import json
import threading
import time

import pytest

from virtax_flow import connect
from virtax_flow.__main__ import main
from virtax_flow.client import DiskOperations
from virtax_flow.guest_service import HOOK_BEFORE_CAPTURE, GuestServiceCore
from virtax_flow.hooks import register_simulated_service, verify_guest_hooks
from virtax_flow.testing import Control


@pytest.fixture
def service():
    with Control() as cluster:
        register_simulated_service(cluster)
        with connect(cluster.endpoint, api_key="test") as client:
            yield client


def test_failed_copy_wait_reports_retained_disk(monkeypatch, tmp_path):
    ready, remove = DiskOperations.ready, DiskOperations.remove
    waits: list[str] = []

    def fail_copy(self, disk, **kwargs):
        waits.append(disk)
        if len(waits) == 2:
            raise OSError("copy not ready")
        return ready(self, disk, **kwargs)

    def retain_copy(self, disk):
        if disk == waits[1]:
            raise OSError("copy retained")
        return remove(self, disk)

    monkeypatch.setattr(DiskOperations, "ready", fail_copy)
    monkeypatch.setattr(DiskOperations, "remove", retain_copy)
    path = tmp_path / "proof.json"
    assert main(["guest-hooks", "--simulate", "--json", str(path)]) == 4
    report = json.loads(path.read_text())
    assert report["status"] == "failed" and not report["cleanup_ok"]
    assert "copy not ready" in report["errors"][0]
    assert report["cleanup_errors"] == [f"remove disk {waits[1]}: copy retained"]


def test_blocked_flush_is_single_flight(monkeypatch):
    core = GuestServiceCore()
    core.configure('{"paths":["/slow"]}', "m", 0)
    release = threading.Event()
    workers: list[threading.Thread] = []

    def blocked(paths):
        workers.append(threading.current_thread())
        release.wait()
        return [], []

    monkeypatch.setattr(core, "_fsync_paths", blocked)
    try:
        for _ in range(4):
            assert not core.hook(HOOK_BEFORE_CAPTURE, max_budget=0.05)
        assert len(workers) == 1
        assert len(core.audit) == 4 and all(not e["ok"] for e in core.audit)
        assert all(e["fsync_errors"] == ["fsync still in progress from an earlier hook"]
                   for e in list(core.audit)[1:])
    finally:
        release.set()
        for worker in workers:
            worker.join(1)
    assert core.hook(HOOK_BEFORE_CAPTURE)


def test_timed_out_command_kills_background_child(tmp_path):
    core = GuestServiceCore()
    marker = tmp_path / "marker"
    command = f"sh -c '(sleep 0.2; echo child > {marker}) & sleep 5'"
    core.configure(json.dumps({"before_capture": [command]}), "m", 0)
    assert not core.hook(HOOK_BEFORE_CAPTURE, max_budget=0.08)
    assert core.audit[-1]["commands"][0]["error"] == "timeout"
    time.sleep(0.4)
    assert not marker.exists()


def test_historical_config_changed_is_not_proof(service, monkeypatch):
    original = GuestServiceCore.call

    def stale(self, method, payload, **kwargs):
        data = json.loads(original(self, method, payload, **kwargs))
        data["configures"] = [{"machine": self.machine, "why": why}
                              for why in ("started", "config-changed")]
        return json.dumps(data).encode()

    monkeypatch.setattr(GuestServiceCore, "call", stale)
    # The stale service never adds a new Configure, so this waits out the
    # deadline; generous so load does not expire the deadline before the
    # Configure check runs.
    report = verify_guest_hooks(service, timeout=4.0)
    assert report.status == "failed" and report.cleanup_ok
    assert report.errors == [f"{report.source}: missing config-changed Configure"]


@pytest.mark.parametrize("stall_at", [1, 2, 5])
def test_hooks_rpc_deadline_reaches_grpc(service, monkeypatch, stall_at):
    original = GuestServiceCore.call
    calls = 0
    release = threading.Event()
    stalled = threading.Event()

    def stall(self, method, payload, **kwargs):
        nonlocal calls
        calls += 1
        if calls >= stall_at:
            stalled.set()
            release.wait(40)
        return original(self, method, payload, **kwargs)

    monkeypatch.setattr(GuestServiceCore, "call", stall)
    started = time.monotonic()
    try:
        # Allow slow CI setup to reach the selected RPC. The fifth Hooks call
        # follows Inspect, so incomplete state evidence must not abort first.
        # Returning before release (and the 40 s server wait) proves that the
        # RPC deadline, not the handler finishing, unblocked verification.
        report = verify_guest_hooks(service, timeout=20.0)
        assert time.monotonic() - started < 35.0
        assert stalled.is_set() and not release.is_set()
        assert calls >= stall_at
        assert report.status == "failed" and report.cleanup_ok and report.errors
        assert any("timed-out" in error or "deadline" in error for error in report.errors)
    finally:
        release.set()
