"""Actionable advice derived from the capacity-gate proof."""

from __future__ import annotations

from test_capacity_gate import Stub, point, worker

from virtax_flow.capacity import canonical_json, invalid_report


def test_default_fit_lists_drain_safe_workers() -> None:
    result = Stub().run()
    advice = result["advice"]
    assert result["decision"] == "fit"
    assert advice["slots_needed_min"] == {"warm": 0, "pool": 0}
    assert advice["max_confirmed_slots_per_worker"] == 2
    assert advice["additional_workers"] == 0
    assert advice["copy_points_for_warm"] == []
    assert advice["warm_copy_targets"] == {}
    assert advice["warm_copies_for_added_workers"] == []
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
    assert advice["warm_copies_for_added_workers"] == ["pnt_a"]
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


def test_two_points_missing_copies_are_sorted_with_targets() -> None:
    s = Stub()
    s.points["pnt_b"] = point("pnt_b")
    for pid in ("pnt_a", "pnt_b"):
        s.points[pid].pinned.Clear()
    result = s.run(points=[{"point": "pnt_b", "forks": 2}, {"point": "pnt_a", "forks": 2}])
    advice = result["advice"]
    assert result["decision"] == "deficit" and result["pool_status"] == "fit"
    assert advice["slots_needed_min"] == {"warm": 4, "pool": 0}
    assert advice["copy_points_for_warm"] == ["pnt_a", "pnt_b"]
    assert advice["warm_copy_targets"] == {
        "pnt_a": ["x", "y"],
        "pnt_b": ["x", "y"],
    }


def test_no_workers_has_null_worker_estimate_but_still_names_copies() -> None:
    s = Stub()
    s.members.clear()
    result = s.run()
    advice = result["advice"]
    assert result["decision"] == "deficit"
    assert advice["max_confirmed_slots_per_worker"] is None
    assert advice["additional_workers"] is None
    assert advice["copy_points_for_warm"] == ["pnt_a"]
    assert advice["warm_copy_targets"] == {"pnt_a": []}
    assert advice["drain_safe_workers"] == []


def test_single_worker_cannot_survive_its_own_loss_without_another_worker() -> None:
    s = Stub()
    s.members[:] = [s.members[0]]
    result = s.run()
    advice = result["advice"]
    assert result["decision"] == "deficit"
    assert advice["max_confirmed_slots_per_worker"] == 2
    assert advice["additional_workers"] == 1


def test_invalid_report_has_no_advice() -> None:
    result = invalid_report("invalid_invocation")
    assert result["decision"] == "invalid"
    assert result["advice"] is None


def test_report_size_budget_with_advice() -> None:
    s = Stub()
    s.members.extend(worker(str(i)) for i in range(126))
    s.points["pnt_a"].pinned.to.extend(["x", "y"])
    result = s.run()
    assert result["advice"] is not None
    assert len(canonical_json(result)) < 1 << 20


def test_advice_is_deterministic_for_reordered_inputs() -> None:
    s = Stub()
    s.members.reverse()
    first = canonical_json(s.run(points=[{"point": "pnt_a", "forks": 2}]))
    s.members.reverse()
    second = canonical_json(s.run(points=[{"point": "pnt_a", "forks": 2}]))
    assert first == second


def test_three_worker_fit_survives_each_loss_and_lists_all_drain_safe() -> None:
    s = Stub()
    s.members.append(worker("z"))
    s.points["pnt_a"].pinned.on[:] = ["x", "y", "z"]
    s.points["pnt_a"].pinned.workers = 3
    result = s.run(points=[{"point": "pnt_a", "forks": 5}])
    advice = result["advice"]
    # Three 4-slot workers, five forks: losing any one worker still leaves 8 slots.
    assert result["decision"] == "fit"
    assert result["warm_status"] == "fit" and result["pool_status"] == "fit"
    assert advice["slots_needed_min"] == {"warm": 0, "pool": 0}
    assert advice["additional_workers"] == 0
    assert advice["drain_safe_workers"] == ["x", "y", "z"]


def _pooled_stub(worker_count: int, slots: int, demand: int):
    s = Stub()
    s.members = []
    names = []
    for i in range(worker_count):
        member = worker(f"w{i}")
        member.memory_total = slots * 10
        s.members.append(member)
        names.append(f"w{i}")
    p = point("pnt_a")
    p.pinned.on[:] = names
    p.pinned.workers = len(names)
    s.points = {"pnt_a": p}
    return s, names, [{"point": "pnt_a", "forks": demand}]


def test_additional_workers_recommendation_actually_resolves_deficits() -> None:
    """Adding the recommended workers (with max confirmed slots and copies) fits."""
    checked = 0
    for worker_count in range(1, 4):
        for slots in range(1, 5):
            for demand in range(1, 9):
                s, names, entries = _pooled_stub(worker_count, slots, demand)
                first = s.run(points=entries)
                advice = first["advice"]
                assert advice is not None
                extra = advice["additional_workers"]
                assert extra is not None
                if first["decision"] == "deficit":
                    assert extra > 0
                    confirmed = advice["max_confirmed_slots_per_worker"]
                    assert confirmed is not None and confirmed > 0
                    for j in range(extra):
                        member = worker(f"added{j}")
                        member.memory_total = confirmed * 10
                        s.members.append(member)
                        names.append(f"added{j}")
                    s.points["pnt_a"].pinned.on[:] = names
                    s.points["pnt_a"].pinned.workers = len(names)
                    second = s.run(points=entries)
                    assert second["decision"] == "fit", (
                        worker_count,
                        slots,
                        demand,
                        extra,
                        second["decision"],
                        second["advice"],
                    )
                    assert second["advice"]["additional_workers"] == 0
                    checked += 1
                else:
                    assert extra == 0
    assert checked > 0
