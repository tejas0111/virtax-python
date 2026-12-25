"""Forward ledger edits cannot manufacture rollback recovery."""

import json
from pathlib import Path

import pytest

from virtax_flow.__main__ import main


def simulate(tmp_path, spec, exit_code):
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(spec))
    out = tmp_path / "report.json"
    assert main(["horizon", str(scenario), "--simulate", "--json", str(out)]) == exit_code
    return json.loads(out.read_text())


@pytest.fixture
def example():
    return json.loads(Path("examples/horizon-rollback.json").read_text())


@pytest.mark.parametrize("replacement", ["", "order-41\n"])
def test_forward_rewrite_cannot_restore_compatibility(tmp_path, example, replacement):
    example["steps"][2] = {"id": "forget", "do": [{"write": ["/ack/ids", replacement]}]}
    report = simulate(tmp_path, example, 1)
    assert report["status"] == "rollback-window"
    assert report["first_rollback_failure"] == 2
    assert report["passing_islands"] == []
    assert report["recovery_boundary"] is None
    assert "order-42" in report["boundaries"][3]["rollback_text"]


def test_missing_baseline_is_not_an_empty_ledger(tmp_path, example):
    del example["seed"]["/ack/ids"]
    example["new_reader"] = {"fs_exists": "/db/v1/order-41"}
    report = simulate(tmp_path, example, 3)
    assert report["status"] == "inconclusive"
    assert report["boundaries"][0]["rollback"] == "invalid"
    assert "/ack/ids" in report["boundaries"][0]["rollback_text"]


def test_explicit_ids_supplement_observed_ids(tmp_path, example):
    example["old_reader"]["all"][0]["lines_present"]["expected"] = ["order-41"]
    report = simulate(tmp_path, example, 1)
    assert "missing 1/2: order-42" in report["boundaries"][2]["rollback_text"]
    assert report["recovery_boundary"] == 3
