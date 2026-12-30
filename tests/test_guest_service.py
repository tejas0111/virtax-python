"""Real virtax guest service: Configure/Hook protocol and state endpoint."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import grpc
import pytest

import virtax_flow
from virtax_flow._pb.virtax.cluster import services_pb2 as services_model
from virtax_flow._pb.virtax.init import guest_pb2, guest_pb2_grpc, init_pb2
from virtax_flow.guest_service import (
    GuestServiceCore,
    serve_unix,
)
from virtax_flow.testing import Control

Q = "/virtax.flow.State/Quiesce"
R = "/virtax.flow.State/Resume"
PREPARE = b'{"cut":"one","participants":["mch_a"]}'
RELEASE = b'{"cut":"one"}'


@pytest.mark.parametrize("key", ["quiesce", "resume"])
@pytest.mark.parametrize("bad", [None, "true", [1]])
def test_barrier_config_types(key, bad):
    with pytest.raises(ValueError, match=key):
        GuestServiceCore().configure(json.dumps({key: bad}), "mch_a", 0)


def test_barrier_ownership_and_idempotency(tmp_path):
    log = tmp_path / "commands"
    core = GuestServiceCore()
    core.configure(json.dumps({"quiesce": [f"echo pause >> {log}"],
                               "resume": [f"echo play >> {log}"]}), "mch_a", 0)
    for bad in [b'{}', RELEASE, PREPARE.replace(b'mch_a', b'mch_b')]:
        with pytest.raises(ValueError):
            core.call(Q, bad)
    assert json.loads(core.call(Q, PREPARE))["ok"]
    core = core.clone(keep_history=True)
    retry = json.loads(core.call(Q, PREPARE))
    assert retry["ok"] and retry["commands"] == 1
    for method, payload in [(Q, PREPARE), (R, RELEASE)]:
        conflict = json.loads(core.call(method, payload.replace(b'one', b'two')))
        assert not conflict["ok"] and conflict["cut"] == "one"
    state = json.loads(core.call("/virtax.flow.State/Hooks", b""))
    assert state["quiesced"] and state["cut"] == "one" and state["quiesced_at"]
    for _ in range(2):
        assert json.loads(core.call(R, RELEASE))["ok"]
    assert log.read_text().split() == ["pause", "play"]
    assert [e["moment"] for e in core.audit] == ["quiesce", "resume"]


@pytest.mark.parametrize("command", ["exit 3", "sleep 30"])
def test_failed_fence_can_be_compensated(command, tmp_path):
    lock = tmp_path / "lock"
    core = GuestServiceCore()
    core.configure(json.dumps({"quiesce": [f"touch {lock}", command],
                               "resume": [f"rm {lock}"], "hook_timeout_seconds": 0.2}), "mch_a", 0)
    start = time.monotonic()
    assert not json.loads(core.call(Q, PREPARE))["ok"]
    # Generous bound (still far below the 30 s sleep) under shared-host load.
    assert time.monotonic() - start < 15 and lock.exists()
    assert not core.audit[-1]["ok"]
    assert json.loads(core.call(R, RELEASE))["ok"] and not lock.exists()
    # A server-side max_budget bounds barrier commands below hook_timeout_seconds.
    bounded = GuestServiceCore()
    bounded.configure('{"quiesce": ["sleep 5"], "hook_timeout_seconds": 30}', "mch_a", 0)
    started = time.monotonic()
    assert not json.loads(bounded.call(Q, PREPARE, max_budget=0.1))["ok"]
    assert time.monotonic() - started < 4
    # A request queued behind _operation still honours its caller deadline.
    queued = GuestServiceCore()
    marker = tmp_path / "queued-marker"
    queued.configure(json.dumps({"quiesce": [f"touch {marker}"]}), "mch_a", 0)
    held, release = threading.Event(), threading.Event()

    def holder() -> None:
        with queued._operation:
            held.set()
            release.wait(5)

    thread = threading.Thread(target=holder)
    thread.start()
    assert held.wait(2)
    answer: dict[str, object] = {}

    def queued_call() -> None:
        answer["result"] = json.loads(queued.call(Q, PREPARE, max_budget=0.05))

    caller = threading.Thread(target=queued_call)
    caller.start()
    time.sleep(0.2)
    release.set()
    thread.join(2)
    caller.join(2)
    assert not answer["result"]["ok"] and not marker.exists()
    # Compensation timeout is pinned across reconfiguration after Quiesce.
    pinned = GuestServiceCore()
    pinned.configure(
        json.dumps({"quiesce": ["true"], "resume": ["sleep 0.15"], "hook_timeout_seconds": 5}),
        "mch_a", 0,
    )
    assert json.loads(pinned.call(Q, PREPARE))["ok"]
    pinned.configure(
        json.dumps({"quiesce": ["true"], "resume": ["sleep 0.15"], "hook_timeout_seconds": 0.01}),
        "mch_a", 1,
    )
    assert json.loads(pinned.call(R, RELEASE))["ok"]


def test_barrier_socket(free_socket):
    target, path = free_socket
    server = serve_unix(path)
    try:
        with grpc.insecure_channel(target) as channel:
            with pytest.raises(grpc.RpcError) as exc:
                channel.unary_unary(Q)(RELEASE, timeout=2)
            assert exc.value.code() == grpc.StatusCode.INVALID_ARGUMENT
            assert json.loads(channel.unary_unary(Q)(PREPARE, timeout=2))["ok"]
            assert json.loads(channel.unary_unary(R)(RELEASE, timeout=2))["ok"]
    finally:
        server.stop()


def test_failed_resume_does_not_acknowledge_stale_prepare(tmp_path):
    gate = tmp_path / "gate"
    core = GuestServiceCore()
    core.configure(json.dumps({"resume": [f"test -f {gate}"]}), "mch_a", 0)
    assert json.loads(core.call(Q, PREPARE))["ok"]
    assert not json.loads(core.call(R, RELEASE))["ok"]
    assert not json.loads(core.call(Q, PREPARE))["ok"]
    gate.touch()
    assert json.loads(core.call(R, RELEASE))["ok"]
    assert not json.loads(core.call(Q, PREPARE))["ok"]


@pytest.fixture
def free_socket(tmp_path):
    path = tmp_path / "guest.sock"
    return f"unix:{path}", str(path)


def test_core_configure_and_hooks_run_commands(tmp_path):
    marker = tmp_path / "log"
    core = GuestServiceCore("probe")
    ok = core.configure(
        json.dumps({
            "before_capture": [f"echo before >> {marker}"],
            "after_start_from_point": [f"echo start >> {marker}"],
            "after_wake": [f"echo wake >> {marker}"],
            "paths": ["/etc/hostname"],
        }),
        "mch_000000000000000000000001",
        guest_pb2.WHY_STARTED,
    )
    assert ok is True
    assert core.hook(init_pb2.HOOK_BEFORE_CAPTURE) is True
    assert core.hook(init_pb2.HOOK_AFTER_START_FROM_POINT) is True
    assert core.hook(init_pb2.HOOK_AFTER_WAKE) is True
    assert marker.read_text().split() == ["before", "start", "wake"]
    moments = [entry["moment"] for entry in core.audit]
    assert moments == ["before-capture", "after-start-from-point", "after-wake"]
    assert all(entry["ok"] for entry in core.audit)


def test_core_hook_failure_is_recorded_without_raising(tmp_path):
    core = GuestServiceCore("probe")
    core.configure(json.dumps({"before_capture": ["exit 3"]}), "mch_x", 0)
    assert core.hook(init_pb2.HOOK_BEFORE_CAPTURE) is False
    entry = core.audit[-1]
    assert entry["ok"] is False and entry["returncode"] == 3


def test_quiesce_creates_file_before_flush(tmp_path):
    path = tmp_path / "created"
    core = GuestServiceCore()
    core.configure(json.dumps({"before_capture": [f"touch {path}"], "paths": [str(path)]}), "m", 0)
    assert core.hook(init_pb2.HOOK_BEFORE_CAPTURE)
    assert path.exists() and not core.audit[-1]["fsync_missing"]


def test_rpc_deadline_bounds_slow_flush(free_socket, monkeypatch):
    import threading

    target, path = free_socket
    core = GuestServiceCore()
    core.configure('{"paths":["/slow"],"hook_timeout_seconds":60}', "m", 0)
    assert core.config["hook_timeout_seconds"] < 5

    release = threading.Event()

    def slow(paths):
        # Longer than the RPC deadline so a bounded server must abandon it and
        # record the timeout; generous slack keeps this stable under host load.
        release.wait(60)
        return [], []

    monkeypatch.setattr(core, "_fsync_paths", slow)
    server = serve_unix(path, core)
    try:
        with grpc.insecure_channel(target) as channel:
            grpc.channel_ready_future(channel).result(timeout=20)
            began = time.monotonic()
            try:
                answer = guest_pb2_grpc.GuestStub(channel).Hook(
                    guest_pb2.HookRequest(moment=init_pb2.HOOK_BEFORE_CAPTURE),
                    timeout=8.0,
                )
                assert not answer.done
            except grpc.RpcError as error:
                # The client deadline can win under load; the server must still
                # have bounded the flush rather than waiting out the 60 s stall.
                assert error.code() == grpc.StatusCode.DEADLINE_EXCEEDED
            assert time.monotonic() - began < 30.0
            limit = time.monotonic() + 20.0
            while time.monotonic() < limit and not core.audit:
                time.sleep(0.05)
            assert core.audit
            assert "timeout" in core.audit[-1]["fsync_errors"][0]
    finally:
        release.set()
        server.stop()


@pytest.mark.parametrize("timeout", [None, True, False, "nan", "inf", 0, -1, 10**400])
def test_invalid_timeout_preserves_configuration(free_socket, timeout):
    target, path = free_socket
    core = GuestServiceCore()
    core.configure('{"hook_timeout_seconds": 2}', "original", 0)
    server = serve_unix(path, core)
    try:
        with grpc.insecure_channel(target) as channel, pytest.raises(grpc.RpcError) as caught:
            guest_pb2_grpc.GuestStub(channel).Configure(guest_pb2.ConfigureRequest(
                machine="replacement", config=json.dumps({"hook_timeout_seconds": timeout})
            ), timeout=5)
        assert caught.value.code() == grpc.StatusCode.INVALID_ARGUMENT
        assert core.machine == "original" and core.config["hook_timeout_seconds"] == 2
        assert len(core.configures) == 1
    finally:
        server.stop()


def test_hook_binary_output_and_launch_failure_are_audited(monkeypatch):
    core = GuestServiceCore()
    core.configure(json.dumps({"after_wake": [r"printf '\377'"]}), "machine", 0)
    assert core.hook(init_pb2.HOOK_AFTER_WAKE)

    def fail(*args, **kwargs):
        raise OSError("cannot launch")

    monkeypatch.setattr("subprocess.Popen", fail)
    assert not core.hook(init_pb2.HOOK_AFTER_WAKE)
    assert [entry["ok"] for entry in core.audit] == [True, False]
    assert "cannot launch" in core.audit[-1]["commands"][0]["error"]


def test_fsync_missing_is_nonfatal_but_io_error_fails_capture(tmp_path, monkeypatch):
    path = tmp_path / "state"
    core = GuestServiceCore()
    core.configure(json.dumps({"paths": [str(path)]}), "machine", 0)
    assert core.hook(init_pb2.HOOK_BEFORE_CAPTURE)
    assert core.audit[-1]["fsync_missing"] == [str(path)]
    path.touch()

    def fail(fd):
        raise OSError("sync failed")

    monkeypatch.setattr("os.fsync", fail)
    assert not core.hook(init_pb2.HOOK_BEFORE_CAPTURE)
    assert "sync failed" in core.audit[-1]["fsync_errors"][0]
    assert not core.audit[-1]["ok"]


def test_core_inspect_and_hooks_methods():
    core = GuestServiceCore("probe")
    core.configure(json.dumps({"paths": ["/etc/hostname"]}), "mch_x", 0)
    raw = core.call("/virtax.flow.State/Inspect", b"")
    snap = json.loads(raw)
    assert snap["schema"] == 1
    assert snap["processes"]
    assert "/etc/hostname" in snap["files"]
    hooks = json.loads(core.call("/virtax.flow.State/Hooks", b""))
    assert hooks["service"] == "probe"
    assert hooks["machine"] == "mch_x"
    with pytest.raises(KeyError):
        core.call("/virtax.flow.State/Nope", b"")


def test_guest_service_wire_configure_hook_and_call_over_unix_socket(free_socket):
    target, path = free_socket
    core = GuestServiceCore("probe")
    server = serve_unix(path, core)
    try:
        channel = grpc.insecure_channel(target)
        stub = guest_pb2_grpc.GuestStub(channel)
        answer = stub.Configure(
            guest_pb2.ConfigureRequest(
                config=json.dumps({"paths": ["/etc/hostname"]}),
                machine="mch_000000000000000000000001",
                why=guest_pb2.WHY_STARTED,
            ),
            timeout=10,
        )
        assert answer.configured is True
        hooked = stub.Hook(
            guest_pb2.HookRequest(moment=init_pb2.HOOK_BEFORE_CAPTURE), timeout=10
        )
        assert hooked.done is True
        inspect = channel.unary_unary(
            "/virtax.flow.State/Inspect",
            request_serializer=lambda b: b,
            response_deserializer=lambda b: b,
        )
        snap = json.loads(inspect(b"", timeout=10))
        assert snap["schema"] == 1 and "/etc/hostname" in snap["files"]
        hooks = channel.unary_unary(
            "/virtax.flow.State/Hooks",
            request_serializer=lambda b: b,
            response_deserializer=lambda b: b,
        )
        log = json.loads(hooks(b"", timeout=10))
        assert log["audit"][-1]["moment"] == "before-capture"
        channel.close()
    finally:
        server.stop(0)


def test_fake_invokes_before_capture_after_start_and_after_wake():
    with Control() as cluster:
        cluster.define_guest_service(
            "probe",
            hooks=[
                services_model.HOOK_BEFORE_CAPTURE,
                services_model.HOOK_AFTER_START_FROM_POINT,
                services_model.HOOK_AFTER_WAKE,
            ],
        )
        core = GuestServiceCore("probe")
        cluster.register_guest_service("probe", core)
        with virtax_flow.connect(cluster.endpoint, api_key="test") as client:
            boot = client.image.oci("python:3.13-slim")
            machine = client.machine.create(
                boot.id,
                services=[("probe", {"paths": ["/etc/hostname"]})],
                wait=True,
            )
            def hooks(mid):
                return json.loads(client.machine.call(mid, "probe", "/virtax.flow.State/Hooks"))

            assert hooks(machine.id)["machine"] == machine.id
            assert hooks(machine.id)["config"]["paths"] == ["/etc/hostname"]
            point = client.machine.capture(machine.id, wait=True)
            assert [e["moment"] for e in hooks(machine.id)["audit"]] == ["before-capture"]
            fork = client.machine.fork(machine.id, wait=True)
            assert [e["moment"] for e in hooks(machine.id)["audit"]] == [
                "before-capture",
                "before-capture",
            ]
            assert hooks(fork.id)["machine"] == fork.id
            assert [e["moment"] for e in hooks(fork.id)["audit"]] == [
                "after-start-from-point",
            ]
            client.machine.hibernate(machine.id)
            client.machine.wake(machine.id)
            assert [e["moment"] for e in hooks(machine.id)["audit"]][-2:] == [
                "before-capture",
                "after-wake",
            ]
            assert cluster.guest_hook_log[0]["machine"] == machine.id
            assert cluster.guest_hook_log[1]["machine"] == machine.id
            assert cluster.guest_hook_log[2]["machine"] == fork.id
            assert all(entry["ok"] for entry in cluster.guest_hook_log)
            assert point.id  # captured after the hook ran
            # The state methods also work through the control API's Inside/Call.
            raw = client.machine.call(
                machine.id,
                "probe",
                "/virtax.flow.State/Inspect",
                b'{"paths": ["/etc/hostname"]}',
            )
            snapshot = json.loads(raw)
            assert snapshot["schema"] == 1
            assert "/etc/hostname" in snapshot["files"]
            assert len(hooks(fork.id)["audit"]) == 1


def test_inspect_state_prefers_guest_service_transport_when_offered():
    from virtax_flow.state import inspect_state

    with Control() as cluster:
        cluster.define_guest_service("virtax-flow", hooks=[])
        core = GuestServiceCore("virtax-flow")
        cluster.register_guest_service("virtax-flow", core)
        with virtax_flow.connect(cluster.endpoint, api_key="test") as client:
            boot = client.image.oci("python:3.13-slim")
            machine = client.machine.create(
                boot.id,
                services=[("virtax-flow", {"paths": ["/etc/hostname"]})],
                wait=True,
            )

            def forbidden(*args, **kwargs):
                raise AssertionError("exec/fs upload path must not be used")

            client.machine.exec = forbidden  # type: ignore[method-assign]
            client.machine.fs.write = forbidden  # type: ignore[method-assign]
            snapshot = inspect_state(client, machine.id, paths=["/etc/hostname"])
            assert snapshot.schema == 1
            assert "/etc/hostname" in snapshot.files
            assert snapshot.processes
            hooks = json.loads(
                client.machine.call(machine.id, "virtax-flow", "/virtax.flow.State/Hooks")
            )
            assert hooks["machine"] == machine.id


@pytest.mark.parametrize("mode", ["cli", "mounted", "override"])
def test_guest_service_cli_serves_init_protocol_and_state(tmp_path, mode):
    args = [sys.executable, "-m", "virtax_flow", "guest-service"]
    env = None
    marker = tmp_path / "imported"
    if mode != "cli":
        root = tmp_path / "virtax/services/virtax-flow"
        package = root / "usr/local/lib/python3.13/site-packages/virtax_flow"
        shutil.copytree(Path(virtax_flow.__file__).parent, package, ignore=shutil.ignore_patterns("__pycache__"))
        with (package / "__init__.py").open("a") as init:
            init.write(f"\nfrom pathlib import Path\nPath({str(marker)!r}).touch()\n")
        launcher = Path(__file__).resolve().parents[1] / "guest/guest_launcher.py"
        env = {"PATH": os.environ["PATH"]}
        if mode == "mounted":
            dest = root / "opt/virtax-flow/guest_launcher.py"
            dest.parent.mkdir(parents=True)
            launcher = Path(shutil.copy(launcher, dest))
        else:
            env["VIRTAX_FLOW_SERVICE_ROOT"] = str(root)
        args = [sys.executable, str(launcher)]

    sock = tmp_path / "cli.sock"
    proc = subprocess.Popen(
        [*args, str(sock)], env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        for _ in range(100):
            if sock.exists() or proc.poll() is not None:
                break
            time.sleep(0.05)
        assert sock.exists(), proc.stderr.read() if proc.stderr and proc.poll() is not None else "no socket"
        if mode != "cli":
            assert marker.exists()
        channel = grpc.insecure_channel(f"unix:{sock}")
        grpc.channel_ready_future(channel).result(timeout=10)
        stub = guest_pb2_grpc.GuestStub(channel)
        answer = stub.Configure(
            guest_pb2.ConfigureRequest(
                config=json.dumps({"paths": ["/etc/hostname"]}),
                machine="mch_000000000000000000000001",
                why=guest_pb2.WHY_STARTED,
            ),
            timeout=10,
        )
        assert answer.configured
        assert stub.Hook(
            guest_pb2.HookRequest(moment=init_pb2.HOOK_BEFORE_CAPTURE), timeout=10
        ).done
        method = channel.unary_unary(
            "/virtax.flow.State/Inspect",
            request_serializer=lambda b: b,
            response_deserializer=lambda b: b,
        )
        snapshot = json.loads(method(b"", timeout=10))
        assert snapshot["schema"] == 1 and "/etc/hostname" in snapshot["files"]
        channel.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
