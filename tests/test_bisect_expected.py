import json
from pathlib import Path

import pytest

from virtax_flow.__main__ import main


@pytest.fixture
def scenario():
    return json.loads(Path("examples/bisect-scenario.json").read_text())


def run_scenario(tmp_path, scenario):
    source = tmp_path / "scenario.json"
    source.write_text(json.dumps(scenario))
    report = tmp_path / "bisect.json"
    return main(["bisect", str(source), "--simulate", "--json", str(report)]), report


@pytest.mark.parametrize("expected", [6, 3, 0])
def test_bisect_checks_expected_step(tmp_path, scenario, expected, capsys):
    scenario["expected_first_bad"] = expected
    rc, report = run_scenario(tmp_path, scenario)
    assert rc == (0 if expected == 6 else 1)
    data = json.loads(report.read_text())
    assert data["first_bad"] == 6
    assert data["expected_first_bad"] == expected
    assert data["expectation_met"] is (expected == 6)
    output = capsys.readouterr().out
    assert "first bad step: 6" in output
    if expected != 6:
        assert f"bisect  FAIL  expected first bad step {expected}, got 6" in output


def test_bisect_unreproduced_fails_expectation(tmp_path, scenario):
    scenario["steps"][5][-1] = "ok"
    rc, report = run_scenario(tmp_path, scenario)
    assert rc == 1
    data = json.loads(report.read_text())
    assert data["reproduced"] is False
    assert data["expectation_met"] is False


@pytest.mark.parametrize("invalid", [True, False, None, -1, 6.0, "6"])
def test_bisect_rejects_invalid_expectation(tmp_path, scenario, invalid, capsys):
    scenario["expected_first_bad"] = invalid
    rc, _ = run_scenario(tmp_path, scenario)
    assert rc == 2
    assert "expected_first_bad must be a non-negative integer" in capsys.readouterr().out
