#!/usr/bin/env bash
# Every gate the submission claims, in one command.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv ]; then . .venv/bin/activate; fi

echo "== ruff =="
ruff check src tests

echo "== mypy =="
mypy src/virtax

echo "== tests =="
pytest -q

if [ "${1:-}" = "--coverage" ]; then
  echo "== coverage =="
  # The plugin's import at startup hides module-level lines, so it is disabled
  # here; its own tests are skipped for the same reason. The vendored stubs are
  # excluded in pyproject.toml.
  coverage erase
  pytest -q -p no:virtax --ignore=tests/test_pytest_plugin.py \
    --cov=virtax --cov-report=term
fi

echo "== the demo runs with no cluster =="
python examples/demo.py > /dev/null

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
