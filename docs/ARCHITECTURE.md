# Architecture

## System overview

An order can be durable on every live tier and still disappear from a restore.
If web is captured before the order and db after it, both points can be valid
while the restored services disagree. **Fleet Cut moves the coordination to
before capture.** The machines need not stop at the same instant. They need to
stop changing the same application state while the points are taken.

[![Fleet Cut coordinates web and db on one worker. The client guest stays outside the cut.](architecture.svg)](architecture.svg)

The diagram shows the [30 Dec 2026 concurrent SQLite run](CONCURRENT_SQLITE.md), not
the earlier [three-tier guest experiment](TRANSACTION.md). Three databases
live on **two** participating guests. A third guest records what eight TCP
clients actually saw, so rolling back the servers does not roll back the
acknowledgment history used to check them.

| Boundary | Implementation | Responsibility |
| --- | --- | --- |
| Caller → virtax | [CLI](../src/virtax_flow/__main__.py), [sync](../src/virtax_flow/client.py) and [async](../src/virtax_flow/aio.py) clients | Generated [protobuf stubs](../src/virtax_flow/_pb/) carry authenticated gRPC calls. The same services run on a [fake control plane](../src/virtax_flow/testing/fake.py) for CI, not performance measurement. |
| Coordinator → guests | [Fleet Cut](../src/virtax_flow/fleet.py#L295), [guest service](../src/virtax_flow/guest_service.py#L383) | The coordinator orders operations. Each guest owns its cut ID, runs bounded commands and records an audit. |
| Client → application | [Order handler](../guest/concurrent_orders.py#L238), [workload hooks](../scripts/live_concurrent_orders.py#L65) | The application controls admission and writes. Order payloads travel over TCP, not through the Fleet Cut coordinator. |
| Points → restored services | [Live driver](../scripts/live_concurrent_orders.py#L515), [replay](../guest/concurrent_orders.py#L169) | Fork the captured machines, inspect files and test new writes. Separately, try to repair a torn independent restore. |
| Operator → checks | [Capacity gate](../src/virtax_flow/capacity.py#L907), [offline verifier](../scripts/verify_evidence.py#L1436) | Separate tools evaluate placement feasibility and recorded evidence. Neither participates in the write path. |

## Fleet Cut: quiesce, capture, resume

A **point** records a machine's state, including memory and frozen disks. A
**fork** starts another machine from a point and writable disk copies. A
**Fleet Cut** groups one point per participant under one cut ID. It does not
turn independent writes into a distributed database transaction.

### One order and one cut

In the concurrent SQLite workload, web checks the admission fence and registers active work under the
[same lock](../guest/concurrent_orders.py#L115) that protects the drain check.
Otherwise the drain could see zero between admitting a request and counting it.
The [reference adapter](FENCE_ADAPTER.md) exposes this pattern for other apps;
the workload uses its own file fence and in-process counter.

```mermaid
sequenceDiagram
  participant C as TCP clients
  participant W as Web + cache
  participant D as Database
  participant F as Fleet Cut
  participant V as virtax API
  C->>W: Order ID and payload
  W->>W: Check fence and register request
  W->>D: Commit order
  F->>W: Quiesce via Inside/Call
  W->>W: Close admission
  C->>W: Another order
  W-->>C: busy
  D-->>W: Committed
  W->>W: Commit web and cache
  W-->>C: Acknowledge original order
  W->>W: Drain and stop writer
  W-->>F: Prepared for this cut
  F->>D: Quiesce via Inside/Call
  D-->>F: Writer stopped for same cut
  loop Each participant
    F->>V: Machine/Capture with cut label
    V-->>F: Point ID
  end
  loop Each point
    F->>V: Point/Ready strict
    V-->>F: Ready
  end
  F->>W: Resume original web
  F->>D: Resume original db
  Note over F,V: Driver forks both points and checks restored files
```

This is one possible interleaving, not a trace. Guest arrows include the guest
service and its local hooks. **Order matters:** leave db running while admitted
web requests finish. The workload's web hook waits for drain and evidence of refusal
before stopping the process. That refusal check relies on continued test
traffic. A quiet application needs a drain condition suited to its workload.

The [coordinator](../src/virtax_flow/fleet.py#L362) requires a positive
quiesce command count from every participant by default. `--checkpoint-only`
opts out. Even with commands, `consistent` reports protocol success, not proof
that all writers obeyed the fence. Only a **cooperative fence** covering every
write path protects the application boundary. Orders accepted after Resume may
be outside the points even if the coordinator has not yet returned.

The original machines and their forks have different lifecycles. Forks can
inherit stopped writers and an active cut. Inspect ownership before resuming
live processes on a fork. **The concurrent SQLite run instead stops the inherited workload** and
starts fresh services on the restored files. Continuing a live process or TCP
session was tested [separately](../README.md#limitations-and-prior-art).

## Failure handling and recovery

| Failure | Response and limit |
| --- | --- |
| Prepare, capture or strict readiness fails | Attempt Resume on every attempted guest, even after a lost reply. By default, then remove points returned to this attempt. An uncertain capture may leave an unrecorded point: inspect it, never delete by label alone. |
| Resume fails after all points are ready | `resume-incomplete` preserves the ready points. Some original writers may still be stopped. Do not infer service availability from point readiness. |
| Coordinator crashes | If journaling was enabled, use [`fleet-cut --recover`](FLEET_CUT.md#recover-after-a-coordinator-crash) with the trusted journal. This reconciles ownership and cleanup, not order data. |
| Independent points disagree | Redo can fill missing derived rows only from orders present in the restored db. Equal ledgers after repair do not imply complete acknowledgment coverage. |

**Coordinator recovery.** The optional [journal](../src/virtax_flow/fleet.py#L54)
records pending operations and returned point IDs. [Recovery](../src/virtax_flow/fleet.py#L541)
queries `Hooks` on every listed guest, not just those that acknowledged.
It resumes the matching owner, releases an idle guest to reject a late
Quiesce, and reports a conflicting owner rather than disturbing another cut.
It checks journaled points against machine and cut identity or records their
absence. Deleting verified points is opt-in. The journal is not an inventory
of captures whose replies never arrived.

**Order redo.** In the [spaced independent run](demo/concurrent-2026-12-30/REPORT.md),
web and cache each restored 135 rows while db restored 276. Replaying the
restored db log over TCP repaired 141 rows per derived tier. Matching retries
are idempotent; conflicting payloads are reported, not overwritten. All three
files then agreed at 276 rows, but **4 of 154 capture-window acknowledgments
remained unrecovered** because those IDs were missing from db too.

## What the checks establish

- **Restore:** the 30 Dec 2026 run compared ID sets and SHA-256 digests of IDs and payloads,
  then checked the client acknowledgment set against the restored rows.
  Fleet Cut restored 42,112 rows per file, including all 41,984 pre-cut and
  128 window acknowledgments. A fresh 64-order batch left 42,176 per file.
  These are observations on one stream, not a reliability estimate.
- **Capacity:** the [N−1 gate](CAPACITY.md) models equal-memory fork demand
  against worker slots with max-flow and explains shortages with a minimum
  cut. Rules 13 use conservative shared-layer accounting. This is not a
  reservation. The [separate capacity run](../evidence/cluster-2026-12-28-0125/capacity-gate.json)
  fit 12 pool forks normally and none after losing the only worker. Real runs
  used **one KVM worker**; multi-worker failover is untested on hardware.
- **Evidence:** from the repo root, run the command below. It checks the
  [manifest](demo/concurrent-2026-12-30/MANIFEST.json) for the report, run
  JSON and [raw driver log (gzip)](demo/concurrent-2026-12-30/raw-run.log.gz), compares
  all 13 ordered, timestamped events with the JSON and checks the final stdout
  summary. The bundle is **operator-attested**, not independently attested.
  Offline verification checks internal agreement, not the live cluster.

```sh
python3 -B scripts/verify_evidence.py --concurrent --explain
```

## A fork, step by step

`client.machine.fork(machine)` in the client, following the documented
four-step recipe.

```mermaid
sequenceDiagram
  participant P as Python
  participant C as Client
  participant K as virtax cluster
  P->>C: fork(machine_id)
  C->>K: Machine/Get
  K-->>C: Placed (running)
  C->>K: Machine/Capture
  K-->>C: Point (pnt_…)
  C->>K: Point/Ready (waits)
  K-->>C: Point ready
  C->>K: Disk/Copy (for each point disk)
  K-->>C: Disk (copy-on-write, dsk_…)
  C->>K: Disk/Ready
  K-->>C: Disk ready
  C->>K: Machine/Create from point + disk copies
  K-->>C: Placed (placed, stopped)
  C->>K: Cluster/Events (follow, machine)
  C->>K: Machine/Get … until running
  K-->>C: Event MachinePhase
  C-->>P: Machine (running)
```

## Checkpointed bisect

`virtax_flow.bisect` executes each step once, holds a memory-included point after
each, and binary-searches warm forks for the first bad step. It copies **all**
point disks, not only boot, and confirms the culprit on a fresh fork.

```mermaid
flowchart LR
  base["running machine"] --> p0["P0: start"]
  p0 -->|"step 1"| p1["P1"]
  p1 -->|"..."| pn["PN: final (FAIL)"]
  pn -.->|"check #1 FAIL"| r0["probe order:<br/>N, 0, mid, …, culprit, confirm"]
  r0 -->|"first_bad = hi"| culprit["culprit step<br/>+ confirmed flag"]
```

`virtax_flow.lineage` reconstructs the same provenance chain from the control
plane's own `Cluster/Events` (`PointCaptured.of`, `PointReady.of`) and event
order, with confirmed and inferred edges distinguished in its Mermaid output.

## Waits

```mermaid
flowchart LR
  open["Open Cluster/Events<br/>machine=… follow=true"] --> get["Machine/Get"]
  get --> q{"phase == asked?"}
  q -- yes --> done["Return the machine"]
  q -- no --> off{"called off<br/>and not settled?"}
  off -- yes --> fail["VirtaxError(conflict, called-off)"]
  off -- no --> next["Wait for the next event<br/>(deadline from timeout)"]
  next --> get
  next -. timeout .-> timeout["VirtaxError(unavailable, timed-out)"]
```

The stream is opened *before* the first `Get`, so no change is missed. A
background thread reads the stream into a queue, because a gRPC iterator cannot
be abandoned on a deadline. The async client starts the first read before its
snapshot too, and re-asks the phase after a five-second silent spell, because
`grpc.aio` may open an RPC only on its first read.

## Data model (the API's, not ours)

```mermaid
classDiagram
  class Machine {
    id mch_
    shape Shape
    inside Inside
    on worker
    phase stopped|running|paused|hibernated
    wanted
    called_off
  }
  class Disk {
    id dsk_
    size
    ready
    frozen
    architecture
  }
  class Point {
    id pnt_
    of Machine
    shape
    disks map~block, Disk~
    ready
    failed
  }
  class Network {
    id net_
    name
    range
  }
  class PublicPort {
    id prt_
    address
    port
    protocol
    to Target(machine, net, port)
    from
  }
  class Device {
    block BlockDevice
    net NetDevice
  }
  Machine --> Device
  Machine --> Point : capture
  Point --> Disk : freezes
  Machine --> Network : net device
  PublicPort --> Machine : forwards
```

The SDK does not invent a schema: every field is the protobuf's, and each
Python view keeps the message in `.raw`.

## Deployment

```mermaid
flowchart LR
  subgraph dev["Developer / CI"]
    clone["git clone + pip install -e"]
    pytest["pytest → fake control plane"]
  end
  subgraph prod["Against a cluster"]
    key["VIRTAX_API_KEY"]
    api["VIRTAX_API<br/>https://name → ingress:443<br/>name → control:7400"]
  end
  subgraph site["Landing page"]
    static["static HTML/CSS/SVG"]
    server["python -m http.server -d site<br/>or docker compose up"]
  end
  clone --> pytest
  clone --> key --> api
  static --> server
```

## Package layout

```
proto/                      vendored official protos (see proto/README.md)
src/virtax_flow/
  _pb/                      generated stubs (committed: no protoc to install)
  client.py                 sync client and namespaces
  aio.py                    async client
  models.py                 Pythonic views with .raw
  errors.py                 gRPC details → Failure(class, code, fields, type)
  endpoint.py               VIRTAX_API forms, TLS, CA
  ids.py                    typed id checks
  _common.py                request builders (devices, egress, size, env)
  _events.py                the follower thread for event waits
  guest_service.py          real virtax.init.Guest service + state/barrier RPCs
  hooks.py                  guest-hooks verifier and lifecycle deltas
  fleet.py                  Fleet Cut coordinator (quiesce/capture/resume)
  fence.py                  reference admission and drain adapter
  fleet_live.py             disposable three-machine live proof
  schedules.py              Schedule Explorer over legal actor orders
  horizon.py                Rollback Horizon across boundaries
  capacity.py               N-1 warm-fleet max-flow capacity gate
  state.py                  in-guest state observer and fidelity diff
  speculate.py              explore / race (sync + async)
  bisect.py                 checkpointed binary search for the first bad step
  compare.py                branch file-tree diff
  promote.py                canary promotion and rollback (sync + async)
  lineage.py                fork provenance from Cluster/Events
  conformance.py            13 semantic checks (--json)
  benchmark.py              real-cluster medians (refuses fake timings)
  testing/fake.py           the in-memory control plane (21 servicers)
  testing/fleet_demo.py     deterministic epoch-writer Fleet Cut demo
  testing/transaction_demo.py  real TCP web/db/cache acknowledged-order demo
  testing/scenarios.py      stateful guest models for the fake
  testing/pytest_plugin.py  warm-VM fixtures + --virtax-keep-failed
guest/concurrent_orders.py   SQLite WAL workload and order redo
scripts/live_concurrent_orders.py  concurrent SQLite cluster driver
scripts/verify_evidence.py  offline evidence checks
scripts/generate.sh         regenerate stubs from proto/
scripts/record_trace.py     record / verify the 204-event replay
scripts/make_film.py        render the launch film + captions
scripts/film_render.py      deterministic Pillow motion renderer
site/                       landing page, interactive replay, docs
examples/                   demo.py, speculate.py, bisect-scenario.json
tests/                      unit + end-to-end against the fake
```
