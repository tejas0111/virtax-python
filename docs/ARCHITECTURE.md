# Architecture

## System overview

```mermaid
flowchart TB
  subgraph your["Your Python"]
    app["Application code"]
    tests["Tests"]
  end
  subgraph sdk["virtax-python"]
    wf["Workflow layer<br/>Fleet Cut · guest service · schedules · horizon<br/>capacity gate · speculate · bisect · canary"]
    client["Client / AsyncClient<br/>endpoint, auth, errors, waits"]
    groups["Namespaces<br/>machine · disk · point · network<br/>port · host · range · cluster · access · secret"]
    views["Models<br/>Machine · Disk · Point · PublicPort · ExecResult"]
    stubs["Generated gRPC stubs<br/>src/virtax_flow/_pb"]
    fake["Fake control plane<br/>virtax_flow.testing + StatefulGuest"]
  end
  cluster[("virtax cluster<br/>control nodes · workers · ingress")]
  replay["site/replay.html<br/>204-event recorded trace"]
  app --> wf --> client
  tests --> fake
  client --> groups --> stubs
  client --> views
  wf --> lineage["Lineage.from_client<br/>Cluster/Events"] --> groups
  stubs -->|"gRPC over HTTP/2<br/>protobuf + auth metadata"| cluster
  fake -->|"same services on a real socket"| stubs
  fake -.->|"scripts/record_trace.py --verify"| replay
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
  C->>K: Disk/Copy (point's boot disk)
  K-->>C: Disk (copy-on-write, dsk_…)
  C->>K: Disk/Ready
  K-->>C: Disk ready
  C->>K: Machine/Create from point + disk copy
  K-->>C: Placed (placed, stopped)
  C->>K: Cluster/Events (follow, machine)
  C->>K: Machine/Get … until running
  K-->>C: Event MachinePhase
  C-->>P: Machine (running)
```

## Fleet Cut: quiesce, capture, resume

`virtax_flow.fleet.fleet_cut` coordinates an application fence across
machines. Every guest service acknowledges the same cut id before any capture
is requested; every point must be strictly ready before any writer is resumed.
On a failed prepare or capture, the coordinator resumes attempted guests first,
then removes only points issued by this attempt.

```mermaid
sequenceDiagram
  participant O as fleet_cut
  participant A as Guest service A
  participant B as Guest service B
  participant K as Control API
  O->>A: Inside/Call /virtax.flow.State/Quiesce {cut, participants}
  A->>A: run configured quiesce commands (bounded)
  A-->>O: {ok:true, cut, machine} or ok:false error
  O->>B: Quiesce {cut, participants}
  B-->>O: {ok:true, cut, machine}
  Note over O: only after all barrier acks
  O->>K: Machine/Capture(wait=false, labels fleet_cut=cut) × N
  K-->>O: point ids
  O->>K: Point/Ready(strict=true) × N
  K-->>O: ready
  O->>A: /virtax.flow.State/Resume {cut}
  O->>B: /virtax.flow.State/Resume {cut}
  A-->>O: ok:true (idempotent; stale cuts rejected)
  Note over O,K: on prepare/capture failure: resume first, then remove owned points;
```

The guest service stores the active cut and its configured resume commands in
guest memory, audits each quiesce/resume command with its budget, remembers
released cut ids to reject late prepares, and reports state through
`/virtax.flow.State/Hooks`. A restored point can itself contain a fenced
application, so restored writers are inspected before admitting traffic. The
coordinator cannot intercept arbitrary writes: application consistency depends
on the configured quiesce commands actually fencing the application.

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
proto/                      vendored official protos (+ three name fixes)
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
scripts/generate.sh         regenerate stubs from proto/
scripts/record_trace.py     record / verify the 204-event replay
scripts/make_film.py        render the launch film + captions
scripts/film_render.py      deterministic Pillow motion renderer
site/                       landing page, interactive replay, docs
examples/                   demo.py, speculate.py, bisect-scenario.json
tests/                      unit + end-to-end against the fake
```
