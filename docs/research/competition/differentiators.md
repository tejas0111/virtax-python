# Differentiators, vetted against prior art

Original audit, 2026-12-23. Scope: the five claimed differentiators of the
`virtax-python` entry, against direct competition and the public virtax docs.

**Read for this check:** `README.md`, `docs/research/competitors.md`,
`docs/API_COVERAGE.md`, `SUBMISSION.md`, `src/virtax_flow/speculate.py`,
`src/virtax_flow/testing/pytest_plugin.py`, `src/virtax_flow/testing/fake.py`, and the
public docs at <https://docs.virtax.dev> (index, points, performance, Control
API, TypeScript SDK, Rust SDK, Python SDK, `llms.txt`).

**Verdict key**

| Verdict | Means |
| - | - |
| Unique | No prior art found in direct competition after the searches listed below. |
| Rare | Prior art exists, but only in a few specialized products or as a research primitive; not a mainstream expectation. |
| Table stakes | Multiple mainstream or same-family implementations; not a differentiator on its own. |

The original audit found prior art for all five primitives. The stronger
comparison today is what the workflows can diagnose: which interleaving lost
an update, when rollback became unsafe, or why a healthy port hid a dead
worker. The additions below have local evidence, but the original searches
do not establish that any of them is unique.

## Added after the 2026-12-23 audit

These results come from the fake control plane, local protocol tests and
placement checks. The ten-report proof has passed on a real virtax 0.1.21 cluster
(`evidence/cluster-2026-12-26/`); the capacity gate ran there on two equal-1 GiB
points and returned `deficit` (pool 4/6, warm 0/6). The [live proof](../../RUNNING_ON_A_CLUSTER.md)
defines the expected reports and reproduces them on another cluster.

1. **Storage-bounded checkpoint planning (`--max-points B`)** — `planner.plan`
   enforces an explicit cap on live frozen memory points and their copied
   disks and records the budget in `BisectResult.plan`. Default `auto` compares
   segmented and checkpointed layouts, isolating each probe on a fresh fork.
   For `B >= 2`, the tightest uniform stride is `ceil(N/(B-1))`. A one-point
   budget requires `--strategy linear` or Python `strategy="auto", allow_in_place=True`,
   only for idempotent checks that cannot affect later steps or probes.
   `live.yml` requests `--max-points 4`. See the [planner guide](../../BISECT.md)
   and [budget tests](../../../tests/test_planner_bisect.py).
1. **Guest state fidelity observer (`guest/state_agent.py`, `virtax_flow.state`)** — a
   deployable stdlib-only in-guest agent that reads real `/proc` processes,
   listening sockets, memory and file hashes, plus `state_fidelity` (capture →
   fork → inspect → diff) and `bisect_state` (checkpointed binary search with
   an in-guest state predicate). The [state tests](../../../tests/test_state.py)
   check inspection and diffing. A [live fidelity report](../../GUEST_STATE.md)
   is needed to measure what virtax actually preserves.
1. **[Guest service and consistency hooks](../../GUEST_SERVICE.md)** — the
   [service](../../../src/virtax_flow/guest_service.py) accepts per-machine
   configuration, runs quiesce commands and best-effort fsync before capture,
   and audits actions after start from a point and after wake. [Unix-socket
   gRPC tests](../../../tests/test_guest_service.py) exercise the protocol;
   [fake lifecycle tests](../../../tests/test_guest_hooks.py) check hook
   ordering, configuration and the fork's file hash. Only `verified` in
   `guest-hooks.json` establishes hook evidence on a live run. `unavailable`
   records an absent service.
1. **[Schedule Explorer](../../SCHEDULES.md)** — instead of requiring a known
   failing trace, the [explorer](../../../src/virtax_flow/schedules.py) generates
   legal actor orders and reuses shared prefixes under a checkpoint budget.
   In the [lost-update tests](../../../tests/test_schedules.py), 2 orders pass
   and 4 fail. A witness and a passing neighbor show how swapping two adjacent
   steps changes the result.
1. **[Rollback Horizon](../../HORIZON.md)** — the [runner](../../../src/virtax_flow/horizon.py)
   checks every forward boundary with separate new-reader and rollback forks.
   In the [rollback tests](../../../tests/test_horizon.py), the old reader loses
   an acknowledged order at boundary 2 and sees it again at 3 after backfill.
   The new reader passes throughout. A monotonic binary search could miss that recovery.
1. **[N−1 warm-fleet capacity gate](../../CAPACITY.md)** — the read-only
   [gate](../../../src/virtax_flow/capacity.py) checks whether all requested
   forks fit on workers with whole local copies, now and after each single
   candidate worker loss. A minimum cut explains shared bottlenecks that
   per-point checks miss. [Inventory tests](../../../tests/test_capacity_gate.py)
   and an [exhaustive small-graph oracle](../../../tests/test_capacity_flow.py)
   check the model. It reserves no capacity and runs separately from the live proof.
1. **[Memory-only failure diagnosis](../../LIVE_STATE.md)** — the [demo](../../../examples/memory_live_state.py)
   contrasts a disk-only boot with a warm fork. At step 3 the worker dies,
   but TCP 8080 still listens and all three migration file hashes match step 2.
   `bisect_state` confirms the culprit on a fresh fork. The [tests](../../../tests/test_memory_live_state.py)
   exercise modeled processes and sockets, not actual RAM or TCP restoration.
1. **Dual-SDK wire comparison** — [the differential script](../../../scripts/differential.py)
   can compare `virtax_flow` and boxd's official `virtax` client against the
   same cluster with `--api`. `differential.json` records read-only observations
   such as build, node count, ranges and event kinds. Agreement on the fake
   alone cannot establish real-cluster behavior.

## Original five-claim comparison

| Claim | Prior art found | Verdict | Evidence URL | What would make it stronger |
| - | - | - | - | - |
| **1. Speculative execution over memory-included forks** (fork a running machine N ways, run alternatives, keep the winner) | PandaStack `explore()`/`promote`; crucible fork-per-variant "keep the winner"; FlashVMM live fork "keep the winner"; Morph; Archil fastest-passing-fork promotion; CreateOS; BranchContext "commit the winner"; omnivm speculative microVM branching. Research: speculative checkpoint/restart (FastForward, DMTCP), multithreaded fork (Respec). E2B, Modal and Daytona ship the fork/snapshot primitive but leave winner selection to the user. | **Rare** | <https://docs.pandastack.ai/docs/sandboxes/branch-and-explore/> | A measured real-cluster result (N migration variants: wall clock and RAM versus serial), a scorer/policy API, and promotion that yields a durable machine or a diff, not just a kept VM. |
| **2. Warm-VM pytest fixtures** (session golden machine, per-test fork, async twins) | PandaStack's pytest example (seeded session snapshot, per-test fork); pgmem's pytest plugin (session template snapshot, per-test database forks); forkd's `postgres-fixture` recipe (fork a warmed Postgres per test, ~10 ms); Firecracker's `uvm_restored` fixture (snapshot and restore); Testcontainers/pytest-testcontainers session-scoped warm containers (not VMs). | **Rare** | <https://www.pandastack.ai/blog/parallel-test-isolation-microvms/> | A real-cluster benchmark (cold boot versus fork per test, whole-suite time, memory at N parallel tests), `pytest-xdist` support, isolation torture tests, and a migration recipe. |
| **3. A fake control plane over a real gRPC socket** | The official TypeScript SDK's `virtax/testing` is an in-memory control plane speaking the same protocol over a real socket, in the same product family; pytest-grpc and `grpc.aio` in-process server fixtures; Go `bufconn` fakes; service simulators such as modal-twin, NebiusMocker and LocalStack/moto-style fakes. | **Table stakes** | <https://docs.virtax.dev/reference/typescript-sdk.md#testing-with-the-fake-control-plane> | Differential conformance against a real cluster, an RPC/error coverage matrix, and documented fidelity boundaries. The Python implementation and its depth (events, exec/fs, failure trailers) are the edge, not the idea. |
| **4. `keep_winner` / branch promotion** | PandaStack `promote` with `cleanup_siblings` and `explore(winner)`; BranchContext commit-winner; crucible and FlashVMM keep-winner; git/CI branch promotion; A/B-test winner promotion (Evolve, ExperimentFlow, Apex graduation PRs). | **Table stakes** | <https://docs.pandastack.ai/docs/sandboxes/branch-and-explore/> | Promote into a named durable resource (machine or point) with loser cleanup and a diff/merge path; wire it to traffic switching; prove no points or disks leak. |
| **5. Full sync + async Python control-API surface** | The public virtax docs now document a Python SDK with a blocking `Client` and an asyncio `AsyncClient` covering the same operations; revan997's thin Python SDK; dual-client Python SDKs elsewhere (xAI, Pinecone, Openstatus, qbrix, CaptchaSonic); `grpc.aio` is the standard async gRPC stack. | **Table stakes** | <https://docs.virtax.dev/reference/python-sdk.md> | A per-RPC parity matrix with a test that every sync method has an async twin, async tests for every group, a real-cluster smoke test, and streaming/cancellation parity. |

## Claim 1: speculative execution over memory-included forks

**What the entry claims.** `virtax.speculate` forks one running machine per
plan, runs each plan, collects outcomes, and keeps the winner (`best()`,
`winner`, `keep_winner=True` in `race`/`explore`; async `aexplore`/`arace`).
The README frames this as "many futures, one winner", cheap because each branch
resumes from the same running memory instead of booting.

**Prior art found**

- **PandaStack** ships `sandbox.explore([...])`: fork N ways, run each
  candidate, score, promote the winner, reap losers. Its `promote` endpoint
  takes `{tree_id, cleanup_siblings:true}`. <https://docs.pandastack.ai/docs/sandboxes/branch-and-explore/>
- **crucible** markets "Fork one warm server per variant, run them in parallel,
  keep the winner". <https://cruciblehq.dev/usecase/parallel>
- **FlashVMM** live-forks a running VM into copies and says "Keep the winner.
  Diff it, copy out the fix, remove the rest." <https://flashvmm.com/features/fork>
- **Morph** describes "Fork a running environment, try several fixes in
  parallel, keep the winner". <https://www.morphllm.com/fork-vm-for-ai-agents>
- **Archil** documents parallel agent attempts where "the fastest passing fork
  is promoted, and the rest are deleted".
  <https://archil.com/article/running-parallel-agent-attempts-from-one-starting-state-with-copy-on-write-branches>
- **CreateOS** documents pausing a live sandbox, forking it into N copies with
  the same memory, and keeping the winner.
  <https://createos.sh/guides/blog/solution-recommendation/fork-a-running-sandbox-to-try-several-approaches-in-parallel-and-keep-the-best-one-ebac8c>
- **BranchContext** (PyPI) forks a workspace into CoW branches, runs
  speculative attempts, commits the winner and aborts the rest.
  <https://pypi.org/project/BranchContext/>
- **omnivm** advertises "Speculative MicroVM Branching" from snapshots or live
  instances. <https://github.com/SalyyS1/omnivm>
- **Primitive-level prior art:** E2B forks a running sandbox into many copies
  (<https://docs.e2b.dev/sandbox/fork>), Modal has memory snapshots
  (<https://modal.com/docs/guide/sandbox-snapshots.md>), and Daytona forks VM
  sandboxes with memory (<https://www.daytona.io/docs/en/scale.md>). These leave
  scoring and winner selection to the user.
- **Research prior art:** FastForward does distributed speculative
  parallelization over checkpoint/restart
  (<https://doi.org/10.1016/j.procs.2011.04.044>); Respec uses a multithreaded
  fork primitive for checkpoints
  (<https://dl.acm.org/doi/pdf/10.1145/1736020.1736031>); OS-level speculation
  support goes back to 2011 (<https://doi.org/10.1145/1966445.1966467>).

**Searches run**

- Web: "speculative execution multiple VM forks from memory snapshot keep winner"
- Web: "keep the winner branch promotion speculative execution VM"
- Web: "speculative execution fork virtual machine research paper parallel branches checkpoint"
- Web: "Modal sandbox snapshot fork parallel attempts keep best E2B Daytona microVM"
- Web: "Firecracker snapshot restore multiple microVMs parallel test fixture pytest"
- virtax docs search: `speculative execution fork branches winner` (<https://docs.virtax.dev/.well-known/search?q=speculative%20execution%20fork%20branches%20winner>). The docs describe forks and templates but no speculation feature.

**Assessment.** The raw memory fork is now table stakes among agent sandboxes,
and the best-of-N promotion wrapper is already a repeated product pattern.
What remains uncommon is the packaged Python engine with scoring,
preference, async forms and cleanup. The claim should be "rare", never
"unique", and the README's "nothing else can do cheaply" is too strong.

## Claim 2: warm-VM pytest fixtures

**What the entry claims.** A pytest plugin registers `virtax_client`,
`virtax_golden` (a machine prepared once per session), `virtax_sandbox` (a
fork of it per test, removed after), and async twins `avirtax_client` /
`avirtax_sandbox`. Override `virtax_client` to point at a real cluster.

**Prior art found**

- **PandaStack** published exactly the pattern in June 2026: a session-scoped
  seeded snapshot fixture plus a per-test fork fixture, with the database
  inside the fork. <https://www.pandastack.ai/blog/parallel-test-isolation-microvms/>
- **pgmem** is a pytest plugin that prepares a template database once, takes a
  snapshot, and gives each test a fork (`pgmem_fork`, `pgmem_dsn`).
  <https://shibukawa.github.io/pgmem/guides/python/testing/>
- **forkd** ships a `postgres-fixture` recipe: `initdb` runs once in the
  parent, each child forks in ~10 ms and mutates its own Postgres.
  <https://github.com/deeplethe/forkd/tree/main/recipes/postgres-fixture>
- **Firecracker**'s own test suite has `uvm_restored` (boot, snapshot, restore)
  and `uvm_any` (parametrized over booted/restored).
  <https://github.com/firecracker-microvm/firecracker/blob/main/tests/README.md>
- **Testcontainers / pytest-testcontainers** established session-scoped warm
  containers with per-test reset; not memory forks, but the fixture ergonomics
  are the same. <https://github.com/testcontainers/testcontainers-python/issues/53>

**Searches run**

- Web: "pytest fixture warm VM snapshot fork per test"
- Web: "testcontainers pytest session scoped fixture warm container reuse"
- Web: "Firecracker snapshot restore multiple microVMs parallel test fixture pytest"
- virtax docs search: `pytest warm fork golden fixture` (<https://docs.virtax.dev/.well-known/search?q=pytest%20warm%20fork%20golden%20fixture>). The docs describe points and templates as the golden-image recipe, but no pytest plugin.

**Assessment.** The general shape is well established and the VM-fork version
exists in at least three specialized projects. The entry's edge is packaging
it as an auto-registered virtax plugin with a golden/sandbox pair and async
twins, which no other virtax SDK documents. Rare, not unique.

## Claim 3: a fake control plane over a real gRPC socket

**What the entry claims.** `virtax.testing.control()` starts an in-memory
control plane that serves the real protobuf services over a real gRPC socket
(`grpc.server` on `127.0.0.1`, ephemeral port), keeps an event log, keeps
machine files shared by `exec` and `fs`, and returns the API's failure messages
in the details trailer.

**Prior art found**

- **The official TypeScript SDK** already ships `virtax/testing`, an in-memory
  control plane that "speaks the same protocol as a cluster", with `exec`
  handlers, per-method handlers, files shared by `exec` and `fs`, and two
  ranges. This is the closest prior art and it is in the same family.
  <https://docs.virtax.dev/reference/typescript-sdk.md#testing-with-the-fake-control-plane>
- **pytest-grpc** runs a real gRPC server in another thread, or a fake server
  with fake channel internals. <https://github.com/kataev/pytest-grpc>
- **grpc.aio testing guidance** shows a real in-process server on an ephemeral
  port as the standard way to test a Python gRPC client.
  <https://async-concurrency.com/network-io-protocol-handling/grpc-and-rpc/testing-grpc-aio-services/>
- **Go `bufconn`** is the canonical in-memory gRPC transport for fakes.
  <https://rotational.io/blog/transparently-mocking-grpc-services/>
- **Service simulators:** modal-twin serves Modal's gRPC API locally
  (<https://www.rystic.ai/docs/simulators/modal.md>), NebiusMocker serves
  Nebius's gRPC services (<https://github.com/kfirgollan/NebiusMocker>), and
  LocalStack/moto/CloudMock do the same for cloud APIs.

**Searches run**

- Web: "fake gRPC server in-memory Python testing control plane real socket"
- Web: "in-memory fake control plane gRPC service test SDK LocalStack moto pattern"
- virtax docs search: `pytest fixture testing fake control plane` (<https://docs.virtax.dev/.well-known/search?q=pytest%20fixture%20testing%20fake%20control%20plane>). The only virtax hit is the TypeScript SDK's testing section.

**Assessment.** Table stakes. The reference TS SDK already has the same idea,
and real-socket gRPC fakes are standard practice. The Python implementation is
new, and its depth is a legitimate merit, but it is not a differentiator by
itself.

## Claim 4: `keep_winner` / branch promotion

**What the entry claims.** `race()` keeps the first success and
`explore()`/`race()` accept `keep_winner=True`, so the caller owns the winning
machine instead of having every branch removed.

**Prior art found**

- **PandaStack** `promote` with `cleanup_siblings` and `explore()` returning a
  promoted winner. <https://docs.pandastack.ai/docs/sandboxes/branch-and-explore/>
- **BranchContext** commits the winning branch and aborts the rest.
  <https://pypi.org/project/BranchContext/>
- **crucible / FlashVMM / CreateOS / Morph / Archil** all describe keeping the
  winner and discarding the other forks (links above).
- **Git/CI branch promotion** is a standard release workflow, with automated
  promotion PRs between `develop`, `staging` and production.
  <https://www.releaseray.com/blog/automated-branch-promotions>
- **A/B-test winner promotion** is equally standard: Evolve's "Promote winner"
  flow (<https://evolveab.com/docs/marketer-guide>), ExperimentFlow's
  `POST /api/experiments/{id}/promote`
  (<https://experimentflow.com/api-docs>), and Apex's graduation PRs
  (<https://apex.inc/platform/graduation-pipeline>).

**Searches run**

- Web: "keep the winner branch promotion speculative execution VM"
- Web: "git branch promotion winner staging CI promote branch workflow"
- Web: "A/B testing promote winning variant bandit winner branch deploy"

**Assessment.** Table stakes by name and concept. Once forks exist, keeping
one and deleting the rest is a policy flag. The only room to differentiate is
what promotion *produces*: a durable named machine, a point, a disk diff, or a
traffic switch. Today `keep_winner` just leaves the VM alive.

## Claim 5: full sync + async Python control-API surface

**What the entry claims.** Every service group of the control API is wrapped
in both `virtax.Client` and `virtax.aio.AsyncClient`, with typed errors,
streams and event waits in both.

**Prior art found**

- **The official virtax docs now document a Python SDK** with `virtax.Client`
  (blocking) and `virtax.AsyncClient` (asyncio) under the same method names,
  covering networks, images, disks, machines, inside, fs, points, ranges,
  ports, hosts, gateways, zones, issuers, certificates, secrets, registry
  credentials, guest/host services, access, cluster, license and usage
  reports. <https://docs.virtax.dev/reference/python-sdk.md>
- **revan997/virtax-python-sdk** is another Python client, thin (its README
  says 8 tests), with no async, streaming, points/forks, fake control plane,
  speculation or warm fixtures. <https://github.com/revan997/virtax-python-sdk>
- **Dual sync/async Python SDKs are common:** xAI's `Client`/`AsyncClient`
  over `grpc`/`grpc.aio`
  (<https://deepwiki.com/xai-org/xai-sdk-python/2.3-synchronous-vs-asynchronous-clients>),
  Pinecone (<https://sdk.pinecone.io/python/guides/sync-vs-async.html>),
  Openstatus (<https://www.openstatus.dev/docs/sdk/python/overview>), qbrix
  (<https://qbrix.io/docs/python-sdk/>), CaptchaSonic
  (<https://captchasonic.com/en/docs/clients-sdks/python>).
- **`grpc.aio`** is the standard async gRPC stack in Python.
  <https://grpc.github.io/grpc/python/grpc_asyncio.html>

**Searches run**

- Web: "Python SDK sync and async clients same API surface gRPC"
- Read the virtax docs page: <https://docs.virtax.dev/reference/python-sdk.md>
- virtax docs index: <https://docs.virtax.dev/llms.txt>

**Assessment.** Table stakes. The breadth of the control API is a real merit,
but "sync and async" is not a differentiator in 2026, and the public virtax
docs already describe a Python SDK with both. The entry's own coverage table
is evidence from its suite against its fake, not an independent check.
