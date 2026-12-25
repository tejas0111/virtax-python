"""Missing acknowledgement evidence cannot establish compatibility."""

import json
from pathlib import Path

import pytest

from virtax_flow.__main__ import main


@pytest.mark.parametrize("reader", ["old_reader", "new_reader"])
def test_missing_ledger_is_inconclusive(tmp_path, reader):
    spec = json.loads(Path("examples/horizon-rollback.json").read_text())
    spec[reader]["all"][0]["lines_present"]["list"] = "/ack/typo"
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(spec))
    out = tmp_path / "report.json"
    code = main(["horizon", str(scenario), "--simulate", "--json", str(out)])
    report = json.loads(out.read_text())
    assert report["status"] == "inconclusive"
    assert code == 3
    assert report["first_rollback_failure"] is None
    assert len(report["boundaries"]) == 4
    for boundary in report["boundaries"]:
        if reader == "old_reader":
            assert boundary["control"] == "pass"
            assert boundary["rollback"] == "invalid"
            assert boundary["rollback_error_kind"] == "unavailable"
            assert "/ack/typo" in boundary["rollback_text"]
        else:
            assert boundary["control"] == "invalid"
