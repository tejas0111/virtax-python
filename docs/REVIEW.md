# For the judges: a short path through this entry

> **Run scope:** this page describes the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The latest **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`) has updated numbers and a 24-JSON bundle including rules-13 capacity artifacts (see [README](../README.md)).

## 1. Check two real restores before watching the demos

All measured numbers with sources and reproduce commands are collected in [BENCHMARKS.md](BENCHMARKS.md).

1. [Fleet Cut](TRANSACTION.md): three networked guests on one worker, with a fourth
   client outside the cut. Back-to-back independent points (~4.1 s apart)
   restored **5 / 25 / 45** and lost 110 of 111 capture-window orders from the
   earliest tier; a separate spaced run missed 1,146 (2,314 / 2,885 / 3,464).
   Fresh services rejected order 6 without writing. Fleet Cut restored
   **4,663** on every tier, covering all 4,649 pre-cut acknowledgments, and a
   fresh stack persisted 4,664 on all tiers. Real restored forks resumed their
   stopped processes and accepted order 210 over TCP equally
   ([evidence](../evidence/cluster-2026-12-26/fork-continue-live.json)), and a
   real fork resumed the same established TCP connection on port 53518
   (contiguous acks 183 → 203, no errors, equal ledgers;
   [evidence](../evidence/cluster-2026-12-26/session-continue-live.json)).
2. [SQLite rollback](HORIZON.md): the old reader missed acknowledged `order-42`
   only at boundary 2. Backfill hid the problem at 3. Dual-write passed every
   boundary. Eight warm forks retained the parent SQLite session marker.
3. **[Coordinator recovery](FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, recovery took 86, 315 and 884 ms respectively. All three replays succeeded; each recovery pass certifies its `point_set` (present/owned/cut-labeled).
4. **[Paired benchmark](FLEET_CUT.md#paired-live-benchmark).** Both strategies submitted captures back-to-back. At first read after restore, independent epochs diverged in 5/10 pairs; Fleet Cut epochs matched in 10/10. The median combined time rose from 3.200 to 4.784 s in this small, fixed-order sample.
5. Capacity gate one command (no manifest editing): `python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json` — discovers ready same-memory points and emits the `advice` block; or use `--points` / an existing manifest. See [CAPACITY.md](CAPACITY.md).
6. From the repo root, run `python scripts/verify_evidence.py` without credentials
   or dependencies. Expect `PASS: 24 JSON files passed, build 8c7846ee18fee6db`.
   [Coverage](../evidence/README.md) · [Tamper tests](../tests/test_verify_evidence.py).

## 2. See it and run it (offline)

- **[Watch the live-run film](demo/live-fleet-0125/live-fleet-0125.mp4)** — 1:49 **actual screen recording** of one live Fleet Cut run on the real 29 Dec 2026 virtax 0.1.25 (rules 13) cluster (run JSON: 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). 1080p H.264 + AAC neural narration, captions. [Transcript](demo/live-fleet-0125/transcript.txt) · [Run JSON](demo/live-fleet-0125/live-transaction-fleet.json) · [Notes and provenance](demo/live-fleet-0125/REPORT.md). Companion [87 s summary film](demo/winning-proof-0125.mp4) ([notes](demo/winning-proof-0125/REPORT.md)) is a motion reconstruction of the checked 28 Dec bundle. Earlier [26 Dec 2026 0.1.21 (rules 10) film](demo/winning-proof.mp4) ([notes](demo/winning-proof/REPORT.md)) kept for comparison. Site copy `site/assets/live-fleet-0125.mp4`; `site/` needs pushing before the public site URL works.
- **[Live terminal run](demo/live-run.mp4)** — archive only: single-guest transaction passed, recovery failed (`wrong-phase` at 01:43). The successful SIGKILL drills are a separate run.
- [158 s terminal replay](demo/real-cluster-proof.mp4): typeset real output.
- Fake-plane films: [58 s cut](../docs/demo/virtax-python-film-short.mp4) ·
  [89 s full cut](../docs/demo/virtax-python-film.mp4) ·
  [captions](../docs/demo/virtax-python-film.srt)
- Interactive replay: <https://tejas0111.github.io/virtax-python/replay.html>
  (`python scripts/record_trace.py --verify` re-runs the recording)
- Fleet Cut step-through: <https://tejas0111.github.io/virtax-python/fleet.html>
  (`python scripts/record_fleet_demo.py --verify` re-runs the recording)

```bash
pip install -e ".[dev]"
python examples/demo.py                                 # the SDK tour
python examples/speculate.py                            # three futures, one winner
python -m virtax_flow bisect examples/bisect-scenario.json --simulate --strategy checkpointed   # first bad step in log2(N) checks
python -m virtax_flow bisect examples/bisect-scenario.json --simulate  # CLI default: auto
python -m virtax_flow schedules examples/schedules-lost-update.json --simulate  # expected exit 1
python -m virtax_flow horizon examples/horizon-rollback.json --simulate         # expected exit 1
python examples/fleet_cut.py                            # fleet cut: consistent 3,3,3; independent torn 1,2,3
python scripts/fence_workload_demo.py                   # real Linux writers fenced by SIGSTOP/CONT
python examples/transaction_fleet.py                    # real TCP web/db/cache accepted-order demo
./scripts/check.sh                                      # every gate
```

Schedules and Horizon deliberately expose violations on the fake plane. For
capture evidence, follow [state fidelity](GUEST_STATE.md) from the observer
to the diff, then check the [guest service](GUEST_SERVICE.md) hook log.

For the [capacity gate](CAPACITY.md), start with the [fleet manifest](../examples/capacity-fleet.json).
Then read `test_reads_canonical_order_and_joint_loss` in `tests/test_capacity_gate.py`:
the baseline fits, but losing a worker exposes a shared warm bottleneck even
though the pool still fits. This is a local fixture, not a cluster measurement.

## 3. What to read and how to check it

| What | Where | Why it is the hard part |
| - | - | - |
| Cost-based bisect planner | `src/virtax_flow/planner.py`, `src/virtax_flow/planned.py`, [bisect guide](BISECT.md), `tests/test_planner.py`, `tests/test_planner_bisect.py` | CLI `auto` compares segmented and checkpointed plans using measured costs. Fresh forks isolate destructive probes. One simulated run chose `[0, 4, 8]` (6 checks, 3 points); timings and boundaries vary. A one-point budget requires `--strategy linear` or Python `strategy="auto", allow_in_place=True` for idempotent checks. |
| Checkpointed bisect | `src/virtax_flow/bisect.py`, `docs/BISECT.md`, `tests/test_bisect.py`, `tests/test_lineage.py` | Binary search on warm forks: 8 initial step executions + 1 confirmation execution, 6 checks, 9 points vs 36 executions for prefix replay. |
| [Schedule Explorer](SCHEDULES.md) | `tests/test_schedules.py` | In the lost-update demo, 2 schedules pass and 4 fail. Replay the witness and compare the adjacent swap. |
| [Rollback Horizon](HORIZON.md) | `tests/test_horizon.py`, `tests/test_rollback_orders.py` | The old reader fails at boundary 2 and recovers at 3 while the new reader passes throughout. |
| [Fleet Cut](FLEET_CUT.md) | `tests/test_fleet_cut.py`, `tests/test_fleet_recovery.py`, `tests/test_fleet_workload.py`, `tests/test_guest_service.py` | Quiesce/Resume barrier with idempotent cuts, conflict detection, strict readiness, resume-on-failure and owned-point rollback; simulated independent captures restore 1,2,3 vs 3,3,3. Durable journal/`--recover` reconciles crashes without releasing another cut; the workload proof stops a real writer and checks restored epochs; a continuous-traffic real TCP three-tier order demo shows acknowledged orders lost after independent captures and preserved by Fleet Cut's admission fence (busy refusals + drained in-flight work), and fresh processes restarted from restored ledgers accept the next order only after the coordinated cut. |
| [Guest service](GUEST_SERVICE.md) | `tests/test_guest_service.py`, `tests/test_guest_hooks.py` | Local Unix-socket gRPC verifies the protocol; fake lifecycle dispatch checks hook ordering and fork state. |
| [Memory-only failure](LIVE_STATE.md) | `examples/memory_live_state.py`, `tests/test_memory_live_state.py` | On the fake plane, step 3 kills a worker while the listener and file hashes stay unchanged. |
| [N-1 warm-fleet capacity gate](CAPACITY.md) | `tests/test_capacity_gate.py`, `tests/test_capacity_flow.py` | Check strict parsing, pin and ARM eligibility, the incomplete-capacity veto and the exhaustive placement oracle. See the [claim-to-test map](../README.md#every-claim-has-a-test). |
| [State fidelity](GUEST_STATE.md) | `tests/test_state.py` | Compare processes, listening sockets, file hashes and memory across a capture and fork. Real fidelity requires cluster measurements. |
| Event-driven waits & typed failures | `src/virtax_flow/client.py` (`until`, `watch`), `src/virtax_flow/_events.py`, `src/virtax_flow/errors.py` | The event stream must open before the call, resume from the last event when it ends, and a gRPC iterator cannot be abandoned on a deadline (a daemon follower thread does it). `google.rpc.Status` `Any` details become typed failures with fields. |
| Official-SDK adapter | `src/virtax_flow/compat.py`, `tests/test_compat.py` | `adapt(official)` runs `bisect`, `explore`, `compare`, `canary` and `Lineage` on boxd's official `virtax.Client` in the same virtualenv; official interop exposed and fixed a point/disk-hold cleanup bug |
| Provenance, the fake + independent oracle | `src/virtax_flow/testing/fake.py`, `scripts/differential.py`, `src/virtax_flow/lineage.py`, `scripts/record_trace.py` | 21 real generated servicers on a real socket, with an event log, scheduled phases, called-off operations, stateful guest models and API failure details; 27/27 semantic checks agree with boxd's official `virtax` 0.1.23 and 0.1.25 SDKs, and the check caught a real bidi-stream metadata defect. |

Then `src/virtax_flow/speculate.py`, `src/virtax_flow/promote.py`, `src/virtax_flow/compare.py`,
and `docs/API_COVERAGE.md` (what each namespace covers, and what is honestly
not covered).

## 4. How the claims are checked

Every sentence in the README that a judge might doubt points at a test:
[the claim-to-test map](../README.md#every-claim-has-a-test). The suite is
hermetic: 1295 passed, 2 skipped, 1 xfailed without a cluster, root or KVM. See
`tests/test_cli.py` for explicit simulation and target selection. The trace verifier and
film checks are part of `./scripts/check.sh`, which unsets `VIRTAX_API`,
`VIRTAX_API_KEY` and `VIRTAX_CA` for hermetic runs.

## 5. What is not claimed

- **A real-cluster proof completed on 26 Dec 2026** on a single-node virtax
  0.1.21 cluster (build `8c7846ee18fee6db`, rules 10, 2 members, 1 worker):
  ten core JSON reports plus `transaction-fleet.json`, `horizon-sqlite.json`, `transaction-live.json`, `state-fidelity-server.json`,
  `guest-hooks-commands.json`, `fleet-paired-benchmark.json`, `fleet-recovery-live.json`, capacity and schedule-replay extras are in
  `evidence/cluster-2026-12-26/`, summarized in `evidence/README.md`.
  `.github/workflows/live.yml` and `scripts/prove-live.sh` reproduce the core proof and both transaction runs
  on another cluster (`mode=remote` with `VIRTAX_API` / `VIRTAX_API_KEY`, or
  `mode=install` on a KVM-capable runner with kernel 6.17+). Multi-worker
  capacity failover and live TCP session restoration were not exercised; the 58 s /
  89 s films, 204-event replay and local TCP transaction demo are fake-plane
  overviews, and the 158 s terminal replay is a labelled typeset replay of
  captured real output.
- `live.yml` and `scripts/prove-live.sh` require exit 1 for both deliberate
  failures and validate the [schedule witness](SCHEDULES.md#live-proof) and
  [rollback window](HORIZON.md#live-proof), cleanup and non-simulated backend.
  Check `guest-hooks.json` separately: `verified` confirms the lifecycle
  checks passed; `unavailable` records an absent service without proving hooks ran.
- `fleet-cut.json` creates three disposable machines when `virtax-flow` is
  registered and records the Fleet Cut quiesce/resume audit, point labels and
  cleanup; when the service is absent it records `unavailable` without creating
  resources. It does not prove application-level fencing on its own.
- The [N−1 capacity gate](CAPACITY.md) ran on the real cluster against two
  equal-640 MiB points discovered by the one-command flow and returned
  `deficit` on rules 10 (baseline pool and warm both 6/6 fit with both points
  pinned/copied to `worker-0`, loss scenario 6 missing; advice: 1 additional
  worker, no remaining warm copies); the latest rules-13 run on two 640 MiB
  points (demand 12) reported conservative deficit with 12 known slots,
  baseline pool fit (flow 12, missing 0), warm flow 0 missing 12, loss 12
  missing (warm and pool deficit 12), advice 1 additional 12-slot worker, with
  `layer_accounting=conservative_shared_layers`
  (`evidence/cluster-2026-12-28-0125/`); rules-13 accounting is a conservative
  bound, not exact cluster fit. The [memory-only demo](LIVE_STATE.md) remains
  local. See `evidence/cluster-2026-12-26/`.
- The site is published at <https://tejas0111.github.io/virtax-python/>; it is
  check the deployed revision against `site/` before submitting.
- The fake models the API's behaviour, not a cluster's performance. The launch films and interactive replay show simulation results.

## 6. What is new

Everything in the repository was written during the hackathon; the virtax
protos are vendored third-party files (with three documented name fixes).
