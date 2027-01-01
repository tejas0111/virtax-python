# Verification guide: 30 Dec 2026 SQLite run

[Live site](https://tejas0111.github.io/virtax-python/) · [Concurrent SQLite report](demo/concurrent-2026-12-30/REPORT.md) · [1:49 screen recording of a separate 29 Dec run](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4)

With eight clients writing orders, independent checkpoints restored different
row sets in all five immediate trials. Fleet Cut restored **42,112 matching rows per
tier**. Fresh servers accepted another **64 orders** and all three databases
still matched at **42,176** rows per tier. This was a single-worker virtax **0.1.25** cluster, not a
0.1.27 server. The client matches the official **0.1.27** SDK (30/30 protobuf
descriptors, 27/27 semantic checks on the fake control plane).

**Separate latest-tested release proof — [31 Dec 0.1.27 / rules 15](../evidence/cluster-2026-12-31-0127/README):** conformance 13/13; live transaction consistent (64 pre-orders, 66 restored rows/tier, next order 67); Fleet Cut consistent; three recovery drills recovered. Strict four-report bundle, not an eight-client concurrent rerun. Newer upstream releases through 0.1.30/rules 16 are unvalidated here; see [upgrade notes](UPGRADE_NOTES.md).

**Benchmark caveat:** independent-arm restored forks can advance before first read while Fleet Cut forks wait fenced. The 4/10 vs 0/10 paired comparison describes those run procedures, not capture-time corruption or superiority. [Methodology](FLEET_CUT.md#paired-live-benchmark).

## Judge route: inspect, verify, recover, watch

1. **Saved evidence:** [Proof Lab trace](https://tejas0111.github.io/virtax-python/proof-lab.html#trace), order `run-00000278`. In the [run JSON](demo/concurrent-2026-12-30/concurrent-orders.json.gz), `independent.window_ack_ids` includes it; `independent.rows.db` and every `independent.recovered.rows` tier omit it. Repair's `equal=true` and 276 rows/tier do not recover that acknowledgment. Four window IDs remain missing; this is not loss from the protected pre-cut prefix.
2. **Saved evidence:** run `python3 -B scripts/verify_evidence.py --concurrent --explain` below. Check 41,984 protected pre-cut acknowledgments and +64 fresh writes, not just equal totals. Protection requires every writer to honor admission closing and drain. The [negative control](#why-hashes-are-not-enough) checks rejection offline, not live app enforcement.
3. **Separate saved evidence:** inspect the [28 Dec recovery card](FLEET_CUT.md#recover-after-a-coordinator-crash). Its preparing/capturing/resuming drills have `child_returncode=-9`, recovered and repeat-recovered status, writer progress and owned cleanup. Recovery requires explicit operator invocation; these are not SQLite or host power-loss experiments.
4. **Actual recording:** [1:49 execution video](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4), a separate 29 Dec run. The 68-second reconstructed walkthrough is supplementary; local fake-plane demos are simulations. These stops are not one continuous execution.

## Run, version and claim provenance

This is the canonical map for the headline proof legs. Check commands run from the repository root against **saved operator-captured artifacts**, not a live cluster; hashes are not external attestation. The earlier 26 Dec archive and historical CI remain separately labelled below.

| Proof leg / exact identity | Mechanism and allowed headline | Check / excluded claim |
| --- | --- | --- |
| **30 Dec concurrent SQLite** · 0.1.25 / rules 13 · build `14b855de77d891b0` · one worker | Application fence + WAL file restore: 41,984 pre-cut acks → 42,112 restored/tier → +64 → 42,176. Spaced db-log repair reaches 276 each but leaves four window acks unrecovered. [Run](demo/concurrent-2026-12-30/REPORT.md) | `python3 -B scripts/verify_evidence.py --concurrent --explain` · Fresh servers/files, not general process continuity; five immediate controls are not a frequency estimate. |
| **29 Dec actual 1:49 recording** · separate 0.1.25 / rules 13 run · build `14b855de77d891b0` | Actual screen capture: 5,446 pre-cut → 5,456 restored → fresh order 5,457. Labelled omitted boot wait and speed changes. [Media provenance](demo/live-fleet-0125/REPORT.md) | `python3 -B scripts/verify_evidence.py --film` · Not the concurrent run. The 68-second [walkthrough](demo/launch-film/REPORT.md) reconstructs 30 Dec evidence, not live telemetry. |
| **28 Dec recovery/process/session experiments** · 0.1.25 / rules 13 · build `14b855de77d891b0` | Three coordinator kill stages with explicit recovery; separate process fork 208 → 209 and established-session 171 → 183 checks. [Bundle](../evidence/cluster-2026-12-28-0125/) | `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain` · Not concurrent SQLite, arbitrary TCP preservation, automatic failover or host power-loss proof. |
| **31 Dec four-report release bundle** · 0.1.27 / rules 15 · build `c4473dc9b62ba4b2` | 13/13 conformance; loopback transaction 64 pre-orders → 66 restored → order 67; separate Fleet Cut/recovery. [Latest tested release check](../evidence/cluster-2026-12-31-0127/README) | `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-31-0127` · Not an eight-client rerun; 66 is ledger length, not concurrency. |
| **Newer upstream** · official SDK 0.1.30 upload dated 1 Jan · 0.1.30 / rules 16 **unvalidated here** | Compatibility boundary only: capacity guard fails closed. [Upgrade notes](UPGRADE_NOTES.md) | `pytest -q -p no:cacheprovider tests/test_capacity_gate.py` (development install; local guard fixtures only) · No live 0.1.30 compatibility claim; historical pins are not deployment/security advice. |

## Why hashes are not enough

**Offline artifact-verifier negative control**, not a live VM injection or enforcement against bypassing writers. From the repository root, this stdlib-only recipe copies the 0.1.27 bundle to a system temporary directory outside the checkout, changes the existing `accepted_false` case, updates its hashes, and invokes the same verifier. No source evidence is modified. The original must pass before and after; the copy must exit **1** for a semantic failure in `live-transaction-0127.json`, not a checksum failure.

<!-- test: semantic-negative-control -->
```python
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path.cwd()
source = root / "evidence/cluster-2026-12-31-0127"
verifier = root / "scripts/verify_evidence.py"

def snapshot():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in source.iterdir() if p.is_file()}

def check(bundle):
    result = subprocess.run(
        [sys.executable, "-B", str(verifier), "--dir", str(bundle)],
        capture_output=True, text=True,
    )
    print(result.stdout, end="")
    print(f"verifier exit: {result.returncode}")
    return result

before = snapshot()
assert check(source).returncode == 0
with tempfile.TemporaryDirectory(prefix="fleet-negative-") as temporary:
    bundle = shutil.copytree(source, Path(temporary) / "bundle")
    path = bundle / "live-transaction-0127.json"
    data = json.loads(path.read_text())
    data["fleet"]["next"]["accepted"] = False
    path.write_text(json.dumps(data))
    sums = bundle / "SHA256SUMS"
    names = [line.split()[1] for line in sums.read_text().splitlines() if line.strip()]
    sums.write_text("".join(
        f"{hashlib.sha256((bundle / name).read_bytes()).hexdigest()}  {name}\n"
        for name in names
    ))
    rejected = check(bundle)
    assert rejected.returncode == 1
    assert "FAIL live-transaction-0127.json:" in rejected.stdout
    assert "FAIL SHA256SUMS" not in rejected.stdout
assert check(source).returncode == 0
assert snapshot() == before
print("Original bundle unchanged; rehashed semantic mutation rejected.")
```

The copy reports `FAIL live-transaction-0127.json: next order not accepted` followed by `FAIL: 4 JSON files checked, build c4473dc9b62ba4b2` and exit 1. The latter summary counts checked files; it does **not** mean the bad evidence passed. Both original checks report `PASS: 4 JSON files passed, build c4473dc9b62ba4b2`, exit 0.

Matching existing regression test (after `pip install -e ".[dev]"`):

```sh
pytest -q -p no:cacheprovider 'tests/test_verify_evidence.py::test_0127_rejects_rehashed_restore_mutations[accepted_false]'
```

A green pytest result means the test observed semantic **rejection**, not verifier acceptance. [Existing mutations and rehash helper](../tests/test_verify_evidence.py) also cover unequal ledgers and missing tiers.

## 1. Verify the saved run offline

Use Python 3.10+. After cloning, the verifier needs only the standard library:
no cluster, credentials or network. It checks the recorded data, not a new run.

```bash
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -B scripts/verify_evidence.py --concurrent --explain
```

Checked output from the committed 30 Dec 2026 bundle:

```text
PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0
Spaced independent (web/cache/db): 135/135/276; web missing 145/154 window acks, db missing 4
Fair trials: 5/5 diverged; 921/921/1,091; 8,938/8,938/9,138; 17,151/17,151/17,296; 25,152/25,152/25,315; 33,537/33,537/33,774
Recovery: 135/135/276 -> 276/276/276; 0 conflicts, 4 unrecovered window acks
Fleet Cut: 41,984 pre-cut + 128/128 window acks restored; 27 busy refusals; 42,112 equal rows per tier
Fresh: 64 acknowledged, 0 errors; 42,176 equal rows per tier
raw-run.log: 13 progress events agree with concurrent-orders.json
```

To test the SDK as well, install the development dependencies (requires network):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Recorded verification — [CI run 53183457792](https://github.com/tejas0111/virtax-python/actions/runs/53183457792),
commit `f379d89`: **1,714 collected; all jobs succeeded, including packaging; ruff and mypy clean**.
Python **3.10: 1,707 passed, 7 skipped in 259.63 s**;
Python **3.11: 1,707 passed, 7 skipped in 204.94 s**;
Python **3.12: 1,706 passed, 8 skipped in 245.37 s**;
Python **3.13: 1,706 passed, 8 skipped in 194.60 s**.
The extra skip on 3.12–3.13 is the headless Chromium DOM check timing out,
not a passing browser check. These are pytest suite runtimes.
`./scripts/check.sh` runs the full gate separately;
`make verify` also checks all four evidence sets.

## 2. Read the results (30 Dec 2026)

[Report](demo/concurrent-2026-12-30/REPORT.md) · [run JSON (gzip)](demo/concurrent-2026-12-30/concurrent-orders.json.gz) · [raw driver output (gzip)](demo/concurrent-2026-12-30/raw-run.log.gz) · [manifest](demo/concurrent-2026-12-30/MANIFEST.json) · [detail](CONCURRENT_SQLITE.md) · [workload](../guest/concurrent_orders.py) · [driver](../scripts/live_concurrent_orders.py)

Real single-node virtax **0.1.25** cluster (build `14b855de77d891b0`, rules 13,
one worker, KVM 8 vCPU / 32 GiB), driven by the current repository source synced
to official **0.1.27** protobuf descriptors. Two data guests run three real
SQLite WAL databases with `synchronous=FULL` (`web` + `cache` on one guest, `db`
on the other); eight concurrent TCP client threads on a third guest acknowledge
an order only after all three files hold the row. `max_active` observed was
**9** requests, so the workload is genuinely concurrent. `fleet_cut()` ran with
its fail-closed default (`require_quiesce_commands=True`).

| Check | Result |
| - | - |
| Run status / cleanup | `consistent`, 0 errors, `cleanup_ok=true`, **230.917 s** |
| Spaced independent captures | web/cache **135** rows vs db **276** rows (`equal=false`) |
| Capture-window acknowledgments | **154** acks; **145 missing from web**, 4 missing from db |
| Pre-capture acknowledgments kept | all 126 (`covers_pre_web=true`, `covers_pre_db=true`) |
| Fair immediate back-to-back control | **5/5 diverged** (no forced gap), web/cache vs db: 921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774 |
| Transaction repair from the restored db log | restored web/cache **135** replayed from restored db **276** over the restored network → **276 / 276 / 276** equal, same payload digest `264cd695…`; **141** rows repaired into each derived tier, 0 conflicts |
| Fleet Cut quiesce commands executed | `true` (`quiesce_commands_executed=true`) |
| Fleet Cut pre-cut acknowledgments | **41,984** admitted |
| Fleet Cut window acks / busy refusals | **128** acks, **27** `busy` refusals (server-side and client-visible) |
| Fleet Cut restored ledgers | **42,112 / 42,112 / 42,112** equal, same payload-aware digest `5f3206dd…`; covers all 41,984 pre-cut and 128 window acks |
| Fresh restored network path | fresh db + web servers on the restored SQLite files served a **64-order** 8-thread batch (`acked=64, errors=0`) → **42,176 / 42,176 / 42,176** equal, digest `4e6c6ac4…` |

**Equal tiers do not mean every acknowledgment survived.** Idempotent replay
brings web and cache up to the restored db's durable state. In the spaced run,
**4 of 154** IDs acknowledged during capture were absent from db too and
remain unrecovered. To protect pre-cut orders, coordinate admission and drain
with Fleet Cut: all **41,984** pre-cut acknowledgments survived in that run.

The run JSON embeds the raw `(id, payload)` rows and acknowledged id sets, and
`verify_evidence.py --concurrent` **recomputes** every digest, count, coverage
boolean and missing-window count from those rows instead of trusting the summary
fields; the manifest hashes the report, run JSON and raw driver log.
`verify_concurrent()` checks the phase order and metrics of all 13 progress
events against the run JSON. Each ISO-8601 timestamp must include a time
zone and be at least as late as the previous one. The verifier also compares
the trailing stdout JSON summary with the run for status, elapsed seconds,
cleanup, independent checkpoints, Fleet Cut and fresh writes. The operator
captured stdout and timestamped stderr and generated the hashes;
this is not external attestation.

What this shows: on real SQLite tables, independent captures — including all five
back-to-back pairs with no injected wait — restored different prefixes and lost
window acknowledgments, while a fail-closed Fleet Cut restored one equal,
payload-identical set across all three tiers and fresh processes on those files
kept serving. **Limits:** one physical worker, two data guests (three logical
tiers), a deliberately application-cooperative fence, and a small synthetic
`payload`. The spaced arm is a deterministic baseline for the failure mode; the
immediate arm is five trials on one stream, not a frequency estimate. Restored
independent guests can execute before inspection, while Fleet Cut forks inherit
a fence; these observations do not isolate capture-time corruption. See the
[inspection boundary](CONCURRENT_SQLITE.md#inspection-boundary). Recovery uses the db tier as a
single-writer durable redo log, not multi-master consensus.

## 3. Prior runs and simulations

- **29 Dec 2026 live-run film** — 1:49 actual screen recording of a Fleet Cut
  run on the real 0.1.25 / rules-13 cluster (build `14b855de77d891b0`): 5,446
  pre-cut → 5,456 restored equal → next order 5,457 accepted; boot wait skipped
  and labelled, 1.5×/2.5× speed, output unedited. Hashed manifest; verify with
  `python3 -B scripts/verify_evidence.py --film`. [Run JSON](demo/live-fleet-0125/live-transaction-fleet.json) · [Transcript](demo/live-fleet-0125/transcript.txt) · [Notes](demo/live-fleet-0125/REPORT.md).
- **28 Dec 2026 bundle** — 24 JSON reports in
  [`evidence/cluster-2026-12-28-0125/`](../evidence/cluster-2026-12-28-0125/),
  real 0.1.25 / rules-13 cluster: back-to-back independent points restored
  6/34/42 with 43 of 43 capture-window acks missing from the earliest tier;
  staggered 2,672/3,347/4,011 with 1,337 missing; Fleet Cut restored 5,404 equal
  covering all 5,396 pre-cut acks and persisted order 5,405; restored forks
  accepted order 209 over TCP (208 → 209); an established TCP session continued
  on a restored fork from ack 171 to 183 while the original kept serving to 251;
  paired benchmark 4/10 vs 0/10 first-read divergence (median 1.423 s vs
  2.220 s, observational only); coordinator SIGKILL recovery drills; rules-13
  capacity gate `deficit` (`slots_exact=42`, `slots_known=12`, conservative
  shared-layer bound); conformance 13/13 and 0 live differential differences
  against official 0.1.25. Verify with
  `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain`.
  The 87 s summary film is a motion reconstruction of this bundle;
  [scenes.json](demo/winning-proof-0125/scenes.json) records its scene data.
- **26 Dec 2026 pinned bundle** — 24 JSON reports in
  [`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/), real
  0.1.21 / rules-10 cluster (build `8c7846ee18fee6db`), kept pinned for
  reproducibility: Fleet Cut restored equal ledgers preserving every pre-cut
  acknowledgment; real forks resumed stopped processes (order 210 over TCP) and
  one fork continued the same established TCP connection on port 53518; SQLite
  rollback horizon 2 → 3; schedules 2 pass / 4 fail. Verify with the default
  `python3 -B scripts/verify_evidence.py`.
- **Recorded motion reconstruction:** the current 68 s launch film illustrates
  real 30 Dec evidence with actual Proof Lab pixels, not live telemetry.
- **Simulated / fake plane (labelled):** historical 58 s and 89 s overview films,
  [Fleet Cut step-through](https://tejas0111.github.io/virtax-python/fleet.html),
  [204-event replay](https://tejas0111.github.io/virtax-python/replay.html),
  `examples/` demos and the local TCP transaction example. The 158 s terminal
  replay is a typeset replay of captured real output.

Check the two simulated site demos with `python3 scripts/record_trace.py --verify`
and `python3 scripts/record_fleet_demo.py --verify`. For more detail see the
[evidence map](../evidence/README.md) and [benchmarks](BENCHMARKS.md).

## 4. What to read and how to check it

| What | Where | Why it is the hard part |
| - | - | - |
| Concurrent SQLite workload + recovery | `guest/concurrent_orders.py` (`recover_tiers`), `src/virtax_flow/fence.py`, [CONCURRENT_SQLITE.md](CONCURRENT_SQLITE.md), [run report](demo/concurrent-2026-12-30/REPORT.md), `tests/test_concurrent_orders.py` | Real WAL SQLite tables under eight concurrent clients; idempotent redo recovery from the db tier; atomic fence check and request registration under one lock so the drain cannot race admission; offline verifier recomputes digests and coverage from raw rows. |
| Cost-based bisect planner | `src/virtax_flow/planner.py`, `src/virtax_flow/planned.py`, [bisect guide](BISECT.md), `tests/test_planner.py`, `tests/test_planner_bisect.py` | CLI `auto` compares segmented and checkpointed plans using measured costs. Fresh forks isolate destructive probes. One simulated run chose `[0, 4, 8]` (6 checks, 3 points); timings and boundaries vary. A one-point budget requires `--strategy linear` or Python `strategy="auto", allow_in_place=True` for idempotent checks. |
| Checkpointed bisect | `src/virtax_flow/bisect.py`, `docs/BISECT.md`, `tests/test_bisect.py`, `tests/test_lineage.py` | Binary search on warm forks: 8 initial step executions + 1 confirmation execution, 6 checks, 9 points vs 36 executions for prefix replay. |
| [Schedule Explorer](SCHEDULES.md) | `tests/test_schedules.py` | In the lost-update demo, 2 schedules pass and 4 fail. Replay the witness and compare the adjacent swap. |
| [Rollback Horizon](HORIZON.md) | `tests/test_horizon.py`, `tests/test_rollback_orders.py` | The old reader fails at boundary 2 and recovers at 3 while the new reader passes throughout. |
| [Fleet Cut](FLEET_CUT.md) | `tests/test_fleet_cut.py`, `tests/test_fleet_recovery.py`, `tests/test_fleet_workload.py`, `tests/test_guest_service.py` | Quiesce/Resume barrier with idempotent cuts, conflict detection, strict readiness, resume-on-failure and owned-point rollback; simulated independent captures restore 1,2,3 vs 3,3,3. Durable journal/`--recover` reconciles crashes without releasing another cut; the workload proof stops a real writer and checks restored epochs. Quiesce commands are required by default (`require_quiesce_commands=True`). |
| [Guest service](GUEST_SERVICE.md) | `tests/test_guest_service.py`, `tests/test_guest_hooks.py` | Local Unix-socket gRPC verifies the protocol; fake lifecycle dispatch checks hook ordering and fork state. |
| [Memory-only failure](LIVE_STATE.md) | `examples/memory_live_state.py`, `tests/test_memory_live_state.py` | On the fake plane, step 3 kills a worker while the listener and file hashes stay unchanged. |
| [N-1 warm-fleet capacity gate](CAPACITY.md) | `tests/test_capacity_gate.py`, `tests/test_capacity_flow.py` | Check strict parsing, pin and ARM eligibility, the incomplete-capacity veto and the exhaustive placement oracle. See the [claim-to-test map](../README.md#tests). |
| [State fidelity](GUEST_STATE.md) | `tests/test_state.py` | Compare processes, listening sockets, file hashes and memory across a capture and fork. Real fidelity requires cluster measurements. |
| Event-driven waits & typed failures | `src/virtax_flow/client.py` (`until`, `watch`), `src/virtax_flow/_events.py`, `src/virtax_flow/errors.py` | The event stream must open before the call, resume from the last event when it ends, and a gRPC iterator cannot be abandoned on a deadline (a daemon follower thread does it). `google.rpc.Status` `Any` details become typed failures with fields. |
| Official-SDK adapter | `src/virtax_flow/compat.py`, `tests/test_compat.py` | `adapt(official)` runs `bisect`, `explore`, `compare`, `canary` and `Lineage` on boxd's official `virtax.Client` in the same virtualenv; official interop exposed and fixed a point/disk-hold cleanup bug |
| Provenance, the fake + independent oracle | `src/virtax_flow/testing/fake.py`, `scripts/differential.py`, `src/virtax_flow/lineage.py`, `scripts/record_trace.py` | 21 real generated servicers on a real socket, with an event log, scheduled phases, called-off operations, stateful guest models and API failure details; 27/27 semantic checks agree with boxd's official `virtax` 0.1.27 SDK (and earlier 0.1.23/0.1.25 runs), and the check caught a real bidi-stream metadata defect. |

Then `src/virtax_flow/speculate.py`, `src/virtax_flow/promote.py`, `src/virtax_flow/compare.py`,
and `docs/API_COVERAGE.md` (what each namespace covers, and what is honestly
not covered).

### Try it locally (fake plane, seconds)

```bash
python3 examples/demo.py                                 # the SDK tour
python3 examples/speculate.py                            # three futures, one winner
python3 -m virtax_flow bisect examples/bisect-scenario.json --simulate --strategy checkpointed   # first bad step in log2(N) checks
python3 -m virtax_flow bisect examples/bisect-scenario.json --simulate  # CLI default: auto
python3 -m virtax_flow schedules examples/schedules-lost-update.json --simulate  # expected exit 1
python3 -m virtax_flow horizon examples/horizon-rollback.json --simulate         # expected exit 1
python3 examples/fleet_cut.py                            # fleet cut: consistent 3,3,3; independent torn 1,2,3
python3 scripts/fence_workload_demo.py                   # real Linux writers fenced by SIGSTOP/CONT
python3 examples/transaction_fleet.py                    # real TCP web/db/cache accepted-order demo
./scripts/check.sh                                      # every gate
```

Schedules and Horizon deliberately expose violations on the fake plane. For
capture evidence, follow [state fidelity](GUEST_STATE.md) from the observer
to the diff, then check the [guest service](GUEST_SERVICE.md) hook log.

For the [capacity gate](CAPACITY.md), start with the [fleet manifest](../examples/capacity-fleet.json),
or discover points directly with
`python3 -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json`.
Then read `test_reads_canonical_order_and_joint_loss` in `tests/test_capacity_gate.py`:
the baseline fits, but losing a worker exposes a shared warm bottleneck even
though the pool still fits. This is a local fixture, not a cluster measurement.

## 5. How the claims are checked

The README links technical claims to tests through
[the claim-to-test map](../README.md#tests). The suite is
hermetic. CI collected 1,714 tests without a cluster, root or KVM:
1,707 passed, 7 skipped on Python 3.10–3.11;
1,706 passed, 8 skipped on Python 3.12–3.13
(the extra Chromium timeout skip is described above). See
`tests/test_cli.py` for explicit simulation and target selection. The trace
verifier, film checks, proto parity (30/30 against official 0.1.27) and fake-plane SDK
differential are part of `./scripts/check.sh`, which unsets `VIRTAX_API`,
`VIRTAX_API_KEY` and `VIRTAX_CA` for hermetic runs. The evidence verifier has
its own tamper tests (`tests/test_verify_evidence.py`) covering the concurrent
JSON, the film manifest and both cluster bundles.

## 6. What is not claimed

- **All real-cluster evidence comes from a single-node cluster with one
  worker.** The current 30 Dec concurrent-SQLite run used the same real virtax
  0.1.25 cluster (build `14b855de77d891b0`, rules 13, 2 members, 1 worker) with
  the 0.1.27-synced source; the 28 Dec and 26 Dec bundles stay pinned to their
  builds. Multi-worker placement/failover is tested in-process but **untested
  on real hardware**.
- **The concurrent workload is application-cooperative.** The web guest closes
  admission, refuses new requests with `busy`, drains active requests and only
  then lets the guest-service hook stop it; without an admission fence, a
  `consistent` cut certifies the protocol, not transactional invariants. The
  immediate control is five trials, not a frequency estimate; inherited code
  can run before inspection, so divergence is observed after restore, not
  isolated at capture. Recovery is
  single-writer redo from the db tier, not multi-master consensus.
- **Guarantee boundary — Fleet Cut scope.** It preserves every order acknowledged before admission
  closes at Quiesce; writes accepted after Resume are post-cut writes rolled
  back by a restore. `fleet-cut.json` in the 28 Dec bundle creates three
  disposable machines when `virtax-flow` is registered and records the
  quiesce/resume audit, labels and cleanup; when the service is absent it
  records `unavailable` without creating resources.
- **Capacity gate.** On the 28 Dec rules-13 run it returned conservative
  `deficit` with 12 known slots, baseline pool fit, 12 missing after worker
  loss and advice of 1 additional 12-slot worker
  (`layer_accounting=conservative_shared_layers`) — a conservative bound, not
  exact cluster fit. The [memory-only demo](LIVE_STATE.md) is local.
- **Schedules and Horizon** are reproducible failure demonstrations on forks
  (real-cluster runs on 26 and 28 Dec); the 30 Dec concurrent-SQLite run is
  about acknowledged-order survival and recovery, not about them.
- **The site is published** at <https://tejas0111.github.io/virtax-python/>
  from `site/`; re-check the deployed revision after any late edit. The current
  68 s launch film reconstructs recorded real 30 Dec evidence (not live telemetry).
  Historical 58 s / 89 s films, replay and Fleet Cut step-through are fake-plane overviews; the
  87 s summary film is a motion reconstruction of the 28 Dec bundle; the 1:49
  film is a real screen recording; the 158 s replay typesets captured output.
- **The fake models the API's behaviour**, not a cluster's performance.

## 7. What is new

Everything in the repository was written during the hackathon; the virtax
protos are vendored third-party files (synced to `v0.1.27`, with documented
name fixes). The current differentiator is the combination of a
coordinated Fleet Cut, transaction repair from a durable tier log, a
fail-closed admission fence, an offline verifier that recomputes from raw
evidence rows, and the supporting diagnosis and capacity tools in one SDK.

## 8. 31 Dec 2026 · 0.1.27/rules-15 evidence
The single-worker cluster was upgraded to 0.1.27/rules 15. Conformance passed 13/13; the live transaction run was consistent in **55.052 s** (64 pre-orders, 66 restored rows on each tier, fresh-stack order 67 accepted; 94 post-orders observed on the original), and Fleet Cut was consistent. The transaction JSON does not record `max_active`; 66 is a ledger length, not concurrency. Build `c4473dc9b62ba4b2`. [Conformance JSON](../evidence/cluster-2026-12-31-0127/conformance-0127.json) · [Live transaction JSON](../evidence/cluster-2026-12-31-0127/live-transaction-0127.json) · [SHA256SUMS](../evidence/cluster-2026-12-31-0127/SHA256SUMS) · [Run narrative](../evidence/cluster-2026-12-31-0127/README). This is separate from the 30 Dec concurrent SQLite run (0.1.25 cluster, rules 13) and the 28 Dec rules-13 bundle.

## 9. Launch film · native 1080p60
[MP4](../site/assets/launch-film.mp4) · [Poster](../site/assets/launch-film-poster.jpg) · [Captions](../site/assets/launch-film.vtt) · [Sources and production report](demo/launch-film/REPORT.md). A 68-second motion reconstruction of recorded evidence, not live telemetry. The separate actual 1:49 screen recording is retained above.
