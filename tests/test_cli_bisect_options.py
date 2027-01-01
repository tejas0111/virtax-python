"""Malformed bisect JSON must fail usage validation before connecting."""

import json
from unittest.mock import patch

import pytest

from virtax_flow.__main__ import main


@pytest.mark.parametrize("option,value", [
    ("max_points", "2"), ("max_points", {}), ("max_points", True), ("max_points", 0),
    ("segment_size", "2"), ("segment_size", []), ("segment_size", False), ("segment_size", 1),
    ("image", []), ("image", {}), ("image", ""), ("image", None),
    ("name", []), ("strategy", []), ("strategy", "unknown"),
])
def test_malformed_bisect_json_is_usage_error_before_connect(tmp_path, capsys, option, value):
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps({"steps": [["true"]], "check": ["true"], option: value}))
    with patch("virtax_flow.__main__.Client") as factory:
        assert main(["bisect", str(scenario), "--api", "external"]) == 2
        factory.assert_not_called()
    output = capsys.readouterr()
    assert option in output.out
    assert "bisect  FAIL" in output.out
    assert "Traceback" not in output.out + output.err


def test_cli_override_takes_precedence_over_invalid_json_option(tmp_path):
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps({"steps": [["true"]], "check": ["true"], "max_points": "bad"}))
    # Reach target verification, not a JSON validation error, when the invalid
    # JSON value is deliberately replaced by a valid command-line option.
    with patch("virtax_flow.__main__.Client") as factory:
        factory.return_value.cluster.version.return_value.build = "virtax-fake"
        assert main(["bisect", str(scenario), "--api", "external", "--max-points", "2"]) == 2
        factory.assert_called_once()
