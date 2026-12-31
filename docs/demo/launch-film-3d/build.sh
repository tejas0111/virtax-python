#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source workdir.sh
(cd ../../.. && python3 -B scripts/verify_evidence.py --concurrent --explain) | diff -u verified.txt -
export FILM_WORK="$work"
if (($#)); then exec node render.mjs "$@"; fi
node render.mjs
ffmpeg -nostdin -loglevel error -framerate 60 -i "$work/%04d.png" -i score.m4a -map 0:v -map 1:a -vf 'scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p' -colorspace bt709 -color_trc bt709 -color_primaries bt709 -color_range tv -c:v libx264 -preset veryfast -crf 18 -threads 4 -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0 -c:a copy -frames:v 4080 -movflags +faststart -y "$work/launch-film-3d.mp4"
[ "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$work/launch-film-3d.mp4")" = 4080 ]
rm -f launch-film-3d.mp4
cp "$work/launch-film-3d.mp4" .
ffmpeg -v error -ss 44 -i launch-film-3d.mp4 -frames:v 1 -q:v 2 -y launch-film-3d-poster.jpg
cp launch-film-3d{.mp4,-poster.jpg} ../../../site/assets/
cp captions.vtt ../../../site/assets/launch-film-3d.vtt
