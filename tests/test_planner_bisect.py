"""End-to-end tests for cost-planned bisect strategies (sync and async)."""

from __future__ import annotations

import pytest
from test_bisect import stateful, steps_with_bad

from virtax_flow import abisect, bisect
from virtax_flow.planner import CostModel, expected_cost


@pytest.fixture
def cluster():
    import test_bisect as tb

    import virtax_flow.testing as testing

    with testing.Control(exec_handler=stateful) as running:
        tb.cluster_files = running._files
        yield running


@pytest.fixture
def client(cluster):
    import virtax_flow

    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    return client.machine.create(boot.id, wait=True)


@pytest.mark.parametrize("strategy", ["auto", "linear", "segmented", "checkpointed"])
def test_planned_bisect_finds_culprit_and_cleans_up(client, machine, cluster, strategy):
    steps = steps_with_bad(8, 6)
    result = bisect(
        client, steps, ["healthy"], from_=machine.id,
        strategy=strategy,
        costs=(
            None if strategy == "checkpointed" else CostModel(
                step_seconds=(0.01,) * 8, point=0.4, fork=0.4, check=0.9,
            )
        ),
        segment_size=3 if strategy == "segmented" else None,
    )
    assert result.reproduced
    assert result.first_bad == 6
    assert result.culprit == steps[5]
    assert result.confirmed is True
    assert result.strategy == ("checkpointed" if strategy == "checkpointed" else result.plan["strategy"])
    assert result.strategy in ("linear", "segmented", "checkpointed")
    assert all(probe.cleaned_up for probe in result.probes)
    assert result.as_dict()["strategy"] == result.strategy
    if result.plan is not None:
        assert result.plan["boundaries"][0] == 0
        assert result.plan["boundaries"][-1] == 8
        assert "planner" in result.format()
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]
    assert len(cluster._disks) == 1  # only the fixture boot disk


@pytest.mark.parametrize("strategy,allow_in_place", [
    ("auto", False), ("auto", True), ("linear", False), ("segmented", False),
])
async def test_async_planned_bisect(aclient, strategy, allow_in_place):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    steps = steps_with_bad(6, 4)
    result = await abisect(
        aclient, steps, ["healthy"], from_=machine.id, strategy=strategy,
        allow_in_place=allow_in_place,
        costs=CostModel(step_seconds=(0.01,) * 6, point=0.3, fork=0.3, check=0.001),
        segment_size=2 if strategy == "segmented" else None,
    )
    assert result.first_bad == 4
    if strategy == "auto":
        assert (result.strategy == "linear") == allow_in_place
    assert result.confirmed is True
    assert result.plan is not None


def test_auto_calibrates_on_the_target_client(client, machine, cluster):
    result = bisect(
        client, steps_with_bad(4, 3), ["healthy"], from_=machine.id,
        strategy="auto",
    )
    assert result.first_bad == 3
    assert result.plan is not None
    costs = CostModel(**result.plan["costs"])
    assert costs.point >= 0 and costs.fork >= 0 and costs.check >= 0
    assert len(costs.step_seconds) == 4
    assert not cluster._points
    assert len(cluster._disks) == 1  # only the fixture boot disk


@pytest.mark.parametrize("strategy", ["linear", "segmented"])
def test_planned_bisect_reports_no_reproduction_and_initial_bad(
    client, machine, cluster, strategy
):
    costs = CostModel(step_seconds=(0.01,) * 4, point=0.3, fork=0.3, check=0.7)
    clean = bisect(client, steps_with_bad(4, 0), ["healthy"], from_=machine.id,
                   strategy=strategy, costs=costs)
    assert clean.reproduced is False and clean.first_bad is None
    client.machine.fs.write(machine.id, "/step/0", "BAD")
    broken = bisect(client, steps_with_bad(4, 2), ["healthy"], from_=machine.id,
                    strategy=strategy, costs=costs)
    assert broken.initial_bad is True and broken.first_bad == 0
    assert not cluster._points


@pytest.mark.parametrize("strategy", ["auto", "linear", "segmented"])
def test_planned_bisect_cleans_up_after_a_failing_step(client, machine, cluster, strategy):
    costs = CostModel(step_seconds=(0.01,) * 3, point=0.3, fork=0.3, check=0.7)
    with pytest.raises(RuntimeError, match="step 2 failed"):
        bisect(
            client, [["set", "/a", "ok"], ["fail"], ["set", "/c", "ok"]],
            ["healthy"], from_=machine.id, strategy=strategy, costs=costs,
        )
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]
    assert len(cluster._disks) == 1  # only the fixture boot disk


def test_max_points_caps_live_frozen_points_end_to_end(client, machine, cluster):
    costs = CostModel(step_seconds=(0.01,) * 8, point=0.0, fork=0.0, check=0.5)
    result = bisect(
        client, steps_with_bad(8, 6), ["healthy"], from_=machine.id,
        strategy="auto", costs=costs, max_points=3,
    )
    assert result.first_bad == 6
    assert len(result.checkpoints) <= 3
    assert result.plan is not None and result.plan["max_points"] == 3
    assert not cluster._points
    assert len(cluster._disks) == 1


def test_planned_segmented_beats_full_chain_when_checks_are_expensive():
    costs = CostModel(step_seconds=(0.01,) * 8, point=0.4, fork=0.4, check=0.9)
    assert expected_cost(costs, (0, 2, 4, 6, 8)) < expected_cost(costs, tuple(range(9)))
