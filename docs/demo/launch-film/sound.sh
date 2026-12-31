#!/usr/bin/env bash
# Optional regeneration of the authorized original score, including its synthesized SFX.
set -euo pipefail
cd "$(dirname "$0")"
work="${FILM_AUDIO_WORK:-/data/tmp/Codex/launch-film-audio}"
mkdir -p "$work"
node score-source.mjs | ffmpeg -nostdin -v error -f f32le -ar 48000 -ac 2 -i - -c:a pcm_f32le -y "$work/mix.wav"
ffmpeg -hide_banner -i "$work/mix.wav" -af ebur128=peak=true -f null - 2>"$work/meter.txt"
gain=$(awk '/I: .* LUFS/{n=$2} END{print -16-n}' "$work/meter.txt")
ffmpeg -nostdin -v error -i "$work/mix.wav" -af "volume=${gain}dB,alimiter=limit=0.72:attack=5:release=90:level=0:latency=1" -ar 48000 -ac 2 -c:a aac -b:a 224k -y score.m4a
