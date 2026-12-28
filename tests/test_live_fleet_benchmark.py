import json
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
bench = runpy.run_path(str(ROOT / "scripts/live_fleet_benchmark.py"))


def sample(n):
    return dict(
        independent_epochs=[1, 1, n],
        fence_epochs=[4] * 3,
        restored_epochs=[4] * 3,
        live_after=[5] * 3,
        restored_after=[5] * 3,
        fleet_status="consistent",
        independent_seconds=n,
        independent_restore_seconds=1,
        fleet_seconds=n + 1,
        fleet_restore_seconds=2,
    )


def test_paired_denominator_and_nearest_rank():
    result = bench["summarize"]([sample(n) for n in range(1, 11)], 10, [], [])
    assert result["status"] == "consistent"
    assert result["independent_divergence_count"] == result["independent_torn_count"] == 9
    assert result["independent_divergence_fraction"] == result["independent_torn_fraction"] == 0.9
    assert result["timings"]["independent_seconds"] == {"n": 10, "median": 5.5, "p95": 10}
    assert result["fleet_restored_advanced_count"] == 10


def test_recorded_first_read_scope_and_summary():
    path = ROOT / "evidence/cluster-2026-12-26/fleet-paired-benchmark.json"
    report = json.loads(path.read_text())
    assert report["metric_name"] == "restored_first_read_divergence"
    assert "may advance before the first read" in report["metric_scope"]
    assert "not a pure capture-time tear rate" in report["metric_scope"]
    assert report["independent_divergence_count"] == 5
    assert report["independent_observed"] == report["fleet_restored_equal_count"] == 10
    summary = bench["summarize"](report["pairs"], 10, [], [])
    assert summary == {key: report[key] for key in summary}


@pytest.mark.parametrize(
    "change",
    [
        dict(fence_epochs=[4, 3, 4]),
        dict(restored_epochs=[4, 4]),
        dict(restored_after=[5, 4, 5]),
        dict(live_after=[4] * 3),
        dict(fleet_status="resume-incomplete"),
        dict(independent_epochs=[1, None, 1]),
    ],
)
def test_bad_evidence_fails(change):
    assert bench["summarize"]([sample(1) | change], 1, [], [])["status"] == "failed"


def test_no_divergence_required_but_clean_complete_sample_required():
    summary = bench["summarize"]
    assert summary([sample(1)], 1, [], [])["independent_torn_fraction"] == 0
    assert summary([sample(1)], 1, [], [])["status"] == "consistent"
    assert summary([sample(1)], 2, [], [])["status"] == "failed"
    assert summary([sample(1)], 1, [], ["disk"])["status"] == "failed"
    assert summary([], 1, ["boot"], [])["independent_torn_fraction"] is None


def test_arm_order_alternates_each_trial():
    order = bench["arm_order"]
    assert [order(i) for i in range(4)] == [
        ["independent", "fleet"],
        ["fleet", "independent"],
        ["independent", "fleet"],
        ["fleet", "independent"],
    ]
