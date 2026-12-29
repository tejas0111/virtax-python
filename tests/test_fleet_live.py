import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from virtax_flow.client import Client
from virtax_flow.fleet_live import fence_commands, run_fleet_cut_proof
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.testing import Control


@pytest.fixture
def client():
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service("virtax-flow", hooks=[])
        cluster.register_guest_service("virtax-flow", GuestServiceCore())
        yield client


@pytest.fixture(autouse=True)
def commands(monkeypatch):
    calls = Mock(return_value=0)
    monkeypatch.setattr(GuestServiceCore, "_run_command", staticmethod(calls))
    return calls


def assert_clean(client, result):
    assert result["cleanup_ok"] and result["cleanup_errors"] == []
    assert not client.machine.list()
    assert not client.point.list()
    assert not client.disk.list()


def test_consistent_cut_has_guest_evidence(client):
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["status"] == "consistent", result
    assert result["backend"]["simulated"] is True
    assert not result["workload"]["enabled"] and result["workload"]["note"]
    assert result["cut_id"] == result["report"]["cut_id"]
    assert len(set(result["points"].values())) == 3
    assert [h["machine"] for h in result["hooks"]] == result["machines"] == list(result["points"])
    assert all(h["quiesce_ok"] and h["resume_ok"] for h in result["hooks"])
    assert_clean(client, result)


def test_fence_commands():
    stop, resume = fence_commands()
    assert all(path in stop for path in ("/run/fleet.pid", "/run/fleet.epoch", "/run/fleet.fence"))
    assert "-STOP" in stop and "/proc/$pid/status" in stop
    assert "-CONT" in resume and "/run/fleet.pid" in resume


@pytest.mark.parametrize("failure", [None, "mismatch", "stalled", "placement"])
def test_workload_restores_and_checks_each_point(client, monkeypatch, commands, failure):
    monkeypatch.setattr(client.cluster, "version", lambda: SimpleNamespace(build="test-stub"))
    launched = set()
    uploaded = set()
    restored = []
    reads = {}
    restored_by_fork = {}
    resumed_forks = set()
    create = client.machine.create
    call = client.machine.call

    def place(*args, **kwargs):
        if "point" in kwargs:
            restored.append(kwargs["point"])
            if failure == "placement":
                raise RuntimeError("fork placement failed")
            machine = create(*args, **kwargs)
            restored_by_fork[machine.id] = kwargs["point"]
            return machine
        return create(*args, **kwargs)

    def guest_call(mid, service, method, *args, **kwargs):
        if mid in restored_by_fork:
            cut = client.point.get(restored_by_fork[mid]).labels["virtax_flow.fleet_cut"]
            if method.endswith("/Hooks"):
                return json.dumps(
                    {"machine": mid, "service": service, "cut": cut, "quiesced": True,
                     "ok": True, "audit": [], "configures": []}
                ).encode()
            if method.endswith("/Resume"):
                resumed_forks.add(mid)
                return json.dumps({"ok": True, "cut": cut, "machine": mid}).encode()
        return call(mid, service, method, *args, **kwargs)

    def upload(self, mid, path, data):
        assert path == "/opt/fleet_writer.py" and data == Path("guest/fleet_writer.py").read_bytes()
        uploaded.add(mid)

    def spawn(mid, command, *, keep):
        assert mid in uploaded and command == ["python3", "/opt/fleet_writer.py"] and keep
        launched.add(mid)
        return Mock()

    def read(self, mid, path):
        if path == "/run/fleet.pid":
            return "101"
        if path == "/run/fleet.fence":
            return "7"
        assert path == "/run/fleet.epoch"
        if mid not in launched:
            if mid in resumed_forks:
                return "9"
            return "8" if failure == "mismatch" else "7"
        reads[mid] = reads.get(mid, 0) + 1
        if reads[mid] <= 2:
            return str(reads[mid])
        return "7" if failure == "stalled" or reads[mid] == 3 else "9"

    monkeypatch.setattr(client.machine, "create", place)
    monkeypatch.setattr(client.machine, "call", guest_call)
    monkeypatch.setattr(client.machine, "spawn", spawn)
    monkeypatch.setattr(type(client.machine.fs), "write", upload)
    monkeypatch.setattr(type(client.machine.fs), "read_text", read)
    # The "stalled" case must wait out the timeout for a writer that never
    # advances; 2 s keeps the in-memory RPCs from hitting their own deadline
    # under heavy shared-host load (it passes either way on an idle host).
    result = run_fleet_cut_proof(client, timeout=2.0 if failure == "stalled" else 5)
    assert result["status"] == ("failed" if failure else "consistent"), result
    assert launched == set(result["machines"]) and len(launched) == 3
    assert restored == list(result["points"].values())
    assert {c.args[0] for c in commands.call_args_list} == set(fence_commands())
    evidence = result["workload"]
    assert evidence["enabled"] and evidence["resumed_advanced"] == (failure != "stalled")
    assert evidence["restored_equal"] == (
        [] if failure in ("mismatch", "placement") else result["machines"]
    )
    for record in evidence["machines"].values():
        assert record["writer_pid"] == 101 and record["fence_epoch"] == 7
        assert record["live_after_epoch"] == (None if failure == "stalled" else 9)
        assert record["restored_epoch"] == {"mismatch": 8, "placement": None}.get(failure, 7)
        assert record["restored_live_after_epoch"] == (None if failure == "placement" else 9)
    assert_clean(client, result)


def test_unregistered_service_skips_boot(monkeypatch):
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        monkeypatch.setattr(client.disk, "from_image", lambda image: pytest.fail("unexpected boot"))
        result = run_fleet_cut_proof(client)
        assert result["status"] == "unavailable" and "virtax-flow" in result["note"]
        assert not result["machines"] and not result["points"] and not result["hooks"]
        assert result["report"] is None
        assert_clean(client, result)


def test_partial_create_releases_disks_and_machines(client, monkeypatch):
    create = client.machine.create

    def fail_second(*args, **kwargs):
        if kwargs["name"] == "fleet-b":
            raise RuntimeError("placement failed")
        return create(*args, **kwargs)

    monkeypatch.setattr(client.machine, "create", fail_second)
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["status"] == "failed" and "placement failed" in str(result["errors"])
    assert len(result["machines"]) == 1
    assert_clean(client, result)


def test_wrong_cut_audit_invalidates_success(client, monkeypatch):
    call = client.machine.call

    def stale(mid, service, method, *args, **kwargs):
        reply = call(mid, service, method, *args, **kwargs)
        if method.endswith("/Hooks"):
            data = json.loads(reply)
            for entry in data["audit"]:
                entry["cut"] = "other"
            return json.dumps(data).encode()
        return reply

    monkeypatch.setattr(client.machine, "call", stale)
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["report"]["status"] == "consistent"
    assert result["status"] == "failed" and result["errors"]
    assert len(result["hooks"]) == 3 and not any(h["resume_ok"] for h in result["hooks"])
    assert_clean(client, result)


def test_capture_rollback_preserves_existing_resources():
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service("virtax-flow", hooks=[])
        cluster.register_guest_service("virtax-flow", GuestServiceCore())
        disk = client.image.oci("alpine")
        machine = client.machine.create(disk.id, wait=True)
        point = client.machine.capture(machine.id, wait=True)
        cluster.fail_next_point("broken")
        result = run_fleet_cut_proof(client, image="alpine", timeout=5)
        assert result["status"] == "failed" and "broken" in str(result["errors"])
        assert result["report"]["status"] == "capture-failed" and result["cleanup_ok"]
        assert [m.id for m in client.machine.list()] == [machine.id]
        assert [p.id for p in client.point.list()] == [point.id]
        assert [d.id for d in client.disk.list()] == [disk.id]


def test_script_rejects_fake_endpoint(tmp_path, client):
    path = tmp_path / "fleet-cut.json"
    result = subprocess.run(
        [
            sys.executable,
            "scripts/live_fleet_cut.py",
            "--json",
            str(path),
            "--api",
            client.endpoint.target,
            "--api-key",
            "test",
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2 and "real cluster" in result.stderr
    assert not path.exists()


def test_script_requires_api(tmp_path):
    path = tmp_path / "fleet-cut.json"
    result = subprocess.run(
        [sys.executable, "scripts/live_fleet_cut.py", "--json", str(path)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k not in ("VIRTAX_API", "VIRTAX_API_KEY")},
    )
    assert result.returncode == 2 and "VIRTAX_API" in result.stderr
    assert not path.exists()
