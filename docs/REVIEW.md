# For the judges: a short path through this entry

Judging is on the technology: what an entry does with virtax, how hard the
problem is, and how well it is built. This page says where those three are,
in the order I would look.

## 1. What it is, in one paragraph

`virtax-python` (installs as `virtax_flow`) is the **workflow layer on virtax memory
points**. It installs alongside boxd's official `virtax` SDK and can drive that
client directly through `virtax_flow.adapt()`; it also ships a complete typed
control client for standalone and fake-plane use. It forks one running machine
into many futures and keeps the winner
(`speculate`), finds the exact step that broke a stateful migration by binary
searching captured memory points (`bisect`), diffs branches and promotes a
canary behind a probe (`compare`, `canary`), and gives every test a warm fork
(pytest fixtures). All of it runs in CI against a protocol-faithful fake
control plane that serves the real protos over a real gRPC socket — and is
cross-checked against the official `virtax` 0.1.19 SDK and a verifiable
204-event recorded trace.

## 2. See it and run it (two minutes, no cluster)

- Film: [72 s cut](../docs/demo/virtax-python-film-short.mp4) ·
  [125 s full cut](../docs/demo/virtax-python-film.mp4) ·
  [captions](../docs/demo/virtax-python-film.srt)
- Interactive replay: <https://tejas0111.github.io/virtax-python/replay.html>
  (`python scripts/record_trace.py --verify` re-runs the recording)

```bash
pip install -e ".[dev]"
python examples/demo.py                                 # the SDK tour
python examples/speculate.py                            # three futures, one winner
python -m virtax_flow bisect examples/bisect-scenario.json --simulate --strategy checkpointed   # first bad step in log2(N) checks
./scripts/check.sh                                      # every gate
```

## 3. The three things worth reading

| What | Where | Why it is the hard part |
| - | - | - |
| Cost-based bisect planner | `src/virtax_flow/planner.py`, `src/virtax_flow/planned.py`, `docs/BISECT.md`, `tests/test_planner.py`, `tests/test_planner_bisect.py` | Measures capture/fork/step/check costs on the target client and chooses linear, strided checkpoints or the full chain by exact expected-work simulation; CLI `--strategy auto` |
| Checkpointed bisect | `src/virtax_flow/bisect.py`, `docs/BISECT.md`, `tests/test_bisect.py` | Executes each step once, holds memory-included points, binary-searches warm forks: 8 step executions + 6 checks (incl. confirmation) vs 36 for prefix replay. Provenance labels, exact work accounting, sync/async, CLI. |
| Event-driven waits & typed failures | `src/virtax_flow/client.py` (`until`, `watch`), `src/virtax_flow/_events.py`, `src/virtax_flow/errors.py` | The event stream must open before the call, resume from the last event when it ends, and a gRPC iterator cannot be abandoned on a deadline (a daemon follower thread does it). `google.rpc.Status` `Any` details become typed failures with fields. |
| Official-SDK adapter | `src/virtax_flow/compat.py`, `tests/test_compat.py` | `adapt(official)` runs `bisect`, `explore`, `compare`, `canary` and `Lineage` on boxd's official `virtax.Client` in the same virtualenv; official interop exposed and fixed a point/disk-hold cleanup bug |
| Provenance, the fake + independent oracle | `src/virtax_flow/testing/fake.py`, `scripts/differential.py`, `src/virtax_flow/lineage.py`, `scripts/record_trace.py` | 21 real generated servicers on a real socket, with an event log, scheduled phases, called-off operations, stateful guest models and API failure details; 27/27 semantic checks agree with boxd's official `virtax` 0.1.19 SDK, and the check caught a real bidi-stream metadata defect. |

Then `src/virtax_flow/speculate.py`, `src/virtax_flow/promote.py`, `src/virtax_flow/compare.py`,
and `docs/API_COVERAGE.md` (what each namespace covers, and what is honestly
not covered).

## 4. How the claims are checked

Every sentence in the README that a judge might doubt points at a test:
[the claim-to-test map](../README.md#every-claim-has-a-test). The suite is
hermetic: 474 tests pass with no server, root or KVM; the trace verifier and
film checks are part of `./scripts/check.sh`.

## 5. What is not claimed

- No run on a real virtax cluster is claimed: this build environment has no
  `/dev/kvm` (nor does Google Colab; see `docs/COLAB_KVM.md`).
  `.github/workflows/live.yml` defaults to `mode=remote` against a cluster you
  own with `VIRTAX_API` / `VIRTAX_API_KEY` secrets (no KVM needed), or
  `mode=install` provisions a real virtax 0.1.19 cluster on demand on a
  KVM-capable runner (set the `runner` input; standard `ubuntu-24.04` usually
  lacks writable `/dev/kvm`), uploading conformance, benchmark, differential,
  bisect, state-fidelity and lineage JSON. It has **0 runs** so far; see
  `docs/RUNNING_ON_A_CLUSTER.md`.
- The site is published at <https://tejas0111.github.io/virtax-python/>; it is
  static, so the local copy in `site/` is the same.
- The fake models the API's behaviour, not a cluster's performance. No KVM
  timings appear in the film or replay.

## 6. What is new

Everything in the repository was written during the hackathon; the virtax
protos are vendored third-party files (with three documented name fixes).
