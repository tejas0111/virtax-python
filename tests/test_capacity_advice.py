"""Actionable advice derived from the capacity-gate proof."""

from __future__ import annotations

from test_capacity_gate import Stub, point

from virtax_flow.capacity import invalid_report


def test_default_fit_lists_drain_safe_workers() -> None:
    result = Stub().run()
    advice = result["advice"]
    assert result["decision"] == "fit"
    assert advice["slots_needed_min"] == {"warm": 0, "pool": 0}
    assert advice["max_confirmed_slots_per_worker"] == 2
    assert advice["additional_workers"] == 0
    assert advice["copy_points_for_warm"] == []
    assert advice["warm_copy_targets"] == {}
    assert advice["drain_safe_workers"] == ["x", "y"]


def test_loss_deficit_recommends_one_more_worker() -> None:
    # Two 4-slot workers, five forks: baseline fits pool/warm, losing either
    # worker leaves four slots; one more 4-slot worker makes the loss safe.
    result = Stub().run(points=[{"point": "pnt_a", "forks": 5}])
    advice = result["advice"]
    assert result["decision"] == "deficit"
    assert advice["slots_needed_min"]["warm"] == 1
    assert advice["max_confirmed_slots_per_worker"] == 4
    assert advice["additional_workers"] == 1
    assert advice["drain_safe_workers"] == []


def test_missing_warm_copy_names_point_and_targets_without_new_workers() -> None:
    s = Stub()
    s.points["pnt_a"] = point("pnt_a")
    s.points["pnt_a"].pinned.Clear()
    result = s.run()
    advice = result["advice"]
    assert result["decision"] == "deficit"
    assert result["pool_status"] == "fit"
    assert advice["slots_needed_min"] == {"warm": 2, "pool": 0}
    assert advice["copy_points_for_warm"] == ["pnt_a"]
    assert advice["warm_copy_targets"] == {"pnt_a": ["x", "y"]}
    assert advice["additional_workers"] == 0


def test_invalid_report_has_no_advice() -> None:
    result = invalid_report("invalid_invocation")
    assert result["decision"] == "invalid"
    assert result["advice"] is None
