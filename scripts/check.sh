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

echo "== offline evidence and live-film manifest verification =="
python -B scripts/verify_evidence.py
python -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125
python -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-31-0127
python -B scripts/verify_evidence.py --concurrent
python -B scripts/verify_evidence.py --film

echo "== the site's scripts and media =="
if command -v node >/dev/null; then
  node --check site/main.js
  node --check site/replay.js
  node --check site/fleet.js
  node --check site/proof-lab.js
fi
if command -v ffprobe >/dev/null; then
  python - <<'PY'
import hashlib
import json
import subprocess
from pathlib import Path

def same_bytes(source, target):
    assert target.is_file(), f"MISSING {target}"
    assert hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(target.read_bytes()).digest(), (
        f"docs/site copies differ: {source}, {target}"
    )

for folder, name, caption_name, site_caption in (
    ("live-fleet-0125", "live-fleet-0125", "captions.vtt", "live-fleet-0125.vtt"),
    ("launch-film", "launch-film", "captions.vtt", "launch-film.vtt"),
):
    directory = Path("docs/demo") / folder
    path = (Path("site/assets") if name == "launch-film" else directory) / f"{name}.mp4"
    assert path.is_file(), f"MISSING {path}"
    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate",
         "-of", "json", str(path)], capture_output=True, text=True, check=True,
    ).stdout)
    duration = float(info["format"]["duration"])
    codecs = {s["codec_type"]: s["codec_name"] for s in info["streams"]}
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert codecs.get("video") == "h264" and codecs.get("audio") == "aac", (name, codecs)
    assert (video["width"], video["height"]) == (1920, 1080), (name, video)
    assert 0 < duration <= 180, (name, duration)
    if name == "launch-film":
        audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
        assert video["r_frame_rate"] == "60/1" and abs(duration - 68) < 0.1, info
        assert audio["sample_rate"] == "48000", audio
    print(f"{name}: {duration:.1f}s, h264+aac")
    caption = directory / caption_name
    assert caption.is_file() and caption.stat().st_size > 100, caption
    assert caption.read_text().startswith("WEBVTT") and " --> " in caption.read_text(), caption
    same_bytes(path, Path("site/assets") / path.name)
    same_bytes(caption, Path("site/assets") / site_caption)
    report = directory / "REPORT.md"
    assert report.is_file() and report.stat().st_size > 100, report

live = Path("docs/demo/live-fleet-0125")
for name in ("captions.srt", "transcript.txt", "MANIFEST.json"):
    assert (live / name).is_file() and (live / name).stat().st_size > 100, name
poster = Path("site/assets/launch-film-poster.jpg")
assert poster.is_file() and poster.stat().st_size > 1000, poster
finished = Path("docs/demo/launch-film/verified.txt")
if finished.is_file():
    for asset in (Path("site/assets/launch-film.mp4"), poster,
                  Path("site/assets/launch-film.vtt")):
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()
        assert f"{digest}  {asset}" in finished.read_text(), f"finished-file hash differs: {asset}"
retired = "launch-film" + "-3d"
assert not (Path("docs/demo") / retired).exists(), "retired film source remains"
assert not list(Path("site/assets").glob(f"{retired}*")), "retired film delivery remains"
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
if grep -rInE '<\|(end|start)\|>|<rfl:' --exclude-dir=.venv --exclude-dir=.git --exclude=check.sh --exclude=PROGRESS.md --exclude='.gate*.log' .; then
  echo "CORRUPTED TRANSCRIPT TEXT WAS FOUND"; exit 1
else
  echo "no corrupted transcript text"
fi

echo "== secret scan =="
# Match credential-shaped values, not bare prefixes in scanner documentation.
# Tool caches and ignored priv/ research can contain third-party examples.
# All normal source (including tests and untracked public files) is scanned.
secret_hits=$(grep -rIlE "(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})" \
    --exclude-dir=.venv --exclude-dir=vendor --exclude-dir=.git --exclude-dir=_pb --exclude-dir=priv \
    --exclude-dir=.pytest_cache --exclude-dir=.hypothesis --exclude-dir=.ruff_cache \
    --exclude-dir=.mypy_cache --exclude-dir=__pycache__ --exclude=check.sh --exclude='.gate*.log' . || true)
if [ -n "$secret_hits" ]; then
  # Print file names only; never echo a matching line into CI logs.
  printf '%s\n' "$secret_hits"
  echo "A SECRET-LIKE STRING WAS FOUND"; exit 1
else
  echo "no secrets found"
fi

echo "ALL CHECKS PASSED"
