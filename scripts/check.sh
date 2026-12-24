#!/usr/bin/env bash
# Every gate the submission claims, in one command.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv ]; then . .venv/bin/activate; fi

echo "== ruff =="
ruff check src tests examples

echo "== mypy =="
mypy src/virtax

echo "== tests =="
pytest -q

if [ "${1:-}" = "--coverage" ]; then
  echo "== coverage =="
  # `coverage run` starts measuring before pytest imports the package's own
  # plugin; pytest-cov would start after it and hide module-level lines. The
  # whole suite runs. The vendored stubs are omitted in pyproject.toml.
  coverage erase
  coverage run -m pytest -q
  coverage report --include='src/virtax/*'
fi

echo "== the demo runs with no cluster =="
python examples/demo.py > /dev/null
if [ -n "${VIRTAX_OFFICIAL_PATH:-}" ]; then
  echo "== differential conformance against the official SDK =="
  python scripts/differential.py --official "$VIRTAX_OFFICIAL_PATH"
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

echo "== secret scan =="
if grep -rInE "(ghp_|github_pat_|sk-[A-Za-z0-9]{20,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})" \
    --exclude-dir=.venv --exclude-dir=vendor --exclude-dir=.git --exclude-dir=_pb --exclude=check.sh .; then
  echo "A SECRET-LIKE STRING WAS FOUND"; exit 1
else
  echo "no secrets found"
fi

echo "ALL CHECKS PASSED"
