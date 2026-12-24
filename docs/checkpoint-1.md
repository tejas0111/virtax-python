# Checkpoint 1 (at the ~50-cycle mark, written late at cycle 62)

## The entry, in one paragraph

`virtax-python`: the Python SDK for the virtax control API (sync and async,
every service group), a protocol-faithful fake control plane for tests, a
warm-VM pytest kit (one golden machine per session, a fork per test), and
`virtax_flow.speculate`, which forks one running machine into many futures and
keeps the winner. Plus `python -m virtax_flow doctor`, interceptors, typed errors,
retries and leader fallback.

## What is verified

- `./scripts/check.sh`: ruff, mypy, the suite (189 passed, 1 skipped), the
  no-cluster demo, the site's local links and the secret scan - ALL CHECKS
  PASSED at `d4b5bcf`.
- 90% line coverage of the hand-written client; models at 100%.
- Docs' and site's code samples are executed by the suite.
- The sdist and wheel build; the wheel installs and runs.

## What is not verified (and cannot be here)

- A run on a real virtax cluster: this sandbox has no `/dev/kvm`.
- A public repo or deployed site: no `GITHUB_TOKEN`, no public address.

## Scorecard

9.0 / 9.0 / 8.3 (sponsor engineer / senior developer / product person).
The only sub-9 is difficulty for the product persona: "I cannot watch a real
VM boot here."

## Next targets

1. Fresh judge subagents (no prior context) and act on their worst flaws.
2. Keep the fake's rules at parity with the API's documented rules.
3. Polish the demo and the write-up; the submission itself is the user's.
