#!/usr/bin/env bash
# Capture a real terminal session to docs/demo/live-run/raw-capture.mp4.
# Run from /data/home/virtax-hackathon.
set -u

BASE=/data/home/virtax-hackathon/docs/demo/live-run
DISP=:99
RAW="$BASE/raw-capture.mp4"
LOG="$BASE/capture.log"
: > "$LOG"

cleanup() {
  if [ -n "${FFMPEG_PID:-}" ]; then kill -INT "$FFMPEG_PID" 2>/dev/null || true; wait "$FFMPEG_PID" 2>/dev/null || true; fi
  if [ -n "${TERM_PID:-}" ]; then kill "$TERM_PID" 2>/dev/null || true; wait "$TERM_PID" 2>/dev/null || true; fi
  tmux kill-session -t virtax-live 2>/dev/null || true
  if [ -n "${XVFB_PID:-}" ]; then kill "$XVFB_PID" 2>/dev/null || true; wait "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

# Clean stale processes/display.
pkill -f "Xvfb :99" 2>/dev/null || true
tmux kill-session -t virtax-live 2>/dev/null || true
sleep 0.5

Xvfb "$DISP" -screen 0 1920x1080x24 -ac &
XVFB_PID=$!
sleep 1

tmux new-session -d -s virtax-live 'bash'
tmux set-option -t virtax-live status off
xfce4-terminal --display="$DISP" --fullscreen -e 'tmux attach -t virtax-live' >/tmp/virtax-terminal.log 2>&1 &
TERM_PID=$!
sleep 4

ffmpeg -y -f x11grab -draw_mouse 0 -thread_queue_size 512 \
  -framerate 30 -video_size 1920x1080 -i "$DISP.0" \
  -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p \
  "$RAW" >/tmp/virtax-ffmpeg.log 2>&1 &
FFMPEG_PID=$!
sleep 2

send() { tmux send-keys -t virtax-live "$@"; }

send 'clear' C-m
sleep 0.5
send 'echo "VIRTAX LIVE TERMINAL RUN - REAL CLUSTER"' C-m
sleep 0.3
send 'echo "endpoint: 10.40.14.123:7400  build: 8c7846ee18fee6db  date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"' C-m
sleep 0.5
send 'echo "commands are executed live; output is not typeset or replayed."' C-m
sleep 1

send 'bash /data/home/virtax-hackathon/docs/demo/live-run/run-doctor.sh' C-m
sleep 4

send 'bash /data/home/virtax-hackathon/docs/demo/live-run/run-verify-evidence.sh' C-m
sleep 3

send 'bash /data/home/virtax-hackathon/docs/demo/live-run/run-live-transaction.sh' C-m
sleep 58

send 'bash /data/home/virtax-hackathon/docs/demo/live-run/run-live-recovery.sh' C-m
sleep 66

send 'echo "live run complete: doctor + verifier + transaction + recovery"' C-m
sleep 1
send 'echo "artifacts: /tmp/live-run-transaction.json /tmp/live-run-recovery.json"' C-m
sleep 3

# stop recording
kill -INT "$FFMPEG_PID"
wait "$FFMPEG_PID" 2>/dev/null || true
FFMPEG_PID=""
sleep 1
