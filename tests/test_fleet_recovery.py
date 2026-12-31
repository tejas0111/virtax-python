import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from virtax_flow.__main__ import main
from virtax_flow.client import Client
from virtax_flow.fleet import fleet_cut, recover_fleet_cut
from virtax_flow.guest_service import QUIESCE, RESUME, GuestServiceCore
from virtax_flow.testing import Control

SERVICE = "virtax-flow"
HOOKS = "/virtax.flow.State/Hooks"


@pytest.fixture
def fleet(tmp_path):
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service(SERVICE, hooks=[])
        cluster.register_guest_service(SERVICE, GuestServiceCore())
        machines = [
            client.machine.create(
                client.image.oci("alpine").id,
                services=[(SERVICE, {"quiesce": ["true"], "resume": ["true"]})],
                wait=True,
            ).id
            for _ in range(3)
        ]
        yield client, machines, tmp_path / "cut.json"


def prepare(client, machines, count=3, cut="mine"):
    payload = json.dumps({"cut": cut, "participants": machines}).encode()
    for mid in machines[:count]:
        assert json.loads(client.machine.call(mid, SERVICE, QUIESCE, payload))["ok"]


def journal(path, participants, **fields):
    data = dict(
        version=1,
        cut_id="mine",
        machines=participants,
        service=SERVICE,
        phase="preparing",
        prepared=[],
        points={},
        removed=[],
    )
    path.write_text(json.dumps({**data, **fields}))


def test_journal_validation_traverses_point_ids_linearly(tmp_path, monkeypatch):
    from virtax_flow import fleet

    visited = 0

    class CountedPoints(dict):
        def values(self):
            nonlocal visited
            for value in super().values():
                visited += 1
                yield value

    n = 100
    machines = [f"mch_{i}" for i in range(n)]
    points = CountedPoints((mid, f"pnt_{i}") for i, mid in enumerate(machines))
    data = dict(
        version=1, cut_id="mine", machines=machines, phase="aborted", points=points,
        removed=list(points.values()), removed_invalid=list(points.values()),
        removed_unverified=list(points.values()),
    )
    path = tmp_path / "journal"
    path.write_text("{}")
    monkeypatch.setattr(fleet.json, "loads", lambda _: data)
    visited = 0
    assert fleet._read(path) is data
    assert visited <= 8 * n, f"point IDs traversed {visited} times for {n} points"


def test_durable_cut(fleet, monkeypatch):
    client, machines, path = fleet
    call = client.machine.call

    def observe(mid, service, method, *args, **kwargs):
        data = json.loads(path.read_text())
        if method == QUIESCE:
            assert data["phase"] == "preparing"
            assert data["prepared"] == machines[: machines.index(mid)]
            with pytest.raises(ValueError, match="locked"):
                recover_fleet_cut(client, path)
        elif method == RESUME:
            assert data["phase"] == "resuming" and len(data["points"]) == 3
        return call(mid, service, method, *args, **kwargs)

    monkeypatch.setattr(client.machine, "call", observe)
    for _ in range(2):
        report = fleet_cut(client, machines, journal=path)
        data = json.loads(path.read_text())
        assert data["version"] == 1 and data["phase"] == "done"
        for key in ("cut_id", "points", "prepared", "removed", "status"):
            assert data[key] == getattr(report, key)
        assert set(path.parent.iterdir()) == {path, path.with_name(path.name + ".lock")}


def test_active_and_invalid(tmp_path):
    client = Mock(spec=Client)
    path = tmp_path / "journal"
    machines = ["mch_a", "mch_b"]
    journal(path, machines)
    with pytest.raises(ValueError, match="active journal; recover first"):
        fleet_cut(client, machines, journal=path)
    path.write_text("{")
    with pytest.raises(ValueError):
        recover_fleet_cut(client, path)
    for unresolved in ("aborted", "recovered", "recovery-incomplete"):
        journal(path, machines, phase=unresolved, status="capture-failed", cleanup_ok=True)
        with pytest.raises(ValueError, match="unresolved journal"):
            fleet_cut(client, machines, journal=path)
    journal(path, machines, phase="done", status="resume-incomplete", cleanup_ok=True)
    with pytest.raises(ValueError, match="unresolved journal"):
        fleet_cut(client, machines, journal=path)
    journal(path, machines, phase="done", status="consistent", cleanup_ok=False)
    with pytest.raises(ValueError, match="unresolved journal"):
        fleet_cut(client, machines, journal=path)
    journal(path, machines)
    invalid: list[dict[str, object]] = [
        {"version": 2},
        {"machines": machines * 2},
        {"phase": []},
        {"points": {"mch_c": "pnt_a"}},
        {"points": {"mch_a": "bad"}},
        {"service": None},
        {"cut_id": ""},
    ]
    for fields in invalid:
        journal(path, machines, **fields)
        with pytest.raises(ValueError):
            recover_fleet_cut(client, path)
    journal(
        path,
        machines,
        phase="done",
        status="consistent",
        cleanup_ok=True,
        points={"mch_a": "not-a-point"},
    )
    with pytest.raises(ValueError, match="invalid journal point id"):
        recover_fleet_cut(client, path)
    assert not client.mock_calls


def test_partial_prepare(fleet):
    client, machines, path = fleet
    prepare(client, machines, 2)
    journal(path, machines, prepared=machines[:2])
    report = recover_fleet_cut(client, path)
    assert report.status == "recovered" and report.resumed == machines[:2] and not report.points
    for mid in machines:
        assert json.loads(client.machine.call(mid, SERVICE, HOOKS))["cut"] is None
    again = recover_fleet_cut(client, path)
    assert again.status == "recovered" and not again.resumed


def test_unacknowledged_partial_owner(fleet, monkeypatch):
    client, machines, path = fleet
    prepare(client, machines, 1)
    journal(path, machines)
    call = client.machine.call

    def partial(mid, service, method, *args, **kwargs):
        if method == HOOKS and mid == machines[0]:
            return json.dumps(
                {"machine": mid, "service": service, "cut": "mine", "quiesced": False}
            ).encode()
        return call(mid, service, method, *args, **kwargs)

    monkeypatch.setattr(client.machine, "call", partial)
    assert recover_fleet_cut(client, path).resumed == machines[:1]
    assert json.loads(call(machines[0], SERVICE, HOOKS))["cut"] is None


def test_recovery_reserves_idle_guest_against_delayed_quiesce(fleet):
    client, machines, path = fleet
    journal(path, machines)
    report = recover_fleet_cut(client, path)
    assert report.status == "recovered"
    assert report.released == machines and report.resumed == []
    payload = json.dumps({"cut": "mine", "participants": machines}).encode()
    for mid in machines:
        reply = json.loads(client.machine.call(mid, SERVICE, QUIESCE, payload))
        assert reply["ok"] is False and reply["error"] == "cut already released"
        hooks = json.loads(client.machine.call(mid, SERVICE, HOOKS))
        assert hooks["cut"] is None and hooks["quiesced"] is False


def test_recovery_releases_guest_while_quiesce_is_in_progress(fleet, monkeypatch):
    client, machines, path = fleet
    journal(path, machines)
    entered, release, resume_started = (threading.Event(), threading.Event(), threading.Event())
    original_commands = GuestServiceCore._commands

    def slow(self, commands, deadline, *, fail_fast=False):
        if fail_fast:
            entered.set()
            release.wait(2)
        return original_commands(self, commands, deadline, fail_fast=fail_fast)

    monkeypatch.setattr(GuestServiceCore, "_commands", slow)
    call = client.machine.call

    def observe(mid, service, method, *args, **kwargs):
        if mid == machines[0] and method == RESUME:
            resume_started.set()
        return call(mid, service, method, *args, **kwargs)

    monkeypatch.setattr(client.machine, "call", observe)
    payload = json.dumps({"cut": "mine", "participants": machines}).encode()
    quiesce_reply = []

    def prepare_first():
        quiesce_reply.append(client.machine.call(machines[0], SERVICE, QUIESCE, payload))

    thread = threading.Thread(target=prepare_first)
    thread.start()
    assert entered.wait(2)
    result = []
    recovery = threading.Thread(target=lambda: result.append(recover_fleet_cut(client, path)))
    recovery.start()
    assert resume_started.wait(2)
    release.set()
    thread.join(5)
    recovery.join(5)
    assert not thread.is_alive() and not recovery.is_alive()
    assert json.loads(quiesce_reply[0])["ok"] is True
    assert result[0].status == "recovered" and result[0].released == machines
    hooks = json.loads(call(machines[0], SERVICE, HOOKS))
    assert hooks["cut"] is None and hooks["quiesced"] is False


def test_failed_journal_update_still_releases_guest(fleet, monkeypatch):
    client, machines, path = fleet
    replace = os.replace

    def fail_after_prepare(src, dst):
        if dst == path and path.exists() and json.loads(path.read_text())["pending"] == machines[0]:
            raise OSError("disk full")
        replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail_after_prepare)
        with pytest.raises(OSError, match="disk full"):
            fleet_cut(client, machines, journal=path)
    assert set(path.parent.iterdir()) == {path, path.with_name(path.name + ".lock")}
    assert json.loads(path.read_text())["phase"] == "preparing"
    assert json.loads(client.machine.call(machines[0], SERVICE, HOOKS))["cut"] is None
    assert recover_fleet_cut(client, path).status == "recovered"


def test_partial_points(fleet):
    client, machines, path = fleet
    borrowed = client.machine.capture(machines[0], wait=True).id
    prepare(client, machines)
    points = {mid: client.machine.capture(mid, wait=True).id for mid in machines[:2]}
    journal(path, machines, phase="ready", prepared=machines, points=points)
    report = recover_fleet_cut(client, path)
    assert report.status == "recovered" and report.resumed == machines and report.points == points
    assert {p.id for p in client.point.list()} == {borrowed, *points.values()}
    for cleanup in (True, True, False):
        report = recover_fleet_cut(client, path, cleanup_points=cleanup)
        assert report.status == "recovered" and not report.points
        assert set(report.removed) == set(points.values())
        assert [p.id for p in client.point.list()] == [borrowed]
        assert json.loads(path.read_text())["points"] == points


def test_failed_cleanup_retry(fleet, monkeypatch):
    client, machines, path = fleet
    point = client.machine.capture(machines[0], wait=True).id
    journal(path, machines, points={machines[0]: point})
    with monkeypatch.context() as patch:
        patch.setattr(client.point, "remove", Mock(side_effect=RuntimeError("pinned")))
        report = recover_fleet_cut(client, path, cleanup_points=True)
    assert not report.cleanup_ok and report.status == "recovery-incomplete"
    assert report.points == {machines[0]: point} and "pinned" in report.cleanup_errors[0]
    assert recover_fleet_cut(client, path, cleanup_points=True).removed == [point]


@pytest.mark.parametrize("failure", ["conflict", HOOKS, RESUME])
def test_guest_failure(fleet, monkeypatch, failure):
    client, machines, path = fleet
    prepare(client, machines, 1, "other" if failure == "conflict" else "mine")
    prepare(client, machines[1:])
    journal(path, machines)
    call = client.machine.call

    def fail(mid, service, method, *args, **kwargs):
        if mid == machines[0]:
            if method == RESUME:
                assert failure == RESUME
                return b'{"ok":false,"error":"locked"}'
            if failure == HOOKS:
                raise TimeoutError("offline")
        return call(mid, service, method, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(client.machine, "call", fail)
        report = recover_fleet_cut(client, path)
    assert report.status == "recovery-incomplete" and report.resumed == machines[1:]
    assert report.errors and json.loads(path.read_text())["phase"] == report.status
    if failure == "conflict":
        assert "conflict" in report.errors[0]
        assert json.loads(call(machines[0], SERVICE, HOOKS))["cut"] == "other"
    else:
        assert recover_fleet_cut(client, path).resumed == machines[:1]


def test_cli(tmp_path, monkeypatch):
    monkeypatch.delenv("VIRTAX_API", raising=False)
    path = str(tmp_path / "cut.json")
    recover = ["fleet-cut", "--recover", path]
    assert main(["fleet-cut", "--simulate", "--journal", path]) == 0
    assert json.loads((tmp_path / "cut.json").read_text())["phase"] == "done"
    assert main(recover) == 2
    assert main([*recover, "--simulate"]) == 2
    with Control() as cluster:
        assert main([*recover, "--api", cluster.endpoint]) == 2


def test_real_coordinator_sigkill_releases_lock_and_recovers(tmp_path):
    marker = tmp_path / "quiesced"
    release = tmp_path / "release"
    journal = tmp_path / "cut.json"

    class BlockingCore(GuestServiceCore):
        def __init__(self):
            super().__init__(SERVICE)

        def clone(self, *, keep_history=False):
            candidate = BlockingCore()
            if keep_history:
                self._copy_history(candidate)
            return candidate

        def call(self, method, payload):
            result = super().call(method, payload)
            if method == QUIESCE and not marker.exists():
                marker.write_text("1")
                deadline = time.monotonic() + 10
                while not release.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
            return result

    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service(SERVICE, hooks=[])
        machines = [
            client.machine.create(
                client.image.oci("alpine").id, services=[(SERVICE, {})], wait=True
            ).id
            for _ in range(3)
        ]
        cluster.register_guest_service(SERVICE, BlockingCore(), machine=machines[0])
        for mid in machines[1:]:
            cluster.register_guest_service(SERVICE, GuestServiceCore(), machine=mid)
        script = (
            "import virtax_flow\n"
            "from virtax_flow.fleet import fleet_cut\n"
            f"with virtax_flow.connect({cluster.endpoint!r}, api_key='test', timeout=10) as client:\n"
            f"    fleet_cut(client, {machines!r}, journal={str(journal)!r}, timeout=5)\n"
        )
        child = subprocess.Popen([sys.executable, "-c", script])
        deadline = time.monotonic() + 10
        while not marker.exists():
            assert time.monotonic() < deadline, "child never reached the first Quiesce"
            assert child.poll() is None, f"child exited before kill: {child.returncode}"
            time.sleep(0.01)
        child.kill()
        child.wait(timeout=5)
        release.write_text("1")
        data = json.loads(journal.read_text())
        assert data["phase"] == "preparing" and data["pending"] == machines[0]
        assert data["prepared"] == [] and data["points"] == {}
        report = recover_fleet_cut(client, journal)
        assert report.status == "recovered" and report.resumed == machines[:1]
        hooks = json.loads(client.machine.call(machines[0], SERVICE, HOOKS))
        assert hooks["cut"] is None and hooks["quiesced"] is False
        assert json.loads(journal.read_text())["phase"] == "recovered"


@pytest.mark.parametrize("terminal_only", [False, True], ids=["all-writes", "terminal-only"])
def test_recovery_releases_guests_when_journal_write_fails(fleet, monkeypatch, terminal_only):
    client, machines, path = fleet
    prepare(client, machines)
    journal(path, machines)
    replace = os.replace

    def fail(src, dst):
        if Path(dst) == path and (
            not terminal_only or json.loads(Path(src).read_text())["phase"] == "recovered"
        ):
            raise OSError("disk full")
        replace(src, dst)

    monkeypatch.setattr(os, "replace", fail)
    report = recover_fleet_cut(client, path)
    assert report.status == "recovery-incomplete"
    assert report.resumed == machines and report.cleanup_ok
    # Journal write errors are accumulated; check that at least one exists.
    assert any("journal write failed" in e for e in report.errors)
    assert json.loads(path.read_text())["phase"] == ("recovering" if terminal_only else "preparing")
    for mid in machines:
        hooks = json.loads(client.machine.call(mid, SERVICE, HOOKS))
        assert hooks["cut"] is None and hooks["quiesced"] is False


def test_recovery_certifies_owned_point_set(fleet):
    client, machines, path = fleet
    prepare(client, machines)
    point = client.machine.capture(
        machines[0], labels={"virtax_flow.fleet_cut": "mine"}, wait=True
    ).id
    journal(path, machines, phase="capturing", prepared=machines, points={machines[0]: point})
    report = recover_fleet_cut(client, path)
    assert report.status == "recovered" and report.point_set == {
        "journaled": 1,
        "verified": [point],
        "issues": [],
        "certified": True,
    }
    assert "point-set: certified (1/1)" in report.format()
    client.point.remove(point)


def test_recovery_marks_unlabeled_point_uncertified(fleet):
    client, machines, path = fleet
    prepare(client, machines)
    point = client.machine.capture(machines[0], wait=True).id
    journal(path, machines, phase="capturing", prepared=machines, points={machines[0]: point})
    report = recover_fleet_cut(client, path)
    assert report.status == "recovered"
    assert report.point_set["certified"] is False
    assert report.point_set["verified"] == []
    assert report.point_set["issues"] == [{"point": point, "code": "cut_label_mismatch"}]
    assert "point-set: unverified (0/1)" in report.format()
    client.point.remove(point)
    # Cleanup of an unlabeled point must stay uncertified across passes.
    second_point = client.machine.capture(machines[0], wait=True).id
    journal(path, machines, phase="capturing", prepared=machines, points={machines[0]: second_point})
    first_cleanup = recover_fleet_cut(client, path, cleanup_points=True)
    assert first_cleanup.point_set["certified"] is False
    assert first_cleanup.removed == [second_point]
    second_cleanup = recover_fleet_cut(client, path, cleanup_points=True)
    assert second_cleanup.point_set["certified"] is False
    assert second_cleanup.point_set["verified"] == []
    assert second_cleanup.point_set["issues"] == [
        {"point": second_point, "code": "cut_label_mismatch"}
    ]


def test_recovery_certifies_removed_point_on_second_pass(fleet):
    client, machines, path = fleet
    prepare(client, machines)
    point = client.machine.capture(
        machines[0], labels={"virtax_flow.fleet_cut": "mine"}, wait=True
    ).id
    journal(path, machines, phase="capturing", prepared=machines, points={machines[0]: point})
    first = recover_fleet_cut(client, path, cleanup_points=True)
    assert first.point_set["certified"] is True and first.removed == [point]
    second = recover_fleet_cut(client, path, cleanup_points=True)
    assert second.point_set == {
        "journaled": 1,
        "verified": [point],
        "issues": [],
        "certified": True,
    }
    # A point that had already vanished before its first cleanup pass was never
    # ownership-verified and must not become certified on the next pass.
    missing = client.machine.capture(
        machines[0], labels={"virtax_flow.fleet_cut": "mine"}, wait=True
    ).id
    client.point.remove(missing)
    journal(path, machines, phase="capturing", prepared=machines, points={machines[0]: missing})
    first_missing = recover_fleet_cut(client, path, cleanup_points=True)
    assert first_missing.point_set["certified"] is False
    assert first_missing.point_set["issues"] == [{"point": missing, "code": "missing"}]
    second_missing = recover_fleet_cut(client, path, cleanup_points=True)
    assert second_missing.point_set["certified"] is False
    assert second_missing.point_set["verified"] == []
    assert second_missing.point_set["issues"] == [{"point": missing, "code": "missing"}]
