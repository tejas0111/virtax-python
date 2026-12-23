# Sandbox and microVM APIs for Python developers

Research note, read on 2026-12-23. Scope: products that give developers a
programmable sandbox or microVM and expose snapshots, forks, warm pools or
suspend/resume. The question for every entry is not "is it a VM?" but "can a
Python program branch a running machine, and where does that machine run?"

Short answer: memory-included branching is no longer rare. E2B, Daytona,
Mitos, Morph and microsandbox all advertise some form of memory capture or
live fork. What is still rare is doing it on hardware you own, through a
control plane you can test without hardware. That is virtax's corner.

## Summary

| Product | Memory-included fork? | Python SDK | Pricing model | Your hardware? |
|---|---|---|---|---|
| Modal Sandboxes | Memory snapshot (alpha), but source terminates; filesystem snapshot is disk-only | Yes, first-class | Per CPU-core-second and GiB-second | No |
| E2B | Yes, true fork with source kept running; N-way | Yes, sync + async | Per vCPU-second and GiB-second | No (BYOC on Enterprise) |
| Daytona | Yes for Linux VM/Windows forks; disk-only for containers and macOS | Yes, sync + async | Per core-hour, GiB-hour, disk-hour | No (BYOC regions offered) |
| Fly.io Machines | Suspend/resume captures memory, one machine at a time; no N-way fork | No official SDK | Per-second while running; storage for suspended | No |
| Morph Cloud | Yes, memory+disk snapshots, N-way branch | Yes | Morph Compute Units, $0.05/MCU-hour | No |
| microsandbox | Yes locally (full snapshot, CoW fork); disk-only on cloud | Yes, async-first | Apache-2.0 OSS; managed cloud | Yes, local machine |
| Mitos | Yes, live copy-on-write fork, N-way | Yes, sync + async | Per vCPU-second + GiB-second; Apache-2.0 engine | Yes, self-hosted on K8s |
| Kubernetes Agent Sandbox | Warm pools; gVisor pod snapshots restore memory, not live fork | Yes (snapshots Python-only) | Free OSS; you pay for the cluster | Yes, your K8s cluster |
| sandkiln | Full memory+disk snapshot; fork from snapshot, one live fork at a time | Yes, sync + async | MIT OSS, self-hosted | Yes, single host |

## Modal Sandboxes

- **Workflow.** `modal.Sandbox.create(app=..., image=...)` returns a sandbox
  handle that behaves like `asyncio.subprocess.Process`; you run commands with
  `.exec()`, read `.stdout`, then either `snapshot_filesystem()` (returns an
  `Image`) or `_experimental_snapshot()` (returns a `SandboxSnapshot`).
  Restoring is `modal.Sandbox.create(image=...)` for filesystem snapshots or
  `Sandbox._experimental_from_snapshot(snapshot)` for memory snapshots
  ([snapshots guide](https://modal.com/docs/guide/sandbox-snapshots),
  [Sandbox SDK](https://modal.com/docs/sdk/py/latest/Sandbox)).
- **Memory fork or disk only?** Both, with different shapes. Filesystem and
  directory snapshots are disk only and can spawn many sandboxes. Memory
  snapshots capture memory plus filesystem, but are alpha: taking one
  terminates the source sandbox, they expire after 7 days, cannot run with
  GPUs, cannot pin a region, and must restore on the same instance type.
  Filesystem snapshots default to a 30-day TTL. So Modal has memory-included
  restore, not a live fork that leaves the parent running.
- **Python ergonomics.** Among the best. Object-oriented, typed, context
  managers, process-like handles, `modal.App.lookup`, and the same API in Go
  and JS. It feels like a Python library, not a REST wrapper.
- **Pricing.** Usage-based per second: Sandboxes at $0.1419 per CPU core-hour
  and $0.024 per GiB-hour (with bursting above the request), volumes at
  $0.09/GiB/month, egress at $0.04/GiB
  ([pricing](https://modal.com/pricing)).
- **Vs virtax.** Modal is a hosted multi-tenant fleet: you do not manage nodes
  or own the hardware, and the control plane is Modal's. Its memory snapshot is
  a terminate-and-restore checkpoint with a 7-day life, not a point you can
  fork many ways while the original keeps working. Its Python surface is more
  polished than virtax-python's today, but it cannot expose cluster lifecycle
  because there is no cluster of yours.

## E2B

- **Workflow.** `Sandbox.create()`, run code, then `sandbox.fork(count=N)` for
  running copies or `sandbox.create_snapshot()` for a reusable ID that
  `Sandbox.create(snapshot_id)` boots later. The CLI has
  `e2b sandbox fork <id>` ([forking](https://docs.e2b.dev/sandbox/fork),
  [snapshots](https://docs.e2b.dev/sandbox/snapshots)).
- **Memory fork or disk only?** A real memory fork. The source is paused,
  captured with filesystem and memory, then resumed with the same ID and
  expiration; each child starts from that exact instant and diverges. The SDK
  and CLI allow up to 20 forks per call, and the API reference allows
  `count` 1-100. Snapshots can also be filesystem-only with
  `mode="filesystem"` ([fork API](https://docs.e2b.dev/api-reference/sandboxes/fork-sandbox)).
- **Python ergonomics.** Strong: `pip install e2b`, `Sandbox` and
  `AsyncSandbox`, `commands.run`, `files.write`, typed exceptions, and a
  client object (`E2B(...)`) for multi-key processes
  ([Python SDK](https://github.com/e2b-dev/e2b/blob/main/packages/python-sdk/README.md)).
- **Pricing.** Hobby is free with $100 of one-time credit; Pro is
  $150/month plus usage; Enterprise is custom (starting at a $2,000/month
  commit with 500 concurrent sandboxes per the pricing page). Usage is
  $0.000014 per vCPU-second ($0.0504/vCPU-hour) and $0.0000045 per GiB-second
  ($0.0162/GiB-hour); disk is included (10 GiB Hobby / 20 GiB Pro)
  ([pricing](https://e2b.dev/pricing), [billing](https://docs.e2b.dev/billing)).
- **Vs virtax.** E2B is the closest match on the fork primitive and arguably
  ahead on it: one call fans a warm source into many running children, on a
  hosted fleet with no hardware to own. Virtax's difference is that the same
  primitive runs against your cluster, with your node lifecycle and no
  per-second meter. E2B's BYOC is Enterprise-only and still runs E2B's
  control plane inside your cloud account; virtax's control plane is the
  product on your hardware.

## Daytona

- **Workflow.** `Daytona()` client, `daytona.create(...)`, then
  `sandbox.fork(memory=True|False)` or `sandbox.create_snapshot(name)`.
  Sandboxes can be created from snapshots, and a snapshot can back a warm
  pool of pre-created running sandboxes that claim requests instantly
  ([Python Sandbox API](https://www.daytona.com/docs/python-sdk/sandbox),
  [snapshots](https://www.daytona.io/docs/en/snapshots/),
  [sandboxes](https://www.daytona.io/docs/en/sandboxes/)).
- **Memory fork or disk only?** Memory-included forks exist, but with shape
  restrictions. Fork requires a persistent sandbox and refuses attached
  volumes; Linux VM and Windows forks continue from memory by default
  (`memory=False` copies disk only and boots fresh); macOS forks are disk
  only; container sandboxes cannot fork at all, only snapshot
  ([fork docs](https://www.daytona.com/docs/python-sdk/sandbox)). Snapshots are
  "cold" (filesystem only, stopped sandbox) or "hot" (filesystem + memory,
  running Linux VM).
- **Python ergonomics.** Very good: official `daytona` package for Python
  3.10+, `Sandbox` and `AsyncSandbox`, typed errors such as `ConflictError`,
  `GoneError` and `NotSupportedForClassError`, plus extras for OpenTelemetry
  and the v0 namespace ([PyPI](https://pypi.org/project/daytona/2.9.0/)).
- **Pricing.** Pay as you go, billed per second but priced per hour:
  $0.0706/core-hour for Zen 3-class CPU, $0.0113/GiB-hour RAM, persistent
  disk $0.000108/GiB-hour, snapshots $0.000108/GiB-hour, plus GPU rates.
  Starter is $0 with credits, Team starts at $250 compute/month, Enterprise is
  custom ([pricing](https://www.daytona.com/pricing),
  [billing](https://www.daytona.com/docs/billing)).
- **Vs virtax.** Daytona is a hosted, broad-OS compute platform (Linux,
  macOS, Windows, GPUs) with a polished Python SDK. Its fork is a feature on
  top of a general sandbox product, and the control plane, fleet and billing
  are Daytona's. Virtax puts the point/fork at the center and gives you the
  cluster's own API; Daytona gives you a much wider machine catalog and no
  hardware to run.

## Fly.io Machines

- **Workflow.** `fly machine run`, then lifecycle through flyctl or the
  Machines API. Suspend is `POST /v1/apps/{app}/machines/{id}/suspend`; start
  resumes from the snapshot. Fly Proxy can auto-suspend on idle and auto-start
  on a request. `fly machine clone` copies a machine's config and image, and
  volumes can be snapshotted and restored
  ([suspend/resume](https://docs.fly.io/reference/suspend-resume),
  [clone](https://docs.fly.io/flyctl/cmd/fly_machine_clone)).
- **Memory fork or disk only?** Suspend/resume is memory-included: Firecracker
  snapshots CPU, memory and open file handles, resumed in a few hundred
  milliseconds. But it is one machine resuming itself, not a fork. There is no
  N-way branch from a memory snapshot. Clone is disk/config only, and volume
  snapshots are disk only. Snapshots are explicitly not guaranteed: deploys,
  host migrations, maintenance or corruption can force a cold start, and
  suspend is only recommended at ≤2 GB memory
  ([suspend/resume](https://docs.fly.io/reference/suspend-resume)).
- **Python ergonomics.** Weakest of this list. There is no official Python SDK
  for Machines; Python developers use `httpx`/`requests` against the REST API,
  shell out to `flyctl`, or use community clients. Fly's agent story is MCP
  and flyctl, not a Python package.
- **Pricing.** Per-second while a machine runs, by CPU/RAM size. Suspended and
  stopped machines cost storage only, $0.15/GB/month of rootfs; volume
  snapshots are $0.08/GB/month with 10 GB free
  ([pricing](https://docs.fly.io/about/pricing)).
- **Vs virtax.** Fly is a mature global app platform, not a sandbox API: it has
  memory suspend but no fork, no point, no Python client. Virtax's difference
  is the branch primitive and the Python control surface; Fly's advantage is a
  fully managed global fleet and years of operational tooling.

## Morph Cloud

- **Workflow.** `MorphCloudClient()`, `client.snapshots.create(...)`,
  `client.instances.start(snapshot_id)`, `instance.snapshot()` to capture a
  running instance, and `instance.branch(count=N)` to snapshot once and start
  N clones ([branch](https://cloud.morph.so/docs/documentation/instances/branch),
  [snapshots](https://cloud.morph.so/docs/documentation/instances/creating-snapshot)).
- **Memory fork or disk only?** Memory included. Snapshots are immutable
  point-in-time copies of memory and disk, and instances started from them
  continue running processes. Pause preserves memory; stop terminates. Branch
  is N-way fan-out from one snapshot. Morph calls the technology
  "Infinibranch" and claims snapshot/branch/restore under 250 ms
  ([Morph docs](https://cloud.morph.so/docs/developers)).
- **Python ergonomics.** Good: the `morphcloud` package is the primary SDK
  (`MorphCloudClient`, typed objects, snapshot chains), with a CLI and a
  TypeScript SDK. The Python API even models snapshots as layers:
  `Snapshot.build()` reuses the longest cached prefix
  ([Python SDK](https://github.com/morph-labs/morph-python-sdk)).
- **Pricing.** Morph Compute Units: 1 MCU = 1 vCPU-hour + 4 GB RAM-hour +
  16 GB disk-hour (or 5 TB snapshot-hours), $0.05 per MCU-hour, charged as the
  max of the dimensions. Plans: Developer $0, Team $40/month with 1,000 MCUs,
  Scale $250/month with 7,500 MCUs
  ([pricing](https://cloud.morph.so/web/pricing)).
- **Vs virtax.** Morph is the closest hosted analogue of virtax's
  point-and-fork model, with a Python-first snapshot-chain design. It is still
  hosted: no nodes, no own hardware, per-MCU billing, and the branch is a
  managed snapshot service rather than a control plane you operate. Virtax
  wins on ownership and cluster transparency; Morph wins on snapshot-layer
  caching ergonomics and zero-ops.

## microsandbox

- **Workflow.** `Sandbox.create(name, image="...")`, `await sandbox.shell(...)`,
  then `sandbox.snapshot("history", full=True)` to capture, `sandbox.fork("x")`
  to branch locally, or `Sandbox.restore("api:baseline", cow_memory=True)` to
  start from a checkpoint ([Python snapshots](https://docs.microsandbox.dev/sdk/python/snapshots),
  [snapshot guide](https://docs.microsandbox.dev/sandboxes/snapshots)).
- **Memory fork or disk only?** Local: both. Snapshots are a history of
  checkpoints; disk is the default, `full=True` adds memory, execution and
  device state, and forks use copy-on-write memory. Cloud: disk snapshots
  only; full snapshots and pause/resume are documented as local-only
  ([features](https://microsandbox.dev/features/snapshots)).
- **Python ergonomics.** Strong async-first Python: `async with await
  Sandbox.create(...)`, typed dataclasses, `StrEnum`s, `.pyi` stubs and
  `py.typed`; `pip install microsandbox` bundles the runtime on Linux, macOS
  and Windows (WHP preview) ([PyPI](https://pypi.org/project/microsandbox/)).
- **Pricing.** Apache-2.0 open source, free locally. A managed cloud exists
  (the docs mark several features "limited on cloud"), but no public rate card
  was captured in this research; treat cloud pricing as unverified here.
- **Vs virtax.** microsandbox is the local-first opposite: one machine, one
  developer, no cluster, no fleet. It matches virtax on memory snapshots and
  CoW forks locally, and beats it on laptop onboarding. It does not offer a
  cluster control plane, node lifecycle, or a multi-tenant API; virtax is the
  one you'd run for a team's shared hardware.

## Mitos

- **Workflow.** `pip install mitos-run`, then `import mitos;
  sb = mitos.create("python"); swarm = sb.fork(8)`, with `exec`, `run_code`,
  `files`, `pty`, `pause/resume`, and `terminate`. Hosted at mitos.run or
  self-hosted on Kubernetes via `SandboxPool`, `Sandbox` and `Workspace` CRDs
  ([site](https://mitos.run/), [PyPI](https://pypi.org/project/mitos-run/)).
- **Memory fork or disk only?** Live memory fork, N-way. A fork copies the
  running VM with copy-on-write: children share the parent's pages and pay for
  what they dirty (about 3 MiB each right after a fork). The project claims
  ~27 ms per fork. The engine is Firecracker + KVM, with the fork served by a
  per-node `forkd` over gRPC and an HTTP sandbox API
  ([architecture](https://mitos.run/docs/architecture)).
- **Python ergonomics.** Excellent and directly comparable to virtax-python:
  sync and async clients, `run_code`, file operations, PTY, structured error
  envelopes with `code` and `remediation`, plus a TypeScript SDK, CLI and MCP
  server.
- **Pricing.** Hosted: per second, vCPU $0.046/vCPU-hour, RAM $0.012/GiB-hour,
  storage $0.073/GiB-month, no egress fees, no platform fee, $100 signup
  credit; the page labels rates illustrative until GA. The engine is
  Apache-2.0 and free to self-host ([pricing](https://mitos.run/pricing)).
- **Vs virtax.** This is the sharpest competitor. It shares the thesis:
  Firecracker forks on hardware you can own, Python-first, K8s-based. The
  difference is the control plane: Mitos is Kubernetes CRDs plus `forkd`,
  while virtax is its own gRPC control plane with points, disks, networks,
  ports, node lifecycle, leader following and a fake control plane for tests.
  Mitos is ahead on live N-way fork ergonomics (`sb.fork(8)`), MCP, and having
  a hosted option today.

## Kubernetes Agent Sandbox (kubernetes-sigs)

- **Workflow.** Install the Agent Sandbox controller, define a
  `SandboxTemplate` and `SandboxWarmPool`, then in Python:
  `SandboxClient().create_sandbox(warmpool="example-sandbox-pool", namespace="default")`,
  `sandbox.commands.run(...)`, `sandbox.terminate()`. Snapshots go through
  `PodSnapshotSandboxClient` on GKE with gVisor
  ([project docs](https://agent-sandbox.sigs.k8s.io/),
  [snapshots](https://agent-sandbox.sigs.k8s.io/docs/sandbox/snapshots/)).
- **Memory fork or disk only?** Warm pools, not forks: pre-created running
  sandboxes are claimed instantly. Pod snapshots capture a gVisor sandbox's
  filesystem and memory and restore it on suspend/resume, one sandbox to its
  own state; a "golden snapshot" policy can share one snapshot group across a
  whole template so every warm-pool sandbox boots from it. There is no
  documented live N-way fork of a running sandbox.
- **Python ergonomics.** Good official Python client (`pip install
  k8s-agent-sandbox`), with a `SandboxClient` and command/file helpers. The
  GKE snapshot path is Python-only because the Go client doesn't wrap GKE's
  `podsnapshot.gke.io` resources yet.
- **Pricing.** Free open-source software (Apache-2.0 Kubernetes project).
  You pay for the Kubernetes cluster and nodes (GKE, EKS, AKS, or your own),
  which is where the real cost lives. GKE has a managed Agent Sandbox
  integration.
- **Vs virtax.** Agent Sandbox is Kubernetes-native and runtime-agnostic
  (gVisor, Kata, runc, Firecracker examples), which is its strength: it meets
  teams where their cluster already is. Virtax is not Kubernetes-shaped; it is
  a purpose-built API for machines, points and forks. Agent Sandbox is ahead
  on ecosystem, isolation-runtime choice and warm-pool integration; virtax is
  ahead on memory branching and on a Python client that can drive the whole
  control plane, not just sandbox pods.

## sandkiln

- **Workflow.** Run the `sandkilnd` daemon yourself, then
  `Sandbox.create(name=..., vcpu_count=..., mem_size_mib=...)`,
  `sandbox.run_command(...)`, `sandbox.snapshot()` (saves full state, stops the
  VM), `Sandbox.resume(snapshot_id)` (consumes it) or
  `Sandbox.fork(snapshot_id)` (keeps it reusable)
  ([Python SDK](https://sandkiln.mintlify.app/api-reference/python-sdk/sandbox)).
  Pools can transparently resume a warm snapshot for a matching create.
- **Memory fork or disk only?** Memory included: snapshots save full memory
  and disk state, resume boots from that state, and fork boots from it without
  consuming it. It is serialized rather than live: a second fork of the same
  snapshot returns 409 while an earlier fork is still live. Stopping keeps a
  resumable snapshot by default.
- **Python ergonomics.** Good and deliberately symmetric with the JS SDK:
  `sandkiln` on PyPI, sync `Sandbox` plus `AsyncSandbox`, typed exceptions
  (`SandkilnApiError`, `SandkilnSandboxLimitError`, `SandkilnExecTimeoutError`)
  ([introduction](https://sandkiln.mintlify.app/getting-started/introduction)).
- **Pricing.** MIT open source, self-hosted, no hosted service. You pay for
  your own hardware.
- **Vs virtax.** sandkiln is the closest in spirit on ownership: Firecracker
  microVMs, local daemon, free. But it is a single-host daemon API, not a
  cluster control plane. Virtax adds multi-node membership, points as
  first-class resources, N-way branches, and a test fake; sandkiln adds a
  dead-simple local loop and a JS-mirrored API.

## Where virtax-python can be uniquely better

1. **Own hardware plus a real control plane in one client.** Every hosted
   product here hides the cluster; every local OSS product here lacks the
   cluster. Virtax-python is the only client in this set that can drive
   machines, points, forks, disks, networks, ports, pins and node membership on
   hardware you own.
2. **A fake control plane, not just a mock.** `virtax.testing.control()` runs
   the real API surface in-process over a real socket, with an event log. None
   of Modal, E2B, Daytona, Fly, Morph, Mitos, Agent Sandbox or sandkiln ships an
   in-process fake of its own control plane. This lets a Python team test
   fork/branch/cleanup logic in CI without KVM or a cluster.
3. **Pytest-native warm forks.** The `virtax_sandbox` fixture gives each test a
   fresh fork of a golden machine and removes it afterward. Competitors have
   warm pools (Daytona, Agent Sandbox) but not a per-test fork fixture.
4. **Speculative execution as a primitive.** `virtax.speculate` runs the same
   starting state N ways, picks a winner, and cleans up the branches and the
   point when the block ends. No other product in this file exposes that as a
   Python context manager.
5. **One SDK, sync and async, with the cluster's own error model.** Typed
   errors, event-driven waits (`machine.until`, `machine.watch`,
   `cluster.leader`), streaming exec, and leader following are all in the same
   client. Most competitors offer a sandbox CRUD client; virtax-python exposes
   the control plane's actual semantics.
6. **No meter, quota or expiry between you and a fork.** Hosted forks are
   bounded by plan concurrency, snapshot TTLs and instance-type matching
   (Modal's memory snapshot is 7 days and same-instance-type). On your own
   hardware, the limit is your hardware.

## Where they are ahead

1. **Polished, documented Python APIs.** Modal, E2B, Daytona and Mitos have
   mature docs, quickstarts, typed clients and broad examples. Virtax-python is
   a hackathon entry with a long README; it needs the same doc depth.
2. **Hosted zero-ops and global scale.** Modal, E2B, Daytona, Fly and Morph
   give you a URL and an API key, multi-region capacity, GPU SKUs and someone
   else on call. Virtax needs a cluster and KVM-capable hardware first.
3. **Proven N-way live fork performance.** Mitos claims ~27 ms forks and
   ~3 MiB per child; E2B forks up to 20 via the SDK; Morph claims sub-250 ms
   branches. Virtax publishes 0.118 s to capture a point, 0.052 s to copy a
   disk and 0.087 s to start from a point, but not a comparable N-way fork
   benchmark at agent-swarm scale.
4. **Feature breadth.** Daytona covers Linux, macOS, Windows and GPUs;
   Modal has filesystem, directory and memory snapshot types; Morph has
   layered snapshot-build caching; Daytona and Agent Sandbox have warm pools;
   Agent Sandbox offers gVisor and Kata isolation choices.
5. **Ecosystem and integrations.** MCP servers (Mitos, Agent Sandbox), agent
   framework examples (OpenClaw, Claude/OpenAI managed agents, Ray, KEDA),
   LangChain-style tooling, and SDKs in many languages. Virtax-python is one
   language and a fake control plane.
6. **Local onboarding.** microsandbox and sandkiln install with pip and run on
   a laptop (microsandbox even on macOS and Windows). Virtax-python's fake
   helps, but a real fork still needs a Linux/KVM cluster.
