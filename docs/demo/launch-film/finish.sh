#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
picture="${FILM_OUT:-/data/tmp/Codex/launch-film-picture.mp4}"
out=../../../site/assets/launch-film.mp4
ffmpeg -nostdin -v warning -i "$picture" -i score.m4a -map 0:v -map 1:a -c copy -movflags +faststart -y "$out"
ffmpeg -nostdin -v error -ss 3 -i "$out" -frames:v 1 -q:v 2 -y ../../../site/assets/launch-film-poster.jpg
cp captions.vtt ../../../site/assets/launch-film.vtt
python3 audit.py
