"""A failed race can return diagnostics, but cannot transfer ownership."""

import pytest

import virtax_flow


def inventory(cluster):
    return set(cluster._machines), set(cluster._points), set(cluster._disks)


def fail(branch):
    return virtax_flow.ExecResult(b"", b"failed", 1)


def succeed(branch):
    return virtax_flow.ExecResult(b"ok", b"", 0)


@pytest.mark.parametrize("asynchronous", [False, True], ids=["race", "arace"])
@pytest.mark.parametrize("second", [fail, succeed])
async def test_keep_winner_only_retains_a_success(
    client, aclient, machine, cluster, asynchronous, second
):
    before = inventory(cluster)
    plans = {"first": fail, "second": second}
    if asynchronous:
        outcome = await virtax_flow.arace(aclient, machine.id, plans, keep_winner=True)
    else:
        outcome = virtax_flow.race(client, machine.id, plans, keep_winner=True)

    assert outcome is not None
    if second is fail:
        assert not outcome.ok and outcome.result.code == 1
        assert outcome.points == ()
    else:
        assert outcome.ok and outcome.plan == "second"
        machines, points, _ = before
        assert set(cluster._machines) == machines | {outcome.branch.id}
        assert len(outcome.points) == 1
        assert set(cluster._points) == points | set(outcome.points)
        client.machine.stop(outcome.branch.id)
        client.machine.remove(outcome.branch.id, disks="all")
        for point in outcome.points:
            client.point.remove(point)
    assert inventory(cluster) == before


@pytest.mark.parametrize("asynchronous", [False, True], ids=["race", "arace"])
async def test_failed_race_reports_unremoved_point(
    client, aclient, machine, cluster, monkeypatch, asynchronous,
):
    before_machines, before_points, before_disks = inventory(cluster)

    def blocked(point):
        raise virtax_flow.ConflictError(virtax_flow.Failure("conflict", "busy", "in use", {}))

    async def ablocked(point):
        blocked(point)

    with (
        monkeypatch.context() as patch,
        pytest.raises(virtax_flow.VirtaxError, match="cleanup-incomplete") as caught,
    ):
        if asynchronous:
            patch.setattr(aclient.point, "remove", ablocked)
            await virtax_flow.arace(aclient, machine.id, {"bad": fail}, keep_winner=True)
        else:
            patch.setattr(client.point, "remove", blocked)
            virtax_flow.race(client, machine.id, {"bad": fail}, keep_winner=True)
    failure = caught.value
    assert failure.code == "cleanup-incomplete"
    machines, points, disks = inventory(cluster)
    assert machines == before_machines and disks == before_disks
    owned_points = points - before_points
    assert len(owned_points) == 1
    assert set(failure.failure.fields["points"]) == owned_points
    for point in owned_points:
        assert point in str(failure)
        client.point.remove(point)
    assert "busy: in use" in str(failure)
    assert inventory(cluster) == (before_machines, before_points, before_disks)
