#!/usr/bin/env bash
# Produce the six real-cluster JSON evidence artifacts in one command.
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
python -m virtax_flow bisect examples/bisect-cluster-scenario.json \
  --api "$VIRTAX_API" --max-points 4 --json bisect.json
python -m virtax_flow state-fidelity --json state-fidelity.json
python -m virtax_flow lineage --api "$VIRTAX_API" --json lineage.json
pytest -q -m cluster

echo "Wrote conformance.json benchmark.json differential.json bisect.json state-fidelity.json lineage.json"
