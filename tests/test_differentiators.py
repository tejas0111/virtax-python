"""Regression tests for storage-bounded planning and dual-SDK conformance."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

import pytest

import virtax_flow
from virtax_flow.planner import CostModel, plan
from virtax_flow.testing import Control, StatefulGuest, migration_scenario

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import differential

pytest.importorskip("virtax")


@pytest.fixture
def cluster():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as running:
        guest.bind(running)
        yield running


@pytest.fixture
def client(cluster):
    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    return client.machine.create(boot.id, wait=True)


def test_classic_bisect_honors_max_points(client, machine, cluster):
    spec = migration_scenario(8, 6)
    result = virtax_flow.bisect(
        client, spec["steps"], spec["check"], from_=machine.id,
        max_points=4,
    )
    assert result.first_bad == 6
    assert result.plan is not None
    assert len(result.checkpoints) <= 4
    assert not cluster._points


def test_calibration_respects_max_points_of_one(client, machine, cluster):
    spec = migration_scenario(6, 4)
    result = virtax_flow.bisect(
        client, spec["steps"], spec["check"], from_=machine.id,
        strategy="auto", max_points=1, allow_in_place=True,
    )
    assert result.first_bad == 4
    assert result.plan is not None and result.plan["expected_points"] == 1
    assert len(result.checkpoints) == 1
    assert not cluster._points


def test_plan_one_step_with_budget_one():
    costs = CostModel(step_seconds=(0.01,), point=0.1, fork=0.1, check=0.5)
    chosen = plan(costs, max_points=1, allow_in_place=True)
    assert chosen.strategy == "linear"
    assert chosen.expected_points == 1


def test_tight_stride_respects_budget_for_nine_steps():
    costs = CostModel(step_seconds=(0.01,) * 9, point=0.0, fork=0.0, check=0.5)
    chosen = plan(costs, max_points=3)
    assert len(chosen.boundaries) <= 3
    assert chosen.boundaries == (0, 5, 9)


def test_cluster_differential_normalizes_failed_point_event(cluster):
    from virtax._dial import dialing

    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as setup:
        setup.network.create(name="diff-fail-net")
        cluster._point_failure = "injected"
        with contextlib.suppress(virtax_flow.VirtaxError):
            setup.machine.capture(
                setup.machine.create(
                    setup.image.oci("docker.io/library/busybox:1.37").id, wait=True
                ).id,
                wait=True,
            )
    original = dialing.port
    dialing.port = int(cluster.endpoint.rsplit(":", 1)[1])
    try:
        report = differential.cluster_differential(
            cluster.endpoint, "test", official_api="127.0.0.1"
        )
    finally:
        dialing.port = original
    assert not report["differences"], report["differences"]
    assert "point_failed" in report["observations"]["event_kinds"]["ours"]
