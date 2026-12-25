import json
from pathlib import Path

import pytest

from virtax_flow.__main__ import main
from virtax_flow.planner import CostModel


def run_auto(tmp_path, options, *flags):
    scenario = json.loads(Path("examples/bisect-scenario.json").read_text())
    source = tmp_path / "scenario.json"
    source.write_text(json.dumps({**scenario, **options}))
    report = tmp_path / "report.json"
    rc = main(["bisect", str(source), "--simulate", "--strategy", "auto", *flags,
               "--json", str(report)])
    return rc, report


@pytest.mark.parametrize("options,flags,linear", [
    ({}, [], False),
    ({}, ["--allow-in-place"], True),
    ({"allow_in_place": True}, [], True),
    ({"allow_in_place": False}, ["--allow-in-place"], True),
])
def test_auto_in_place_opt_in(tmp_path, monkeypatch, options, flags, linear):
    # Keep the choice independent of wall-clock timing on the fake cluster.
    cheap = CostModel(step_seconds=(0.01,) * 8, point=0.3, fork=0.3, check=0.001)
    monkeypatch.setattr("virtax_flow.planned._calibrate", lambda *args, **kwargs: cheap)
    rc, report = run_auto(tmp_path, options, *flags)
    assert rc == 0
    data = json.loads(report.read_text())
    assert data["first_bad"] == data["expected_first_bad"] == 6
    assert data["expectation_met"] is True
    assert data["strategy"] == data["plan"]["strategy"]
    if linear:
        assert data["strategy"] == "linear"
    else:
        assert data["strategy"] in ("segmented", "checkpointed")


@pytest.mark.parametrize("invalid", [None, 0, 1, "false"])
def test_invalid_allow_in_place(tmp_path, capsys, invalid):
    rc, _ = run_auto(tmp_path, {"allow_in_place": invalid})
    assert rc == 2
    assert "allow_in_place must be a boolean" in capsys.readouterr().out
