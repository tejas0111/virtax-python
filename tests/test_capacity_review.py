from __future__ import annotations

import struct
from contextlib import nullcontext
from pathlib import Path

import pytest
from test_capacity_gate import Stub, codes, document, entry, point, worker

from virtax_flow import capacity
from virtax_flow.errors import Failure, VirtaxError


@pytest.mark.parametrize(
    ("key", "failure"),
    [
        ("pnt_a", Failure("missing", "no-such-point", "", {})),
        ("dsk_b", Failure("forbidden", "no-such-disk", "", {"disk": "dsk_b"})),
        ("pnt_a", Failure("missing", "no-such-point", "", {"point": "pnt_b"})),
        ("dsk_b", Failure("missing", "no-such-point", "", {"disk": "dsk_b"})),
    ],
)
def test_unproven_absence_is_global_unknown(key: str, failure: Failure) -> None:
    s = Stub()
    s.failure = key, VirtaxError(failure)
    r = s.run()
    assert r["decision"] == "unknown" and r["scenarios"] == []
    assert codes(r) and codes(r).isdisjoint({"point_missing", "disk_missing"})


def test_report_budget_before_solving(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s = Stub()
    s.members.extend(worker(str(i)) for i in range(126))
    s.points["pnt_a"].pinned.to.extend(["x", "y"])
    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: nullcontext(s))
    path = tmp_path / "fleet.json"
    path.write_text(document())
    code, report = capacity.capacity_gate(path)
    assert code == 0 and len(report["scenarios"]) == 129
    assert len(capacity.canonical_json(report)) < 1 << 20

    pid = "pnt_" + "a" * 200_000
    s.points[pid] = point(pid)
    s.points[pid].pinned.to.extend(["x", "y"])
    path.write_text(document(points=[entry(pid)]))
    monkeypatch.setattr(capacity, "solve", lambda *a: pytest.fail("oversized proof solved"))
    code, report = capacity.capacity_gate(path)
    assert code == 2 and report["decision"] == "invalid"
    assert codes(report) == {"output_too_large"} and report["scenarios"] == []
    assert len(capacity.canonical_json(report)) < 1024


@pytest.mark.parametrize("rules", range(1, 8))
def test_legacy_x86_has_pool_but_no_confirmed_pins(rules: int) -> None:
    s = Stub()
    s.v.rules = rules
    s.members[0].has.architecture = 0
    s.points["pnt_a"].needs.architecture = 0
    r = s.run()
    assert r["decision"] == r["warm_status"] == "unknown" and r["pool_status"] == "fit"
    assert "pin_reporting_unsupported" in codes(r)
    for scenario in r["scenarios"]:
        assert scenario["warm"]["known"]["flow"] == 0
        assert scenario["warm"]["possible"] == scenario["pool"]["possible"]


def test_legacy_no_workers_is_deficit() -> None:
    s = Stub()
    s.v.rules = 7
    s.members.clear()
    r = s.run()
    assert r["decision"] == r["pool_status"] == "deficit"
    assert r["scenarios"][0]["warm"]["possible"]["flow"] == 0


@pytest.mark.parametrize("arch", [1, 77])
@pytest.mark.parametrize("host", [True, False])
def test_legacy_non_x86_is_global_unknown(arch: int, host: bool) -> None:
    s = Stub()
    s.v.rules = 7
    metadata = s.members[0].has if host else s.points["pnt_a"].needs
    metadata.architecture = arch
    r = s.run()
    assert r["decision"] == "unknown" and r["scenarios"] == []
    assert "unsupported_version" not in codes(r)


def test_nan_payload_drift() -> None:
    s = Stub()
    policy = s.members[0].overcommit
    policy.times = struct.unpack(">d", bytes.fromhex("7ff8000000000001"))[0]
    other = struct.unpack(">d", bytes.fromhex("7ff8000000000002"))[0]
    s.change = lambda: setattr(policy, "times", other)
    r = s.run()
    assert codes(r) == {"snapshot_drift"}
    assert r["decision"] == "unknown" and r["scenarios"] == []


def test_implicit_pin_targets_count_all_same_arch_workers() -> None:
    s = Stub()
    assert "pin_inconsistent" not in codes(s.run())
    spare = worker("z")
    s.members.append(spare)
    r = s.run()
    assert "pin_inconsistent" in codes(r)
    assert r["points"][0]["whole_on"] == ["x", "y"] and r["decision"] == "unknown"
    spare.placement = 1
    assert "pin_inconsistent" in codes(s.run())
    spare.has.architecture = 1
    assert "pin_inconsistent" not in codes(s.run())
