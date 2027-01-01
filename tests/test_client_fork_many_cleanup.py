"""Setup teardown uses the fake plane, not a live virtax cluster."""

import pytest

from virtax_flow.errors import Failure, VirtaxError


def unavailable(message):
    return VirtaxError(Failure("unavailable", "unavailable", message))


@pytest.mark.parametrize("started", [0, 2], ids=["startup", "partial-success"])
@pytest.mark.parametrize("removal_fails", [False, True], ids=["removed", "survivor"])
def test_fork_many_setup_cleanup(client, machine, monkeypatch, started, removal_fails):
    before_disks = {disk.id for disk in client.disk.list()}
    before_machines = {one.id for one in client.machine.list()}
    before_points = {point.id for point in client.point.list()}
    until, remove = client.machine.until, client.machine.remove
    startup_error = RuntimeError("fork startup failed")
    branches = []
    confirmed_stopped = []
    removed = []

    def injected_until(mid, phase, **kwargs):
        if mid != machine.id and phase == "running":
            branches.append(mid)
            if len(branches) == started + 1:
                raise startup_error
        result = until(mid, phase, **kwargs)
        if mid != machine.id and phase == "stopped":
            confirmed_stopped.append(mid)
        return result

    def injected_remove(mid, **kwargs):
        assert mid in confirmed_stopped
        if removal_fails and mid == branches[0]:
            raise unavailable("temporary removal outage")
        removed.append(mid)
        return remove(mid, **kwargs)

    monkeypatch.setattr(client.machine, "until", injected_until)
    monkeypatch.setattr(client.machine, "remove", injected_remove)
    # The context manager cannot rescue a failure before its first yield.
    with (
        pytest.raises(RuntimeError) as caught,
        client.machine.branches(machine.id, count=started + 1),
    ):
        pytest.fail("setup must fail before yielding")
    assert caught.value is startup_error
    assert confirmed_stopped == branches
    remaining_machines = {one.id for one in client.machine.list()} - before_machines
    remaining_disks = {disk.id for disk in client.disk.list()} - before_disks
    remaining_points = {point.id for point in client.point.list()} - before_points
    if not removal_fails:
        assert caught.value.__cause__ is None
        assert removed == branches
        assert not remaining_machines | remaining_disks | remaining_points
        return

    failure = caught.value.__cause__
    assert isinstance(failure, VirtaxError)
    assert failure.code == "cleanup-incomplete"
    fields = failure.failure.fields
    assert fields["machines"] == branches
    assert set(fields["disks"]) >= remaining_disks
    assert fields["points"] == list(remaining_points)
    assert fields["retained_machines"] == [branches[0]]
    assert set(fields["retained_disks"]) == remaining_disks
    assert fields["retained_points"] == list(remaining_points)
    assert remaining_machines == {branches[0]}
    assert len(remaining_disks) == len(remaining_points) == 1
    assert client.machine.get(branches[0]).phase == "stopped"
    assert removed == branches[1:]

    # Recovery uses only reported ownership, never source resources. Repeated
    # disk deletion tolerates disks already removed with the branch.
    for mid in fields["retained_machines"]:
        remove(mid, disks="all")
    for disk in fields["retained_disks"]:
        try:
            client.disk.remove(disk)
        except VirtaxError as error:
            assert error.code == "no-such-disk"
    for point in fields["retained_points"]:
        client.point.remove(point)
    assert {one.id for one in client.machine.list()} == before_machines
    assert {disk.id for disk in client.disk.list()} == before_disks
    assert {point.id for point in client.point.list()} == before_points


@pytest.mark.parametrize("failed_resource", ["disk", "point"])
def test_fork_many_removal_failure_before_machine_creation(
    client, machine, monkeypatch, failed_resource,
):
    before_disks = {disk.id for disk in client.disk.list()}
    before_machines = {one.id for one in client.machine.list()}
    startup_error = unavailable("copy readiness failed")
    disk_remove, point_remove = client.disk.remove, client.point.remove

    def fail_ready(*args, **kwargs):
        raise startup_error

    def fail_remove(*args, **kwargs):
        raise unavailable("temporary removal outage")

    monkeypatch.setattr(client.disk, "ready", fail_ready)
    monkeypatch.setattr(getattr(client, failed_resource), "remove", fail_remove)
    with pytest.raises(VirtaxError) as caught:
        client.machine.fork_many(machine.id)
    assert caught.value is startup_error
    cleanup = caught.value.__cause__
    assert isinstance(cleanup, VirtaxError)
    assert cleanup.code == "cleanup-incomplete"
    fields = cleanup.failure.fields
    remaining_disks = {disk.id for disk in client.disk.list()} - before_disks
    remaining_points = {point.id for point in client.point.list()}
    assert fields["machines"] == fields["retained_machines"] == []
    assert len(fields["disks"]) == len(fields["points"]) == 1
    assert set(fields["retained_disks"]) == remaining_disks
    assert set(fields["retained_points"]) == remaining_points
    assert bool(remaining_disks) == (failed_resource == "disk")
    assert bool(remaining_points) == (failed_resource == "point")
    for disk in remaining_disks:
        disk_remove(disk)
    for point in remaining_points:
        point_remove(point)
    assert {one.id for one in client.machine.list()} == before_machines
    assert {disk.id for disk in client.disk.list()} == before_disks
    assert not client.point.list()


def test_fork_many_stop_failure_does_not_skip_other_cleanup(client, machine, monkeypatch):
    before_disks = {disk.id for disk in client.disk.list()}
    before_machines = {one.id for one in client.machine.list()}
    until, stop = client.machine.until, client.machine.stop
    startup_error = RuntimeError("startup failed after branch stopped")
    branches = []

    def injected_until(mid, phase, **kwargs):
        if mid != machine.id and phase == "running":
            branches.append(mid)
            # Simulate a stop whose reply is lost: teardown must still confirm
            # the stopped phase and attempt removal despite its stop RPC error.
            stop(mid)
            until(mid, "stopped", timeout=60)
            raise startup_error
        return until(mid, phase, **kwargs)

    def fail_stop(*args, **kwargs):
        raise unavailable("stop reply lost")

    monkeypatch.setattr(client.machine, "until", injected_until)
    monkeypatch.setattr(client.machine, "stop", fail_stop)
    with pytest.raises(RuntimeError) as caught:
        client.machine.fork_many(machine.id, count=1)
    assert caught.value is startup_error
    cleanup = caught.value.__cause__
    assert isinstance(cleanup, VirtaxError)
    assert cleanup.code == "cleanup-incomplete"
    assert "stop reply lost" in str(cleanup)
    fields = cleanup.failure.fields
    assert fields["machines"] == branches
    assert fields["retained_machines"] == []
    assert fields["retained_disks"] == []
    assert fields["retained_points"] == []
    assert {one.id for one in client.machine.list()} == before_machines
    assert {disk.id for disk in client.disk.list()} == before_disks
    assert not client.point.list()
