# Architecture

## System overview

```mermaid
flowchart TB
  subgraph your["Your Python"]
    app["Application code"]
    tests["Tests"]
  end
  subgraph sdk["virtax-python"]
    client["Client / AsyncClient<br/>endpoint, auth, errors, waits"]
    groups["Namespaces<br/>machine · disk · point · network<br/>port · host · range · cluster · access · secret"]
    views["Models<br/>Machine · Disk · Point · PublicPort · ExecResult"]
    stubs["Generated gRPC stubs<br/>src/virtax/_pb"]
    fake["Fake control plane<br/>virtax.testing"]
  end
  cluster[("virtax cluster<br/>control nodes · workers · ingress")]
  app --> client
  tests --> fake
  client --> groups --> stubs
  client --> views
  stubs -->|"gRPC over HTTP/2<br/>protobuf + auth metadata"| cluster
  fake -->|"same services on a real socket"| stubs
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
src/virtax/
  _pb/                      generated stubs (committed: no protoc to install)
  client.py                 sync client and namespaces
  aio.py                    async client
  models.py                 Pythonic views with .raw
  errors.py                 gRPC details → Failure(class, code, fields, type)
  endpoint.py               VIRTAX_API forms, TLS, CA
  ids.py                    typed id checks
  _common.py                request builders (devices, egress, size, env)
  _events.py                the follower thread for event waits
  testing/fake.py           the in-memory control plane
scripts/generate.sh         regenerate stubs from proto/
site/                       landing page
examples/demo.py            the tour the video shows
tests/                      unit + end-to-end against the fake
```
