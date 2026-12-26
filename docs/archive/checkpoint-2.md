# Checkpoint 2 (cycle 100)

The second 50-cycle checkpoint of `virtax-python`, the Python SDK for the
virtax control API. It is written at the cycle-100 mark, as the grind rules
ask; the work continues after it.

## What the project is

A production-shaped Python client for the virtax control API, sync and async,
with three things around it:

- `virtax_flow.testing`: a fake control plane that serves the real generated
  servicers over a real gRPC socket, plus pytest fixtures for a warm fork per
  test.
- `virtax_flow.speculate`: fork one running machine into many futures, run a plan
  in each, and keep the winner.
- `docs/`, `site/` and `docs/demo/`: the written path, the static site and the
  narrated demo.

## State at cycle 100

- **Gate**: `./scripts/check.sh` passes: ruff, mypy, pytest, the demo, the
  site's local links and a secret scan.
- **Tests**: 259 passed, 1 skipped. The skip is `tests/test_cluster.py`, the
  smoke test that needs `VIRTAX_API` and a real cluster.
- **API**: protos from `virtax@0.1.16`, checked against `0.1.18` with no schema
  change. Every control service the SDK binds has a fake path; the async
  surface now includes the long-tail streams, file operations, `moving`,
  `image.efi` and the guest/host service catalogs.
- **Last blind judge round**: three fresh subagents scored (what it does with
  virtax / difficulty / built) 9/9/9, 9/9/8 and 8/8/8. Average 8.6. Each ranked
  it first, but the visible field was only this entry.

## What changed since checkpoint 1

- The async client reached parity with the sync one for the core, the long
  tail, the newest control groups, the production options (retry, leader
  fallback, config, user-agent, channel options, interceptors) and the
  remaining file and stream methods.
- The fake was extended and corrected against the API's own words: placement,
  ranges and taps, certificates and issuers, disk ownership, fork nets,
  called-off operations, permanent failures, service catalogs and event
  streams.
- The waits were hardened: a stream error is not a caller deadline, a late
  stream start cannot lose an event, sync and async both reopen, and a stale
  called-off no longer aborts an unrelated wait.
- The speculative engine was fixed where tests could prove it: timeouts reach
  the command, points and branches are cleaned up, cancellation cannot leave a
  late process running, and a cancelled plan no longer aborts its siblings.
- Documentation and verification grew: executed README and tutorial blocks,
  the per-method coverage table, ADRs, a cluster run guide, `scripts/check.sh`
  and an 86-second narrated demo.

## Remaining weaknesses

The same three structural objections recur in the judge reports:

1. **No real-cluster evidence.** The environment has no `/dev/kvm`, so the one
   test that would touch virtax itself is skipped.
2. **Sync and async are parallel implementations.** They can drift; the watch
   race was one such drift and is fixed, but the shape remains.
3. **The fake is the only oracle.** It is written from the same protos and
   docs as the client, so a shared misreading would stay invisible.

The submission also still needs what this environment cannot provide: a public
repository URL, a public site address, a real-cluster run and the final
hand-in. No `STOP` file exists and the deadline has not passed.

## Evidence

```text
./scripts/check.sh    -> ALL CHECKS PASSED
pytest                -> 259 passed, 1 skipped
ruff check .          -> All checks passed
mypy src/virtax       -> Success: no issues found in 97 source files
```
