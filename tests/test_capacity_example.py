"""Judge-facing capacity examples must execute without a real cluster."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("workers", "code", "decision", "missing", "additional"),
    [(2, 1, "deficit", 2, 1), (3, 0, "fit", 0, 0)],
)
def test_capacity_demo_offline(workers, code, decision, missing, additional, tmp_path):
    env = dict(os.environ, VIRTAX_API="https://must-not-contact.invalid", VIRTAX_API_KEY="ignored")
    command = [
        sys.executable,
        str(ROOT / "examples/capacity-fleet-demo.py"),
        "--workers",
        str(workers),
    ]
    runs = [
        subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20)
        for _ in range(2)
    ]
    for run in runs:
        assert run.returncode == code, run.stderr or run.stdout
        output = json.loads(run.stdout)
        assert output["simulated"] is True
        assert output["exit_code"] == code
        report = output["report"]
        assert report["decision"] == decision
        assert report["issues"] == []
        assert report["demand"] == 6
        assert report["rules"] == 13
        assert report["layer_accounting"] == "conservative_shared_layers"
        assert {w["slots_known"] for w in report["workers"]} == {4}
        assert report["scenarios"][0]["warm"]["known"]["flow"] == 6
        assert len(report["scenarios"]) == workers + 1
        assert {s["warm"]["missing_min"] for s in report["scenarios"][1:]} == {missing}
        assert report["advice"]["additional_workers"] == additional
    assert runs[0].stdout == runs[1].stdout
