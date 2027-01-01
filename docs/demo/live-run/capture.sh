#!/usr/bin/env bash
# Capture a real terminal session to docs/demo/live-run/raw-capture.mp4.
# Generated raw video is ignored by git; the historical capture is not retained.
# Run from /data/home/virtax-hackathon.
set -euo pipefail

BASE=/data/home/virtax-hackathon/docs/demo/live-run
DISP=:99
RAW="$BASE/raw-capture.mp4"
LOG="$BASE/capture.log"
mkdir -p "$BASE"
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

# The sequence stops on its first failed command. Keep the failure in frame.
status=$(mktemp -d)
trap 'rm -rf "$status"; cleanup' EXIT
tmux send-keys -t virtax-live "clear; bash '$BASE/sequence.sh'; rc=\$?; echo Exit: \$rc; echo \$rc > '$status/code'; tmux wait-for -S vf-done-$$" C-m
timeout 600 tmux wait-for vf-done-$$
sleep 3
exit "$(cat "$status/code")"
