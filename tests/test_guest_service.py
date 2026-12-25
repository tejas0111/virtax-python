"""Real virtax guest service: Configure/Hook protocol and state endpoint."""

from __future__ import annotations

import json
import time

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
            assert core.machine == machine.id
            assert core.config["paths"] == ["/etc/hostname"]
            point = client.machine.capture(machine.id, wait=True)
            assert [e["moment"] for e in core.audit] == ["before-capture"]
            fork = client.machine.fork(machine.id, wait=True)
            assert [e["moment"] for e in core.audit] == [
                "before-capture",
                "before-capture",
                "after-start-from-point",
            ]
            client.machine.hibernate(machine.id)
            client.machine.wake(machine.id)
            assert [e["moment"] for e in core.audit][-2:] == [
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
            hooks = json.loads(
                client.machine.call(machine.id, "probe", "/virtax.flow.State/Hooks")
            )
            assert hooks["audit"][-1]["moment"] == "after-wake"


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


def test_guest_service_cli_serves_init_protocol_and_state(tmp_path):
    import subprocess
    import sys

    sock = tmp_path / "cli.sock"
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "virtax_flow", "guest-service",
            str(sock), "--paths", "/etc/hostname",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        for _ in range(100):
            if sock.exists():
                break
            time.sleep(0.05)
        assert sock.exists(), proc.stderr.read() if proc.stderr else "no socket"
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
