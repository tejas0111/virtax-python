#!/usr/bin/env bash
set -euo pipefail
cd /data/home/virtax-hackathon
echo "=== virtax_flow doctor ($(date -u '+%Y-%m-%dT%H:%M:%SZ')) ==="
/data/tmp/opencode/boxssh 'bash -s' <<'REMOTE'
set -euo pipefail
cd "$HOME/virtax-proof"
. .venv/bin/activate
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat "$HOME/virtax-live/.virtax-state/api-key")"
python -m virtax_flow doctor
REMOTE
