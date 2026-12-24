.PHONY: install test lint type check demo video site clean

install:
	python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"

test:
	. .venv/bin/activate && pytest -q

lint:
	. .venv/bin/activate && ruff check src tests

type:
	. .venv/bin/activate && mypy src/virtax_flow

check: lint type test

demo:
	. .venv/bin/activate && python examples/demo.py

video:
	. .venv/bin/activate && python scripts/make_film.py --pillow && python scripts/make_film.py --pillow --short

site:
	. .venv/bin/activate && python -m http.server 8000 -d site

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache dist build *.egg-info
