import hashlib
import json

import pytest

from virtax_flow import connect
from virtax_flow.__main__ import main
from virtax_flow.guest_service import HOOK_BEFORE_CAPTURE, GuestServiceCore
from virtax_flow.hooks import register_simulated_service, verify_guest_hooks
from virtax_flow.state import GUEST_SERVICE, compare_states, inspect_state
from virtax_flow.testing import Control


def inventory(client):
    return tuple({item.id for item in api.list()} for api in (client.machine, client.point, client.disk))


@pytest.fixture
def service():
    with Control() as cluster:
        register_simulated_service(cluster)
        with connect(cluster.endpoint, api_key="test") as client:
            yield client


def test_lifecycle_and_fork_hash(service):
    before = inventory(service)
    report = verify_guest_hooks(service, paths=["/tmp/proof", "/missing"])
    assert report.status == "verified", report.format()
    assert report.moments == [
        "before-capture", "after-start-from-point", "before-capture", "after-wake",
    ]
    assert any(c["why"] == "config-changed" and c["machine"] == report.source for c in report.configures)
    assert report.files == {
        "/tmp/proof": hashlib.sha256(b"virtax-flow guest-hooks\n").hexdigest(),
        "/missing": "MISSING",
    }
    assert report.cleanup_ok and inventory(service) == before


def test_simulated_inspection_has_complete_deterministic_agent_schema(service):
    boot = service.image.oci("python:3.13-slim")
    machine = service.machine.create(boot.id, services=[(GUEST_SERVICE, {})], wait=True)
    service.machine.fs.write(machine.id, "/proof", b"synthetic")
    before = inspect_state(service, machine.id, ["/proof", "/missing"], transport="guest")
    after = inspect_state(service, machine.id, ["/proof", "/missing"], transport="guest")
    assert before.to_dict() == after.to_dict()
    assert before.hostname == "simulated-guest" and before.boot_id == "simulated-boot"
    assert before.processes == ({
        "pid": 1, "comm": "sleep", "state": "S", "ppid": 0,
        "rss_kb": 1024, "kernel": False,
    },)
    assert before.sockets == ()
    assert before.memory["rss_kb"] == sum(p["rss_kb"] for p in before.processes)
    assert before.files == {
        "/proof": hashlib.sha256(b"synthetic").hexdigest(), "/missing": "MISSING",
    }
    assert compare_states(before, after).identical


def test_started_configure_does_not_prove_config_update(service, monkeypatch):
    before = inventory(service)
    monkeypatch.setattr(service.machine, "services", lambda *args: None)
    report = verify_guest_hooks(service)
    assert report.status == "failed"
    assert f"{report.source}: missing config-changed Configure" in report.errors, report.format()
    assert report.cleanup_ok and inventory(service) == before


def test_failed_command_is_not_a_proof(service):
    before = inventory(service)
    report = verify_guest_hooks(service, before_capture=["exit 3"])
    assert report.status == "failed" and report.errors
    assert any(entry["returncode"] == 3 for entry in report.audit)
    assert report.cleanup_ok and inventory(service) == before


@pytest.mark.parametrize(("skip", "operation"), [(1, "explicit capture"), (2, "hibernation")])
def test_missing_before_capture_is_operation_specific(service, monkeypatch, skip, operation):
    original = GuestServiceCore.hook
    count = 0

    def drop(self, moment, **kwargs):
        nonlocal count
        if moment == HOOK_BEFORE_CAPTURE:
            count += 1
            if count == skip:
                return True
        return original(self, moment, **kwargs)

    monkeypatch.setattr(GuestServiceCore, "hook", drop)
    report = verify_guest_hooks(service)
    assert report.status == "failed" and report.cleanup_ok
    assert f"missing {operation} before-capture" in report.format()


def test_simulated_commands_never_use_host_shell(service, tmp_path):
    marker = tmp_path / "host"
    commands = [f"touch {marker}"]
    report = verify_guest_hooks(service, before_capture=commands, after_start=commands, after_wake=commands)
    assert not marker.exists()
    assert report.status == "verified" and all(e["commands"] for e in report.audit)


def test_duplicate_hook_is_not_a_proof(service, monkeypatch):
    original = GuestServiceCore.hook

    def duplicate(self, moment, **kwargs):
        if moment == HOOK_BEFORE_CAPTURE:
            original(self, moment, **kwargs)
        return original(self, moment, **kwargs)

    monkeypatch.setattr(GuestServiceCore, "hook", duplicate)
    report = verify_guest_hooks(service)
    assert report.status == "failed" and "unexpected explicit capture" in report.format()


def test_stale_inherited_config_fails(service, monkeypatch):
    original = GuestServiceCore.call

    def stale(self, method, payload, **kwargs):
        data = json.loads(original(self, method, payload, **kwargs))
        if any(e["moment"] == "after-start-from-point" for e in data["audit"]):
            data["config"]["paths"].pop()
        return json.dumps(data).encode()

    monkeypatch.setattr(GuestServiceCore, "call", stale)
    report = verify_guest_hooks(service)
    assert report.status == "failed" and "config" in report.format() and report.cleanup_ok


def test_wrong_hash_fails_and_cleans_up(service, monkeypatch):
    before = inventory(service)
    monkeypatch.setattr(type(service.machine.fs), "write", lambda *args: None)
    report = verify_guest_hooks(service)
    assert report.status == "failed" and "hash" in report.format()
    assert report.cleanup_ok and inventory(service) == before


def test_unavailable_and_cli_target_handling(tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    with Control() as cluster, connect(cluster.endpoint, api_key="test") as client:
        before = inventory(client)
        report = verify_guest_hooks(client)
        assert report.status == "unavailable" and not report.moments and not report.audit
        args = ["guest-hooks", "--api", cluster.endpoint, "--json", str(tmp_path / "proof.json")]
        assert main(args) == 2
        assert main([*args, "--simulate"]) == 3
        assert main([*args, "--simulate", "--optional"]) == 0
        assert inventory(client) == before


def test_cli_simulated(tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTAX_API", "invalid://ignored")
    path = tmp_path / "proof.json"
    assert main(["guest-hooks", "--simulate", "--json", str(path)]) == 0
    data = json.loads(path.read_text())
    assert data["status"] == "verified" and data["cleanup_ok"]
    assert data["backend"]["simulated"] is True
    assert "/etc/app.conf" in data["files"]


def test_cli_reports_cleanup_failure(tmp_path, monkeypatch):
    from virtax_flow.client import PointOperations

    def cannot_remove(self, point):
        raise OSError("point retained")

    monkeypatch.setattr(PointOperations, "remove", cannot_remove)
    path = tmp_path / "proof.json"
    assert main(["guest-hooks", "--simulate", "--optional", "--json", str(path)]) == 4
    data = json.loads(path.read_text())
    assert not data["cleanup_ok"]
    assert sum("point retained" in error for error in data["cleanup_errors"]) == 1


def test_fork_delta_accepts_inherited_audit_under_new_machine_id():
    import time

    from virtax_flow.hooks import GuestHookReport, _check_delta

    class MachineAPI:
        def call(self, mid, service, method, timeout=None):
            return json.dumps({
                "service": "virtax-flow",
                "machine": "mch_fork",
                "config": {"paths": ["/etc/app.conf"]},
                "configures": [],
                "audit": [
                    {"moment": "before-capture", "ok": True},
                    {"moment": "after-start-from-point", "ok": True},
                ],
            }).encode()

    class FakeClient:
        machine = MachineAPI()

    report = GuestHookReport(source="mch_source", fork="mch_fork")
    inherited = [{"moment": "before-capture", "ok": True}]
    out = _check_delta(
        FakeClient(), report, "mch_fork", [("fork", "after-start-from-point")],
        {"paths": ["/etc/app.conf"]}, [], time.monotonic() + 5, inherited_previous=inherited,
    )
    assert report.errors == [], report.errors
    assert [e["moment"] for e in out] == ["before-capture", "after-start-from-point"]
    assert report.moments == ["after-start-from-point"]
