# Submission

> The repository and site are public; the final hand-in is the submitter's.

## Title

**virtax-flow — Restore your app without losing acknowledged orders.**

## Hook

**Restore your app without losing acknowledged orders.** virtax-flow coordinates cooperating services behind an application-enforced admission fence, rather than treating independent VM checkpoints as a transaction boundary.

**Latest release proof — [31 Dec 0.1.27/rules 15](evidence/cluster-2026-12-31-0127/README):** conformance 13/13; live transaction consistent (64 pre-orders, 66 restored rows/tier, next order 67); Fleet Cut consistent; three recovery drills recovered. Strict four-report bundle. This is separate single-worker evidence, not an eight-client concurrent rerun.

**Comparison boundary:** independent-arm restored forks can advance before the first read while Fleet Cut forks wait fenced. The 4/10 vs 0/10 paired comparison describes those procedures, not capture-time corruption or superiority. [Benchmark methodology](docs/FLEET_CUT.md#paired-live-benchmark).

**30 Dec 2026 · Primary evidence: concurrent SQLite run.** Independent checkpoints split the ledgers in five immediate trials. Fleet Cut kept all 41,984 pre-cut orders, restored 42,112 matching rows per tier and accepted another 64 orders without a mismatch.

Eight clients wrote to three SQLite WAL databases on a single-worker virtax 0.1.25 cluster (rules 13, source synced to 0.1.27). Web and cache shared one guest; db ran on another. The run took 230.917 s and reached nine active requests.

- **Independent checkpoints.** Spaced captures restored 135 rows each on web and cache versus 276 on db. Web lacked 145 of 154 capture-window orders. Without a forced gap, web/cache vs db counts were 921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774. Five pairs on one stream do not establish a failure rate.
- **Repair.** Replaying the restored db log over the restored network repaired 141 rows per derived tier with 0 conflicts. All three tiers matched at 276 rows with one payload digest. Replay is idempotent and reports conflicts, but **4 of 154** window orders were missing from db too and remain unrecovered.
- **Fleet Cut.** The guest refused 27 requests as busy and drained active requests. All three tiers matched at **42,112** rows with the same SHA-256 over IDs and payloads, covering all 41,984 pre-cut and 128 window acknowledgments. Fresh web/db servers accepted a 64-order batch over the restored network (`acked=64, errors=0`), leaving **42,176** matching rows per tier ([report](docs/demo/concurrent-2026-12-30/REPORT.md), [JSON (gzip)](docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz)).

Run `python3 -B scripts/verify_evidence.py --concurrent --explain` to check the three hashed files: report, JSON and [raw driver output (gzip)](docs/demo/concurrent-2026-12-30/raw-run.log.gz). The verifier checks the order and metrics of all 13 events in `raw-run.log.gz` against `concurrent-orders.json.gz`. ISO-8601 timestamps must include a time zone and never move backwards. It also compares the trailing stdout JSON summary with the run JSON for status, duration, cleanup, independent checkpoints, Fleet Cut and fresh writes. `--explain` prints the checked results for the spaced split, five immediate trials, recovery, Fleet Cut and fresh writes. The operator captured the log and generated the hashes; this is not external attestation.

## Earlier runs and films

The 26–29 Dec films below depict their own earlier runs. The current 68-second
launch film is a native-1080p60 motion reconstruction of the recorded 30 Dec workload, not live telemetry.

- **29 Dec · Actual live recording (separate run).** **[Watch the 1:49 live-run film](docs/demo/live-fleet-0125/live-fleet-0125.mp4)** — actual screen recording of one live Fleet Cut run on the real **29 Dec 2026 virtax 0.1.25 (rules 13, build `14b855de77d891b0`)** single-node cluster (1080p H.264 + AAC narration, burned captions; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). [Run JSON](docs/demo/live-fleet-0125/live-transaction-fleet.json) · [Transcript](docs/demo/live-fleet-0125/transcript.txt) · [Captions SRT](docs/demo/live-fleet-0125/captions.srt) / [VTT](docs/demo/live-fleet-0125/captions.vtt) · [Notes and provenance](docs/demo/live-fleet-0125/REPORT.md).
- **28 Dec · Earlier [24-JSON bundle](evidence/cluster-2026-12-28-0125/)** (virtax 0.1.25, rules 13, build `14b855de77d891b0`). **[Companion 87 s summary film]** — product-release motion reconstruction of the checked **28 Dec 2026** evidence bundle. [transcript](docs/demo/winning-proof-0125/transcript.txt) · [captions SRT](docs/demo/winning-proof-0125/captions.srt) / [VTT](docs/demo/winning-proof-0125/captions.vtt) · [notes](docs/demo/winning-proof-0125/REPORT.md). The `docs/demo/winning-proof-0125.mp4` file has been replaced by updated bundle artifacts.
- **26 Dec · Earlier pinned [24-JSON bundle](evidence/cluster-2026-12-26/)** (virtax 0.1.21, rules 10, build `8c7846ee18fee6db`). Earlier 26 Dec 2026 film numbers are 26 Dec data in [`evidence/cluster-2026-12-26/`](evidence/cluster-2026-12-26/); the `docs/demo/winning-proof.mp4` file has been replaced.
- **31 Dec · 0.1.27/rules-15 single-worker upgrade.** Conformance 13/13, live transaction consistent in **55.052 s** (64 pre-orders, 66 restored rows per tier, fresh-stack order 67 accepted; 94 post-orders on the original), Fleet Cut consistent. `max_active` is not recorded; ledger length is not concurrency. Build `c4473dc9b62ba4b2`. [Conformance JSON](evidence/cluster-2026-12-31-0127/conformance-0127.json) · [Live transaction JSON](evidence/cluster-2026-12-31-0127/live-transaction-0127.json). Separate from the 30 Dec v11 concurrent SQLite run on 0.1.25/rules 13.
- **68-second launch film · native 1080p60.** Motion reconstruction of recorded real 30 Dec evidence (not live telemetry). [MP4](site/assets/launch-film.mp4) · [Poster](site/assets/launch-film-poster.jpg) · [Captions](site/assets/launch-film.vtt) · [Sources and production report](docs/demo/launch-film/REPORT.md).

## Earlier 28 Dec transaction and recovery tests

**Both restores preserved pre-capture acknowledgments. Only Fleet Cut restored equal ledgers that accepted the next write.** Three networked web/db/cache guests ran on one worker; a fourth guest submitted one order at a time outside the cut. In the 28 Dec [three-guest run](evidence/cluster-2026-12-28-0125/transaction-fleet.json) on a single-node KVM virtax 0.1.25 cluster (build `14b855de77d891b0`, rules 13, 8 vCPU / 32 GiB, 2 members `worker-0` + `ingress-0`), separate checkpoints taken back-to-back across a **1.044 s** span restored web/db/cache at **6 / 34 / 42**. Of **43** orders acknowledged during that capture window, **43 were missing from the earliest restored tier** (all 6 pre-capture acknowledgments survived). A fresh stack rejected order 7 without changing any ledger. In a separate staggered-capture run, independent points restored **2,672 / 3,347 / 4,011** and missed **1,337** acknowledged orders (range 2,673–4,009); its fresh stack rejected 2,673.

Fleet Cut restored identical ledgers at **5,404** on all three tiers (same SHA-256), covering all **5,396** pre-snapshot acknowledgments and forming a strict prefix of **7,258** orders observed after Resume. Between the pre-snapshot and the Fleet Cut call's return (a **1.914 s** quiesce→capture→resume window), the client received **10** further acknowledgments and **1** `busy` refusal; the restored ledgers include **8** of those 10 acknowledgments (**5,404 = 5,396 + 8**) and every pre-snapshot acknowledgment; the fenced window observed **1** `busy` refusal. Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s), consistent with post-Resume acknowledgment. A fresh stack persisted **5,405** on all three tiers. Cleanup succeeded (205.4 s total).

The [restart test](docs/TRANSACTION.md) ran all three services on one fresh guest using restored ledger bytes. Separately, real forks of the three Fleet Cut points kept cut ownership, stayed stopped until Resume, resumed their live stopped processes through the real guest service, and accepted order **209 over TCP** on the restored web fork with identical ledgers on all three tiers (208 → 209); cleanup succeeded ([fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json), 107.86 s).

**Session continuity: the established TCP connection persisted.** A real restored fork resumed the same established TCP connection (local port 41222, contiguous client acks 172–183 after the restore, total 183, no errors) with the restored ledgers equal; the original kept serving to 251. The restored process memory and its established TCP socket survived the fork alongside all three ledgers ([session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json), 37.36 s).

**Rollback can fail and then recover.** On [eight real SQLite forks](evidence/cluster-2026-12-28-0125/horizon-sqlite.json),
the forward reader always passed. The old reader missed acknowledged `order-42`
at boundary 2, then passed after backfill at 3. A dual-write trigger made both
readers pass at all four boundaries. Each fork inherited the SQLite TEMP session marker from its corresponding memory point.

**[Coordinator recovery](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, the three full drills took 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points); the first recovery call took 0.084 s, 0.245 s and 0.211 s. All three replays succeeded; every recovery pass certifies its journaled point set (`point_set.certified`).

**[Paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark).** Ten trials ran with arm order alternating by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent). At first read after restore, independent epochs diverged in 4/10 pairs; Fleet Cut epochs matched in 10/10 (0/10 divergence). Median total time was 1.423 s (p95 1.663 s) for independent and 2.220 s (p95 2.378 s) for Fleet Cut in this small sample.

| Total seconds, median / p95 (n=10) | Independent | Fleet Cut |
|---|---:|---:|
| All timed phases per trial | 1.423 / 1.663 | 2.220 / 2.378 |

**Verify offline:** 28 Dec rules-13 bundle (24 JSON, including the rules-13 capacity artifacts):
`python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain` →
`PASS: 24 JSON files passed, build 14b855de77d891b0`.
Earlier pinned rules-10 bundle (24 JSON): `python3 -B scripts/verify_evidence.py` →
`PASS: 24 JSON files passed, build 8c7846ee18fee6db`.
[Verification scope](evidence/README.md) · [Tamper tests](tests/test_verify_evidence.py).

**Reference transactional fence adapter:** `virtax_flow.fence.AdmissionFence` (stdlib-only) provides `admit()` / `close_admission()` / `drain()` / `resume()`, a durable `FenceStore`, timeout tokens and participant agreement; `examples/transaction_fence.py` is a runnable example and `docs/FENCE_ADAPTER.md` documents the protocol. It gives guest hooks an explicit busy/refused drain instead of relying on command exit alone.

## What is new

Individual fork workflows have prior art. This project combines guest-side
capture controls, repeatable failure diagnosis and read-only placement checks
in Python.
The workflows were built during the hackathon using the vendored virtax protos.

### 1. [Fleet Cut](docs/FLEET_CUT.md)

`python examples/fleet_cut.py` restores independent and coordinated points of
three tiers under one live writer on the fake plane. Independent captures restore
`web=1, db=2, cache=3` (torn). `fleet_cut()` sends `/virtax.flow.State/Quiesce`
to every guest service, captures all three machines only after every barrier
acknowledges the same cut, waits for strict point readiness, then sends
`/Resume`: the restored simulated points all show epoch 3 and the machines continue at 4.
A failed prepare resumes acknowledged guests without capturing; a failed capture
removes only points issued by the attempt and resumes everyone; a failed resume
keeps the complete point set and reports `resume-incomplete`. The guest barrier
is implemented in the real guest service and tested over Unix-socket gRPC; the
three-tier demo runs on the protocol-faithful fake. A durable journal (`--journal`)
and `fleet-cut --recover` reconcile a crashed coordinator: they query every
original guest's Hooks, resume only the matching cut owner, report conflicts,
and retain or clean recorded points idempotently. [Three live SIGKILL drills](evidence/cluster-2026-12-28-0125/fleet-recovery-live.json) each recovered twice, with both writers advancing and an unrelated point preserved. Recovery sends the idempotent
Resume even to guests that look idle, reserving the cut as released so a
delayed Quiesce cannot fence the guest after recovery reports success. The live proof additionally
runs a real writing guest process, fences it with SIGSTOP/CONT, and requires
restored point epochs to equal the fence epochs; `scripts/fence_workload_demo.py`
demonstrates the same shell fence on three real Linux processes, with no VM.
`python examples/transaction_fleet.py` runs three real TCP services (web, db,
cache) under continuous order traffic: independent captures at spaced moments
restore different ledger prefixes and miss acknowledged orders, while Fleet Cut's
application fence refuses new admissions (`busy`), drains in-flight orders and
restores one equal acknowledged prefix across all three tiers; the client then
acknowledges more orders after resume. Fresh server processes restarted from
the restored ledger bytes reject the next order on the torn stack and accept
and durably apply it on all three tiers of the Fleet Cut stack. In this local fake-plane demo, point bookkeeping is simulated and processes
restart from ledger bytes; the real-cluster restored-fork proof above is the
separate test that resumes live stopped processes and their listening socket.
A separate real single-guest run with real memory points and the
Fleet Cut barrier was consistent in 61.02 s: independent points were torn and
the Fleet Cut stack accepted next order 65 on all three tiers (`transaction-live.json`).

On the 28 Dec cluster (virtax 0.1.25, build `14b855de77d891b0`, rules 13),
the separate writer proof was consistent with 3 points, quiesce/resume audit,
and cleanup; the fenced follow-up run took 88.23 s (`fleet-cut.json`,
`fleet-cut-fenced.json`). The earlier pinned 0.1.21 run fenced real writers at
epochs 168/88/9 and advanced restored forks to 169/89/10 (`evidence/cluster-2026-12-26/fleet-cut.json`).

### 2. [Guest service and consistent capture](docs/GUEST_SERVICE.md)

The service implements `virtax.init.Guest` over gRPC. `Configure` sets the
application commands and paths. `Hook` can quiesce writers and flush files
before capture, then run recovery commands after resume. The verifier checks
`before-capture`, `after-start-from-point` and `after-wake`. Local tests use
Unix-socket gRPC and fake lifecycle dispatch. Try `python -m virtax_flow guest-hooks --simulate`.
The `guest-hooks.json` live report distinguishes verified hooks from an
unavailable service; `fleet-cut.json` runs a three-machine cut against
registered guests and records the audit, points and cleanup, or `unavailable`
when the service is not registered. On the real cluster `guest-hooks.json`
recorded `verified` with `before-capture`, `after-start-from-point` and
`after-wake` (`evidence/cluster-2026-12-28-0125/guest-hooks.json`; the
`guest-hooks-commands.json` follow-up executed real commands).

### 3. [Schedule Explorer](docs/SCHEDULES.md)

`python -m virtax_flow schedules examples/schedules-lost-update.json --simulate`
checks all six legal orders on forks: 2 pass and 4 lose an update (expected
exit 1). A failing witness and a passing neighbor isolate one adjacent swap.
`--max-points` bounds the cache of shared prefixes.

### 4. [Rollback Horizon](docs/HORIZON.md)

[SQLite evidence](evidence/cluster-2026-12-28-0125/horizon-sqlite.json) records eight memory points,
eight warm forks and an inherited SQLite TEMP marker. For a local file-based example,
`python -m virtax_flow horizon examples/horizon-rollback.json --simulate`
compares a new-reader control with an old reader after downgrade at each
boundary. The old reader misses `order-42` at boundary 2 and sees it again
after backfill at 3 (expected exit 1). The new reader passes throughout.

### 5. [N−1 warm-fleet capacity gate](docs/CAPACITY.md)

The read-only gate uses max-flow to place all requested forks together on
workers with whole local copies, then repeats the calculation after each
single candidate worker loss. A minimum cut explains shared shortages. An
[exhaustive small-graph oracle](tests/test_capacity_flow.py) checks placements
and bottlenecks; [inventory tests](tests/test_capacity_gate.py) use stubs and
a local fake. The gate reserves nothing. Run it separately from the live proof
after replacing the [manifest IDs](examples/capacity-fleet.json) with equal-RAM
points from your cluster:
`python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"`.

### 6. [A dead worker behind an open port](docs/LIVE_STATE.md)

`python examples/memory_live_state.py` compares a disk-only boot with a warm
fork. At step 3 the modeled worker dies, yet TCP 8080 still listens and all
three file hashes match. `bisect_state` confirms the culprit on a fresh fork.

## Problem

Python teams can now call virtax through the official SDK. But trying several
migrations, configurations or fixes from one running state still means booting
copies or doing them one after another; finding which step of a stateful
workflow broke a running service means replaying prefixes from cold; a test
still needs a cluster or a cold boot; and CI has nothing to talk to. The hard
part is not another client — it is making futures and diagnoses cheap and
testable.

## Approach

Use the official protos as the contract (generate the stubs, never invent a
schema); use the API's own words (`machine`, `point`, `disk`, `until`,
`ready`); make failures typed by unpacking `google.rpc.Status` details; follow
`Cluster/Events` for waits instead of polling; prove all of it against an
in-memory control plane that serves the real services over a real socket, and
cross-check that plane with the sponsor's own Python SDK.

## What was built

1. **The SDK** (`virtax_flow`, sync, and `virtax_flow.aio`, async), covering the whole
   control API: machines and their lifecycle, disks and OCI images, points,
   forks, branches, networks, public ports, hosts, ranges, SSH gateways, DNS
   zones, certificates and issuers, registry credentials, secret stores,
   licenses and usage reports, cluster nodes (join, drain, exclude, leave) and
   events, streaming `exec`/`spawn`/`logs`/`join`/`call`/`tunnel`/`console`,
   file read/write/stat/list/mkdir/remove/rename/realpath inside machines, and
   the guest/host service catalogs. Every service group has a sync and an async
   form.
2. **Typed failures and production behaviour**: `MissingError`,
   `ConflictError`, `UnavailableError`, … with the API's code, fields and
   message type; retries with backoff for failures that changed nothing (never
   `outcome-unknown`), leader discovery and reconnect on a dead channel,
   `ClientConfig`/`Retry`, a user-agent, logging, and timeouts.
3. **`virtax_flow.testing`**: a fake control plane (21 gRPC servicers over a real
   socket: machines, disks, points, networks, ports, ranges, hosts, secrets,
   access, events, exec, fs) with scheduled readiness, called-off operations,
   permanent failures, stateful guest models, provenance labels and complete
   point events; plus a pytest plugin — `virtax_golden` (one machine per
   session), `virtax_sandbox` (a warm fork per test), and their async forms.
4. **`virtax_flow.speculate`**, **`virtax_flow.compare`** and **`virtax_flow.canary`**:
   `explore()` forks one machine per plan and collects the outcomes; `race()`
   runs them concurrently and returns the first successful outcome. Set
   `keep_winner=True` to retain its machine. `canary()` routes the
   winner to a public port behind a probe and rolls back on rejection;
   `compare()` diffs the files two branches changed. Async forms included.
5. **`virtax_flow.bisect`**: checkpointed binary search.
   Execute every step once, capture a memory point after each, and binary-search
   the checkpoints from warm forks to find the first bad step in
   ≤⌈log₂(N)⌉+3 health checks instead of re-executing prefixes from cold.
   In the recorded 8-step migration: 8 initial step executions + 1 confirmation execution, 6 checks, 9 points, culprit
   step 6, versus 36 step executions for prefix replay. Sync and async forms,
   a CLI (`python -m virtax_flow bisect`), provenance labels on points, confirmation
   on a fresh fork, and honest work accounting (linear in-place, prefix replay,
   checkpointed search). `src/virtax_flow/planner.py` measures capture/fork/step/check
   costs on the target client. The CLI default, `--strategy auto`, compares only
   `segmented` and `checkpointed`, isolating destructive checks on fresh forks.
   One simulated run chose segmented boundaries `[0, 4, 8]` (6 checks, 3 points);
   timings and boundaries vary. For idempotent checks that cannot affect later
   steps or probes, force `--strategy linear` or let Python consider linear with
   `strategy="auto", allow_in_place=True`. The 204-event trace shows
   `--strategy checkpointed`, which is the
   Python API default. `virtax_flow.lineage` reconstructs a Mermaid provenance
   graph from `Cluster/Events` and powers `replay.html`.
6. **Cross-SDK wire check**: `scripts/differential.py` runs this SDK and
   the official `virtax` 0.1.27 SDK against the same fake — 27/27 semantic
   checks agree, and the check caught a real bidi-stream metadata defect.
   `scripts/record_trace.py` records a six-step workflow as 204 real
   control-plane events; `--verify` re-runs the scenario and checks the
   recording (204 events). `virtax_flow.conformance` runs 13 semantic checks against the fake
   or a real cluster with `--json report.json`.

## How virtax is used

Every call is a method of `virtax.control.*` served by a cluster (or by the
fake when there is no cluster). The fork workflow uses the documented four
steps — `Machine/Capture`, `Point/Ready`, `Disk/Copy`, `Machine/Create` from
the point. Waits use `Cluster/Events` plus `Machine/Get`, reopening the stream
from the last event if it ends. `exec` is the bidirectional `Inside/Exec`;
files are `Fs/Read` and `Fs/Write`. The protos are the official ones from
`virtax` (protos synced to `v0.1.27`, 30/30 shared descriptors byte-identical to official `0.1.27`), with one
documented rpc/return name fix so `protoc` can read them.

## The surprise: many futures, one winner — and one culprit

```python
with explore(client, machine.id, {
    "a": ["sh", "-c", "migrate --variant a"],
    "b": ["sh", "-c", "migrate --variant b"],
}) as run:
    for outcome in run.outcomes:
        print(outcome.plan, outcome.ok, outcome.seconds)

result = bisect(client, steps, ["health"], from_=machine.id)
assert result.first_bad == 6     # 8 initial steps + 1 confirmation, 6 checks, 9 points
```

Each branch resumes from the same running memory; the alternatives cost a
copy-on-write disk, not a boot. The branches are removed at the end of the
block. Use `canary()` for persistent routing. `bisect` extends the same primitive from *choosing a future* to
*explaining a failure*.

## Warm VMs for tests

```python
def test_checkout(virtax_sandbox):
    run(virtax_sandbox, "pytest -q")     # a fork of the golden machine, not a boot
```

One machine is prepared per session; each test gets a fresh fork and throws
it away. virtax's own published medians are why that is cheap: capture 0.118 s,
disk copy 0.052 s, start from a point 0.087 s, against 0.685 s for a cold boot
(<https://docs.virtax.dev/internals/performance.md>; the sponsor's hardware,
not ours).

## Verification and limitations

Recorded verification — [CI run 53030750192](https://github.com/tejas0111/virtax-python/actions/runs/53030750192), commit `cb9bb08`: **1,503 collected; Python 3.10: 1,496 passed, 6 skipped, 1 xfailed in 202.70 s; Python 3.11: 1,496 passed, 6 skipped, 1 xfailed in 266.98 s; Python 3.12: 1,495 passed, 7 skipped, 1 xfailed in 232.90 s; Python 3.13: 1,495 passed, 7 skipped, 1 xfailed in 203.46 s; all jobs succeeded, including packaging; ruff and mypy clean**. The extra skip on 3.12–3.13 is the headless Chromium DOM check timing out, not a passing browser check. These are pytest suite runtimes, not the full check-script runtime. The local examples use fake point bookkeeping.

- This package installs as `virtax_flow` and coexists with the official
  `virtax` PyPI SDK in one environment. `virtax_flow.adapt(official_client)`
  runs the workflow layer on boxd's client; `tests/test_compat.py` exercises
  bisect, explore, compare, canary and lineage that way. See
  `docs/COEXISTENCE.md`.
- **Earlier 28 Dec proof completed** on a fresh single-node virtax 0.1.25
  cluster (KVM host 8 vCPU / 32 GiB, build `14b855de77d891b0`, rules 13,
  2 members `worker-0` + `ingress-0`, one worker) on 28 Dec 2026: the 24-report
  bundle under `evidence/cluster-2026-12-28-0125/` passes the offline verifier.
  Conformance 13/13; live dual-SDK differential against official 0.1.25 with
  0 differences; benchmark medians cold_boot 1.848 s, capture 0.0946 s,
  disk_copy 0.00205 s, start_from_point 0.0231 s; bisect culprit step 6;
  state-fidelity and state-fidelity-server identical (real TCP 18123 listener
  and seeded file hash preserved); schedules 2 pass / 4 fail; horizon break at
  2, recovery at 3; guest-hooks verified (and command-executing follow-up);
  Fleet Cut and fleet-cut-fenced consistent (3 points, fenced run 88.23 s);
  restored forks accepted order 209 over TCP (208 → 209); an established TCP
  session continued on local port 41222 (contiguous restored-fork acks 172–183, total 183; original reached 251);
  paired benchmark 4/10 independent epoch divergence vs 0/10 Fleet Cut; three
  SIGKILL recovery drills took 0.55 / 0.75 / 1.13 s full drill (first recovery calls 0.084 / 0.245 / 0.211 s); cleanup ok.
  Capacity: the rules-13 capacity gate returned `deficit` on two 640 MiB
  points (6 forks each, demand 12, 512 MiB margin, `issues=[]`); `worker-0`
  reported `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline
  pool fit (flow 12, missing 0), warm flow 0 missing 12, losing `worker-0`
  leaves 12 missing (warm and pool deficit 12); advice recommends 1 additional
  worker (12 confirmed slots),
  both points in `copy_points_for_warm`/`warm_copies_for_added_workers` with
  `worker-0` as warm copy target, and no drain-safe workers.
- **Earlier pinned bundle** on virtax 0.1.21 (build `8c7846ee18fee6db`, rules
  10, 2 members) on 26 Dec 2026 remains in `evidence/cluster-2026-12-26/`:
  24 JSON reports including conformance 13/13, benchmark medians 1.815 /
  0.168 / 0.005 / 0.044 s, differential identical on 14 fields, schedules
  2/4, horizon break 2 / recovery 3, Fleet Cut fence epochs 168/88/9 → 169/89/10,
  restored order 210, session port 53518, and the real rules-10 capacity gate
  `deficit` (baseline and warm fit 6/6 on `worker-0`, one-worker loss leaves 6
  missing, advice 1 additional worker). `pytest -q -m cluster` passed 2 tests.
  A 158 s 1080p terminal film (live Fleet Cut run, 29 Dec 2026),
  replays the captured commands and output (typeset replay, labelled in the
  frame and notes).
- To re-run on another cluster, click **Actions → "live cluster proof" → Run
  workflow** with `VIRTAX_API` / `VIRTAX_API_KEY` secrets (default `mode=remote`,
  no KVM needed on the runner; `mode=install` provisions virtax 0.1.21 on a
  KVM-capable runner), or run `./scripts/prove-live.sh` locally with those two
  variables set (and `VIRTAX_FLOW_GUEST_SERVICE_IMAGE` to require verified hooks
  and a consistent Fleet Cut).
- The read-only capacity gate accepts rules 1–13 (rules 10 adds capture-layer
  reporting, 11 hold/record rules, 12 `Disk.lost` blocks its point with
  `disk_lost`, and 13 computes physical slots minus the number of distinct
  demanded points, then caps at demand, with
  `layer_accounting="conservative_shared_layers"`).
  The rules-13 accounting is a conservative bound, not exact cluster fit:
  live node inventory increments `memory_given` by exactly one `shape.memory`
  per live machine regardless of shared point layers and exposes no layer
  graph. On the 28 Dec rules-13 bundle, two real equal-640 MiB points
  (6 forks each, demand 12, 512 MiB margin) returned `decision=deficit`, exit
  1, `issues=[]`; `worker-0` had `slots_exact=42`, `slots_known=12`,
  `slots_possible=12`; baseline pool fit (flow 12, missing 0), warm flow 0
  (missing 12), and losing `worker-0` left 12 missing (warm and pool deficit
  12); `advice` recommended 1 additional worker (12 confirmed slots), both
  points in
  `copy_points_for_warm` and `warm_copies_for_added_workers`, both
  `warm_copy_targets` on `worker-0`, and `drain_safe_workers=[]`. On the
  earlier real rules-10 cluster, two real equal-640 MiB points discovered by
  `capacity-gate --forks 3 --write-manifest` returned `decision=deficit`, exit
  1, `issues=[]`; one worker has 6 slots, baseline pool and warm both fit 6/6
  (both points pinned/copied to `worker-0`, `whole_on=["worker-0"]`), and
  losing the only worker leaves 6 missing; `advice` recommends 1 additional
  worker (6 confirmed slots), with `copy_points_for_warm=[]`.
  The local TCP three-tier demo uses fake point bookkeeping; `transaction-live.json`
  adds a real single-guest run (three loopback tiers, real point and barrier,
  fresh stack from restored ledger bytes, 61.02 s). `transaction-fleet.json`
  captures three networked guests on one worker. Fresh-stack checks restart
  from files; separate restored-fork and session proofs resume live
  processes/sockets (`fork-continue-live.json`, `session-continue-live.json`).
  The 58 s / 89 s launch films and the 204-event replay are fake-plane
  overviews; the real cluster results are kept separate in `evidence/`.
- The simulated overview is narrated by a neural synthetic voice (Edge TTS) with burned-in
  captions and matching SRT/VTT files; both the 58 s and 89 s cuts are narrated.
- The repository and site are public. The final hand-in is the submitter's.

## Links

- Repository: https://github.com/tejas0111/virtax-python
- **[Watch the live-run film](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4)** (1:49 actual screen recording, 29 Dec 2026 live Fleet Cut run) · **[Companion 87 s summary film]** — 87 s product-release motion reconstruction of the checked 28 Dec 2026 virtax 0.1.25 (rules 13) real-cluster run (build `14b855de77d891b0`; numbers in `evidence/cluster-2026-12-28-0125/`). 1080p H.264 + AAC neural narration. [Transcript](docs/demo/winning-proof-0125/transcript.txt) · [Captions SRT](docs/demo/winning-proof-0125/captions.srt) / [VTT](docs/demo/winning-proof-0125/captions.vtt) · [Production notes and sources](docs/demo/winning-proof-0125/REPORT.md). Earlier 26 Dec 2026 virtax 0.1.21 (rules 10) film numbers are 26 Dec data in `evidence/cluster-2026-12-26/`. Site copies `site/assets/live-fleet-0125.mp4` are published.



  Chapters: torn checkpoint, Fleet Cut barrier and restore, Schedule Explorer,
  Rollback Horizon, capacity gate, evidence and limits
  (`docs/demo/virtax-python-film-short.chapters.txt`); full-cut chapters:
  `docs/demo/virtax-python-film.chapters.txt`
- Simulated overview (89 s full cut): `docs/demo/virtax-python-film.mp4`
- Captions: `docs/demo/virtax-python-film.srt`

- Landing page: https://tejas0111.github.io/virtax-python/
- Interactive replay: https://tejas0111.github.io/virtax-python/replay.html
- Fleet Cut step-through: https://tejas0111.github.io/virtax-python/fleet.html
