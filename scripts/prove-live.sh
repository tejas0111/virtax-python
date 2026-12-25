#!/usr/bin/env bash
# Produce the nine real-cluster JSON evidence artifacts in one command.
#
# Usage (on your own machine, with a real virtax cluster):
#   export VIRTAX_API=<address> VIRTAX_API_KEY=<key>
#   ./scripts/prove-live.sh
#
# Refuses to run without credentials: no fake or simulated report is ever
# written by this script. The same commands run in .github/workflows/live.yml.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${VIRTAX_API:?set VIRTAX_API to your cluster address (bare host or https://...)}"
: "${VIRTAX_API_KEY:?set VIRTAX_API_KEY to your cluster key}"
if [ -d .venv ]; then . .venv/bin/activate; fi

python -m virtax_flow doctor
python -m virtax_flow conformance --json conformance.json
python -m virtax_flow benchmark --json benchmark.json
python scripts/differential.py --api "$VIRTAX_API" --json differential.json
: > bisect.json
python -m virtax_flow bisect examples/bisect-cluster-scenario.json \
  --api "$VIRTAX_API" --max-points 4 --json bisect.json
python -E - <<'PY'
import json
from pathlib import Path

bisect = json.loads(Path("bisect.json").read_text())
assert bisect["first_bad"] == 6, f"bisect: expected first bad step 6, got {bisect['first_bad']}"
assert bisect["reproduced"] is True, "bisect: failure did not reproduce"
assert bisect["error"] is None, "bisect: report contains an error"
assert bisect.get("expectation_met", True) is True, "bisect: unmet scenario expectation"
assert bisect["backend"]["simulated"] is False, "bisect: expected a real backend"
PY
: > state-fidelity.json
python -m virtax_flow state-fidelity --json state-fidelity.json
python -E - <<'PY'
import json
from pathlib import Path

state = json.loads(Path("state-fidelity.json").read_text())
assert state["diff"]["identical"] is True, state["diff"]
assert state["backend"]["simulated"] is False
assert state["backend"]["build"] and state["backend"]["build"] != "virtax-fake"
assert state["cleanup_ok"] is True and state["cleanup_errors"] == [], state["cleanup_errors"]
PY
python -m virtax_flow lineage --api "$VIRTAX_API" --json lineage.json
python -m virtax_flow guest-hooks --api "$VIRTAX_API" --optional --json guest-hooks.json
# Both examples deliberately find a failure. Require fresh evidence.
: > schedules.json
rc=0
python -m virtax_flow schedules examples/schedules-lost-update.json --api "$VIRTAX_API" --json schedules.json || rc=$?
test "$rc" -eq 1
: > horizon.json
rc=0
python -m virtax_flow horizon examples/horizon-rollback.json --api "$VIRTAX_API" --json horizon.json || rc=$?
test "$rc" -eq 1
python -E - <<'PY'
import json
from pathlib import Path

import os

hooks = json.loads(Path("guest-hooks.json").read_text())
if os.environ.get("VIRTAX_FLOW_GUEST_SERVICE_IMAGE"):
    assert hooks["status"] == "verified", "configured guest service was not verified"
else:
    assert hooks["status"] in ("verified", "unavailable")
assert hooks["backend"]["simulated"] is False
assert hooks["cleanup_ok"] is True
if hooks["status"] == "verified":
    assert {"before-capture", "after-start-from-point", "after-wake"} <= set(hooks["moments"])
else:
    assert not hooks["moments"] and not hooks["audit"] and not hooks["configures"]
schedules = json.loads(Path("schedules.json").read_text())
assert schedules["status"] == "violation"
assert schedules["total_legal"] == 6
assert schedules["pass_count"] == 2
assert schedules["fail_count"] == 4
assert schedules["witness"] is not None
assert schedules["swap"] is not None
horizon = json.loads(Path("horizon.json").read_text())
assert horizon["status"] == "rollback-window"
assert horizon["first_rollback_failure"] == 2
assert horizon["recovery_boundary"] == 3
for report in (schedules, horizon):
    assert report["cleanup_ok"] is True
    backend = report["backend"]
    assert backend["simulated"] is False
PY
pytest -q -m cluster

echo "Wrote conformance.json benchmark.json differential.json bisect.json state-fidelity.json lineage.json schedules.json horizon.json guest-hooks.json"
