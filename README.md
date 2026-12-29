# virtax-flow — Will a restore keep every confirmed order?

**On virtax 0.1.25 (build `14b855de77d891b0`, rules 13), independent checkpoints restored web, db and cache at 6 / 34 / 42 and a fresh stack rejected order 7; Fleet Cut restored all three at 5,404 and persisted order 5,405 on every tier.**

There are two real runs here and their counts differ slightly because a client keeps sending orders while each run executes: the **checked evidence bundle** is the 28 Dec run (Fleet Cut restored **5,404**, next order **5,405**), while the **primary 1:49 screen-recording film** is a separate live 29 Dec run (pre-cut **5,446**, restored **5,456**, next order **5,457**). Both show Fleet Cut restoring equal ledgers with every pre-cut acknowledgement retained; the raw film output is in [`docs/demo/live-fleet-0125/live-transaction-fleet.json`](docs/demo/live-fleet-0125/live-transaction-fleet.json).

Both methods preserved every order acknowledged before capture: 6 of 6 for the independent points and 5,396 of 5,396 for Fleet Cut. The difference was whether the ledgers agreed. Of 43 orders acknowledged **during** the 1.044 s independent capture window, 43 were absent from the earliest tier. In the Fleet Cut arm, a matched 1.914 s window from the pre-snapshot to the call's return (quiesce→capture→resume) observed 10 further acknowledgments and 1 `busy` refusal; the restored ledgers include 8 of those 10 acknowledgments (5,404 = 5,396 + 8) and every pre-snapshot acknowledgment. The other 2 are not in the restored ledgers and their order numbers (5,405–5,406) follow the restored prefix; admission is closed until Resume, so they are acknowledged after Resume and appear among the 7,258 post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 > restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced window saw 1 `busy` refusal. [Inspect the experiment](docs/TRANSACTION.md).

**[Watch the live-run film](docs/demo/live-fleet-0125/live-fleet-0125.mp4)** — **1:49 actual screen recording** of a live Fleet Cut run on the real **29 Dec 2026 virtax 0.1.25 (rules 13, build `14b855de77d891b0`)** cluster: four microVMs, independent checkpoints, then Fleet Cut. This run reported pre-cut **5,446** acknowledged orders, restored ledgers equal at **5,456**, fresh-stack order **5,457** accepted on every tier, and **1,306** acknowledged orders missing with staggered independent points — [run JSON](docs/demo/live-fleet-0125/live-transaction-fleet.json). 1080p H.264 + AAC neural narration, burned captions; real-time boot wait skipped (labelled), 1.5× then 2.5× speed, terminal output unedited. [Transcript](docs/demo/live-fleet-0125/transcript.txt) · [Captions SRT](docs/demo/live-fleet-0125/captions.srt) / [VTT](docs/demo/live-fleet-0125/captions.vtt) · [Production notes and provenance](docs/demo/live-fleet-0125/REPORT.md).

**[Watch the 87 s summary film](docs/demo/winning-proof-0125.mp4)** — product-release motion reconstruction of the checked **28 Dec 2026 virtax 0.1.25 (rules 13)** evidence bundle (back-to-back 6/34/42 and 43 of 43 acks lost, staggered 2,672/3,347/4,011, Fleet Cut 5,396 pre-cut / 5,404 restored / next 5,405, fork 208→209, 4/10 vs 10/10 paired trials, SQLite dual write, 3 recovery drills). [Transcript](docs/demo/winning-proof-0125/transcript.txt) · [Captions SRT](docs/demo/winning-proof-0125/captions.srt) / [VTT](docs/demo/winning-proof-0125/captions.vtt) · [Notes and sources](docs/demo/winning-proof-0125/REPORT.md). The earlier [26 Dec 2026 0.1.21 (rules 10) film](docs/demo/winning-proof.mp4) ([notes](docs/demo/winning-proof/REPORT.md)) is kept for comparison; its numbers (4,663 / 4,649 / 4,664, 110 of 111, median 3.200 vs 4.784 s) are 26 Dec data in [`evidence/cluster-2026-12-26/`](evidence/cluster-2026-12-26/).

**[Live terminal archive](docs/demo/live-run.mp4)** — 139 s uncut capture: single-guest transaction passed; the recovery command failed with `wrong-phase` at 01:43. Archive only, not a successful recovery demo. The three recovered SIGKILL drills are a separate run. [Transcript and provenance](docs/demo/live-run/REPORT.md)

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![CI](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml/badge.svg)](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml)
[![site: live](https://img.shields.io/badge/site-live-brightgreen)](https://tejas0111.github.io/virtax-python/)

| Component | Version |
| --- | --- |
| Source, vendored protos and SDK adapter | **virtax 0.1.23** source sync (rules 12); descriptors byte-identical across official **0.1.23–0.1.25** (30/30 each), 27/27 dual-SDK checks, live 0.1.25 differential 0 differences ([upgrade notes](docs/UPGRADE_NOTES.md)) |
| Latest real-cluster evidence bundle (24 JSON, 28 Dec 2026) | **virtax 0.1.25**, build `14b855de77d891b0`, rules 13 — single-node KVM 8 vCPU / 32 GiB, 2 members (`worker-0` + `ingress-0`), one worker; includes a rules-13 capacity-gate run with conservative shared-layer accounting |
| Earlier pinned bundle (24 JSON, 26 Dec 2026) | **virtax 0.1.21**, build `8c7846ee18fee6db`, rules 10 — kept pinned to that build for reproducibility |
| [Separate client check, 27 Dec](evidence/client-2026-12-27/conformance.json) | **13/13** with 0.1.23-synced virtax-flow source against the **0.1.21 server**, not a rules-12 or rules-13 run |
| Fake control plane, local demos, 58 s / 89 s films | simulated and labelled |

**Capacity rules in one line.** Under rules 12 a disk whose worker lost its newest writes carries `lost`, the capacity gate blocks its point with `disk_lost`, and discovery skips it. Under rules 13 the gate accepts the generation with conservative shared-layer accounting: physical slots minus distinct demanded points, capped at demand (`layer_accounting="conservative_shared_layers"`), because node inventory exposes no layer graph — a conservative bound, not an exact cluster fit. Rules 13 also lets captures of ended runs fail explicitly, blocks doubtful disks and counts shared memory layers per worker; descriptor agreement is not permission to use rules-12 sizing. See [UPGRADE_NOTES.md](docs/UPGRADE_NOTES.md).

Earlier pinned 26 Dec numbers: independent 5 / 25 / 45 vs Fleet Cut 4,663 equal, next order 4,664 persisted; 110 of 111 capture-window acks missing; epoch agreement 5/10 vs 10/10; combined median 3.200 s vs 4.784 s, p95 3.473 s vs 8.260 s ([older trial data](evidence/cluster-2026-12-26/fleet-paired-benchmark.json)).

![virtax-flow site: Fleet Cut restored equal ledgers where independent captures diverged; verifier pass and 1,283 tests](docs/demo/screens/index.png)

[Fleet Cut](docs/FLEET_CUT.md) uses virtax guest services to stop new orders, drain admitted work and capture every tier behind one barrier. In the [real TCP test](docs/TRANSACTION.md), web, db and cache ran in separate guests on one physical worker; a fourth guest sent one order at a time outside the cut.

| Restore | Last order on web / db / cache | Fresh services from restored ledger bytes |
| --- | --- | --- |
| Independent points, back-to-back (1.044 s span) | 6 / 34 / 42 | Rejected order 7; 43 of 43 capture-window acks missing from earliest tier |
| Independent points, staggered (separate run) | 2,672 / 3,347 / 4,011 | Rejected order 2,673; 1,337 acknowledged orders missing (range 2,673–4,009) |
| [Fleet Cut](evidence/cluster-2026-12-28-0125/transaction-fleet.json) | 5,404 / 5,404 / 5,404 | Persisted order 5,405 on all three tiers |
| **Restored fork, established TCP session** | **Same connection on local port 41222, no errors** | **Restored ledgers equal; continued from ack 171 to 183 (contiguous 172–183, total 183; the original served to 251)** |

The coordinated restore included **all 5,396 pre-snapshot acknowledgments** and was a strict prefix of **7,258** orders observed after Resume. The matched cut window (1.914 s from pre-snapshot to the Fleet Cut call's return) recorded 10 further acknowledgments and 1 `busy` refusal; the restored ledgers include 8 of those 10 acknowledgments (5,404 = 5,396 + 8) and every pre-snapshot acknowledgment. The other 2 are not in the restored ledgers and their order numbers (5,405–5,406) follow the restored prefix; admission is closed until Resume, so they are acknowledged after Resume and appear among the 7,258 post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 > restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced window observed 1 `busy` refusal. Admission control is real in that run: web checks the fence on every order, refuses new work with `busy`, and the hook waits for that refusal before stopping the request loop. The fresh-stack next-order test started all three services on one fresh guest from restored ledger bytes; the restored-fork and session tests resume live processes and sockets.

**Restored forks resume too.** Real forks of the three Fleet Cut points kept cut ownership, were confirmed stopped before Resume, then resumed through the real guest service and accepted order **209 over TCP** on the restored web fork, with identical ledgers on all three tiers (208 → 209) — [fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json).

**Session continuity.** A real restored fork continued the same established TCP connection (local port 41222, no client errors) from ack **171 to 183** (contiguous 172–183, total 183), with restored ledgers equal and advancing 171 → 183; the original kept serving to **251**. Restored process memory and its established socket survived the fork alongside all three ledgers — [session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json).

**Which test resumes what?** Three separate real-cluster checks make each limit explicit:

| Proof | Topology | What survives the restore |
| --- | --- | --- |
| `transaction-fleet.json` (fresh stack) | 3 networked tier guests + external client | **Ledger bytes only** on one fresh guest: bounded stack rejects order 7; Fleet Cut stack accepts and persists 5,405 on all tiers |
| `fork-continue-live.json` | 3 networked tier guests + external client | **Real stopped processes in three restored forks**; guest-service Resume wakes them and the restored web fork accepts order **209** over a new TCP connection (208 → 209) |
| `session-continue-live.json` | 1 guest, 3 loopback tiers, one persistent client | **Ledger + established TCP connection**: same socket continues on the restored fork 171 → 183, no errors; original kept serving to **251** |

**Capture policy.** Use **Fleet Cut** whenever acknowledged orders must survive a rollback (all 5,396 preserved). Use **back-to-back independent captures** only for disposable/dev snapshots (43 of 43 capture-window acks lost in 1.044 s). **Staggered/spaced captures** are a diagnostic baseline for torn restores (1,337 missing), not a restore strategy. When live processes or sockets must continue, use **restored forks + guest-service Resume**; a fresh stack from ledger bytes alone rejects order 7 unchanged.

**Bring your own app fence.** [`virtax_flow.fence`](docs/FENCE_ADAPTER.md) is a stdlib-only reference adapter — `AdmissionFence.admit()`, `close_admission()`, `drain()`, durable `FenceStore`, quiesce timeout tokens and participant resume agreement — runnable in guest hooks or tests (`examples/transaction_fence.py`).

**Can a rollback hide an order?** In a separate [SQLite migration](docs/HORIZON.md), the new reader passed throughout; the old reader missed acknowledged `order-42` at boundary 2 and recovered at 3. With a dual-write trigger, both passed all four boundaries. Eight real memory points produced eight warm forks, each inheriting its parent’s SQLite TEMP session marker.

**[Coordinator recovery](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, the three drills recovered in 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points). All replays succeeded, and every recovery pass certifies its journaled point set (present or already removed, owned by the journal machine, cut-labeled).

**[Paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark) — observational only.** Ten trials with arm order alternating by trial: independent epochs diverged in 4/10 pairs; Fleet Cut matched in 10/10 (0/10 divergence). Median total time 1.423 s (p95 1.663 s) independent vs 2.220 s (p95 2.378 s) Fleet Cut in this small sample — Fleet Cut costs **+0.797 s** median here for the coordinated fence/drain path, the reliability–latency trade-off. It is a first-read metric: independent restored forks keep running and can advance before the read while Fleet Cut forks wait for Resume, so it is **not** a capture-time consistency rate and does not establish superiority — the capture-time evidence is the restored-ledger comparison in the table above. [Trial data](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

**Verify evidence offline in one command** (Python 3.10+, no install or cluster). The latest 28 Dec rules-13 bundle has 24 JSON files (including rules-13 capacity artifacts); the earlier 26 Dec rules-10 bundle also has 24:

```sh
python scripts/verify_evidence.py
python scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
```

Earlier pinned bundle: `PASS: 24 JSON files passed, build 8c7846ee18fee6db` · latest bundle: `PASS: 24 JSON files passed, build 14b855de77d891b0` · [Coverage](evidence/README.md) · [Tamper tests](tests/test_verify_evidence.py)

The latest 28 Dec procedure (virtax 0.1.25, rules 13) is at the top of [Reproduce all](docs/REPRODUCE_ALL.md#latest-run--28-december-2026-virtax-0125-rules-13) and also documents `scripts/make_manifest.py` for generating the bundle's SHA-256 manifest (operator-run integrity hashes, not an external attestation).

`virtax_flow` 0.1.0 installs alongside the official [virtax](https://virtax.dev) 0.1.23 through 0.1.25 Python SDK. The [guest service](docs/GUEST_SERVICE.md) runs capture commands and audits hooks. A durable journal supports `fleet-cut --recover`.

| Question | How to answer it |
| --- | --- |
| Which interleaving loses an update? | [Schedule Explorer](docs/SCHEDULES.md) runs legal actor orders on forks. In the [latest real counter run](evidence/cluster-2026-12-28-0125/schedules.json), 2 pass and 4 fail; one adjacent swap explains the difference. |
| Can every requested fork fit after a worker loss? | The read-only [N−1 capacity gate](docs/CAPACITY.md) discovers ready same-memory points, uses max-flow for placement, a minimum cut to explain shared shortages, and an `advice` block (slots missing, extra workers, warm-copy targets, drain-safe workers); `--apply-warm-copies` applies targets and re-evaluates once. The [28 Dec rules-13 run](evidence/cluster-2026-12-28-0125/capacity-gate.json) returned `deficit` with no issues (two 640 MiB points, 12 forks demand; `worker-0` `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline fits 12/12, warm flow 0 leaves 12 missing; advice: 1 additional 12-slot worker); the [26 Dec rules-10 run](evidence/cluster-2026-12-26/capacity-gate.json) stays pinned. An [exhaustive oracle](tests/test_capacity_flow.py) checks small cases. |
| Why is the port open but the worker dead? | The [memory-only demo](docs/LIVE_STATE.md) pinpoints step 3 even though TCP 8080 still listens and all three file hashes match. |

**Verified on a real single-node virtax 0.1.25 cluster** (build `14b855de77d891b0`, rules 13; KVM 8 vCPU / 32 GiB; members `worker-0` + `ingress-0`, 1 worker): `conformance` 13/13, live dual-SDK differential 0 differences, guest hooks `verified`, three-machine Fleet Cut `consistent` (3 points; 88.23 s), restored forks accepting order 209, state-fidelity identical, benchmark medians cold boot 1.848 s / capture 0.0946 s / disk copy 0.00205 s / start 0.0231 s, schedules 2 pass / 4 fail, horizon 2 → 3, and 24 JSON reports passing the verifier. Multi-worker placement/failover is tested in-process up to 128 points/workers but **untested on real hardware** (one-worker host). [Latest reports](evidence/cluster-2026-12-28-0125/) · [Earlier pinned reports](evidence/cluster-2026-12-26/) · [Measured numbers](docs/BENCHMARKS.md).

**Quick links.** [Judging path](docs/REVIEW.md) · [Transaction experiment](docs/TRANSACTION.md) · [Fleet Cut](docs/FLEET_CUT.md) · [Capacity gate](docs/CAPACITY.md) · [Upgrade notes](docs/UPGRADE_NOTES.md) · [Reproduce all](docs/REPRODUCE_ALL.md) · [Evidence coverage](evidence/README.md) · [Architecture](docs/ARCHITECTURE.md) · [API coverage](docs/API_COVERAGE.md) · [Tutorial](docs/TUTORIAL.md) · [Landing page](https://tejas0111.github.io/virtax-python/) · [Docs site](https://tejas0111.github.io/virtax-python/docs.html).

<p align="center">
  <a href="https://tejas0111.github.io/virtax-python/"><img src="docs/demo/cover.jpg" alt="virtax-python launch film cover" width="880"></a>
</p>

| | |
| - | - |
| **Restored forks resume the next order** | [fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json): real forks of the three Fleet Cut points resume stopped in-memory processes and accept order 209 equally on all tiers (208 → 209). |
| **Session continuity** | Same TCP connection (port 41222, restored fork 171 → 183, no errors), restored ledgers equal; original kept serving to 251 — [session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json). |
| **Overview films (simulation)** | [58 s cut](docs/demo/virtax-python-film-short.mp4) · [89 s full cut](docs/demo/virtax-python-film.mp4) · [captions (SRT)](docs/demo/virtax-python-film.srt) |
| **Earlier real-cluster replay (158 s)** | [real-cluster-proof.mp4](docs/demo/real-cluster-proof.mp4) · [transcript](docs/demo/real-cluster-proof-transcript.txt) · [provenance notes](docs/demo/real-cluster-proof-notes.md) · [raw evidence](evidence/cluster-2026-12-26/) |
| **Earlier pinned 0.1.21 bundle (24 JSON)** | [evidence/cluster-2026-12-26/](evidence/cluster-2026-12-26/) · verify with default `python scripts/verify_evidence.py` |
| **Interactive replay (fake plane)** | [Step through 204 recorded events](https://tejas0111.github.io/virtax-python/replay.html) · [Step through a Fleet Cut](https://tejas0111.github.io/virtax-python/fleet.html) |
| **Cross-SDK wire check** | 27/27 semantic checks agree on the fake ([report](docs/research/competition/differential-report.md)); live differential against official 0.1.25 has 0 differences ([evidence](evidence/cluster-2026-12-28-0125/differential.json)) |

## Limitations and prior art

- **Single-worker real cluster.** All real-cluster numbers come from one KVM host with one `virtax-worker` (latest rules 13; earlier pinned rules 10). Multi-worker placement/failover is tested in-process but **untested on real hardware**.
- **Independent captures can lose acknowledged orders** (43 of 43 back-to-back, 1,337 staggered). Use Fleet Cut to restore confirmed orders.
- **Certified drain needs application cooperation**: guest-service quiesce/resume hooks plus an admission gate (reference `AdmissionFence`).
- **Fresh stack vs live state.** Fresh stacks from ledger bytes reject order 7; continuing processes or sockets needs restored forks + guest-service Resume.
- **Simulated vs real.** 58 s / 89 s films, replay, Fleet Cut step-through and `examples/` use the fake plane; the 24 JSON reports per bundle are real-cluster artifacts; the 1:49 live-run film is an actual screen recording of a live 29 Dec 0.1.25 run, the 87 s summary film is a motion reconstruction of the checked 28 Dec 0.1.25 run, and the 139.87 s archive is an earlier 26 Dec capture (earlier 26 Dec 0.1.21 film and numbers are kept in `evidence/cluster-2026-12-26/`).
- **Prior art.** Individual fork workflows and scheduling/rollback checks have prior art ([survey](docs/research/competition/hackathon-entries.md), [26 Dec](docs/research/competition/2026-12-26-field-update.md) / [27 Dec](docs/research/competition/2026-12-27-field-update.md) updates); this entry claims the combination of guest capture controls, Fleet Cut recovery/continuity, repeatable diagnosis, capacity advice and an offline verifier in one SDK.

## Five minutes

From the repository root, run these demos individually. No KVM, root or external server is needed. **Schedules and horizon intentionally exit 1** when they reproduce the expected failure.

```bash
pip install -e ".[dev]"
python -m virtax_flow guest-hooks --simulate
python examples/fleet_cut.py
python examples/transaction_fleet.py    # real web/db/cache TCP services, acknowledged orders
python scripts/fence_workload_demo.py   # real Linux processes, no VM
python -m virtax_flow schedules examples/schedules-lost-update.json --simulate  # expected exit 1
python -m virtax_flow horizon examples/horizon-rollback.json --simulate        # expected exit 1
python examples/memory_live_state.py
python -m virtax_flow bisect examples/bisect-scenario.json --simulate
```

SDK tour and repository checks:

```bash
python examples/demo.py
python examples/speculate.py
python examples/lineage.py   # Mermaid fork provenance from events
./scripts/check.sh          # lint, types, tests, replay verifier, film, site links, secret scan
python -m http.server -d site  # landing page, interactive replay and docs on :8000
```

### On a real cluster

**Capacity gate without editing a manifest:** `python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json` discovers ready same-memory points (read-only `Point.List`), runs the N−1 proof and saves the generated manifest; use `--points pnt_a,pnt_b` to choose explicitly.

**Actions → "live cluster proof" → Run workflow** defaults to `mode=remote` with `VIRTAX_API` and `VIRTAX_API_KEY` secrets; no KVM needed. `mode=install` needs a KVM-capable `runner` with kernel 6.17+ to provision single-node virtax 0.1.21, plus a pullable [guest service image](docs/FINAL_HANDOFF.md) via `guest_service_image`. Both modes and `./scripts/prove-live.sh` produce twelve reports: `conformance`, `benchmark`, `differential`, `bisect`, `state-fidelity`, `lineage`, `schedules`, `horizon`, `guest-hooks`, `fleet-cut`, `transaction-live` (single guest) and `transaction-fleet` (three networked guests + client), plus `cluster-info.txt`. Fleet Cut creates three machines when `virtax-flow` is registered, verifies quiesce/resume audits, labels and cleanup, or writes an honest `unavailable` report. Schedules/horizon must exit 1 with successful cleanup; `guest-hooks --optional` reports `verified` only with hook evidence. See [cluster setup](docs/RUNNING_ON_A_CLUSTER.md).

`python -m virtax_flow doctor` checks address, connection, build and leader (never prints the key); `conformance` runs 13 semantic checks with `--json report.json`; `state-fidelity --json state-fidelity.json` measures real `/proc` processes, sockets, memory and hashes across a point and warm fork ([state fidelity](docs/GUEST_STATE.md), [guest service](docs/GUEST_SERVICE.md)). Use the [N-1 capacity gate](docs/CAPACITY.md) with [example point IDs](examples/capacity-fleet.json) for fits now and after one worker loss. `scripts/differential.py` runs both SDKs on the fake: 27/27 checks agree ([report](docs/research/competition/differential-report.md)), validating client agreement, not cluster fidelity; it caught a real bidi-stream initial-metadata interop defect.

Judging? [`docs/REVIEW.md`](docs/REVIEW.md) is the short path through the entry.

## Why

Each fork starts from the same running state, so you can vary actor order, reader version or health check without rebuilding the environment. The primitive supports warm-VM diagnosis (bisect isolates destructive checks on fresh forks), speculative execution, Fleet Cut across machines, warm-VM tests, and a fake control plane speaking real protobuf services over a real gRPC socket so everything runs in CI without KVM.

Use `virtax_flow.adapt()` for [supported workflows on the official Python SDK](docs/COEXISTENCE.md), or the bundled sync and async clients covering [every control API service group](docs/API_COVERAGE.md): same endpoint rules as `vx` (`https://name` → ingress 443, bare name → control nodes 7400, `VIRTAX_API`/`VIRTAX_API_KEY`), same failure classes and `vx` exit codes parsed from `grpc-status-details-bin` into typed codes with fields, event-driven waits (`machine.until`, `machine.watch`, `cluster.leader`), real streaming `exec` and file reads/writes, and sync **and** async clients.

## Quick start (60 seconds)

```bash
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m virtax_flow guest-hooks --simulate
python examples/memory_live_state.py
pytest -q                        # 1283 passed, 2 cluster tests skipped, 1 xfailed
```

Against a real cluster:

```bash
export VIRTAX_API=https://api.example.com     # or a control node: 10.0.0.10:7400
export VIRTAX_API_KEY=...                    # from `vx key create`
python -c "import virtax_flow; print(virtax_flow.connect().cluster.version().build)"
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
print(client.machine.exec(machine.id, ["hostname"]).text)   # web-1
```

## Architecture

```mermaid
flowchart LR
  app["Your Python program"] --> sdk["virtax client<br/>(sync + async)"]
  sdk --> stubs["generated gRPC stubs<br/>from the official protos"]
  stubs -->|"HTTP/2 + protobuf"| cluster["virtax cluster<br/>control / worker / ingress"]
  test["Your tests"] --> fake["virtax_flow.testing.control<br/>in-memory control plane"]
  fake -->|"same protobuf services,<br/>real gRPC socket"| sdk
```

| Layer | What it does |
| - | - |
| `virtax_flow.client` / `virtax_flow.aio` | Endpoint rules, auth metadata, typed errors, waits, streams, namespaces |
| `virtax_flow.models` | Pythonic views (`Machine`, `Disk`, `Point`, `PublicPort`, `ExecResult`) with `.raw` for the full protobuf |
| `virtax_flow._pb` | Stubs generated from vendored official protos (`proto/`) |
| `virtax_flow.testing` | Fake control plane: machine/disk/point/network/port/range/cluster events/exec/fs |

## What the SDK does with virtax

Every operation is a real call of the API's own services (`virtax.control.*`), not a re-implementation. Highlights:

```python
# Machine from an OCI image, with a net device, waiting for it to run
machine = client.machine.create(boot.id, cpus=2, memory=2 * 1024**3,
    args=["httpd", "-f", "-p", "8080"],
    devices=[client.machine.device.net("eth0", network.id)], wait=True)

# Streaming exec (Inside/Exec, bidi)
result = client.machine.exec(machine.id, ["sh", "-c", "cat"], input=b"hello")
assert result.text == "hello" and result.code == 0

# Files through the API (Fs/Write client stream, Fs/Read server stream)
client.machine.fs.write(machine.id, "/etc/app.conf", "port=8080\n", mode=0o600)
assert client.machine.fs.read_text(machine.id, "/etc/app.conf") == "port=8080\n"

# Fork in four steps (Machine/Capture, Disk/Copy, Machine/Create from point)
fork = client.machine.fork(machine.id, name="canary")

# A wait that follows events (Cluster/Events + Machine/Get)
stopped = client.machine.until(machine.id, "stopped", timeout=30)

# Typed failures
try:
    client.machine.get("mch_0000000000000000000")
except virtax_flow.VirtaxError as error:
    assert error.failure.class_ == "missing"
    assert error.code == "no-such-machine"
    assert error.failure.type == "virtax.machine.NoSuchMachine"
```

## Many futures, one winner

`virtax_flow.speculate` runs the same starting state N ways and keeps the winner; each branch resumes from the same running memory, so alternatives cost a copy-on-write disk, not a boot.

```python
from virtax_flow.speculate import explore, race

with explore(client, machine.id, {
    "a": ["sh", "-c", "migrate --variant a"],
    "b": ["sh", "-c", "migrate --variant b"],
}) as run:
    for outcome in run.outcomes:
        print(outcome.plan, outcome.ok, outcome.seconds)
    winner = run.best()        # fastest success (or fastest if none)

winner = race(client, machine.id, {"a": [...], "b": [...]})   # all at once
```

Branches and their point are removed when the block ends. Async forms are `aexplore` and `arace`; `race(..., keep_winner=True)` leaves the winning branch alive. `compare(client, left, right)` shows changed files; `canary(client, machine, plans, port=..., probe=...)` forks, tries plans, routes the winner to a public port behind a probe and rolls back on rejection. `examples/speculate.py` runs it with no cluster.

## Use it with the official `virtax` SDK

`virtax_flow` installs alongside boxd's official `virtax` Python SDK. Wrap an official client to run the workflows directly:

```python
import virtax
from virtax_flow import adapt, bisect, explore, compare, canary, Lineage

with virtax.Client(API, proof=KEY) as official:
    client = adapt(official)
    result = bisect(client, steps, ["health"], from_=machine_id)
    graph = Lineage.from_client(client)
    print(graph.to_mermaid())
```

`tests/test_compat.py` runs bisect, explore, compare, canary and lineage on the official client against the same fake; see [`docs/COEXISTENCE.md`](docs/COEXISTENCE.md). Official SDK methods lack some per-call workflow timeouts, so `adapt()` enforces `timeout=` with a daemon worker (typed `unavailable/timed-out`, client-side only — a timed-out mutation may still land on the server). `strict=True` on readiness and `resume=`/`timeout=` on `cluster.events` are supported there.

## Find the broken step, without replaying the prefix

`virtax_flow.bisect` is checkpointed binary search over running virtax machines. Each step runs **once**; its resulting state (memory included) is held as a point. A health check runs on a warm fork resumed from a point, and binary search finds the first bad step:

```
$ python -m virtax_flow bisect examples/bisect-scenario.json --simulate --strategy checkpointed
  result   first bad step: 6 of 8
  culprit  migrate 6 bad
  budget   8 steps once (+1 confirmation), 6 checks, 9 points
  vs replay of prefixes: 36 step executions
  vs linear in-place:    8 steps + 8 checks, 0 points
  point  8  FAIL  0.008s (check 0.003s)  mch_…  health: FAILED
  point  0  PASS  0.009s (check 0.003s)  mch_…  health: OK
  point  4  PASS  0.006s (check 0.002s)  mch_…  health: OK
  point  6  FAIL  0.005s (check 0.002s)  mch_…  health: FAILED
  point  5  PASS  0.004s (check 0.002s)  mch_…  health: OK
  point  6  FAIL  0.007s (check 0.003s)  mch_…  health: FAILED  # confirmation
```

Every point carries `virtax_flow.bisect.run` and `virtax_flow.bisect.step` labels. `abisect` is the async form, `on_probe` streams probes, and `keep_points=True` leaves the chain. For non-monotonic failures, `virtax_flow.minimize()` applies ddmin over warm forks (`python -m virtax_flow minimize examples/bisect-scenario.json --simulate`). Linear pass (8 steps + 8 checks, no points) is simpler when a cheap check can safely run after every step; `bisect` is for expensive, destructive or state-isolated checks and assumes monotonic failure. Default `--strategy auto` measures capture, fork, step and check costs and chooses `segmented` or `checkpointed` (both run each check on a fresh fork); `--strategy linear` or `allow_in_place=True` allows in-place checks when safe. See [`docs/BISECT.md`](docs/BISECT.md) for full accounting, confirmation rules and prior art.

## Warm VMs for tests

A point is a machine at an instant, memory included. `virtax_golden` is a machine prepared once per session (override the fixture with the services and data your tests need); `virtax_sandbox` is a fork of it, fresh for each test and removed after:

<!-- test: warm -->
```python
def test_checkout(virtax_client, virtax_sandbox):
    # Your suite runs in a warm fork of the golden machine.
    answer = virtax_client.machine.exec(virtax_sandbox.id, ["hostname"])
    assert answer.ok and answer.text.strip() == virtax_sandbox.name
```

Async tests have the same pair as `avirtax_client` and `avirtax_sandbox`. Override `virtax_client` in `conftest.py` to point the kit at a real cluster instead of the fake. Why this is cheap: virtax publishes its own medians — capture 0.118 s, disk copy 0.052 s, start from point 0.087 s, cold boot 0.685 s (<https://docs.virtax.dev/internals/performance.md>) — on their hardware, not ours; see [`docs/research/performance.md`](docs/research/performance.md).

Both fixtures come from the package's pytest plugin and work against the fake (the plugin registers on install; `-p no:virtax` turns it off for a run):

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

- **Typed failures**: `MissingError`, `ConflictError`, `ExhaustedError`, `ForbiddenError`, `InvalidError`, `UnavailableError` — all `VirtaxError`, with `.failure.code` and fields.
- **Retries with backoff** for failures that changed nothing (`no-leader`, `api-unreachable`), never for `outcome-unknown` (a retried create can make a second machine). `Retry` controls attempts, backoff and retried codes.
- **Leader fallback**: `connect(follow_leader=True)` moves to the leading control node when a call cannot reach the cluster, or call `client.follow_leader()`; in-flight calls finish on the old channel.
- **One config object**: `connect(config=ClientConfig(endpoint=..., retry=Retry(...), ...))`.
- **Logging** under the `virtax` logger: calls and retries, never request bodies or keys.
- **Interceptors** (`interceptors=` on either client or `ClientConfig`) for tracing, auth and metrics; kept when following a leader.
- **Timeouts** on every call, context managers, sync and async, configurable user-agent.

## The fake control plane

`virtax_flow.testing.control()` starts an in-memory gRPC server implementing cluster services: a real event log, machine files shared by `exec`/`fs`, and API failure messages in the details trailer.

```python
from virtax_flow.testing import control
import virtax_flow

with control() as cluster:                 # 127.0.0.1, a free port
    client = virtax_flow.connect(cluster.endpoint, api_key="test")
    machine = client.machine.create(client.image.oci("busybox").id, wait=True)
    assert client.machine.exec(machine.id, ["hostname"]).text.strip() == machine.name
```

## Demo and interactive replay

- The [1:49 live-run film](docs/demo/live-fleet-0125/live-fleet-0125.mp4) (actual screen recording of a live 29 Dec 0.1.25/rules-13 Fleet Cut run; [run JSON](docs/demo/live-fleet-0125/live-transaction-fleet.json)), the [87 s summary film](docs/demo/winning-proof-0125.mp4) (motion reconstruction of the checked 28 Dec bundle; earlier [26 Dec 0.1.21/rules-10 film](docs/demo/winning-proof.mp4) kept for comparison), simulated [58 s](docs/demo/virtax-python-film-short.mp4) / [89 s](docs/demo/virtax-python-film.mp4) overviews (1080p, captions [SRT](docs/demo/virtax-python-film.srt) / [VTT](docs/demo/virtax-python-film.vtt)) and earlier [158 s real-cluster replay](docs/demo/real-cluster-proof.mp4) are linked above; the simulated films come from fake-plane runs, built by `scripts/make_film.py --pillow` and `scripts/film_render.py`. [Paired benchmark](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json) is in the latest bundle.
- [`replay.html`](site/replay.html) steps through **204 recorded events** from six workflow stages using [`site/assets/trace.json`](site/assets/trace.json); verify with `python scripts/record_trace.py --verify`. Against a cluster: `python -m virtax_flow bisect examples/bisect-cluster-scenario.json --api "$VIRTAX_API" --max-points 4`.
- Landing page <https://tejas0111.github.io/virtax-python/> (source [`site/index.html`](site/index.html)), docs <https://tejas0111.github.io/virtax-python/docs.html>; static, runs locally with `python -m http.server -d site` or `docker compose up site`.

## What is new (hackathon entry)

Everything here was written during the hackathon: the sync + async Python SDK; the fake control plane on the same protos with stateful guest models (`virtax_flow.testing.StatefulGuest`), provenance labels and `PointCaptured.of` / `PointReady.of` events; the workflow layer (`speculate`, `compare`, `canary`, `promote`, `bisect`, `virtax_flow.state`); the vendored proto tree synced to `boxd-sh/virtax` tag `v0.1.23` (27 Dec 2026; rules 12), with one documented name collision `protoc` cannot read (`proto/README.md`) and 30/30 descriptors byte-identical to official 0.1.23 and 0.1.25 via `scripts/check_proto_parity.py`; the docs, 204-event replay, launch film and self-hosted typography. No virtax source was changed.

## Tests

```
$ pytest -q
1283 passed, 2 skipped, 1 xfailed
```

A pytest plugin registers on install, so tests of code built on virtax need no fixture imports:

```python
def test_my_tool(virtax_client):
    boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
    machine = virtax_client.machine.create(boot.id, wait=True)
    assert virtax_client.machine.exec(machine.id, ["hostname"]).ok
```

Every claim is traced to a test in `tests/`: event waits and streams (`test_events.py`, `test_streams.py`); fork/branch/exec/files (`test_machine.py`); typed failures, retries, leader fallback and async parity (`test_errors.py`, `test_production.py`, `test_async*.py`); speculate, bisect and cost planner (`test_speculate.py`, `test_bisect.py`, `test_planner*.py`); warm fixtures (`test_pytest_plugin.py`); guest service, Fleet Cut, recovery, fence workload and TCP transaction (`test_guest_service.py`, `test_fleet_cut.py`, `test_fleet_recovery.py`, `test_fleet_workload.py`, `test_fleet_live.py`, `test_transaction_fleet.py`); schedules, horizon, capacity gate/flow oracle, state fidelity, evidence verifier (`test_schedules.py`, `test_horizon.py`, `test_capacity_*.py`, `test_state.py`, `test_verify_evidence.py`); docs, site, CLI, conformance, parser properties, optional cluster smoke (`test_docs.py`, `test_site.py`, `test_cli.py`, `test_conformance.py`, `test_properties.py`, `test_cluster.py`). See [`docs/API_COVERAGE.md`](docs/API_COVERAGE.md) and [`docs/TUTORIAL.md`](docs/TUTORIAL.md). `./scripts/check.sh --coverage` measures coverage (generated stubs excluded); do not use `pytest --cov` because the plugin imports `virtax_flow` first. `ruff` and `mypy` pass in CI.

## Stack and why

Python 3.10+ with modern typing and asyncio; grpcio with generated stubs from official protos; dataclass views with `.raw`; threading + queue for deadline-abandonable waits; grpc.aio for real async; pytest over real gRPC sockets rather than mocks.

## Not covered yet (the honest small print)

- Automatic leader discovery is opt-in (`follow_leader=True`); by default the client trusts the connected control node to forward to the leader.
- Client and fake are pure Python; the hermetic suite exercises POSIX process, socket and guest helpers on Linux x86-64. Windows and macOS are untested.
- The fake models API behaviour, not cluster performance or timing under load.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security: [SECURITY.md](SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

Apache-2.0. The vendored protos are from [`boxd-sh/virtax`](https://github.com/boxd-sh/virtax), under its own license; kept verbatim apart from the three documented name fixes.
