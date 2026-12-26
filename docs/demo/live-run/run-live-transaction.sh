#!/usr/bin/env bash
set -euo pipefail
cd /data/home/virtax-hackathon
echo "=== live_transaction.py ($(date -u '+%Y-%m-%dT%H:%M:%SZ')) ==="
/data/tmp/opencode/boxssh 'bash -s' <<'REMOTE'
set -euo pipefail
cd "$HOME/virtax-proof"
. .venv/bin/activate
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat "$HOME/virtax-live/.virtax-state/api-key")"
python scripts/live_transaction.py --api "$VIRTAX_API" --json /tmp/live-run-transaction.json
REMOTE
