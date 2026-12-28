# virtax-flow — Will a restore keep every confirmed order?

**Independent checkpoints restored web, db and cache at 5 / 35 / 43. The restarted stack rejected order 6. Fleet Cut restored all three at 5,511 and persisted order 5,512 on every tier.**

Both methods preserved every order acknowledged before capture: 4 of 4 for the independent points and 5,503 of 5,503 for Fleet Cut. The difference was whether the ledgers agreed. Of 46 orders acknowledged **during** the 1.076 s independent capture window, 45 were absent from the earliest tier. Fleet Cut did not record an equivalent window count. [Inspect the experiment](docs/TRANSACTION.md).

**[Watch the Fleet Cut proof film](docs/demo/winning-proof.mp4)** — 87 s (1:27) product-release motion reconstruction of real cluster evidence (1080p H.264 + AAC neural narration). [Transcript](docs/demo/winning-proof/transcript.txt) · [Captions SRT](docs/demo/winning-proof/captions.srt) / [VTT](docs/demo/winning-proof/captions.vtt) · [Production notes and sources](docs/demo/winning-proof/REPORT.md)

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

Under rules 12, a disk whose worker lost its newest writes carries `lost`; the capacity gate blocks its point with issue `disk_lost`, and one-command discovery skips it (`point_disk_lost` if named). Under rules 13 the capacity gate accepts the generation with conservative shared-layer accounting: it computes physical slots minus the number of distinct demanded points, then caps at demand (`layer_accounting="conservative_shared_layers"`) because node inventory exposes no layer graph, so its model is a conservative bound rather than an exact cluster fit. The 28 Dec bundle has 24 JSON reports including `capacity-gate.json` and `capacity-manifest.json`; the 26 Dec rules-10 bundle keeps its own capacity measurement. See [UPGRADE_NOTES.md](docs/UPGRADE_NOTES.md).

![virtax-flow site: Fleet Cut restored equal ledgers where independent captures diverged; verifier pass and 1,217 tests](docs/demo/screens/index.png)

[Fleet Cut](docs/FLEET_CUT.md) uses virtax guest services to stop new orders,
drain admitted work and capture every tier behind one barrier. In the
[real TCP test](docs/TRANSACTION.md), web, db and cache ran in separate guests
on one physical worker. A fourth guest sent one order at a time outside the cut.

| Restore | Last order on web / db / cache | Fresh services from restored ledger bytes |
| --- | --- | --- |
| Independent points, back-to-back (1.076 s span) | 5 / 35 / 43 | Rejected order 6; 45 of 46 capture-window acks missing from earliest tier |
| Independent points, staggered (separate run) | 2,764 / 3,439 / 4,106 | Rejected order 2,767; 1,340 acknowledged orders missing (range 2,767–4,106) |
| [Fleet Cut](evidence/cluster-2026-12-28-0125/transaction-fleet.json) | 5,511 / 5,511 / 5,511 | Persisted order 5,512 on all three tiers |
| **Restored fork, established TCP session** | **Same connection on local port 41222, no errors** | **Restored ledgers equal; continued from ack 171 to 183 (contiguous 172–183, total 183; the original served to 251)** |

The coordinated restore included **all 5,503 pre-cut acknowledgments** and was
a strict prefix of **7,409** orders observed after Resume. Admission control is
real in that run: web checks the fence on every order, refuses new work with
`busy`, and the hook waits for that refusal before stopping the request loop. The fresh-stack next-order test started all three services on one fresh guest from restored ledger bytes; the restored-fork and session tests below resume live processes and sockets.

**Restored forks resume too.** Real forks of the three Fleet Cut points kept
cut ownership, were confirmed stopped before Resume, then resumed through the
real guest service and accepted order **209 over TCP** on the restored web fork,
with identical ledgers on all three tiers (208 → 209) — [fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json).

**Session continuity: the established TCP connection persisted.** A real restored
fork continued the same established TCP connection (local port 41222, no client
errors) from ack **171 to 183** (contiguous acks 172–183, total 183), with the
restored ledgers equal and advancing 171 → 183. Separately, the original machine
kept serving on its own copy of the connection to **251**. The restored process
memory and its established TCP socket survived the fork alongside all three
ledgers — [session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json).

**Which test resumes what?** Three separate real-cluster checks cover the full space, so each limit is explicit:

| Proof | Topology | What survives the restore |
| --- | --- | --- |
| `transaction-fleet.json` (fresh stack) | 3 networked tier guests + external client | **Ledger bytes only** on one fresh guest: bounded stack rejects order 6; Fleet Cut stack accepts and persists order 5,512 on all three tiers |
| `fork-continue-live.json` | 3 networked tier guests + external client | **Real stopped processes in three restored forks**; guest-service Resume wakes them and the restored web fork accepts order **209** over a new TCP connection, identical ledgers on all tiers (208 → 209) |
| `session-continue-live.json` | 1 guest, 3 loopback tiers, one persistent client | **Ledger + established TCP connection**: the same socket (local port 41222) continues on the restored fork from ack **171 to 183** (contiguous 172–183, total 183, no errors), restored ledgers equal (171 → 183); the original machine kept serving to **251** |

**Capture policy.** Use **Fleet Cut** whenever acknowledged orders must survive a rollback: it preserved all 5,503 pre-cut acknowledgments in the real test. Use **back-to-back independent captures** only for disposable/dev snapshots where losing confirmed orders is acceptable (they lost 45 of 46 capture-window acknowledgments from the earliest tier in a 1.076 s span). **Staggered/spaced captures** are a diagnostic baseline for demonstrating torn restores (1,340 missing), not a restore strategy. When live processes or sockets must continue, use **restored forks + guest-service Resume**; a fresh stack from ledger bytes alone rejects the next order (order 6 unchanged).

**Bring your own app fence.** [`virtax_flow.fence`](docs/FENCE_ADAPTER.md) is a stdlib-only reference adapter — `AdmissionFence.admit()`, `close_admission()`, `drain()`, durable `FenceStore`, quiesce timeout tokens and participant resume agreement — runnable in guest hooks or tests (`examples/transaction_fence.py`). It turns "quiesce commands ran" into an explicit busy/refused drain protocol.

**Can a rollback hide an order?** In a separate [SQLite migration](docs/HORIZON.md),
the new reader passed throughout. The old reader missed acknowledged `order-42`
at boundary 2 and recovered at 3. With a dual-write trigger, both readers passed all four boundaries.
Eight real memory points produced eight warm forks, each inheriting its parent’s SQLite TEMP session marker.

**[Coordinator recovery](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, the three drills recovered in 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points) respectively. All three replays succeeded, and every recovery pass certifies its journaled point set (present or already removed, owned by the journal machine, cut-labeled).

**[Paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark).** Ten trials ran with arm order alternating by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent). At first read after restore, independent epochs diverged in 4/10 pairs; Fleet Cut epochs matched in 10/10 (0/10 divergence). The median total time was 1.423 s (p95 1.663 s) for independent and 2.220 s (p95 2.378 s) for Fleet Cut in this small sample.

**Verify evidence offline in one command** (Python 3.10+, no install or cluster). The latest 28 Dec rules-13 bundle has 24 JSON files (including its rules-13 capacity artifacts); the earlier 26 Dec rules-10 bundle also has 24:

```sh
python scripts/verify_evidence.py
python scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
```

Earlier pinned bundle: `PASS: 24 JSON files passed, build 8c7846ee18fee6db` · latest bundle: `PASS: 24 JSON files passed, build 14b855de77d891b0` · [Coverage](evidence/README.md) · [Tamper tests](tests/test_verify_evidence.py)

`virtax_flow` 0.1.0 installs alongside the official [virtax](https://virtax.dev)
0.1.23 through 0.1.25 Python SDK. The [guest service](docs/GUEST_SERVICE.md) runs capture commands
and audits hooks. A durable journal supports `fleet-cut --recover`.

| Question | How to answer it |
| --- | --- |
| Which interleaving loses an update? | [Schedule Explorer](docs/SCHEDULES.md) runs legal actor orders on forks. In the [latest real counter run](evidence/cluster-2026-12-28-0125/schedules.json), 2 pass and 4 fail. One adjacent swap explains the difference. |
| Can every requested fork fit after a worker loss? | The read-only [N−1 capacity gate](docs/CAPACITY.md) discovers ready same-memory points with one command (`capacity-gate --forks 4 --write-manifest …`), uses max-flow to find placements, a minimum cut to explain shared shortages, and an `advice` block: slots missing, additional workers needed to survive one loss, points needing warm copies plus target workers, and workers safe to drain; `--apply-warm-copies` applies `warm_copy_targets` (pin + wait for copies) and re-evaluates once; `apply_warm_copies()` is also callable from Python. An [exhaustive oracle](tests/test_capacity_flow.py) checks small cases. The gate accepts rules 1–13; rules 13 computes physical slots minus the number of distinct demanded points, then caps at demand, as a conservative shared-layer bound (`layer_accounting="conservative_shared_layers"`) because node inventory exposes no layer graph. The [28 Dec rules-13 capacity run](evidence/cluster-2026-12-28-0125/capacity-gate.json) returned `deficit` (two 640 MiB points, 6 forks each, demand 12; `worker-0` `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool fit with flow 12 missing 0, warm flow 0 missing 12, losing `worker-0` leaves 12 missing; advice: 1 additional 12-slot worker); the [26 Dec rules-10 capacity run](evidence/cluster-2026-12-26/capacity-gate.json) remains pinned. |
| Why is the port open but the worker dead? | The [memory-only demo](docs/LIVE_STATE.md) pinpoints step 3 even though TCP 8080 still listens and all three file hashes match. |

**Verified on a real single-node virtax 0.1.25 cluster** (build `14b855de77d891b0`, rules 13; KVM host 8 vCPU / 32 GiB; 2 members `worker-0` + `ingress-0`, 1 worker):
`conformance` 13/13, live dual-SDK differential with official `virtax` 0.1.25 with 0 differences, real guest hooks `verified`, a three-machine Fleet Cut `consistent` (3 points; fenced run 88.23 s), restored forks that kept cut ownership and accepted order 209 after Resume, a real listening Python server + seeded file state-fidelity run (identical, socket/file preserved), benchmark medians cold boot 1.848 s / capture 0.0946 s / disk copy 0.00205 s / start from point 0.0231 s, schedules 2 pass / 4 fail, horizon break at 2 / recovery at 3, and 24 JSON reports passing the offline verifier, including the rules-13 capacity gate. On the live rules-13 capacity run (two 640 MiB points, 6 forks each, demand 12, 512 MiB margin) the decision was `deficit` with no issues: `worker-0` reported `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool fit with flow 12 (missing 0), warm flow 0 (missing 12), and losing `worker-0` left all 12 missing; advice recommended `additional_workers=1`, `max_confirmed_slots_per_worker=12`, both points in `copy_points_for_warm` and `warm_copies_for_added_workers`, both `warm_copy_targets` on `worker-0`, and `drain_safe_workers=[]`. The [earlier pinned 0.1.21 / rules-10 bundle](evidence/cluster-2026-12-26/) remains at build `8c7846ee18fee6db` with its 24 JSON files, including its [real capacity deficit](docs/CAPACITY.md) (baseline pool **and** warm both fit 6/6 after copying/pinning both points on `worker-0`, losing the only worker leaves all 6 missing; rules 10). The capacity solver and `advice` block accept up to 128 points/workers and handle single- or multi-worker inventories; multi-worker fits and loss scenarios are covered by the exhaustive placement oracle and unit tests. Positive multi-worker placement and failover remain **untested on real hardware** because the available host had one worker. [Latest reports](evidence/cluster-2026-12-28-0125/) · [Earlier pinned reports](evidence/cluster-2026-12-26/) · [Measured numbers table](docs/BENCHMARKS.md).

<p align="center">
  <a href="https://tejas0111.github.io/virtax-python/"><img src="docs/demo/cover.jpg" alt="virtax-python launch film cover" width="880"></a>
</p>

| | |
| - | - |
| **Flagship proof (within three minutes)** | **[Watch the Fleet Cut proof film](docs/demo/winning-proof.mp4)** — 87 s (1:27) product-release motion reconstruction of real cluster evidence (1080p H.264 + AAC neural narration). [Transcript](docs/demo/winning-proof/transcript.txt) · [Captions SRT](docs/demo/winning-proof/captions.srt) / [VTT](docs/demo/winning-proof/captions.vtt) · [Production notes and sources](docs/demo/winning-proof/REPORT.md)
| **Restored forks resume the next order** | [fork-continue-live.json](evidence/cluster-2026-12-28-0125/fork-continue-live.json) — real forks of the three Fleet Cut points resume stopped in-memory processes and accept order 209 equally on all tiers (208 → 209). |
| **Session continuity** | same TCP connection (port 41222, restored fork continued from ack 171 to 183, contiguous 172–183, no errors) with restored ledgers equal; the original kept serving to 251; latest run in [session-continue-live.json](evidence/cluster-2026-12-28-0125/session-continue-live.json) |
| **Fleet Cut, schedules, horizon and capacity overview (simulation)** | [58 s cut](docs/demo/virtax-python-film-short.mp4) · [89 s full cut](docs/demo/virtax-python-film.mp4) · [captions (SRT)](docs/demo/virtax-python-film.srt) |
| **Earlier real-cluster replay (typeset captured output, 158 s)** | [real-cluster-proof.mp4](docs/demo/real-cluster-proof.mp4) · [transcript](docs/demo/real-cluster-proof-transcript.txt) · [provenance notes](docs/demo/real-cluster-proof-notes.md) · [raw evidence](evidence/cluster-2026-12-26/) |
| **Earlier pinned 0.1.21 bundle (24 JSON)** | [evidence/cluster-2026-12-26/](evidence/cluster-2026-12-26/) · verify with default `python scripts/verify_evidence.py` |
| **Interactive replay (fake plane)** | [Step through 204 recorded control-plane events](https://tejas0111.github.io/virtax-python/replay.html) · [Step through a Fleet Cut](https://tejas0111.github.io/virtax-python/fleet.html) |
| **Cross-SDK wire check** | 27/27 semantic checks agree with official `virtax` 0.1.23/0.1.25 on the fake ([report](docs/research/competition/differential-report.md)); live differential against official `virtax` 0.1.25 has 0 differences ([evidence](evidence/cluster-2026-12-28-0125/differential.json)) |

## Limitations and prior art

- **Single-worker real cluster.** Every real-cluster number comes from one KVM host with one `virtax-worker`: the latest bundle on build `14b855de77d891b0` (rules 13, 8 vCPU / 32 GiB, members `worker-0` + `ingress-0`) and the earlier pinned bundle on build `8c7846ee18fee6db` (rules 10). The capacity solver/advice supports up to 128 workers and multi-worker fits, losses, and remediation are covered by in-process oracle, property and unit tests, but multi-worker placement/failover is **untested on real hardware**.
- **Independent captures can lose acknowledged orders.** Back-to-back points across a 1.076 s span lost 45 of 46 capture-window acks from the earliest tier; staggered captures lost 1,340. Use Fleet Cut for any restore that must preserve confirmed orders (see the capture policy above).
- **Application cooperation is required for a certified drain.** Fleet Cut's barrier needs guest-service quiesce/resume hooks; the reference `AdmissionFence` adapter and the real TCP workload implement busy/refused admission before stopping, but generic apps must integrate an admission gate.
- **Fresh stack vs live state.** A fresh stack from ledger bytes rejects order 6; continuing stopped processes or established TCP connections uses restored forks + guest-service Resume (`fork-continue-live.json`, `session-continue-live.json`).
- **Simulated vs real.** The 58 s / 89 s overview films, 204-event replay, Fleet Cut step-through and local `examples/` use the fake control plane and are labeled simulations. The 24 JSON reports in the latest bundle (and 24 in the earlier pinned bundle), the 139.87 s live terminal run, and the 87 s proof film (a motion reconstruction of saved real-cluster evidence) are the real-cluster artifacts.
- **Prior art.** Individual fork workflows and scheduling/rollback checks have prior art (see the [competition survey](docs/research/competition/hackathon-entries.md) and the [26 Dec](docs/research/competition/2026-12-26-field-update.md) / [27 Dec](docs/research/competition/2026-12-27-field-update.md) field updates); this entry's claim is the combination of guest-side capture controls, Fleet Cut recovery/continuity, repeatable failure diagnosis, capacity advice and an offline evidence verifier in one Python SDK, not novelty of every component.

## Five minutes

From the repository root, run these demos individually. No KVM, root or
external server is needed. **Schedules and horizon intentionally exit 1**
when they reproduce the expected failure.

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

For the SDK tour, supporting workflows and repository checks:

```bash
python examples/demo.py
python examples/speculate.py
python examples/lineage.py   # Mermaid fork provenance from events
./scripts/check.sh          # lint, types, tests, replay verifier, film, site links, secret scan
python -m http.server -d site  # landing page, interactive replay and docs on :8000
```

### On a real cluster

**Capacity gate without editing a manifest:** `python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json` discovers ready same-memory points (read-only `Point.List`), runs the N−1 proof and saves the generated manifest; use `--points pnt_a,pnt_b` to choose explicitly.


**Actions → "live cluster proof" → Run workflow** defaults to `mode=remote`:
set `VIRTAX_API` and `VIRTAX_API_KEY` secrets for your cluster. The runner
needs no KVM. With `mode=install`, choose a KVM-capable `runner` with kernel
6.17+ to provision a single-node virtax 0.1.21 cluster. Both modes and
`./scripts/prove-live.sh` target the same twelve reports:
`conformance.json`, `benchmark.json`, `differential.json`, `bisect.json`,
`state-fidelity.json`, `lineage.json`, `schedules.json`, `horizon.json`,
`guest-hooks.json`, `fleet-cut.json`, `transaction-live.json` (single guest)
and `transaction-fleet.json` (three networked guests plus a client). The Fleet Cut proof creates three
machines when `virtax-flow` is registered, verifies quiesce/resume audit entries,
point labels and cleanup; when the service is absent it writes an honest
`unavailable` report without creating resources. Schedules and horizon must exit 1 and match the expected
failures on a non-simulated backend with successful cleanup. `guest-hooks --optional`
reports `verified` only with hook evidence, or `unavailable` if the service is
absent. For install mode, supply a pullable [guest service image](docs/FINAL_HANDOFF.md)
via `guest_service_image`. Both Actions modes also save
SDK-reported cluster details in `cluster-info.txt`. Full proofs have run on real
KVM-hosted clusters: the latest 24-JSON 0.1.25/rules-13 bundle is in
[`evidence/cluster-2026-12-28-0125/`](evidence/cluster-2026-12-28-0125/), and
the earlier pinned 0.1.21/rules-10 bundle and transcript are in
[`evidence/cluster-2026-12-26/`](evidence/cluster-2026-12-26/). See
[cluster setup](docs/RUNNING_ON_A_CLUSTER.md).

`python -m virtax_flow doctor` checks the address, the connection, the
build and the leader (and never prints the key), and `python -m virtax_flow conformance`
runs 13 semantic checks with a pass/fail table and `--json report.json` - the
same checks run against the fake or a real cluster.
`python -m virtax_flow state-fidelity --json state-fidelity.json` measures real
`/proc` processes, sockets, memory and file hashes across a captured memory
point and a warm fork. See [state fidelity](docs/GUEST_STATE.md) and the
[guest service](docs/GUEST_SERVICE.md) for deployment and capture hooks.

- Run `python -m virtax_flow guest-hooks` to require verification on a cluster
  with the service registered.
- Separately, use the [N-1 warm-fleet capacity gate](docs/CAPACITY.md) to check whether all requested
  forks fit together now and after any one candidate worker loss. Replace the
  [example point IDs](examples/capacity-fleet.json) with equal-RAM points from
  your cluster, then run the read-only command
  `python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"`.

A cross-SDK wire check, `scripts/differential.py`, runs this SDK and the
official `virtax` 0.1.23/0.1.25 SDKs against the same fake: 27/27 semantic checks agree
([report](docs/research/competition/differential-report.md)). It validates
agreement between the two clients on the fake, **not** fidelity to a real
cluster; it caught a real bidi-stream initial-metadata interop defect.

Judging? [`docs/REVIEW.md`](docs/REVIEW.md) is the short path through the entry.

## Why

Each fork can start from the same running state. That lets you vary the actor
order, reader version or health check without rebuilding the whole environment.
The same primitive supports:

- **warm-VM diagnosis**: the bisect CLI's default `auto` isolates destructive
  guest checks on fresh forks using segmented or full checkpoints;
- **speculative execution** over points and forks: one running machine, many
  futures, keep the winner;
- **Fleet Cut**: an application fence across machines through the guest service, with durable crash recovery and a real-process fence demo;
- **warm-VM tests**: a golden machine once per session and a fork per test;
- **a fake control plane** that speaks the real protobuf services over a real
  gRPC socket, so all of it runs in CI with no KVM.

Use `virtax_flow.adapt()` for [supported workflows on the official Python SDK](docs/COEXISTENCE.md),
or the bundled sync and async clients covering [every control API service group](docs/API_COVERAGE.md):

- the same endpoint rules as `vx` (`https://name` → ingress on 443, bare name →
  control nodes on 7400, `VIRTAX_API` / `VIRTAX_API_KEY` from the environment);
- the same failure classes as the Rust SDK and the `vx` exit codes, parsed from
  `grpc-status-details-bin` into typed codes with their fields;
- event-driven waits (`machine.until`, `machine.watch`, `cluster.leader`) instead
  of sleep-polling;
- real streaming for `exec` (stdin, stdout, stderr, exit code) and for file
  reads/writes;
- a sync **and** an async client.

## Quick start (60 seconds)

```bash
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m virtax_flow guest-hooks --simulate
python examples/memory_live_state.py
pytest -q                        # 1217 passed, 2 cluster tests skipped, 1 xfailed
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
| `virtax_flow._pb` | Stubs generated from the vendored official protos (`proto/`) |
| `virtax_flow.testing` | The fake control plane: machine/disk/point/network/port/range/cluster events/exec/fs |

## What the SDK does with virtax

Every operation is a real call of the API's own services (`virtax.control.*`), not a
re-implementation. The interesting ones:

**A machine, from an OCI image, with a net device, waiting for it to run**

```python
machine = client.machine.create(
    boot.id,
    cpus=2, memory=2 * 1024**3,
    args=["httpd", "-f", "-p", "8080"],
    devices=[client.machine.device.net("eth0", network.id)],
    wait=True,
)
```

**Streaming exec** (`Inside/Exec`, a bidirectional stream)

```python
result = client.machine.exec(machine.id, ["sh", "-c", "cat"], input=b"hello")
assert result.text == "hello" and result.code == 0
```

**Files through the API** (`Fs/Write`, a client stream; `Fs/Read`, a server stream)

```python
client.machine.fs.write(machine.id, "/etc/app.conf", "port=8080\n", mode=0o600)
assert client.machine.fs.read_text(machine.id, "/etc/app.conf") == "port=8080\n"
```

**A fork, in the four steps the docs describe** (`Machine/Capture`, `Disk/Copy`,
`Machine/Create` from the point)

```python
fork = client.machine.fork(machine.id, name="canary")
```

**A wait that follows events** (`Cluster/Events` + `Machine/Get`)

```python
stopped = client.machine.until(machine.id, "stopped", timeout=30)
```

**Typed failures**

```python
try:
    client.machine.get("mch_0000000000000000000")
except virtax_flow.VirtaxError as error:
    assert error.failure.class_ == "missing"
    assert error.code == "no-such-machine"
    assert error.failure.type == "virtax.machine.NoSuchMachine"
```

## Many futures, one winner

`virtax_flow.speculate` turns a fork into a decision: run the same starting state N
ways and keep the branch that wins. Each branch resumes from the same running
memory, so the alternatives cost a copy-on-write disk, not a boot.

```python
from virtax_flow.speculate import explore, race

with explore(client, machine.id, {
    "a": ["sh", "-c", "migrate --variant a"],
    "b": ["sh", "-c", "migrate --variant b"],
}) as run:
    for outcome in run.outcomes:
        print(outcome.plan, outcome.ok, outcome.seconds)
    winner = run.best()        # the fastest success (or the fastest, if none)

winner = race(client, machine.id, {"a": [...], "b": [...]})   # all at once
```

The branches and the point they came from are removed when the block ends.
The async forms are `aexplore` and `arace`; `race(..., keep_winner=True)`
leaves the winning branch alive. `compare(client, left, right)` shows which
files two branches changed, and `canary(client, machine, plans, port=..., probe=...)`
forks, tries the plans, routes the winner to a public port behind a probe and
rolls back if the probe rejects it. `examples/speculate.py` runs it with no
cluster.

## Use it with the official `virtax` SDK

`virtax_flow` installs alongside boxd's official `virtax` Python SDK. Wrap an
official client to run the workflows on it directly:

```python
import virtax
from virtax_flow import adapt, bisect, explore, compare, canary, Lineage

with virtax.Client(API, proof=KEY) as official:
    client = adapt(official)
    result = bisect(client, steps, ["health"], from_=machine_id)
    graph = Lineage.from_client(client)
    print(graph.to_mermaid())
```

`tests/test_compat.py` runs bisect, explore, compare, canary and lineage on
the official client against the same fake; see
[`docs/COEXISTENCE.md`](docs/COEXISTENCE.md).

## Find the broken step, without replaying the prefix

`virtax_flow.bisect` is checkpointed binary search over running virtax machines.
Each step runs **once**; its resulting state (memory included) is held as a
point. A health check then runs on a warm fork resumed from a point, and binary
search over the checkpoint chain finds the first bad step:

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

Every captured point carries `virtax_flow.bisect.run` and `virtax_flow.bisect.step`
labels, so the chain is inspectable on a real cluster too. `abisect` is the
async form, `on_probe` streams probes as they happen, and `keep_points=True`
leaves the chain for inspection. For **non-monotonic** failures caused by a step
interaction, `virtax_flow.minimize()` applies classic ddmin over warm forks of
the starting point and returns a minimal failing subset (`python -m
virtax_flow minimize examples/bisect-scenario.json --simulate`). This is a workflow only memory-included
points make cheap: steps that mutate live processes or sockets need not be
replayed from a cold boot. When a cheap check can safely run after every step
on one machine, a linear pass (8 steps + 8 checks, no points) is simpler and
cheaper; `bisect` is for expensive, destructive or state-isolated checks, and
assumes a monotonic failure.

The CLI's default `--strategy auto` measures capture, fork, step and check costs
on the target client (`strategy="auto"` in Python, or pass an explicit
`CostModel`) and chooses between `segmented` and `checkpointed`. Both run each
check on a fresh fork, so destructive checks cannot change the state seen by
later probes. Calibration runs the first step and check on a disposable fork;
supply `costs=` to skip it. For cheap, idempotent checks that cannot affect
later steps, use `--strategy linear` or let Python consider linear with
`strategy="auto", allow_in_place=True`. See [`docs/BISECT.md`](docs/BISECT.md) for the
full accounting, confirmation rules and prior art.

## Warm VMs for tests

A point is a machine at an instant, memory included. `virtax_golden` is a machine prepared
once per session (override the fixture with the services and data your tests need);
`virtax_sandbox` is a fork of it, fresh for each test and removed after:

<!-- test: warm -->
```python
def test_checkout(virtax_client, virtax_sandbox):
    # Your suite runs in a warm fork of the golden machine.
    answer = virtax_client.machine.exec(virtax_sandbox.id, ["hostname"])
    assert answer.ok and answer.text.strip() == virtax_sandbox.name
```

Async tests have the same pair as `avirtax_client` and `avirtax_sandbox`.
Override `virtax_client` in `conftest.py` to point the whole kit at a real
cluster instead of the fake.

Why this is cheap: virtax publishes its own medians - capturing a point 0.118 s,
copying a disk 0.052 s, starting from a point 0.087 s, while a cold boot is 0.685 s
(<https://docs.virtax.dev/internals/performance.md>). Those are the sponsor's
measurements on their hardware, not ours; see
[`docs/research/performance.md`](docs/research/performance.md).

Both fixtures come from the package's pytest plugin, and both work against the fake
(the plugin registers on install; `-p no:virtax` turns it off for a run):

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

- **Typed failures**: `MissingError`, `ConflictError`, `ExhaustedError`, `ForbiddenError`,
  `InvalidError`, `UnavailableError` - all `VirtaxError`, with `.failure.code` and fields.
- **Retries with backoff** for failures that changed nothing (`no-leader`,
  `api-unreachable`), never for `outcome-unknown` - a retried create can make a second
  machine. `Retry` controls attempts, backoff and which codes retry.
- **Leader fallback**: `connect(follow_leader=True)` moves to the control node that leads
  when a call cannot reach the cluster, or call `client.follow_leader()` yourself. Calls in
  flight finish on the old channel.
- **One config object**: `connect(config=ClientConfig(endpoint=..., retry=Retry(...), ...))`.
- **Logging** under the `virtax` logger: calls and retries, never request bodies or keys.
- **Interceptors** (`interceptors=` on either client, or `ClientConfig`): the hook for
  tracing, auth and metrics; kept when the client follows a leader.
- **Timeouts** on every call, context managers, sync and async, and a user-agent you can set.

Both clients take the production layer: retries with backoff, leader fallback,
`ClientConfig`, the user-agent and interceptors.

## The fake control plane

`virtax_flow.testing.control()` starts an in-memory gRPC server implementing the same
services a cluster serves. It keeps a real event log, so event-driven waits are
exercised; it keeps machines' files, so `exec` and `fs` see the same data; it
returns the API's failure messages in the details trailer, so error parsing is
tested too.

```python
from virtax_flow.testing import control
import virtax_flow

with control() as cluster:                 # 127.0.0.1, a free port
    client = virtax_flow.connect(cluster.endpoint, api_key="test")
    machine = client.machine.create(client.image.oci("busybox").id, wait=True)
    assert client.machine.exec(machine.id, ["hostname"]).text.strip() == machine.name
```

This is the piece that makes the entry demonstrable without a server: the same
client code, the same protobuf, the same streaming and error paths.

## Demo and interactive replay

- The [87 s product-release film](docs/demo/winning-proof.mp4) is a motion reconstruction of saved real-cluster evidence (real cluster evidence replayed as motion graphics), with [captions (SRT)](docs/demo/winning-proof/captions.srt) and [VTT](docs/demo/winning-proof/captions.vtt) plus a [transcript](docs/demo/winning-proof/transcript.txt). The [paired benchmark](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json) is in the latest 24-JSON bundle (and the earlier pinned 24-JSON bundle).
- The simulated overview ([58 s cut](docs/demo/virtax-python-film-short.mp4),
  [89 s full cut](docs/demo/virtax-python-film.mp4)) is 1080p / 24 fps,
  with neural voiceover (Edge TTS), a quiet procedural score, burned-in
  captions and matching [SRT](docs/demo/virtax-python-film.srt) /
  [VTT](docs/demo/virtax-python-film.vtt) files. Built by
  `scripts/make_film.py --pillow` from `docs/demo/film/` and
  `scripts/film_render.py`. Every line shown comes from a real run against the
  fake control plane; real-cluster results are kept separately in
  [`evidence/cluster-2026-12-28-0125/`](evidence/cluster-2026-12-28-0125/) and
  [`evidence/cluster-2026-12-26/`](evidence/cluster-2026-12-26/) and were not
  mixed into the film.
- [`replay.html`](site/replay.html), hosted at
  <https://tejas0111.github.io/virtax-python/replay.html>, steps through
  **204 recorded control-plane events** from six workflow stages, drawing the
  provenance graph, the bisect checkpoint ruler and the event log from
  [`site/assets/trace.json`](site/assets/trace.json). Reproduce or verify it
  with `python scripts/record_trace.py --verify`.
- `python examples/demo.py` runs the SDK tour; `python examples/speculate.py`
  runs three futures and routes a port to the winner;
  `python -m virtax_flow bisect examples/bisect-scenario.json --simulate` finds the culprit step on the fake. Against a cluster, run
  `python -m virtax_flow bisect examples/bisect-cluster-scenario.json --api "$VIRTAX_API" --max-points 4`.
- The landing page: <https://tejas0111.github.io/virtax-python/> (source
  [`site/index.html`](site/index.html)), with docs at
  <https://tejas0111.github.io/virtax-python/docs.html>.

**Live site:** <https://tejas0111.github.io/virtax-python/>, served by GitHub
Pages from the `gh-pages` branch. It is static, so it also runs locally
(`python -m http.server -d site`) or in the container (`docker compose up site`).

## What is new (hackathon entry)

Everything in this repository was written during the hackathon:

- The Python SDK (sync + async), its models, typed errors, endpoint handling,
  event waits and streaming exec/fs.
- The in-memory control plane for testing, built on the same protos, with
  stateful guest models (`virtax_flow.testing.StatefulGuest`), provenance point
  labels and complete `PointCaptured.of` / `PointReady.of` events.
- The workflow layer: `speculate`, `compare`, `canary`, `promote`, and
  `bisect` (storage-bounded checkpoint planning + binary search over memory points, `--max-points`), and `virtax_flow.state` (deployable in-guest observer measuring real `/proc` state across capture/fork).
- The vendored proto tree, synced to upstream `boxd-sh/virtax` tag `v0.1.23`
  (27 Dec 2026; rules 12), with the one remaining rpc/return name collision
  `protoc` cannot read fixed (documented in `proto/README.md`);
  `scripts/check_proto_parity.py` verifies 30/30 shared descriptors
  byte-identical to official `virtax` in both 0.1.23 and 0.1.25 (30/30 each);
  the live differential against official 0.1.25 shows 0 differences. The latest real-cluster evidence
  was captured on virtax 0.1.25/build `14b855de77d891b0`/rules 13 (24 JSON);
  the earlier pinned bundle was captured on 0.1.21/build
  `8c7846ee18fee6db`/rules 10 (24 JSON), and both are labelled as such; see
  [`docs/UPGRADE_NOTES.md`](docs/UPGRADE_NOTES.md).
- The docs, the interactive replay (204 verifiable events), the launch film
  with SRT/VTT captions, and self-hosted typography on the landing page.

No virtax source was changed; the SDK is built on the API as the hackathon asks.

## Tests

```
$ pytest -q
1217 passed, 2 skipped, 1 xfailed
```

| File | What it covers |
| - | - |
| `test_machine.py`, `test_more.py`, `test_sync_gaps.py` | End-to-end: lifecycle, exec, files, points, forks, branches, ports, pins, live move, hotplug |
| `test_events.py` | Event waits: arrival, timeout, call-off, stream resume, watch, wake after hibernate |
| `test_streams.py` | Logs, join, call, tunnel, console, environment and services |
| `test_speculate.py`, `test_promote.py`, `test_bisect.py`, `test_planner.py`, `test_planner_bisect.py` | The engine: explore, race, preference, failures, async, canary promotion, checkpointed bisect, and cost-based strategy planning |
| `test_guest_service.py`, `test_fleet_cut.py`, `test_fleet_recovery.py`, `test_fleet_live.py`, `test_fleet_workload.py`, `test_fleet_site.py`, `test_transaction_fleet.py` | Guest service barrier and hooks, Fleet Cut coordination and rollback, journal recovery, live proof orchestration, real-process fence workload, interactive site recording, real TCP three-tier acknowledged-order demo |
| `test_control_groups.py`, `test_services.py` | Hosts, gateways, zones, certificates, registry, license, usage, secrets |
| `test_async.py`, `test_async_groups.py` | The async client, group by group |
| `test_production.py`, `test_async_production.py`, `test_parity.py` | Typed errors, retries, leader fallback, config, and sync/async namespace parity |
| `test_errors.py`, `test_endpoint.py`, `test_ids.py`, `test_units.py`, `test_common.py`, `test_models.py` | The units under the client |
| `test_properties.py` | Hypothesis properties for the parsers |
| `test_pytest_plugin.py` | The fixtures, including the warm fork per test |
| `test_docs.py`, `test_site.py` | The documentation and site examples, executed |
| `test_cli.py`, `test_conformance.py` | `python -m virtax_flow version`, `doctor`, `conformance`, `benchmark`, and all 13 semantic checks |
| `test_cluster.py` | The smoke test on a real cluster (skipped without `VIRTAX_API`) |

A pytest plugin registers itself when the package is installed, so tests of code
built on virtax need no fixture imports:

```python
def test_my_tool(virtax_client):
    boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
    machine = virtax_client.machine.create(boot.id, wait=True)
    assert virtax_client.machine.exec(machine.id, ["hostname"]).ok
```

What every operation covers is in [`docs/API_COVERAGE.md`](docs/API_COVERAGE.md);
a worked branch-and-compare tutorial is in [`docs/TUTORIAL.md`](docs/TUTORIAL.md).
`./scripts/check.sh --coverage` measures line coverage (generated stubs
excluded). Measure it that way, not with
`pytest --cov`: the package's own pytest plugin imports `virtax_flow` before
pytest-cov starts, so `--cov` misses module-level lines and reports a much
lower number. `ruff`
and `mypy` pass in CI.

## Every claim has a test

| Claim | Where it is tested |
| - | - |
| A wait follows events, and survives the stream ending | `tests/test_events.py::test_until_waits_for_a_later_phase`, `::test_until_survives_the_event_stream_ending`, `::test_events_resumes_from_the_last_event_without_gaps` |
| A start that is called off is reported, not hung on | `tests/test_events.py::test_until_reports_a_called_off_start` |
| A fork is capture, copy and start | `tests/test_machine.py::test_points_and_forking` |
| Branches are independent and cleaned up | `tests/test_machine.py::test_branches_fork_one_point_many_ways` |
| Failures are typed with their fields | `tests/test_errors.py::test_a_missing_machine_is_typed` |
| Retries only what changed nothing | `tests/test_production.py::test_a_retryable_failure_is_retried`, `::test_by_default_a_create_is_not_retried` |
| Leader fallback reconnects | `tests/test_production.py::test_follow_leader_connects_to_the_named_node`, `::test_a_failed_call_follows_the_leader_once` |
| Exec streams input, output and the exit code | `tests/test_machine.py::test_exec_and_exit_codes` |
| Files round trip through the API | `tests/test_machine.py::test_files_round_trip` |
| A disk or point that can never be ready fails | `tests/test_machine.py::test_a_disk_that_cannot_be_ready_fails_the_wait`, `::test_a_point_that_cannot_be_ready_fails_the_wait` |
| Logs, join, call, tunnel and console work | `tests/test_streams.py` |
| A warm fork per test | `tests/test_pytest_plugin.py::test_the_sandbox_is_a_warm_fork` |
| Exploration ranks outcomes; a race returns the first success | `tests/test_speculate.py::test_explore_runs_every_plan_and_picks_a_success`, `::test_race_keeps_the_fastest_success` |
| Checkpointed bisect finds the first bad step in log₂(N) checks | `tests/test_bisect.py::test_bisect_finds_the_first_bad_step_with_log_checks`, `::test_async_bisect` |
| Bisect checkpoints carry step labels | `tests/test_bisect.py::test_bisect_keeps_points_when_asked` |
| Capture events identify their source via `of` | `tests/test_lineage.py::test_lineage_reads_real_events_and_computes_a_causal_cut` |
| Guest service answers Unix-socket gRPC calls and handles fake lifecycle hooks | `tests/test_guest_service.py` |
| Guest Quiesce/Resume barrier is idempotent, rejects cut conflicts and audits commands | `tests/test_guest_service.py` |
| Fleet Cut fences every guest, captures strictly-ready points, resumes and rolls back owned points | `tests/test_fleet_cut.py`, `tests/test_fleet_site.py` |
| Acknowledged orders survive the coordinated cut in the networked workload | [Real result](docs/TRANSACTION.md), `tests/test_transaction_fleet.py`, `tests/test_verify_evidence.py` |
| SQLite downgrade misses an acknowledged order until backfill; dual-write closes the gap | [Real result](docs/HORIZON.md), `tests/test_rollback_orders.py` |
| Fleet Cut recovers an interrupted journal without resuming a different cut | [Live SIGKILL drills](evidence/cluster-2026-12-28-0125/fleet-recovery-live.json), `tests/test_fleet_recovery.py` |
| Real guest writer stops under the shell fence and restored points keep the fence epoch | `tests/test_fleet_workload.py`, `tests/test_fleet_live.py` |
| Schedule Explorer finds and replays lost updates | `tests/test_schedules.py` |
| Rollback Horizon detects a compatibility break and recovery | `tests/test_horizon.py` |
| The capacity parser rejects malformed manifests before connecting | `tests/test_capacity_gate.py::test_strict_manifest`, `::test_preflight` |
| Warm eligibility checks point pins, ARM compatibility and candidate capacity completeness | `tests/test_capacity_gate.py::test_pin_rules_and_warnings`, `::test_arm`, `::test_candidate_set_and_completeness_veto` |
| Joint placement, min-cuts and uncertainty bounds agree with an exhaustive small-graph oracle | `tests/test_capacity_flow.py::test_exhaustive_graphs_and_losses`, `::test_uncertainty_completions` |
| State fidelity compares guest snapshots across a capture and fork | `tests/test_state.py` |
| CLI simulation requires explicit `--simulate` | `tests/test_cli.py::test_cli_requires_explicit_target_or_simulate`, `::test_cli_rejects_fake_build_without_simulate` |
| The planner picks the cheapest eligible strategy from measured costs | `tests/test_planner.py`, `tests/test_planner_bisect.py`, `tests/test_cli.py::test_bisect_cli_auto_plans_from_measured_costs` |
| The async client does the same | `tests/test_async.py`, `tests/test_more.py`, `tests/test_speculate.py::test_async_explore_and_race` |
| Parsers refuse bad input instead of crashing | `tests/test_properties.py` |

Run one with `pytest "tests/test_events.py::test_until_waits_for_a_later_phase"`, or
run every gate at once with `./scripts/check.sh` (lint, types, tests, the demo, the
site's links, the secret scan).

## Stack and why

| Choice | Why |
| - | - |
| Python 3.10+ | `match`-free but modern typing (`X | None`), asyncio, the language of automation and agent glue |
| grpcio + generated stubs | The API is gRPC; using the official protos keeps every message and field the cluster has |
| dataclass views with `.raw` | Pythonic access without hiding anything the API can do |
| threading + queue for waits | A gRPC iterator cannot be abandoned on a deadline; a follower thread can |
| grpc.aio for the async client | Real async I/O, not `to_thread` in disguise |
| pytest + real gRPC sockets | Tests exercise the wire format, not mocks of it |

## Official-client interop

`virtax_flow` installs alongside the official `virtax` SDK; see
[`docs/COEXISTENCE.md`](docs/COEXISTENCE.md). `virtax_flow.adapt(official_client)`
runs bisect, explore, race, compare, canary and lineage on boxd's client
(`tests/test_compat.py`). Official SDK methods lack several per-call workflow timeouts, so `adapt()`
enforces `timeout=` with a daemon worker (typed `unavailable/timed-out`,
client-side only — a timed-out mutation may still land on the server).
`strict=True` on readiness and `resume=`/`timeout=` on `cluster.events` are
supported on that path (`tests/test_compat.py`).

## Not covered yet (the honest small print)

- Automatic leader discovery is opt-in (`follow_leader=True`); by default the
  client trusts the control node it connects to to forward to the leader.
- The client and fake control plane are pure Python; the hermetic suite exercises POSIX process, socket and guest helpers on Linux x86-64. Windows and macOS are untested.
- The fake models the API's behaviour, not a cluster's performance or timing
  under load.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security: [SECURITY.md](SECURITY.md).
Changes: [CHANGELOG.md](CHANGELOG.md).

## License

Apache-2.0. The vendored protos are from [`boxd-sh/virtax`](https://github.com/boxd-sh/virtax),
under its own license; they are kept verbatim apart from the three documented name fixes.

## What the restore proved

Both methods kept all prior confirmations. Independent checkpoints left web,
db and cache at 5 / 35 / 43. Fleet Cut persisted 5,511 on all three tiers
and accepted the next write (order 5,512). Independent captures could not
accept order 6 from the same ledger. The coordinated restore is the only
path that preserves both all prior acks AND the next write.

## Comparison: Independent vs Fleet Cut restore

Latest bundle (`evidence/cluster-2026-12-28-0125/`, virtax 0.1.25 / build `14b855de77d891b0` / rules 13):

| Metric | Independent | Fleet Cut |
|---|---:|---:|
| Pre-capture acks retained | 4 / 4 | 5,503 / 5,503 |
| Post-restore next write | Rejected (order 6) | Persisted (order 5,512) |
| Capture-window acks | 45 of 46 missing from earliest tier | not measured (no matched window) |
| First-read epoch divergence (10 trials) | 4/10 (6/10 equal) | 0/10 (10/10 equal) |
| Total median time | 1.423 s | 2.220 s |
| Total p95 time | 1.663 s | 2.378 s |

Arm order alternated by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent). [Trial data and metric definition](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

Earlier pinned bundle (`evidence/cluster-2026-12-26/`, virtax 0.1.21 / build `8c7846ee18fee6db` / rules 10): independent 5 / 25 / 45 vs Fleet Cut 4,663 equal, next order 4,664 persisted; 110 of 111 capture-window acks missing; first-read epoch agreement 5/10 vs 10/10; combined median 3.200 s vs 4.784 s, p95 3.473 s vs 8.260 s ([older trial data](evidence/cluster-2026-12-26/fleet-paired-benchmark.json)).

**Capture policy.** Use [Fleet Cut](docs/FLEET_CUT.md) with application-specific
fencing and verify the next write before promotion. Independent captures can
straddle writes: 45 of 46 acknowledgments **during** the 1.076 s back-to-back
capture window were absent from web. That window has no matched Fleet Cut
measurement. Staggered captures are a diagnostic baseline, not a restore policy.

**Fresh services rejected order 6 from independent bytes but persisted
5,512 from coordinated bytes.** The latest run is on virtax 0.1.25 / rules 13; the 0.1.25 client probe reports 27/27 on the fake, and the capacity gate accepts rules 13 with conservative shared-layer accounting (a conservative bound, not an exact cluster fit). The 26 Dec 0.1.21 bundle stays pinned for reproducibility. SDK parity cannot prove these behaviors or justify a one-way upgrade of the evidence host.

### 28 Dec 2026 — new sponsor release and operator baseline

Rechecked [judging, deadline and FAQ](https://virtax.dev/hackathon/): one
server is enough to enter, not evidence of failover. A video must show the
entry running. Use a terminal excerpt, not just motion graphics. [Holdfast](https://github.com/GGGODLIN/holdfast#readme)
reports 10/10 requests answered after sleep vs 5/10 without it. That is a
credible, narrow peer-timeout demo, not an independent benchmark here. Our
operator question is different: can the restored tiers accept a write?

[Upstream performance](https://docs.virtax.dev/internals/performance.md)
checks acknowledged rows after moving Postgres, not rolling back a group.
Compare next writes from the same ledger format, not absolute order counts.

[0.1.24](https://github.com/boxd-sh/virtax/releases/tag/v0.1.24) and
[0.1.25](https://github.com/boxd-sh/virtax/releases/tag/v0.1.25) shipped since
the previous check. Rules 13 change memory accounting; descriptor agreement
is not permission to use rules-12 sizing. See [client checks](docs/UPGRADE_NOTES.md).

[0.1.24](https://github.com/boxd-sh/virtax/releases/tag/v0.1.24) stays at
rules 12. [0.1.25](https://github.com/boxd-sh/virtax/releases/tag/v0.1.25)
introduces rules 13: captures of ended runs can explicitly fail, doubtful
disks block capture, and placement counts shared memory layers per worker. The
capacity gate accepts rules 13 with conservative shared-layer accounting: it computes physical slots minus the number of distinct demanded points, then caps at demand (`layer_accounting="conservative_shared_layers"`), because live node inventory exposes no layer graph; treat the model as a conservative bound, not exact cluster fit.
SDK parity cannot prove these behaviors or justify a one-way upgrade of the
evidence host.
