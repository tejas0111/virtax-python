# Contributing

Thanks for helping. This SDK follows the API's own words, so a change starts
with the protos, not with the wrapper.

1. Open an issue describing what the API does that the SDK does not.
2. `python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`
3. Add a test against the fake control plane (`virtax_flow.testing.control`).
4. Run `ruff check src tests`, `mypy src/virtax_flow` and `pytest`.
5. Send a pull request with the smallest change that covers it.

Do not commit API keys, cluster addresses, or a `.env`. Generated stubs in
`src/virtax_flow/_pb` are rebuilt with `scripts/generate.sh`; change the protos or
that script, and commit both.
