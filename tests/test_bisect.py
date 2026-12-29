"""Checkpointed delta debugging over virtax points."""

import math

import pytest

import virtax_flow
from virtax_flow.bisect import Probe, _resume, abisect, bisect
from virtax_flow.testing import Control


def stateful(command, input_, machine):
    """A tiny stateful guest: set files, and ask whether any file says BAD."""
    if not command:
        return {"code": 2, "errors": b"empty command\n"}
    name = command[0]
    if name == "set" and len(command) == 3:
        files = cluster_files
        files.setdefault(machine.id, {})[command[1].encode()] = command[2].encode()
        return {"output": f"wrote {command[1]}={command[2]}\n".encode(), "code": 0}
    if name == "healthy":
        files = cluster_files.get(machine.id, {})
        broken = [key.decode() for key, value in files.items() if value == b"BAD"]
        if broken:
            return {"output": b"unhealthy\n", "errors": (",".join(broken) + "\n").encode(), "code": 1}
        return {"output": b"healthy\n", "code": 0}
    if name == "fail":
        return {"errors": b"step failed\n", "code": 1}
    return {"errors": f"{name}: not found\n".encode(), "code": 127}


cluster_files: dict[str, dict[bytes, bytes]] = {}


@pytest.fixture
def cluster():
    global cluster_files
    with Control(exec_handler=stateful) as running:
        cluster_files = running._files
        yield running


@pytest.fixture
def client(cluster):
    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    return client.machine.create(boot.id, wait=True)


def steps_with_bad(n: int, bad: int):
    return [
        ["set", f"/step/{index}", "BAD" if index == bad else "ok"]
        for index in range(1, n + 1)
    ]


def test_bisect_finds_the_first_bad_step_with_log_checks(client, machine, cluster):
    steps = steps_with_bad(16, 11)
    seen: list[Probe] = []

    result = bisect(
        client,
        steps,
        ["healthy"],
        from_=machine.id,
        on_probe=seen.append,
    )

    assert result.reproduced
    assert result.found
    assert result.first_bad == 11
    assert result.culprit == steps[10]
    assert result.steps == 16
    assert result.checks_run == len(result.probes) == len(seen)
    assert result.checks_run <= math.ceil(math.log2(16)) + 3
    assert result.naive_replay_steps == 16 * 17 // 2
    assert result.confirmed is True
    assert result.as_dict()["confirmed"] is True
    assert all(probe.cleaned_up for probe in result.probes)
    assert result.probe_order[0] == 16
    assert result.probe_order[1] == 0
    assert result.probes[-1].ok is False
    assert "first bad step: 11" in result.format()
    assert result.as_dict()["first_bad"] == 11
    # All temporary points and branches were cleaned up.
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]


def test_bisect_keeps_points_when_asked(client, machine, cluster):
    result = bisect(
        client, steps_with_bad(4, 2), ["healthy"], from_=machine.id, keep_points=True
    )
    assert result.first_bad == 2
    assert len(result.checkpoints) == 5
    assert len(cluster._points) == 5
    assert [cluster._points[point.id].labels["virtax_flow.bisect.step"] for point in result.checkpoints] == [
        "0", "1", "2", "3", "4"
    ]
    # Every retained copy is a frozen disk held by a kept point; no unfrozen
    # branch copies leak.
    frozen = {entry.disk for point in cluster._points.values() for entry in point.disks}
    assert set(cluster._disks) == frozen
    for point in reversed(result.checkpoints):
        client.point.remove(point.id)
    assert not cluster._points


def test_bisect_with_an_image_owns_and_removes_its_base(client, cluster):
    before = set(cluster._machines)
    result = bisect(
        client,
        steps_with_bad(8, 3),
        ["healthy"],
        image="docker.io/library/busybox:1.37",
    )
    assert result.first_bad == 3
    assert set(cluster._machines) == before
    assert not cluster._points


def test_bisect_reports_no_reproduction(client, machine):
    result = bisect(client, steps_with_bad(5, 0), ["healthy"], from_=machine.id)
    assert result.reproduced is False
    assert result.first_bad is None
    assert result.found is False
    assert "no reproduction" in result.format()


def test_bisect_does_not_confirm_when_culprit_step_fails_on_rerun():
    calls = {"n": 0}
    holder: dict[str, dict[str, dict[bytes, bytes]]] = {}

    def handler(command, input_, placed):
        files = holder["files"]
        if command and command[0] == "set" and len(command) == 3:
            if command == ["set", "/step/1", "BAD"]:
                calls["n"] += 1
                if calls["n"] > 1:
                    return {"errors": b"flaky step\n", "code": 1}
            files.setdefault(placed.id, {})[command[1].encode()] = command[2].encode()
            return {"code": 0}
        if command == ["healthy"]:
            broken = any(v == b"BAD" for v in files.get(placed.id, {}).values())
            return {"code": 1} if broken else {"code": 0}
        return {"errors": b"not found\n", "code": 127}

    with Control(exec_handler=handler) as running:
        holder["files"] = running._files
        with virtax_flow.connect(running.endpoint, api_key="test") as connected:
            boot = connected.image.oci("docker.io/library/busybox:1.37")
            base = connected.machine.create(boot.id, wait=True)
            result = bisect(
                connected, [["set", "/step/1", "BAD"]], ["healthy"], from_=base.id
            )
            assert result.reproduced is False
            assert result.first_bad is None
            assert result.culprit is None
            assert "culprit step failed on confirmation" in (result.error or "")


def test_bisect_reports_a_broken_initial_state(client, machine):
    client.machine.fs.write(machine.id, "/step/0", "BAD")
    result = bisect(client, steps_with_bad(4, 2), ["healthy"], from_=machine.id)
    assert result.reproduced is True
    assert result.initial_bad is True
    assert result.first_bad == 0
    assert result.culprit is None


def test_bisect_accepts_callable_steps_and_checks(client, machine):
    def make(index, value):
        def step(branch):
            return client.machine.exec(branch.id, ["set", f"/step/{index}", value])

        return step

    steps = [make(index, "BAD" if index == 4 else "ok") for index in range(1, 7)]
    result = bisect(
        client, steps, lambda branch: client.machine.exec(branch.id, ["healthy"]).ok,
        from_=machine.id,
    )
    assert result.first_bad == 4
    assert result.as_dict()["culprit"] == "step"


def test_bisect_propagates_a_failing_step_and_still_cleans_up(client, machine, cluster):
    with pytest.raises(RuntimeError, match="step 2 failed"):
        bisect(
            client,
            [["set", "/a", "ok"], ["fail"], ["set", "/c", "ok"]],
            ["healthy"],
            from_=machine.id,
        )
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]


def test_bisect_needs_steps_and_a_start(client, machine):
    with pytest.raises(ValueError):
        bisect(client, [], ["healthy"], from_=machine.id)
    with pytest.raises(ValueError):
        bisect(client, [["set", "/a", "ok"]], ["healthy"])


async def test_async_bisect(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    steps = [["set", f"/step/{index}", "BAD" if index == 5 else "ok"] for index in range(1, 9)]
    result = await abisect(aclient, steps, ["healthy"], from_=machine.id)
    assert result.reproduced
    assert result.first_bad == 5
    assert result.culprit == steps[4]
    assert result.checks_run <= math.ceil(math.log2(8)) + 3


def test_bisect_confirms_the_culprit_on_a_fresh_fork(client, machine):
    """A transient failure must not be reported as a deterministic culprit."""
    calls = {"health": 0}

    def flaky_check(branch):
        calls["health"] += 1
        # The first check (final state) fails; every later check passes.
        return calls["health"] > 1

    result = bisect(
        client, steps_with_bad(8, 5), flaky_check, from_=machine.id, confirm=True
    )
    assert result.reproduced is False
    assert result.confirmed is False
    assert result.first_bad is None
    assert "did not reproduce" in (result.error or "")


def test_bisect_propagates_unexpected_errors(client, machine):
    with pytest.raises(TypeError):
        bisect(client, steps_with_bad(3, 2), 12345, from_=machine.id)


def test_resume_timeout_removes_placed_machine_and_copies(client, machine, monkeypatch):
    data = client.disk.create(1024**3, wait=True)
    client.machine.plug(machine.id, client.machine.device.block("data", data.id, mount_at="/data"))
    point = client.machine.capture(machine.id, wait=True)
    disks = {disk.id for disk in client.disk.list()}
    until = client.machine.until
    failure = TimeoutError("running deadline")

    def fail_running(mid, phase, timeout=None):
        if phase == "running":
            raise failure
        return until(mid, phase, timeout=timeout)

    monkeypatch.setattr(client.machine, "until", fail_running)
    copies = []
    with pytest.raises(TimeoutError) as error:
        _resume(client, point, "late", 2, copies)
    assert error.value is failure
    assert [m.id for m in client.machine.list()] == [machine.id]
    assert {disk.id for disk in client.disk.list()} == disks
    assert copies == []


def test_bisect_resumes_all_point_disks_not_only_boot(client, machine, monkeypatch):
    """_resume must copy every disk of a point, like machine.fork does."""
    def forbidden(_point):
        raise AssertionError("image.point() copies only the boot disk")

    monkeypatch.setattr(client.image, "point", forbidden)
    result = bisect(client, steps_with_bad(4, 2), ["healthy"], from_=machine.id)
    assert result.first_bad == 2


def test_bisect_confirmation_checks_the_step_exit_code(client, machine):
    calls = {"step": 0}

    def step(branch):
        calls["step"] += 1
        # Succeeds in the checkpoint chain; fails when re-run for confirmation.
        if calls["step"] > 8:
            return client.machine.exec(branch.id, ["fail"])
        return client.machine.exec(branch.id, ["set", "/etc/x", "BAD"])

    result = bisect(client, [step] * 8, ["healthy"], from_=machine.id, confirm=True)
    # The step succeeded in the forward chain; failing on re-run means the
    # original check failure did not reproduce, not that this step is the cause.
    assert result.reproduced is False
    assert result.confirmed is False
    assert result.first_bad is None
    assert any(not probe.ok and "culprit step failed on confirmation" in probe.text
               for probe in result.probes)


def test_bisect_confirm_false_does_not_claim_confirmation(client, machine):
    result = bisect(
        client, steps_with_bad(8, 5), ["healthy"], from_=machine.id, confirm=False
    )
    assert result.first_bad == 5
    assert result.confirmed is None
    assert result.as_dict()["confirmed"] is None


def test_bisect_probe_seconds_include_the_warm_fork_resume(client, machine):
    result = bisect(client, steps_with_bad(4, 2), ["healthy"], from_=machine.id)
    for probe in result.probes:
        assert probe.check_seconds is not None
        assert probe.seconds >= probe.check_seconds
        assert probe.as_dict()["check_seconds"] is not None


def test_bisect_leaves_no_disks_or_points_behind(client, machine, cluster):
    before = set(cluster._disks)
    result = bisect(client, steps_with_bad(4, 2), ["healthy"], from_=machine.id)
    assert result.first_bad == 2
    assert set(cluster._disks) == before
    assert not cluster._points


async def test_async_bisect_leaves_no_disks_or_points_behind():
    from virtax_flow import aconnect
    from virtax_flow.testing import Control

    with Control(exec_handler=stateful) as cluster:
        global cluster_files
        cluster_files = cluster._files
        aclient = await aconnect(cluster.endpoint, api_key="test", timeout=300)
        try:
            boot = await aclient.image.oci("docker.io/library/busybox:1.37")
            machine = await aclient.machine.create(boot.id, wait=True)
            before = set(cluster._disks)
            result = await abisect(
                aclient, steps_with_bad(4, 2), ["healthy"], from_=machine.id
            )
            assert result.first_bad == 2
            assert set(cluster._disks) == before
            assert not cluster._points
        finally:
            await aclient.close()


def test_disk_cleanup_propagates_real_errors(monkeypatch):
    from virtax_flow.bisect import _remove_disk_quietly
    from virtax_flow.errors import ConflictError, Failure

    class BadDisk:
        def remove(self, _disk):
            raise ConflictError(Failure("conflict", "disk-in-use", "in use"))

    class Holder:
        disk = BadDisk()

    with pytest.raises(ConflictError):
        _remove_disk_quietly(Holder(), "dsk_123")
