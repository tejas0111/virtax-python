"""Lightweight checks for scripts/prove-extras.sh."""

from __future__ import annotations

import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "prove-extras.sh"


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)


def test_script_passes_bash_syntax():
    result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_script_refuses_without_credentials():
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTAX_API", "VIRTAX_API_KEY")}
    result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "VIRTAX_API:" in result.stderr


def test_script_has_strict_mode():
    body = SCRIPT.read_text()
    # set -e has been removed per the fix for the single point of failure bug;
    # the script now uses set -uo pipefail with explicit error handling.
    assert "set -euo pipefail" not in body
    assert "set -uo pipefail" in body


def test_script_contains_expected_commands():
    body = SCRIPT.read_text()
    expected = [
        'live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json',
        'live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json',
        'live_session_continue.py --api "$VIRTAX_API" --json session-continue-live.json',
        'live_rollback_orders.py --scenario examples/horizon-sqlite.json --json horizon-sqlite.json',
        'live_fleet_recovery.py --json fleet-recovery-live.json',
        'live_fleet_benchmark.py --trials "$PROOF_BENCHMARK_TRIALS" --json fleet-paired-benchmark.json',
        'guest-hooks --api "$VIRTAX_API" --optional --json guest-hooks-commands.json',
        'state-fidelity --workload server --json state-fidelity-server.json',
        'live_fleet_cut.py --api "$VIRTAX_API" --json fleet-cut-fenced.json',
        'schedules examples/schedules-lost-update.json',
        '--replay "A.read,B.read,A.commit,B.commit"',
        '--replay "A.read,A.commit,B.read,B.commit"',
        'schedules-replay-fail.json',
        'schedules-replay-pass.json',
        'PROOF_BENCHMARK_TRIALS="${PROOF_BENCHMARK_TRIALS:-10}"',
        'test "$rc" -eq 1',
        'test "$rc" -eq 0',
    ]
    for snippet in expected:
        assert snippet in body, snippet
