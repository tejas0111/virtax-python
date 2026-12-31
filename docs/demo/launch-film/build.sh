#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export FILM_DEPS="${FILM_DEPS:-/data/tmp/Codex/editorial-film-deps}"
export FILM_OUT="${FILM_OUT:-/data/tmp/Codex/launch-film-picture.mp4}"
# npm install --prefix "$FILM_DEPS" --no-audit --no-fund puppeteer-core@24.37.2
# Optional fresh captures: node capture.mjs (the delivered PNGs pin the captured UI).
node render.mjs
bash finish.sh
