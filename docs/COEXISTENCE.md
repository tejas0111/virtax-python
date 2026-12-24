# Coexistence with the official `virtax` SDK

The official `virtax` Python SDK (0.1.19 on PyPI) installs the import name
`virtax`. This entry also installs `import virtax` for its protocol-level
client and workflow layer (`virtax.bisect`, `virtax.speculate`, `virtax.lineage`,
`virtax.testing`). **The two distributions cannot be installed into the same
Python environment** — whichever is installed last owns `virtax/__init__.py`.

This is a known packaging limitation of the entry, not a hidden one.

## How to use both today

1. Keep this entry in its own virtualenv:
   `python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`
2. Put the official SDK in a separate virtualenv when comparing behaviour.
   `scripts/differential.py` does this automatically: it downloads the official
   wheel into an isolated directory and runs both SDKs in separate subprocesses
   against the same fake control plane, comparing 17 semantic observations.
3. Against a real cluster, either SDK can be used on its own; this entry's
   `python -m virtax conformance --json report.json`, `bisect`, and `lineage`
   commands work with `VIRTAX_API` / `VIRTAX_API_KEY` from either an ingress
   endpoint or a bare control-node address.

## Why the import name was kept

The vendored protos and generated stubs live under `virtax._pb`, and the
pytest plugin (`pytest11` entry point) imports `virtax.testing.pytest_plugin`.
Keeping `import virtax` lets a test that uses this entry read exactly like a
test that uses the sponsor's SDK, and lets the differential script swap one
for the other without changing the scenario source.

## The clean long-term fix

Rename this distribution's import package to a non-colliding name such as
`virtax_flow` (distribution `virtax-flow`) and publish it alongside the
official `virtax` client, with a thin adapter for that client's namespaces.
That would turn "an alternative SDK plus workflow layer" into "a workflow
library that installs next to the official SDK". It is intentionally not
faked here: `import virtax` in this repo resolves to this entry, and the
README and SUBMISSION drafts state that plainly.
