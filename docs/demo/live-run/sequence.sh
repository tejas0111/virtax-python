#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo 'VIRTAX LIVE TERMINAL RUN — cluster identity from doctor'
bash run-doctor.sh
echo 'Offline verification of saved evidence (separate runs)'
bash run-verify-evidence.sh
echo 'Live single-guest transaction, then coordinator recovery'
bash run-live-transaction.sh
bash run-live-recovery.sh
echo 'Remote artifacts: /tmp/live-run-transaction.json /tmp/live-run-recovery.json'
