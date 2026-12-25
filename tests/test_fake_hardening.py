import json

import pytest

from virtax_flow._pb.virtax.cluster import services_pb2
from virtax_flow.actions import EvidenceMissing, evaluate_invariant, run_action
from virtax_flow.errors import Failure, InvalidError, MissingError, VirtaxError
from virtax_flow.guest_service import GuestServiceCore


def register(cluster, name="probe"):
    cluster.define_guest_service(name, hooks=[services_pb2.HOOK_AFTER_WAKE])
    cluster.register_guest_service(name, GuestServiceCore(name))


def test_invalid_create_publishes_no_machine_or_runtime(cluster, client):
    register(cluster)
    register(cluster, "second")
    boot = client.image.oci("python:3.13-slim")
    events = len(cluster._events)
    with pytest.raises(InvalidError):
        client.machine.create(boot.id, services=[("probe", {}), ("second", {"paths": 1})])
    assert not cluster._machines and not cluster._boot and not cluster._files
    assert not cluster._guest_runtimes
    assert len(cluster._events) == events


def test_invalid_services_preserves_all_previous_config(cluster, client, machine):
    register(cluster)
    register(cluster, "second")
    client.machine.services(machine.id, [("probe", {"paths": ["/old"]})])
    before = client.machine.get(machine.id).raw.inside
    with pytest.raises(InvalidError):
        client.machine.services(machine.id, [("probe", {}), ("second", {"paths": 1})])
    assert client.machine.get(machine.id).raw.inside == before
    hooks = json.loads(client.machine.call(machine.id, "probe", "/virtax.flow.State/Hooks"))
    assert hooks["config"]["paths"] == ["/old"]
    assert len(hooks["configures"]) == 1


def test_call_checks_machine_and_attachment(cluster, client, machine):
    register(cluster)
    with pytest.raises(MissingError) as caught:
        client.machine.call("mch_000000000000000000000001", "echo", "/test")
    assert caught.value.code == "no-such-machine"
    for service in ("unknown", "probe"):
        with pytest.raises(MissingError) as caught:
            client.machine.call(machine.id, service, "/test")
        assert caught.value.code == "no-such-service"
    assert client.machine.call(machine.id, "echo", "/test", b"ok") == b"ok"
    client.machine.services(machine.id, [("stub", {})])
    assert client.machine.call(machine.id, "stub", "/test", b"ok") == b"ok"


def test_after_wake_waits_for_running(cluster, client, machine):
    register(cluster)
    client.machine.services(machine.id, [("probe", {})])
    cluster.phase_delay = 0.3
    client.machine.hibernate(machine.id)
    client.machine.until(machine.id, "hibernated", timeout=5)
    client.machine.wake(machine.id)
    assert not cluster.guest_hook_log
    client.machine.until(machine.id, "running", timeout=5)
    assert [e["moment"] for e in cluster.guest_hook_log] == ["after-wake"]
    client.machine.services(machine.id, [("probe", {"paths": ["/updated"]})])
    hooks = json.loads(client.machine.call(machine.id, "probe", "/virtax.flow.State/Hooks"))
    assert hooks["config"]["paths"] == ["/updated"]
    assert [e["moment"] for e in hooks["audit"]] == ["after-wake"]
    assert len(hooks["configures"]) == 2


def test_missing_machine_is_not_a_missing_file(client):
    with pytest.raises(MissingError) as caught:
        evaluate_invariant(client, "mch_000000000000000000000001", {"fs_exists": "/file"}, None)
    assert caught.value.code == "no-such-machine"


@pytest.mark.parametrize("invariant", [
    {"equals": ["/file", ""]}, {"contains": ["/file", "x"]}, {"fs_exists": "/file"},
    {"lines_present": {"list": "/file", "in": "/dir"}},
    {"lines_present": {"list": "/ids", "in": "/dir"}},
])
def test_invariants_distinguish_outage_from_missing(client, machine, monkeypatch, invariant):
    def read(self, mid, path):
        if path == "/ids":
            return "id"
        raise VirtaxError(failure)

    # The fs property creates a new operations object for each access.
    monkeypatch.setattr(type(client.machine.fs), "read_text", read)
    failure = Failure("unavailable", "unavailable", "down")
    with pytest.raises(VirtaxError, match="down"):
        evaluate_invariant(client, machine.id, invariant, None)
    failure = Failure("missing", "not-found", "no such file")
    if invariant.get("lines_present", {}).get("list") == "/file":
        with pytest.raises(EvidenceMissing, match="/file"):
            evaluate_invariant(client, machine.id, invariant, None)
    else:
        assert not evaluate_invariant(client, machine.id, invariant, None)[0]


def test_append_only_creates_on_missing(client, machine, monkeypatch):
    fs = client.machine.fs
    read = fs.read_text
    fs.write(machine.id, "/existing", "original")

    def fail(self, mid, path):
        raise VirtaxError(failure)

    monkeypatch.setattr(type(fs), "read_text", fail)
    failure = Failure("unavailable", "unavailable", "down")
    ok, detail = run_action(client, machine.id, {"append": ["/existing", "new"]}, None)
    assert not ok and "down" in detail
    assert read(machine.id, "/existing") == "original"
    failure = Failure("missing", "not-found", "no such file")
    assert run_action(client, machine.id, {"append": ["/new", "new"]}, None)[0]
    assert read(machine.id, "/new") == "new"


def test_point_remove_releases_frozen_disks(cluster, client, machine):
    point = client.machine.capture(machine.id, wait=True)
    boot = point.disks["boot"]
    client.machine.stop(machine.id)
    client.machine.remove(machine.id, disks="none")
    assert cluster._disks[boot].frozen
    client.point.remove(point.id)
    assert boot not in cluster._disks
