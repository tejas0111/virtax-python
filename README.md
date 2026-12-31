# virtax-flow — Restore your app without losing acknowledged orders.

**[Verification guide](docs/VERIFICATION.md)** · [Live site](https://tejas0111.github.io/virtax-python/) · [Proof Lab](https://tejas0111.github.io/virtax-python/proof-lab.html) · [1:49 film (29 Dec)](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4) · [Verify offline](#verify-evidence-offline) · [Quick start](#quick-start-60-seconds) · [Architecture](#architecture) · [Real vs simulated](#limitations-and-prior-art)

## What this is / why it matters

**A Python toolkit for coordinated virtax VM checkpoints.** Restoring services separately can leave their ledgers disagreeing. Fleet Cut closes your application’s admission gate, drains active writes and captures cooperating services behind one barrier. Your application must enforce the fence; post-Resume writes are outside the captured point.

**Strongest workload proof — [30 Dec 2026 concurrent SQLite run](docs/demo/concurrent-2026-12-30/REPORT.md).** With eight clients writing orders, Fleet Cut restored **42,112 matching rows on each tier**, including all **41,984 pre-cut acknowledgments**. Fresh servers accepted **64 more orders** and all three databases still matched at **42,176 rows**. Real single-worker 0.1.25/rules-13 cluster; operator-captured, not external attestation.

**Latest release proof — [31 Dec 0.1.27 / rules 15](evidence/cluster-2026-12-31-0127/README).** Conformance **13/13**; live transaction consistent (**64 pre-orders → 66 restored rows/tier → next order 67**); Fleet Cut consistent; **three recovery drills** recovered. Strict four-report bundle, separate from—not a rerun of—the eight-client experiment.

**Methodology matters.** In the paired benchmark, independent-arm restored forks can advance before the first read while Fleet Cut forks wait fenced. **4/10 vs 0/10** describes these run procedures, not capture-time corruption or superiority. [Benchmark methodology](docs/FLEET_CUT.md#paired-live-benchmark).

### First success: verify real evidence, no install

```sh
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -B scripts/verify_evidence.py --concurrent --explain
```

No install or cluster required (Python 3.10+). Expect `PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0`.
The [offline verifier](#verify-evidence-offline) checks all 13 events in the [raw driver log (gzip)](docs/demo/concurrent-2026-12-30/raw-run.log.gz) against the [run JSON (gzip)](docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz). These are operator-captured results, not external attestation. [Recorded CI test results](#tests): **1,516 collected; 1,509 passed on Python 3.10–3.11; 1,508 passed on Python 3.12–3.13** (version-specific skips below).

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![CI](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml/badge.svg)](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml)
[![site: live](https://img.shields.io/badge/site-live-brightgreen)](https://tejas0111.github.io/virtax-python/)

**See the proof.** [68-second launch film](https://tejas0111.github.io/virtax-python/#film) — native 1080p60 motion reconstruction of recorded evidence, **not live telemetry**. [Actual 1:49 screen recording](https://tejas0111.github.io/virtax-python/#live-recording) — separate 29 Dec live run. [Interactive Proof Lab](https://tejas0111.github.io/virtax-python/proof-lab.html) · [Full-size results chart (SVG)](site/assets/v11-proof-chart.svg).

[![virtax-flow homepage: restore your app without losing acknowledged orders; recorded evidence and native 1080p60 launch film](docs/demo/screens/index.png)](https://tejas0111.github.io/virtax-python/)

## Quick start (60 seconds)

Start with the **real offline verifier above**. To explore the protocol locally without a cluster, install and run this explicitly **simulated Fleet Cut**:

```bash
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 examples/fleet_cut.py
```

Expected simulation output:

```text
independent captures: web=1,db=2,cache=3 (inconsistent)
fleet cut protocol: web=3,db=3,cache=3 (points ready), resumed -> web=4,db=4,cache=4
```

The simulation also prints generated point IDs. “Points ready” is a protocol result; application consistency still needs workload verification.

Run `pytest -q` separately for the [full suite](#tests).

<details>
<summary>Against a real cluster: connect and launch a web server</summary>

```bash
export VIRTAX_API=https://api.example.com     # or a control node: 10.0.0.10:7400
export VIRTAX_API_KEY=...                    # from `vx key create`
python3 -c "import virtax_flow; print(virtax_flow.connect().cluster.version().build)"
```

```python
import virtax_flow

client = virtax_flow.connect()                       # reads VIRTAX_API and VIRTAX_API_KEY
network = client.network.create(name="web")
boot = client.image.oci("docker.io/library/busybox:1.37")
machine = client.machine.create(
    boot.id,
    args=["httpd", "-f", "-p", "8080"],
    devices=[client.machine.device.net("eth0", network.id)],
    wait=True,
)
try:
    print(client.machine.exec(machine.id, ["hostname"]).text)   # web-1
finally:
    client.machine.stop(machine.id)
    client.machine.until(machine.id, "stopped", timeout=60)
    client.machine.remove(machine.id, disks="all")
    client.network.remove(network.id)
    client.close()
```

</details>

## Architecture

A point captures one machine. Fleet Cut coordinates several points by closing admission, draining active requests and waiting for every point to be ready before resuming the original writers. The application must enforce the fence. The restore check then compares the client’s acknowledgments with the orders and payloads on each tier.

[![30 Dec 2026 concurrent SQLite run: Fleet Cut coordinates two data guests while a separate client guest records acknowledgments.](docs/architecture.svg)](docs/ARCHITECTURE.md)

[Architecture and sequence diagram](docs/ARCHITECTURE.md) · [Failure handling and recovery](docs/ARCHITECTURE.md#failure-handling-and-recovery) · [Full-size diagram](docs/architecture.svg)

| Layer | What it does |
| - | - |
| `virtax_flow.client` / `virtax_flow.aio` | Endpoint rules, auth metadata, typed errors, waits, streams, namespaces |
| `virtax_flow.models` | Pythonic views (`Machine`, `Disk`, `Point`, `PublicPort`, `ExecResult`) with `.raw` for the full protobuf |
| `virtax_flow._pb` | Stubs generated from vendored official protos (`proto/`) |
| `virtax_flow.testing` | Fake control plane: machine/disk/point/network/port/range/cluster events/exec/fs |

## Concurrent SQLite: restore and repair

**Concurrent SQLite run (30 Dec 2026, 230.917 s).** On a single-worker virtax 0.1.25 cluster with the 0.1.27-synced source, eight concurrent clients drove three real SQLite WAL databases (`web` + `cache` on one guest, `db` on a second; max 9 active requests; payload-aware digests). Spaced independent captures restored web/cache at **135** rows and db at **276**, keeping all 126 pre-capture acknowledgments but missing **145 of 154** window orders from web. All five immediate back-to-back concurrent trials (no forced gap) also diverged (web/cache vs db: 921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774). These are five observations on one stream, not a failure-rate estimate.

**Repair stops at the restored db.** Replaying its durable order log over the restored network brought web and cache into agreement with db: **276 / 276 / 276** equal rows (141 rows repaired per derived tier, 0 conflicts, one payload SHA-256). Replay is idempotent, but **4 of the 154 window acknowledgments** were for IDs missing from db too. Those orders remain unrecovered.

**To preserve pre-cut orders, coordinate before capture.** Fleet Cut saw **27** client-visible `busy` refusals, drained, and restored **42,112 / 42,112 / 42,112** equal rows (same SHA-256 over id+payload) covering all **41,984** pre-cut and **128** window acknowledgments; fresh web/db servers on the restored files then served a **64-order** concurrent batch over the restored network path, leaving all three at **42,176 / 42,176 / 42,176** (`acked=64, errors=0`). [Report](docs/demo/concurrent-2026-12-30/REPORT.md) · [run JSON (gzip)](docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz) · [detail](docs/CONCURRENT_SQLITE.md).

## Verify evidence offline

Use Python 3.10+ from the repository root. No install or cluster is needed. The [30 Dec manifest](docs/demo/concurrent-2026-12-30/MANIFEST.json) covers the report, JSON and [raw driver log (gzip)](docs/demo/concurrent-2026-12-30/raw-run.log.gz).

The verifier hashes the compressed files, decompresses them automatically, then checks the order and metrics of all 13 events in `raw-run.log.gz` against `concurrent-orders.json.gz`. ISO-8601 timestamps must include a time zone and never move backwards. It also compares the trailing stdout JSON summary with the run JSON for status, duration, cleanup, independent checkpoints, Fleet Cut and fresh writes. `--explain` prints the checked results for the spaced split, five immediate trials, recovery, Fleet Cut and fresh writes.

```sh
python3 -B scripts/verify_evidence.py --concurrent --explain
python3 -B scripts/verify_evidence.py --film
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
python3 -B scripts/verify_evidence.py
```

| Evidence, in command order | Expected result |
| --- | --- |
| 30 Dec 2026 concurrent SQLite run | `PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0` |
| 29 Dec live run ([film manifest](docs/demo/live-fleet-0125/MANIFEST.json), including raw x11grab capture and run JSON) | `PASS: film artifacts, 8 hashed files, build 14b855de77d891b0` |
| 28 Dec rules 13, including capacity artifacts | `PASS: 24 JSON files passed, build 14b855de77d891b0` |
| 26 Dec rules 10, pinned to 0.1.21 | `PASS: 24 JSON files passed, build 8c7846ee18fee6db` |

[Coverage](evidence/README.md) · [Tamper tests](tests/test_verify_evidence.py) · `make verify` runs the full gate plus all offline checks.

The 28 Dec bundle procedure (virtax 0.1.25, rules 13) is at the top of [Reproduce all](docs/REPRODUCE_ALL.md#latest-run--28-december-2026-virtax-0125-rules-13) and also documents `scripts/make_manifest.py` for generating the bundle's SHA-256 manifest (operator-run integrity hashes, not an external attestation).

## Recordings and provenance

**[Watch the live-run film](docs/demo/live-fleet-0125/live-fleet-0125.mp4)** — **1:49 actual screen recording** of a live Fleet Cut run on the real **29 Dec 2026 virtax 0.1.25 (rules 13, build `14b855de77d891b0`)** cluster: four microVMs, independent checkpoints, then Fleet Cut. This run reported pre-cut **5,446** acknowledged orders, restored ledgers equal at **5,456**, fresh-stack order **5,457** accepted on every tier, and acknowledged orders missing with staggered independent points — [run JSON](docs/demo/live-fleet-0125/live-transaction-fleet.json). 1080p H.264 + AAC neural narration, burned captions; real-time boot wait skipped (labelled), 1.5× then 2.5× speed, terminal output unedited. [Transcript](docs/demo/live-fleet-0125/transcript.txt) · [Captions SRT](docs/demo/live-fleet-0125/captions.srt) / [VTT](docs/demo/live-fleet-0125/captions.vtt) · [Production notes and provenance](docs/demo/live-fleet-0125/REPORT.md).

**28 Dec 2026 evidence bundle** — product-release motion reconstruction of the checked **28 Dec 2026 virtax 0.1.25 (rules 13)** evidence bundle. [Transcript](docs/demo/winning-proof-0125/transcript.txt) · [Captions SRT](docs/demo/winning-proof-0125/captions.srt) / [VTT](docs/demo/winning-proof-0125/captions.vtt) · [Notes and sources](docs/demo/winning-proof-0125/REPORT.md). Earlier [26 Dec 2026 0.1.21 (rules 10) film](evidence/cluster-2026-12-26/) is kept only for comparison; its numbers are 26 Dec data.



## Versions and run scope

| Component | Version |
| --- | --- |
| Source, vendored protos and SDK adapter | **virtax 0.1.27** source sync (rules 15); descriptors byte-identical to official **0.1.27** (30/30), 27/27 dual-SDK checks against official 0.1.27, live 0.1.25 differential 0 differences ([upgrade notes](docs/UPGRADE_NOTES.md)) |
| [Concurrent SQLite run (30 Dec 2026)](docs/demo/concurrent-2026-12-30/REPORT.md) | **virtax 0.1.25**, build `14b855de77d891b0`, rules 13, one worker; client synced to 0.1.27 |
| Prior real-cluster evidence bundle (24 JSON, 28 Dec 2026) | **virtax 0.1.25**, build `14b855de77d891b0`, rules 13 — single-node KVM 8 vCPU / 32 GiB, 2 members (`worker-0` + `ingress-0`), one worker; includes a rules-13 capacity-gate run with conservative shared-layer accounting |
| Earlier pinned bundle (24 JSON, 26 Dec 2026) | **virtax 0.1.21**, build `8c7846ee18fee6db`, rules 10 — kept pinned to that build for reproducibility |
| [Separate client check, 27 Dec](evidence/client-2026-12-27/conformance.json) | **13/13** with 0.1.23-synced virtax-flow source against the **0.1.21 server**, not a rules-12 or rules-13 run |
| Fake control plane, local demos, historical 58 s / 89 s films | simulated and labelled; the current 68 s launch film is a motion reconstruction of recorded real evidence, not live telemetry |

**Capacity rules in one line.** Under rules 12 a disk whose worker lost its newest writes carries `lost`, the capacity gate blocks its point with `disk_lost`, and discovery skips it. Under rules 13 the gate accepts the generation with conservative shared-layer accounting: physical slots minus distinct demanded points, capped at demand (`layer_accounting="conservative_shared_layers"`), because node inventory exposes no layer graph — a conservative bound, not an exact cluster fit. Rules 13 also lets captures of ended runs fail explicitly, blocks doubtful disks and counts shared memory layers per worker; descriptor agreement is not permission to use rules-12 sizing. See [UPGRADE_NOTES.md](docs/UPGRADE_NOTES.md).

## Earlier transaction and continuity checks

**Prior transaction run — 28 Dec 2026, on virtax 0.1.25 (build `14b855de77d891b0`, rules 13):** independent checkpoints restored web, db and cache at 6 / 34 / 42 and a fresh stack rejected order 7; Fleet Cut restored all three at 5,404 and persisted order 5,405 on every tier.

In that 28 Dec run, both methods kept every order acknowledged before capture: 6 of 6 for the independent points and 5,396 of 5,396 for Fleet Cut. They differed in whether the restored ledgers agreed. All 43 orders acknowledged **during** the 1.044 s independent capture window were absent from the earliest tier; Fleet Cut restored 5,404 equal on all tiers and persisted order 5,405. The full cut-window accounting is in the table below and [docs/TRANSACTION.md](docs/TRANSACTION.md).

[Fleet Cut](docs/FLEET_CUT.md) uses virtax guest services to stop new orders, drain admitted work and capture every tier behind one barrier. In the [28 Dec real TCP test](docs/TRANSACTION.md), web, db and cache ran in separate guests on one physical worker; a fourth guest sent one order at a time outside the cut.

| Restore | Last order on web / db / cache | Fresh services from restored ledger bytes |
| --- | --- | --- |
| Independent points, back-to-back (1.044 s span) | 6 / 34 / 42 | Rejected order 7; 43 of 43 capture-window acks missing from earliest tier |
| Independent points, staggered (separate run) | 2,672 / 3,347 / 4,011 | Rejected order 2,673; 1,337 acknowledged orders missing (range 2,673–4,009) |
| [Fleet Cut](evidence/cluster-2026-12-28-0125/transaction-fleet.json) | 5,404 / 5,404 / 5,404 | Persisted order 5,405 on all three tiers |
| **Restored fork, established TCP session** | **Same connection on local port 41222, no errors** | **Restored ledgers equal; continued from ack 171 to 183 (contiguous 172–183, total 183; the original served to 251)** |

Compare like windows: the 43 counts capture-window orders absent from the earliest independent tier (both methods kept all pre-capture acknowledgments); Fleet Cut's 0 / 5,396 counts pre-snapshot acknowledgments lost. The drain is **application-cooperative**: the workload checks the fence per order and drains active requests; without an admission gate, `consistent` certifies only the RPC protocol, not transactional invariants.

The matched 1.914 s window (pre-snapshot to the Fleet Cut call's return) recorded 10 further acknowledgments and 1 `busy` refusal. The restored ledgers include 8 of those 10 (5,404 = 5,396 + 8) and every pre-snapshot acknowledgment; the other 2 (orders 5,405–5,406) follow the restored prefix and appear among the 7,258 orders observed after Resume. Per-ack client timestamps (`cut_window_ack_times`; `cut_window_acks_in_restored` = 8; `cut_returned_after_seconds` 1.911) place the first 8 at cut start and the last 2 after Resume — a consistency pattern, not independent clock proof. [Inspect the experiment](docs/TRANSACTION.md). Admission control is real in that run: web checks the fence on every order, refuses new work with `busy`, and the hook waits for that refusal before stopping the request loop; admission stays closed until Resume. **Guarantee boundary:** Fleet Cut preserves every order acknowledged before admission closes at Quiesce. Writes accepted after Resume while the cut call is still returning are post-cut writes outside the captured point — restoring rolls them back. In the checked run the restored ledgers retain all 5,396 pre-snapshot acknowledgments and 8 of the 10 cut-window acknowledgments; the 2 excluded acknowledgments are timestamped after Resume (a client-timestamp consistency pattern, not independent clock proof; there is no separate server-side admission log). The [rollback horizon experiment](docs/HORIZON.md) is a separate SQLite schema-migration compatibility check, not evidence about post-Resume writes. The fresh-stack test started fresh services from restored ledger bytes; the fork and session tests resume live processes and sockets.

**Restored forks resume live state.** Real forks of the three Fleet Cut points kept cut ownership, were confirmed stopped before Resume, then resumed through the guest service and accepted order **209 over TCP** on the restored web fork, with equal ledgers on all three tiers (208 → 209) — [fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json). In the separate session test, one restored fork continued the same established TCP connection (local port 41222, no client errors) from ack **171 to 183** while the original kept serving to **251**, with restored ledgers equal — [session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json).

**Which test resumes what?** Three separate real-cluster checks make each limit explicit:

| Proof | Topology | What survives the restore |
| --- | --- | --- |
| `transaction-fleet.json` (fresh stack) | 3 networked tier guests + external client | **Ledger bytes only** on one fresh guest: bounded stack rejects order 7; Fleet Cut stack accepts and persists 5,405 on all tiers |
| `fork-continue-live.json` | 3 networked tier guests + external client | **Real stopped processes in three restored forks**; guest-service Resume wakes them and the restored web fork accepts order **209** over a new TCP connection (208 → 209) |
| `session-continue-live.json` | 1 guest, 3 loopback tiers, one persistent client | **Ledger + established TCP connection**: same socket continues on the restored fork 171 → 183, no errors; original kept serving to **251** |

**Capture policy.** Use **Fleet Cut** whenever acknowledged orders must survive a rollback (all 5,396 preserved). Use **back-to-back independent captures** only for disposable/dev snapshots (43 of 43 capture-window acks lost in 1.044 s). **Staggered/spaced captures** are a diagnostic baseline for torn restores (1,337 missing), not a restore strategy. When live processes or sockets must continue, use **restored forks + guest-service Resume**; a fresh stack from ledger bytes alone rejects order 7 unchanged.

**Bring your own app fence.** [`virtax_flow.fence`](docs/FENCE_ADAPTER.md) is a stdlib-only reference adapter — `AdmissionFence.admit()`, `close_admission()`, `drain()`, durable `FenceStore`, quiesce timeout tokens and participant resume agreement — runnable in guest hooks or tests (`examples/transaction_fence.py`).

**Can a rollback hide an order?** In a separate [SQLite migration](docs/HORIZON.md), the new reader passed throughout; the old reader missed acknowledged `order-42` at boundary 2 and recovered at 3. With a dual-write trigger, both passed all four boundaries. Eight real memory points produced eight warm forks, each inheriting its parent’s SQLite TEMP session marker.

## Recovery and paired benchmark

**[Coordinator recovery](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, the three full drills took 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points); the first recovery call took 0.084 s, 0.245 s and 0.211 s respectively. All replays succeeded, and every recovery pass certifies its journaled point set (present or already removed, owned by the journal machine, cut-labeled).

**[Paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark) — observational only.** Ten trials with arm order alternating by trial: independent epochs diverged in 4/10 pairs; Fleet Cut matched in 10/10 (0/10 divergence). Median total time 1.423 s (p95 1.663 s) independent vs 2.220 s (p95 2.378 s) Fleet Cut in this small sample — Fleet Cut costs **+0.797 s** median here for the coordinated fence/drain path, the reliability–latency trade-off. It is a first-read metric: independent restored forks keep running and can advance before the read while Fleet Cut forks wait for Resume, so it is **not** a capture-time consistency rate and does not establish superiority — the capture-time evidence is the restored-ledger comparison in the table above. [Trial data](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

## More workflows and evidence

`virtax_flow` 0.1.0 installs alongside the official [virtax](https://virtax.dev) 0.1.27 Python SDK (protos synced to 0.1.27; do not mix a different official proto version in the same process). The [guest service](docs/GUEST_SERVICE.md) runs capture commands and audits hooks. A durable journal supports `fleet-cut --recover`.

| Question | How to answer it |
| --- | --- |
| Which interleaving loses an update? | [Schedule Explorer](docs/SCHEDULES.md) runs legal actor orders on forks. In the [latest real counter run](evidence/cluster-2026-12-28-0125/schedules.json), 2 pass and 4 fail; one adjacent swap explains the difference. |
| Can every requested fork fit after a worker loss? | The read-only [N−1 capacity gate](docs/CAPACITY.md) discovers ready same-memory points, uses max-flow for placement, a minimum cut to explain shared shortages, and an `advice` block (slots missing, extra workers, warm-copy targets, drain-safe workers); `--apply-warm-copies` applies targets and re-evaluates once. The [28 Dec rules-13 run](evidence/cluster-2026-12-28-0125/capacity-gate.json) returned `deficit` with no issues (two 640 MiB points, 12 forks demand; `worker-0` `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline fits 12/12, warm flow 0 leaves 12 missing; advice: 1 additional 12-slot worker); the [26 Dec rules-10 run](evidence/cluster-2026-12-26/capacity-gate.json) stays pinned. An [exhaustive oracle](tests/test_capacity_flow.py) checks small cases. |
| Why is the port open but the worker dead? | The [memory-only demo](docs/LIVE_STATE.md) pinpoints step 3 even though TCP 8080 still listens and all three file hashes match. |

**Verified on a real single-node virtax 0.1.25 cluster** (build `14b855de77d891b0`, rules 13; KVM 8 vCPU / 32 GiB; members `worker-0` + `ingress-0`, 1 worker): `conformance` 13/13, live dual-SDK differential 0 differences, guest hooks `verified`, three-machine Fleet Cut `consistent` (3 points; 88.23 s), restored forks accepting order 209, state-fidelity identical, benchmark medians cold boot 1.848 s / capture 0.0946 s / disk copy 0.00205 s / start 0.0231 s, schedules 2 pass / 4 fail, horizon 2 → 3, and 24 JSON reports passing the verifier. Fresh 30 Dec rechecks with the 0.1.27-synced source against the same 0.1.25 cluster: `conformance` **13/13**, guest-hooks `verified`, live recovery `consistent`, Fleet Cut transaction run `consistent` in **204.42 s** (pre-cut 5,391 → restored 5,399 equal → next order 5,400 accepted; cleanup ok), restored forks accepted order 206 over TCP (`consistent`, 107.998 s), and one established TCP session continued on the restored fork from ack **162 to 166** while the original reached 260 (`consistent`, 37.789 s). Multi-worker placement/failover is tested in-process up to 128 points/workers but **untested on real hardware** (one-worker host). [28 Dec reports](evidence/cluster-2026-12-28-0125/) · [Earlier pinned reports](evidence/cluster-2026-12-26/) · [Measured numbers](docs/BENCHMARKS.md).

**Quick links.** [Verification guide](docs/VERIFICATION.md) · [Transaction experiment](docs/TRANSACTION.md) · [Fleet Cut](docs/FLEET_CUT.md) · [Capacity gate](docs/CAPACITY.md) · [Upgrade notes](docs/UPGRADE_NOTES.md) · [Reproduce all](docs/REPRODUCE_ALL.md) · [Evidence coverage](evidence/README.md) · [Architecture](docs/ARCHITECTURE.md) · [API coverage](docs/API_COVERAGE.md) · [Tutorial](docs/TUTORIAL.md) · [Landing page](https://tejas0111.github.io/virtax-python/) · [Docs site](https://tejas0111.github.io/virtax-python/docs.html).

| More evidence | Source |
| - | - |
| **Earlier real-cluster recording** | [live-fleet-0125.mp4](docs/demo/live-fleet-0125/live-fleet-0125.mp4) · [transcript](docs/demo/live-fleet-0125/transcript.txt) · [provenance notes](docs/demo/live-fleet-0125/REPORT.md) |
| **Earlier pinned 0.1.21 bundle (24 JSON)** | [evidence/cluster-2026-12-26/](evidence/cluster-2026-12-26/) · verify with default `python3 -B scripts/verify_evidence.py` |
| **Interactive replay (fake plane)** | [Step through 204 recorded events](https://tejas0111.github.io/virtax-python/replay.html) · [Step through a Fleet Cut](https://tejas0111.github.io/virtax-python/fleet.html) |
| **Cross-SDK wire check** | 27/27 semantic checks agree on the fake ([report](docs/VERIFICATION.md)); differential against official 0.1.25 has 0 differences |

## Limitations and prior art

- **Single-worker real cluster.** All real-cluster numbers come from one KVM host with one `virtax-worker` (0.1.27/rules 15 rechecks; earlier captured bundles rules 13 and rules 10). Multi-worker placement/failover is tested in-process but **untested on real hardware**.
- **Independent captures can lose acknowledged orders** (43 of 43 back-to-back, 1,337 staggered). Use Fleet Cut to restore confirmed orders.
- **Certified drain needs application cooperation**: guest-service quiesce/resume hooks plus an admission gate (reference `AdmissionFence`).
- **Fresh stack vs live state.** Fresh stacks from ledger bytes reject order 7; continuing processes or sockets needs restored forks + guest-service Resume.
- **Simulated vs real.** Historical 58 s / 89 s films, replay, Fleet Cut step-through and `examples/` use the fake plane; the current 68 s launch film is a motion reconstruction of recorded real 30 Dec evidence (not live telemetry); the 24 JSON reports per bundle are real-cluster artifacts; the 1:49 live-run film is an actual screen recording of a live 29 Dec 0.1.25 run, and the 87 s summary film is a motion reconstruction of the checked 28 Dec 0.1.25 run.

## 31 Dec 2026 · 0.1.27/rules-15 evidence
The single-worker cluster was upgraded to 0.1.27/rules 15. Conformance passed 13/13; the live transaction run was consistent in **55.052 s** (64 pre-orders, 66 restored rows on each tier, fresh-stack order 67 accepted; 94 post-orders observed on the original), and Fleet Cut was consistent. The transaction JSON does not record `max_active`; 66 is a ledger length, not concurrency. Build `c4473dc9b62ba4b2`. [Conformance JSON](evidence/cluster-2026-12-31-0127/conformance-0127.json) · [Live transaction JSON](evidence/cluster-2026-12-31-0127/live-transaction-0127.json) · [SHA256SUMS](evidence/cluster-2026-12-31-0127/SHA256SUMS) · [Run narrative](evidence/cluster-2026-12-31-0127/README). This is separate from the 30 Dec concurrent SQLite run (0.1.25 cluster, rules 13) and the 28 Dec rules-13 bundle.

## Launch film · 68 seconds · native 1080p60
[Watch the launch film](site/assets/launch-film.mp4) · [Poster](site/assets/launch-film-poster.jpg) · [Captions](site/assets/launch-film.vtt) · [Sources, disclosure and production report](docs/demo/launch-film/REPORT.md). Motion reconstruction of recorded evidence, not live telemetry. The actual screen recording remains [separately available](docs/demo/live-fleet-0125/live-fleet-0125.mp4).
- **Prior art.** Individual fork workflows and scheduling/rollback checks have prior art; this entry claims the combination of guest capture controls, Fleet Cut recovery/continuity, repeatable diagnosis, capacity advice and an offline verifier in one SDK.

## Five minutes

From the repository root, run these demos individually. No KVM, root or external server is needed. **Schedules and horizon intentionally exit 1** when they reproduce the expected failure.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m virtax_flow guest-hooks --simulate
python3 examples/fleet_cut.py
python3 examples/transaction_fleet.py    # real web/db/cache TCP services, acknowledged orders
python3 scripts/fence_workload_demo.py   # real Linux processes, no VM
python3 -m virtax_flow schedules examples/schedules-lost-update.json --simulate  # expected exit 1
python3 -m virtax_flow horizon examples/horizon-rollback.json --simulate        # expected exit 1
python3 examples/memory_live_state.py
python3 -m virtax_flow bisect examples/bisect-scenario.json --simulate
```

SDK tour and repository checks:

```bash
python3 examples/demo.py
python3 examples/speculate.py
python3 examples/lineage.py   # Mermaid fork provenance from events
./scripts/check.sh          # lint, types, tests, replay verifier, film, site links, secret scan
python3 -m http.server -d site  # landing page, interactive replay and docs on :8000
```

### On a real cluster

**Capacity gate without editing a manifest:** `python3 -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json` discovers ready same-memory points (read-only `Point.List`), runs the N−1 proof and saves the generated manifest; use `--points pnt_a,pnt_b` to choose explicitly.

**Actions → "live cluster proof" → Run workflow** defaults to `mode=remote` with `VIRTAX_API` and `VIRTAX_API_KEY` secrets; no KVM needed. `mode=install` needs a KVM-capable `runner` with kernel 6.17+ to provision single-node virtax 0.1.21, plus a pullable [guest service image](docs/RUNNING_ON_A_CLUSTER.md) via `guest_service_image`. Both modes and `./scripts/prove-live.sh` produce twelve reports: `conformance`, `benchmark`, `differential`, `bisect`, `state-fidelity`, `lineage`, `schedules`, `horizon`, `guest-hooks`, `fleet-cut`, `transaction-live` (single guest) and `transaction-fleet` (three networked guests + client), plus `cluster-info.txt` in Actions (the local script writes the twelve JSON reports; add metadata per [Reproduce all](docs/REPRODUCE_ALL.md)). Fleet Cut creates three machines when `virtax-flow` is registered, verifies quiesce/resume audits, labels and cleanup, or writes an honest `unavailable` report. Schedules/horizon must exit 1 with successful cleanup; `guest-hooks --optional` reports `verified` only with hook evidence. See [cluster setup](docs/RUNNING_ON_A_CLUSTER.md).

`python3 -m virtax_flow doctor` checks address, connection, build and leader (never prints the key); `conformance` runs 13 semantic checks with `--json report.json`; `state-fidelity --json state-fidelity.json` measures real `/proc` processes, sockets, memory and hashes across a point and warm fork ([state fidelity](docs/GUEST_STATE.md), [guest service](docs/GUEST_SERVICE.md)). Use the [N-1 capacity gate](docs/CAPACITY.md) with [example point IDs](examples/capacity-fleet.json) for fits now and after one worker loss. `scripts/differential.py` runs both SDKs on the fake: 27/27 checks agree (validating client agreement, not cluster fidelity); it caught a real bidi-stream initial-metadata interop defect.

Judging? [`docs/VERIFICATION.md`](docs/VERIFICATION.md) is the short path through the entry.

## Why

Each fork starts from the same running state, so you can vary actor order, reader version or health check without rebuilding the environment. The primitive supports warm-VM diagnosis (bisect isolates destructive checks on fresh forks), speculative execution, Fleet Cut across machines, warm-VM tests, and a fake control plane speaking real protobuf services over a real gRPC socket so everything runs in CI without KVM.

Use `virtax_flow.adapt()` for [supported workflows on the official Python SDK](docs/COEXISTENCE.md), or the bundled sync and async clients covering [every control API service group](docs/API_COVERAGE.md): same endpoint rules as `vx` (`https://name` → ingress 443, bare name → control nodes 7400, `VIRTAX_API`/`VIRTAX_API_KEY`), same failure classes and `vx` exit codes parsed from `grpc-status-details-bin` into typed codes with fields, event-driven waits (`machine.until`, `machine.watch`, `cluster.leader`), real streaming `exec` and file reads/writes, and sync **and** async clients.

## What the SDK does with virtax

Every operation is a real call of the API's own services (`virtax.control.*`), not a re-implementation: machines from OCI images, streaming `Inside/Exec`, `Fs/Read`/`Fs/Write`, fork in four steps (`Machine/Capture` → `Disk/Copy` → `Machine/Create`), event-driven waits (`machine.until` follows `Cluster/Events`), and typed failures (`VirtaxError.failure.class_`, `.code`, `.type`). Full API coverage and runnable samples: [`docs/API_COVERAGE.md`](docs/API_COVERAGE.md), [`docs/TUTORIAL.md`](docs/TUTORIAL.md), `examples/`.

## Many futures, one winner

`virtax_flow.speculate` runs the same starting state N ways and keeps the winner; each branch resumes from the same running memory, so alternatives cost a copy-on-write disk, not a boot (`explore`/`race`, async `aexplore`/`arace`, `keep_winner=True`). `compare`, `canary` and `minimize` are covered in [`docs/BISECT.md`](docs/BISECT.md) and `examples/speculate.py` (no cluster needed).

## Use it with the official `virtax` SDK

`virtax_flow` installs alongside boxd's official `virtax` Python SDK; `adapt(official_client)` runs the workflows directly. `tests/test_compat.py` runs bisect, explore, compare, canary and lineage on the official client against the same fake. Official SDK methods lack some per-call workflow timeouts, so `adapt()` enforces `timeout=` client-side (typed `unavailable/timed-out` — a timed-out mutation may still land on the server). See [`docs/COEXISTENCE.md`](docs/COEXISTENCE.md).

## Find the broken step, without replaying the prefix

`virtax_flow.bisect` is checkpointed binary search over running virtax machines. Each step runs **once**; its state (memory included) is held as a point, and a health check runs on a warm fork. `python3 -m virtax_flow bisect examples/bisect-scenario.json --simulate --strategy checkpointed` finds `first bad step: 6 of 8` with 6 checks and 9 points instead of 36 prefix replays. `abisect`, `minimize` (ddmin over forks), cost-driven `--strategy auto`, labels and accounting are in [`docs/BISECT.md`](docs/BISECT.md).

## Warm VMs for tests

A point is a machine at an instant, memory included. `virtax_golden` is a machine prepared once per session (override the fixture with the services and data your tests need); `virtax_sandbox` is a fork of it, fresh for each test and removed after:

<!-- test: warm -->
```python
def test_checkout(virtax_client, virtax_sandbox):
    # Your suite runs in a warm fork of the golden machine.
    answer = virtax_client.machine.exec(virtax_sandbox.id, ["hostname"])
    assert answer.ok and answer.text.strip() == virtax_sandbox.name
```

Async tests use `avirtax_client` / `avirtax_sandbox`; override `virtax_client` in `conftest.py` to point the kit at a real cluster. Virtax publishes its own medians — capture 0.118 s, disk copy 0.052 s, start from point 0.087 s, cold boot 0.685 s ([docs](https://docs.virtax.dev/internals/performance.md)) — on their hardware, not ours. Both fixtures come from the pytest plugin, which registers on install (`-p no:virtax` disables it):

<!-- test: branches -->
```python
from virtax_flow import connect
from virtax_flow.testing import control

with control() as cluster:
    client = connect(cluster.endpoint, api_key="test")
    golden = client.machine.create(client.image.oci("busybox").id, wait=True)
    with client.machine.branches(golden.id, count=2) as (a, b):
        assert a.id != b.id              # two machines from one instant
```

## Production behaviour

- **Typed failures** (`MissingError`, `ConflictError`, `ExhaustedError`, `ForbiddenError`, `InvalidError`, `UnavailableError`, all `VirtaxError`) and **retries with backoff** for failures that changed nothing (`no-leader`, `api-unreachable`), never for `outcome-unknown`.
- **Leader fallback** via `connect(follow_leader=True)` / `client.follow_leader()`; one `ClientConfig`; logging under `virtax` (never bodies/keys); interceptors; per-call timeouts; context managers; sync and async.

## The fake control plane

`virtax_flow.testing.control()` starts an in-memory gRPC server implementing cluster services over a real socket: event log, machine files shared by `exec`/`fs`, failure details, and stateful guest models; it is what the hermetic tests and local demos run against (`examples/demo.py`).

## Demo and interactive replay

- The live-run film, 87 s summary film, simulated 58s/89s overview films (from fake-plane runs) are linked above; captions SRT/VTT available. The simulated films come from fake-plane runs, built by `scripts/make_film.py --pillow` and `scripts/film_render.py`. [Paired benchmark](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json) is in the 28 Dec bundle.
- [`replay.html`](site/replay.html) steps through **204 recorded events** from six workflow stages using [`site/assets/trace.json`](site/assets/trace.json); verify with `python3 scripts/record_trace.py --verify`. Against a cluster: `python3 -m virtax_flow bisect examples/bisect-cluster-scenario.json --api "$VIRTAX_API" --max-points 4`.
- Landing page <https://tejas0111.github.io/virtax-python/> (source [`site/index.html`](site/index.html)), docs <https://tejas0111.github.io/virtax-python/docs.html>; static, runs locally with `python3 -m http.server -d site` or `docker compose up site`.

## Project scope

Everything here was written during the hackathon: the sync + async Python SDK; the fake control plane on the same protos with stateful guest models (`virtax_flow.testing.StatefulGuest`), provenance labels and `PointCaptured.of` / `PointReady.of` events; the workflow layer (`speculate`, `compare`, `canary`, `promote`, `bisect`, `virtax_flow.state`); the vendored proto tree synced to `boxd-sh/virtax` tag `v0.1.27` (30 Dec 2026; rules 15), with one documented name collision `protoc` cannot read (`proto/README.md`) and 30/30 descriptors byte-identical to official 0.1.27 via `scripts/check_proto_parity.py`; the docs, 204-event replay, launch film and self-hosted typography. No virtax source was changed.

## Tests

Recorded verification — [CI run 53042280609](https://github.com/tejas0111/virtax-python/actions/runs/53042280609) on commit `fac7296`: **1,516 tests collected; all jobs succeeded, including packaging; ruff and mypy clean**. Python **3.10: 1,509 passed, 6 skipped, 1 xfailed in 211.06 s**; Python **3.11: 1,509 passed, 6 skipped, 1 xfailed in 230.13 s**; Python **3.12: 1,508 passed, 7 skipped, 1 xfailed in 206.78 s**; Python **3.13: 1,508 passed, 7 skipped, 1 xfailed in 179.49 s**. The extra skip on 3.12–3.13 is the headless Chromium DOM check timing out, not a passing browser check. These are pytest suite runtimes, not the full `scripts/check.sh` gate runtime.
The suite collected 1,516 tests without cluster credentials:

```sh
pytest -q
# CI Python 3.10: 1509 passed, 6 skipped, 1 xfailed (211.06 s; 1516 collected)
# CI Python 3.11: 1509 passed, 6 skipped, 1 xfailed (230.13 s; 1516 collected)
# CI Python 3.12: 1508 passed, 7 skipped, 1 xfailed (206.78 s; 1516 collected)
# CI Python 3.13: 1508 passed, 7 skipped, 1 xfailed (179.49 s; 1516 collected)
```

A pytest plugin registers on install, so tests of code built on virtax need no fixture imports (`virtax_client`, `virtax_sandbox`, async variants).
Every claim is traced to a test in `tests/`: event waits and streams (`test_events.py`, `test_streams.py`); fork/branch/exec/files (`test_machine.py`); typed failures, retries, leader fallback and async parity (`test_errors.py`, `test_production.py`, `test_async*.py`); speculate, bisect and cost planner (`test_speculate.py`, `test_bisect.py`, `test_planner*.py`); warm fixtures (`test_pytest_plugin.py`); guest service, Fleet Cut, recovery, fence workload and TCP transaction (`test_guest_service.py`, `test_fleet_cut.py`, `test_fleet_recovery.py`, `test_fleet_workload.py`, `test_fleet_live.py`, `test_transaction_fleet.py`); schedules, horizon, capacity gate/flow oracle, state fidelity, evidence verifier (`test_schedules.py`, `test_horizon.py`, `test_capacity_*.py`, `test_state.py`, `test_verify_evidence.py`); docs, site, CLI, conformance, parser properties, optional cluster smoke (`test_docs.py`, `test_site.py`, `test_cli.py`, `test_conformance.py`, `test_properties.py`, `test_cluster.py`). See [`docs/API_COVERAGE.md`](docs/API_COVERAGE.md) and [`docs/TUTORIAL.md`](docs/TUTORIAL.md). `./scripts/check.sh --coverage` measures coverage (generated stubs excluded); do not use `pytest --cov` because the plugin imports `virtax_flow` first. `ruff` and `mypy` pass in CI.

## Stack and why

Python 3.10+ with modern typing and asyncio; grpcio with generated stubs from official protos; dataclass views with `.raw`; threading + queue for deadline-abandonable waits; grpc.aio for real async; pytest over real gRPC sockets rather than mocks.

## Coverage limits

- Automatic leader discovery is opt-in (`follow_leader=True`); by default the client trusts the connected control node to forward to the leader.
- Client and fake are pure Python; the hermetic suite exercises POSIX process, socket and guest helpers on Linux x86-64. Windows and macOS are untested.
- The fake models API behaviour, not cluster performance or timing under load.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security: [SECURITY.md](SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

Apache-2.0. The vendored protos are from [`boxd-sh/virtax`](https://github.com/boxd-sh/virtax) (upstream license terms apply, see its repository); kept verbatim apart from the one remaining documented name fix in `proto/README.md`.
