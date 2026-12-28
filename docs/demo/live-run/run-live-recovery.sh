#!/usr/bin/env bash
set -euo pipefail
cd /data/home/virtax-hackathon
echo "=== live_fleet_recovery.py ($(date -u '+%Y-%m-%dT%H:%M:%SZ')) ==="
set +e
/data/tmp/opencode/boxssh 'bash -s' <<'REMOTE'
set -euo pipefail
cd "$HOME/virtax-proof"
. .venv/bin/activate
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat "$HOME/virtax-live/.virtax-state/api-key")"
python scripts/live_fleet_recovery.py --json /tmp/live-run-recovery.json --timeout 60
REMOTE
RC=$?
set -e
if [ "$RC" -ne 0 ]; then
  echo "FAILED: remote recovery drill exited with code $RC" >&2
  exit "$RC"
fi
