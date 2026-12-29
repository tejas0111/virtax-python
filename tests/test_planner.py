"""Cost-based checkpoint planning for bisect (strategy selection)."""

from __future__ import annotations

import pytest

from virtax_flow.planner import CostModel, Plan, expected_checks, expected_cost, plan

_UNIFORM = CostModel(
    step_seconds=[0.01] * 8,
    point=0.20,
    fork=0.22,
    check=0.002,
)


def test_auto_requires_opt_in_for_linear_even_when_checks_are_cheap():
    assert plan(_UNIFORM).strategy in ("segmented", "checkpointed")
    chosen = plan(_UNIFORM, allow_in_place=True)
    assert chosen.strategy == "linear"
    assert chosen.boundaries == (0, 8)
    assert chosen.expected_points == 1
    assert "linear" in chosen.reason.lower()


def test_expensive_checks_beat_linear_and_avoid_wasted_checkpoints():
    costs = CostModel(
        step_seconds=[0.01] * 16,
        point=0.01,
        fork=0.02,
        check=3.0,
    )
    chosen = plan(costs)
    # Expensive checks rule out linear; but extra checkpoints add no checks
    # here, so fewer checkpoints strictly win over the full chain.
    assert chosen.strategy == "segmented"
    assert chosen.expected_checks < 8
    assert chosen.expected_seconds < expected_cost(costs, (0, 16), strategy="linear")
    assert chosen.expected_seconds <= expected_cost(costs, tuple(range(17)))
    # With truly free points/forks, the full chain is optimal.
    free = CostModel(step_seconds=[0.01] * 16, point=0.0, fork=0.0, check=3.0)
    assert plan(free).strategy == "checkpointed"


def test_expected_cost_selects_strided_checkpoints_in_between():
    costs = CostModel(
        step_seconds=[0.05] * 16,
        point=0.1,
        fork=0.1,
        check=0.5,
    )
    chosen = plan(costs)
    assert chosen.strategy == "segmented"
    assert chosen.boundaries[0] == 0
    assert chosen.boundaries[-1] == 16
    assert 2 < len(chosen.boundaries) < 17
    # The chosen plan genuinely beats both extremes on the exact cost model.
    assert chosen.expected_seconds < expected_cost(costs, tuple(range(17)))
    assert chosen.expected_seconds < expected_cost(costs, (0, 16), strategy="linear")


def test_expected_checks_of_full_checkpointing_is_logarithmic():
    checks = expected_checks(_UNIFORM, tuple(range(9)), strategy="checkpointed")
    # final_ok + first_ok + binary search + confirmation
    assert 4 <= checks <= 6


def test_expected_checks_of_linear_matches_step_by_step_search():
    checks = expected_checks(_UNIFORM, (0, 8), strategy="linear")
    # initial check + mean over culprit j of (j checks + confirmation)
    assert checks == pytest.approx(1 + (1 + 4.5))


def test_heterogeneous_steps_place_boundaries_before_expensive_work():
    costs = CostModel(
        step_seconds=[0.01, 0.01, 4.0, 0.01, 0.01, 4.0, 0.01, 0.01],
        point=0.01,
        fork=0.01,
        check=0.5,
    )
    chosen = plan(costs)
    assert 3 in chosen.boundaries
    assert 6 in chosen.boundaries


def test_plan_is_deterministic_and_serializable():
    first, second = plan(_UNIFORM), plan(_UNIFORM)
    assert first == second
    data = first.as_dict()
    assert data["strategy"] == first.strategy
    assert data["boundaries"] == list(first.boundaries)
    assert data["expected_seconds"] == pytest.approx(first.expected_seconds)
    assert isinstance(first, Plan)


def test_plan_rejects_invalid_cost_models():
    with pytest.raises(ValueError):
        CostModel(step_seconds=[], point=0.1, fork=0.1, check=0.1)
    with pytest.raises(ValueError):
        CostModel(step_seconds=[0.1], point=-1, fork=0.1, check=0.1)
    with pytest.raises(ValueError):
        plan(CostModel(step_seconds=[0.1, 0.1], point=0, fork=0, check=0), strategy="bogus")


def test_plan_scales_to_long_step_lists():
    import time

    costs = CostModel(step_seconds=(0.01,) * 128, point=0.1, fork=0.1, check=0.5)
    began = time.monotonic()
    chosen = plan(costs)
    assert time.monotonic() - began < 30.0
    assert chosen.boundaries[0] == 0 and chosen.boundaries[-1] == 128
    assert chosen.expected_seconds > 0


def test_max_points_caps_checkpoints_and_chooses_cheapest_feasible_plan():
    costs = CostModel(step_seconds=(0.01,) * 16, point=0.0, fork=0.0, check=0.5)
    assert plan(costs).strategy == "checkpointed"  # 17 points unconstrained
    chosen = plan(costs, max_points=5)
    assert len(chosen.boundaries) <= 5
    assert chosen.strategy == "segmented"
    assert chosen.boundaries == (0, 4, 8, 12, 16)
    assert chosen.max_points == 5


def test_max_points_rejects_infeasible_budgets():
    costs = CostModel(step_seconds=(0.01,) * 8, point=0.1, fork=0.1, check=0.5)
    with pytest.raises(ValueError, match="max_points"):
        plan(costs, max_points=0)
    with pytest.raises(ValueError, match="max_points"):
        plan(costs, strategy="checkpointed", max_points=3)
    with pytest.raises(ValueError, match="max_points"):
        plan(costs, max_points=1)
    assert plan(costs, max_points=1, allow_in_place=True).strategy == "linear"


def test_two_boundaries_do_not_imply_in_place_execution():
    one = CostModel((0.01,), point=1, fork=1, check=0.001)
    assert plan(one).strategy == "checkpointed"
    assert plan(one, strategy="checkpointed").expected_points == 2
    assert plan(_UNIFORM, max_points=2).strategy == "segmented"
    assert plan(_UNIFORM, strategy="segmented", segment_size=8).strategy == "segmented"


def test_explicit_strategies_are_honored():
    costs = CostModel(step_seconds=[0.01] * 8, point=0.2, fork=0.2, check=0.002)
    assert plan(costs, strategy="linear").boundaries == (0, 8)
    assert plan(costs, strategy="checkpointed").boundaries == tuple(range(9))
    seg = plan(costs, strategy="segmented", segment_size=4)
    assert seg.boundaries == (0, 4, 8)
