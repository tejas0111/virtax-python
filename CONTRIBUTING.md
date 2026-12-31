# Contributing

Built by Tejas ([@tejas0111](https://github.com/tejas0111)). Contributions are
welcome: bug reports, application-fence integrations, tests and clearer guides
are useful starting points. Check the official API contract and existing
behavior before changing a wrapper.

1. Open an issue describing the problem, expected behavior and a small reproduction.
2. `python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`
3. Add a test against the fake control plane (`virtax_flow.testing.control`).
4. Run `ruff check src tests examples scripts guest`, `mypy src/virtax_flow`
   and `pytest -q`. Run `python3 -B scripts/check_submission.py` for public-doc changes.
5. Send a pull request with the smallest change that covers it.

Keep simulations, saved evidence and fresh cluster measurements clearly labeled.
Record workload and server versions beside results; do not change recorded
evidence or its manifests to make a check pass. Contributions remain under the
project's [Apache-2.0 license](LICENSE); retain upstream attribution.

Do not commit API keys, private cluster addresses, or a `.env`. Generated stubs in
`src/virtax_flow/_pb` are rebuilt with `scripts/generate.sh`; change the protos or
that script, and commit both.
