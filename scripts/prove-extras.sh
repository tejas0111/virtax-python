#!/usr/bin/env bash
# Produce the additional real-cluster JSON evidence artifacts that are not part
# of scripts/prove-live.sh.
#
# Usage (on your own machine, with a real virtax cluster and the virtax-flow
# guest service registered):
#   export VIRTAX_API=<address> VIRTAX_API_KEY=<key>
#   ./scripts/prove-extras.sh
#
# Refuses to run without credentials: no fake or simulated report is ever
# written by this script. The core proof is scripts/prove-live.sh; run it
# first, then this script, then the manual capacity steps in docs.
set -uo pipefail
cd "$(dirname "$0")/.."
: "${VIRTAX_API:?set VIRTAX_API to your cluster address (bare host or https://...)}"
: "${VIRTAX_API_KEY:?set VIRTAX_API_KEY to your cluster key}"
if [ -d .venv ]; then . .venv/bin/activate; fi

PROOF_BENCHMARK_TRIALS="${PROOF_BENCHMARK_TRIALS:-10}"

# Three networked tier guests plus an external client (~233 s).
# Add --progress for timestamped stderr stage lines (stdout JSON unchanged).
python scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json || exit $?

# Real restored forks of the three Fleet Cut points resume and accept the next order (~97 s).
python scripts/live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json || exit $?

# Real restored fork continues the same established TCP connection (~33 s).
python scripts/live_session_continue.py --api "$VIRTAX_API" --json session-continue-live.json || exit $?

# SQLite rollback window and dual-write repair on warm forks (~113 s).
python scripts/live_rollback_orders.py --scenario examples/horizon-sqlite.json --json horizon-sqlite.json || exit $?

# Three Fleet Cut coordinator SIGKILL drills and recovery (~36 s).
python scripts/live_fleet_recovery.py --json fleet-recovery-live.json || exit $?

# Paired independent-vs-Fleet-Cut benchmark (~384 s for the default 10 trials).
python scripts/live_fleet_benchmark.py --trials "$PROOF_BENCHMARK_TRIALS" --json fleet-paired-benchmark.json || exit $?

# Guest lifecycle hooks with real commands in every audit entry (~? s).
python -m virtax_flow guest-hooks --api "$VIRTAX_API" --optional --json guest-hooks-commands.json || exit $?

# Real listening server and seeded state file across capture and fork (~? s).
python -m virtax_flow state-fidelity --workload server --json state-fidelity-server.json || exit $?

# Follow-up Fleet Cut run recording quiesce_commands_executed (~96 s).
python scripts/live_fleet_cut.py --api "$VIRTAX_API" --json fleet-cut-fenced.json || exit $?

# Uncached replay of the failing witness order; expected exit code 1 (~10 s).
rc=0
python -m virtax_flow schedules examples/schedules-lost-update.json \
  --api "$VIRTAX_API" --replay "A.read,B.read,A.commit,B.commit" \
  --json schedules-replay-fail.json || rc=$?
test "$rc" -eq 1 || exit $?

# Uncached replay of the passing neighbour order; expected exit code 0 (~10 s).
rc=0
python -m virtax_flow schedules examples/schedules-lost-update.json \
  --api "$VIRTAX_API" --replay "A.read,A.commit,B.read,B.commit" \
  --json schedules-replay-pass.json || rc=$?
test "$rc" -eq 0 || exit $?

# Capacity artifacts are intentionally not generated here: they need two
# distinct real points with equal positive shape.memory. Replace the
# placeholder point IDs in examples/capacity-fleet.json, then run manually:
#   python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API" > capacity-gate.json
# and record the two points as capacity-manifest.json. See docs/FINAL_HANDOFF.md.

echo "Wrote transaction-fleet.json fork-continue-live.json session-continue-live.json horizon-sqlite.json fleet-recovery-live.json fleet-paired-benchmark.json guest-hooks-commands.json state-fidelity-server.json fleet-cut-fenced.json schedules-replay-fail.json schedules-replay-pass.json"
