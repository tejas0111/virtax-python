#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")"
source workdir.sh
node score.mjs | ffmpeg -v error -f f32le -ar 48000 -ac 2 -i - -c:a pcm_f32le -y "$work"/mix.wav
ffmpeg -hide_banner -i "$work"/mix.wav -af ebur128=peak=true -f null - 2>"$work"/meter
GAIN=$(awk '/I: .* LUFS/{n=$2} END{print -16-n}' "$work"/meter)
ffmpeg -v error -i "$work"/mix.wav -af "volume=${GAIN}dB,alimiter=limit=0.72:attack=5:release=90:level=0:latency=1" -ar 48000 -c:a aac -b:a 224k -y score.m4a
ffmpeg -hide_banner -i score.m4a -af ebur128=peak=true -f null - 2>&1 | tail -13
