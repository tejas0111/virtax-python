#!/usr/bin/env bash
set -euo pipefail
cd /data/home/virtax-hackathon
echo "=== verify_evidence.py ($(date -u '+%Y-%m-%dT%H:%M:%SZ')) ==="
python3 scripts/verify_evidence.py --explain
