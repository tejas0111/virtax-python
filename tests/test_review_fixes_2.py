import hashlib
import json

import grpc
import pytest

from virtax_flow import minimize
from virtax_flow._pb.virtax.cluster import services_pb2
from virtax_flow._pb.virtax.control import inside_pb2
from virtax_flow.errors import Failure, InvalidError, VirtaxError
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.state import inspect_state


def hooks(client, machine):
    return json.loads(client.machine.call(machine.id, "probe", "/virtax.flow.State/Hooks"))


@pytest.mark.parametrize("explicit", [True, False])
def test_late_registration_isolates_hooks(cluster, client, explicit):
    cluster.define_guest_service("probe", hooks=[services_pb2.HOOK_BEFORE_CAPTURE])
    a, b = [
        client.machine.create(client.image.oci("busybox:1.37").id, wait=True,
                              services=[("probe", {"paths": [path]})])
        for path in ("/a", "/b")
    ]
    core = GuestServiceCore("probe")
    if explicit:
        for machine in (a, b):
            cluster.register_guest_service("probe", core, machine=machine.id)
    else:
        cluster.register_guest_service("probe", core)
    client.machine.capture(a.id, wait=True)
    other = hooks(client, b)
    assert other["machine"] == b.id and other["audit"] == []
    assert other["config"]["paths"] == ["/b"]
    assert hooks(client, a)["audit"][0]["moment"] == "before-capture"


def test_custom_runtime_without_clone_is_isolated(cluster, client):
    class Runtime:
        def configure(self, config, machine, why):
            self.machine = machine

        def call(self, method, payload):
            return self.machine.encode()

    cluster.register_guest_service("custom", Runtime())
    machines = [
        client.machine.create(client.image.oci("busybox:1.37").id, services=[("custom", {})])
        for _ in range(2)
    ]
    for machine in machines:
        assert client.machine.call(machine.id, "custom", "/id") == machine.id.encode()


def test_late_default_supplies_auto_snapshot(cluster, client, tmp_path):
    cluster.define_guest_service("virtax-flow", hooks=[])
    path = tmp_path / "state"
    path.write_bytes(b"late")
    machine = client.machine.create(
        client.image.oci("busybox:1.37").id, wait=True,
        services=[("virtax-flow", {"paths": [str(path)]})],
    )
    cluster.register_guest_service("virtax-flow", GuestServiceCore())
    assert inspect_state(client, machine.id).files == {str(path): hashlib.sha256(b"late").hexdigest()}


def test_duplicate_create_is_atomic(cluster, client):
    boot = client.image.oci("busybox:1.37")
    events = len(cluster._events)
    with pytest.raises(InvalidError):
        client.machine.create(boot.id, services=[("probe", {}), ("probe", {})])
    assert not cluster._machines and not cluster._guest_runtimes
    assert len(cluster._events) == events


def test_duplicate_update_is_atomic(cluster, client, machine):
    cluster.register_guest_service("probe", GuestServiceCore("probe"))
    client.machine.services(machine.id, [("probe", {"paths": ["/old"]})])
    before = client.machine.get(machine.id).raw.inside
    original = hooks(client, machine)
    with pytest.raises(InvalidError):
        client.machine.services(machine.id, [("probe", {}), ("probe", {})])
    assert client.machine.get(machine.id).raw.inside == before
    assert hooks(client, machine) == original


@pytest.mark.parametrize("frames", ["", "c", "cs", "ss", "?", "sc?"])
def test_invalid_call_never_echoes(client, machine, frames):
    messages = {
        "s": inside_pb2.CallRequest(start=inside_pb2.CallStart(machine=machine.id, service="echo")),
        "c": inside_pb2.CallRequest(chunk=inside_pb2.Chunk(bytes=b"payload")),
        "?": inside_pb2.CallRequest(),
    }
    stream = client._inside.Call(
        (messages[key] for key in frames), metadata=client._metadata, timeout=5
    )
    with pytest.raises(grpc.RpcError) as caught:
        next(stream)
    assert caught.value.code() == grpc.StatusCode.INVALID_ARGUMENT


def test_probe_removal_failure_is_recoverable(client, cluster, machine):
    disks = set(cluster._disks)
    cluster.fail_next("Machine.Remove", grpc.StatusCode.INVALID_ARGUMENT)
    result = minimize(client, [lambda _: True], lambda _: True, from_=machine.id)
    branch = result.history[0].branch
    assert result.cleanup_ok is False and branch in result.cleanup_errors[0]
    assert result.as_dict()["cleanup_errors"] == list(result.cleanup_errors)
    client.machine.remove(branch, disks="all")
    assert set(cluster._disks) == disks


def test_probe_disk_failure_names_copy(client, cluster, machine, monkeypatch):
    before = set(cluster._disks)

    def unavailable(disk):
        raise VirtaxError(Failure("unavailable", "unavailable", "busy"))

    monkeypatch.setattr(client.disk, "remove", unavailable)
    result = minimize(client, [lambda _: True], lambda _: True, from_=machine.id)
    assert set(cluster._machines) == {machine.id}
    copy, = set(cluster._disks) - before
    assert not result.cleanup_ok and copy in result.cleanup_errors[0]
