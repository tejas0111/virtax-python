import pytest
from test_capacity_gate import Stub, codes, entry, point


@pytest.mark.parametrize(
    ("targets", "count", "on"),
    [
        (["x"], 1, ["x", "y"]),
        (["x", "y"], 2, ["x", "x", "y"]),
        (["x", "x", "y"], 2, ["x", "y"]),
        (["x", "y"], 1, ["x", "y"]),
        ([], 1, ["x", "y"]),
    ],
)
def test_contradictory_pins_are_possible_only(
    targets: list[str], count: int, on: list[str]
) -> None:
    s = Stub()
    for member in s.members:
        member.memory_total = 10
    pin = s.points["pnt_a"].pinned
    pin.to.extend(targets)
    pin.workers = count
    pin.on[:] = on
    r = s.run(points=[entry(n=1)])
    assert r["decision"] == r["warm_status"] == "unknown"
    assert r["pool_status"] == "fit"
    assert "pin_inconsistent" in codes(r)
    for scenario in r["scenarios"]:
        assert scenario["warm"]["known"]["flow"] == 0
        assert scenario["warm"]["possible"]["flow"] == 1


def test_partial_pin_confirms_only_the_reported_worker() -> None:
    s = Stub()
    pin = s.points["pnt_a"].pinned
    pin.to.extend(["x", "y"])
    pin.on.pop()
    r = s.run(points=[entry(n=1)])
    assert "pin_inconsistent" not in codes(r)
    assert r["scenarios"][0]["warm"]["status"] == "fit"
    assert r["scenarios"][1]["lost"] == "x"
    assert r["scenarios"][1]["warm"]["status"] == "deficit"


def test_inconsistency_affects_only_one_point_and_preserves_deficits() -> None:
    s = Stub()
    s.points["pnt_b"] = point("pnt_b")
    pin = s.points["pnt_a"].pinned
    pin.workers = 1
    demand = [entry(n=1), entry("pnt_b", 1)]
    r = s.run(points=demand)
    assert r["decision"] == "unknown"
    assert r["scenarios"][0]["warm"]["known"]["flow"] == 1
    pin.on.pop()
    assert s.run(points=demand)["decision"] == "deficit"
