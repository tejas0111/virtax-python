import json

import pytest

from virtax_flow.__main__ import main
from virtax_flow.client import Client
from virtax_flow.fleet import fleet_cut
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.testing import Control
from virtax_flow.testing.fleet_demo import run_demo


@pytest.fixture
def fleet():
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service("virtax-flow", hooks=[])
        cluster.register_guest_service("virtax-flow", GuestServiceCore())
        machines = [
            client.machine.create(
                client.image.oci("alpine").id, services=[("virtax-flow", {})], wait=True
            ).id
            for _ in range(3)
        ]
        yield cluster, client, machines


def test_demo_restores_torn_and_fenced_epochs():
    report, independent, frozen, live = run_demo()
    assert independent == [1, 2, 3] and frozen == [3, 3, 3] and live == [4, 4, 4]
    assert report.status == "consistent" and report.prepared == report.resumed == report.machines


def test_prepare_lost_reply_resumes_attempted_only(fleet, monkeypatch):
    _, client, machines = fleet
    call = client.machine.call

    def lose(mid, service, method, *args, **kwargs):
        reply = call(mid, service, method, *args, **kwargs)
        if mid == machines[1] and method.endswith("Quiesce"):
            raise TimeoutError("lost")
        return reply

    monkeypatch.setattr(client.machine, "call", lose)
    report = fleet_cut(client, machines, require_quiesce_commands=False)
    assert report.status == "prepare-failed" and report.cleanup_ok
    assert report.prepared == machines[:1] and report.resumed == machines[:2]
    assert not client.point.list()
    monkeypatch.setattr(client.machine, "call", call)
    assert fleet_cut(client, machines, require_quiesce_commands=False).status == "consistent"


@pytest.mark.parametrize("keep", [True, False])
def test_strict_failure_only_rolls_back_owned_points(fleet, keep, tmp_path):
    cluster, client, machines = fleet
    borrowed = client.machine.capture(machines[0], wait=True)
    cluster.fail_next_point("broken")
    path = tmp_path / "cut.json"
    report = fleet_cut(client, machines, keep_on_failure=keep, cut_id="sample", journal=path, require_quiesce_commands=False)
    data = json.loads(path.read_text())
    assert data["phase"] == "aborted" and data["removed"] == report.removed
    assert data["errors"] == report.errors and data["points"] == report.points
    assert report.status == "capture-failed" and report.cleanup_ok and report.resumed == machines
    assert len(report.points) == 3 and "broken" in str(report.errors)
    remaining = {p.id for p in client.point.list()}
    assert remaining == {borrowed.id} | (set(report.points.values()) if keep else set())


def test_resume_failure_preserves_points_and_continues(fleet, monkeypatch):
    _, client, machines = fleet
    call = client.machine.call

    def fail(mid, service, method, *args, **kwargs):
        if mid == machines[0] and method.endswith("Resume"):
            return b'{"ok":false,"error":"locked"}'
        return call(mid, service, method, *args, **kwargs)

    monkeypatch.setattr(client.machine, "call", fail)
    report = fleet_cut(client, machines, require_quiesce_commands=False)
    assert report.status == "resume-incomplete" and report.resumed == machines[1:]
    assert report.points_ready and report.application_consistency == "unverified"
    assert "locked" in str(report.errors)
    points = client.point.list()
    assert len(points) == 3
    assert all(p.labels["virtax_flow.fleet_cut"] == report.cut_id for p in points)


def test_capture_timeout_reports_uncertain_outcome_and_rolls_back_known_ids(fleet, monkeypatch):
    _, client, machines = fleet
    capture = client.machine.capture

    def lose(mid, **kwargs):
        for participant in machines:
            state = json.loads(
                client.machine.call(participant, "virtax-flow", "/virtax.flow.State/Hooks")
            )
            assert state["quiesced"] and state["cut"] == "test"
        point = capture(mid, **kwargs)
        if mid == machines[1]:
            raise TimeoutError("capture reply lost")
        return point

    monkeypatch.setattr(client.machine, "capture", lose)
    report = fleet_cut(client, machines, cut_id="test", require_quiesce_commands=False)
    assert report.status == "capture-failed" and report.resumed == machines
    assert report.removed == [report.points[machines[0]]]
    assert not report.cleanup_ok and machines[1] in report.cleanup_errors[0]
    assert [p.of for p in client.point.list()] == [machines[1]]


def test_rollback_continues_after_failed_removal(fleet, monkeypatch):
    cluster, client, machines = fleet
    cluster.fail_next_point("failed")
    remove = client.point.remove
    attempted = []

    def fail_once(pid):
        attempted.append(pid)
        if len(attempted) == 1:
            raise RuntimeError("pinned")
        return remove(pid)

    monkeypatch.setattr(client.point, "remove", fail_once)
    report = fleet_cut(client, machines, require_quiesce_commands=False)
    assert not report.cleanup_ok and "pinned" in report.cleanup_errors[0]
    assert report.resumed == machines and report.removed == attempted[1:]
    assert [p.id for p in client.point.list()] == attempted[:1]


@pytest.mark.parametrize("machines", [[], ["bad"], ["mch_a", "mch_a"], ["mch_a b"]])
def test_validation_before_network(machines, fleet):
    _, client, _ = fleet
    with pytest.raises(ValueError):
        fleet_cut(client, machines)


def test_cli_target_and_json(tmp_path, fleet, monkeypatch, capsys):
    path = tmp_path / "fleet.json"
    assert main(["fleet-cut", "--api", "localhost"]) == 2
    assert main(["fleet-cut", "--simulate", "--json", str(path)]) == 0
    data = json.loads(path.read_text())
    assert data["backend"]["simulated"] and len(data["points"]) == 3
    assert data["points_ready"] and data["application_consistency"] == "unverified"
    assert "application consistency: unverified" in capsys.readouterr().out

    # Exercise the live CLI policy over an isolated fake transport.
    cluster, client, machines = fleet
    monkeypatch.setattr("virtax_flow.__main__._target_mismatch", lambda *args: False)
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    args = ["fleet-cut", "--api", cluster.endpoint, "--machines", ",".join(machines), "--json", str(path)]
    assert main(args) == 1
    refused = json.loads(path.read_text())
    assert refused["status"] == "prepare-failed" and not refused["points_ready"]
    assert refused["resumed"] == machines and not client.point.list()
    assert "--checkpoint-only" in capsys.readouterr().out
    assert main([*args, "--checkpoint-only"]) == 0
    opted = json.loads(path.read_text())
    assert opted["points_ready"] and opted["application_consistency"] == "unverified"
    assert opted["quiesce_commands_executed"] is False
    assert main(["fleet-cut", "--simulate", "--checkpoint-only"]) == 2


def test_quiesce_commands_executed_distinguishes_empty_commands(fleet):
    _, client, machines = fleet
    # Fails closed by default: a missing command count never reaches capture.
    blocked = fleet_cut(client, machines)
    assert blocked.status == "prepare-failed" and not blocked.points_ready
    assert blocked.quiesce_commands_executed is False and not client.point.list()
    report = fleet_cut(client, machines, require_quiesce_commands=False)
    assert report.status == "consistent" and report.quiesce_commands_executed is False
    for mid in machines:
        client.machine.services(mid, [("virtax-flow", {"quiesce": ["true"], "resume": ["true"]})])
    fenced = fleet_cut(client, machines)
    assert fenced.status == "consistent" and fenced.quiesce_commands_executed is True
    assert fenced.points_ready and fenced.application_consistency == "unverified"
    assert "application consistency: unverified" in fenced.format()


def test_legacy_reply_without_commands_keeps_journal_valid(fleet, tmp_path, monkeypatch):
    from virtax_flow.fleet import recover_fleet_cut
    _, client, machines = fleet
    for mid in machines:
        client.machine.services(mid, [("virtax-flow", {"quiesce": ["true"], "resume": ["true"]})])
    call = client.machine.call

    def legacy(mid, service, method, *args, **kwargs):
        raw = call(mid, service, method, *args, **kwargs)
        if method.endswith("Quiesce"):
            data = json.loads(raw)
            data.pop("commands", None)
            return json.dumps(data).encode()
        return raw

    monkeypatch.setattr(client.machine, "call", legacy)
    path = tmp_path / "cut.json"
    blocked = fleet_cut(client, machines, require_quiesce_commands=True)
    assert blocked.status == "prepare-failed" and blocked.resumed == machines
    assert not client.point.list()
    report = fleet_cut(client, machines, journal=path, require_quiesce_commands=False)
    assert report.status == "consistent" and report.quiesce_commands_executed is None
    journal = json.loads(path.read_text())
    assert journal["version"] == 1 and journal["phase"] == "done"
    recovered = recover_fleet_cut(client, path)
    assert recovered.status == "recovered" and not recovered.errors
