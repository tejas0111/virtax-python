.PHONY: install test lint type verify check help wheel clean demo video video-legacy site FORCE

venv := .venv

install:
	python3 -m venv $(venv) && . $(venv)/bin/activate && pip install -e ".[dev]"

test: $(venv)
	. $(venv)/bin/activate && python3 -B -m pytest -q

lint:
	. $(venv)/bin/activate && ruff check src tests examples scripts guest

type:
	. $(venv)/bin/activate && mypy src/virtax_flow

check:
	bash scripts/check.sh

verify: check
	python3 -I -S scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
	python3 -I -S scripts/verify_evidence.py
	python3 -I -S scripts/verify_evidence.py --film
	python3 -I -S scripts/verify_evidence.py --concurrent

help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "Targets:"
	@echo "  help           Show this help message"
	@echo "  install        Install package in development mode with venv"
	@echo "  test           Run pytest suite (exclude broken test collections)"
	@echo "  lint           Run ruff source/code style checker"
	@echo "  type           Run mypy type checker on virtax_flow source"
	@echo "  check          Run the full check.sh gate"
	@echo "  verify         Run check gate plus all evidence verifier checks"
	@echo "  wheel          Build Python wheel into dist/"
	@echo "  demo           Run the package demo"
	@echo "  video          Render and audit the promoted 68-second launch film (Node/Chromium/FFmpeg)"
	@echo "  video-legacy   Render historical Pillow films (not the promoted launch film)"
	@echo "  site           Start local HTTP server on port 8000 from site/ directory"
	@echo "  clean          Remove temporary build artifacts (never deletes evidence directories)"

demo:
	. $(venv)/bin/activate && python3 -B examples/demo.py

video:
	bash docs/demo/launch-film/build.sh

video-legacy:
	. $(venv)/bin/activate && python scripts/make_film.py --pillow && python scripts/make_film.py --pillow --short

site:
	. $(venv)/bin/activate && python -m http.server 8000 -d site

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache dist build *.egg-info
	@echo "clean: removed temporary build outputs only; evidence directories preserved"

wheel: FORCE
	. $(venv)/bin/activate && pip wheel --no-deps -w dist ".[dev]"

FORCE:
