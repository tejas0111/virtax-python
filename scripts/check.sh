#!/usr/bin/env bash
# Every gate the submission claims, in one command.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv ]; then . .venv/bin/activate; fi
unset VIRTAX_API VIRTAX_API_KEY VIRTAX_CA

echo "== ruff =="
ruff check src tests examples scripts guest

echo "== mypy =="
mypy src/virtax_flow

echo "== tests =="
pytest -q

if [ "${1:-}" = "--coverage" ]; then
  echo "== coverage =="
  # `coverage run` starts measuring before pytest imports the package's own
  # plugin; pytest-cov would start after it and hide module-level lines. The
  # whole suite runs. The vendored stubs are omitted in pyproject.toml.
  coverage erase
  coverage run -m pytest -q
  coverage report --include='src/virtax_flow/*'
fi

echo "== the demo runs with no cluster =="
python examples/demo.py > /dev/null
echo "== differential conformance against the official SDK =="
if [ -n "${VIRTAX_OFFICIAL_PATH:-}" ]; then
  python scripts/differential.py --official "$VIRTAX_OFFICIAL_PATH"
else
  # Downloads the official wheel from PyPI and isolates both SDKs in
  # subprocesses. Set VIRTAX_OFFICIAL_SKIP=1 only for offline runs.
  if [ "${VIRTAX_OFFICIAL_SKIP:-}" = "1" ]; then
    echo "  skipped (VIRTAX_OFFICIAL_SKIP=1)"
  else
    python scripts/differential.py
  fi
fi

echo "== protobuf descriptor parity with the official SDK =="
python scripts/check_proto_parity.py

echo "== the recorded trace is reproducible =="
python scripts/record_trace.py --verify > /dev/null

echo "== the site's scripts and media =="
if command -v node >/dev/null; then
  node --check site/main.js
  node --check site/replay.js
fi
if command -v ffprobe >/dev/null; then
  python - <<'PY'
import json, subprocess, sys
from pathlib import Path
for name in ("virtax-python-film.mp4", "virtax-python-film-short.mp4"):
    path = Path("docs/demo") / name
    if not path.exists():
        print("MISSING", path); sys.exit(1)
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name",
         "-of", "json", str(path)], capture_output=True, text=True, check=True,
    ).stdout)
    duration = float(info["format"]["duration"])
    codecs = {s["codec_type"]: s["codec_name"] for s in info["streams"]}
    assert codecs.get("video") == "h264" and codecs.get("audio") == "aac", (name, codecs)
    assert 0 < duration <= 180, (name, duration)
    print(f"{name}: {duration:.1f}s, h264+aac")
    caption = path.with_suffix(".srt")
    assert caption.exists() and caption.stat().st_size > 100, caption
PY
else
  echo "ffprobe not available; media check skipped"
fi

echo "== the site's local links =="
python - <<'PY'
import re, pathlib, sys
bad = 0
for page in pathlib.Path("site").glob("*.html"):
    for href in re.findall(r'(?:href|src)="([^"]+)"', page.read_text()):
        if href.startswith(("http://", "https://", "#")):
            continue
        if not (page.parent / href.split("#")[0]).resolve().exists():
            print("MISSING", page.name, href)
            bad += 1
if bad:
    sys.exit(1)
print("0 broken local links")
PY

echo "== transcript-corruption scan =="
if grep -rInE '<\|(end|start)\|>|<rfl:' --exclude-dir=.venv --exclude-dir=.git --exclude=check.sh --exclude=PROGRESS.md .; then
  echo "CORRUPTED TRANSCRIPT TEXT WAS FOUND"; exit 1
else
  echo "no corrupted transcript text"
fi

echo "== secret scan =="
secret_hits=$(grep -rIlE "(ghp_|github_pat_|sk-[A-Za-z0-9]{20,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})" \
    --exclude-dir=.venv --exclude-dir=vendor --exclude-dir=.git --exclude-dir=_pb --exclude=check.sh . || true)
if [ -n "$secret_hits" ]; then
  # Print file names only; never echo a matching line into CI logs.
  printf '%s\n' "$secret_hits"
  echo "A SECRET-LIKE STRING WAS FOUND"; exit 1
else
  echo "no secrets found"
fi

echo "ALL CHECKS PASSED"
