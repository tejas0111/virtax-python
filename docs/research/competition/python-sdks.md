# Python SDK competitors for the virtax control API


> Update 25 Dec 2026: official `virtax` is now 0.1.21 (PyPI and cluster).
> Our vendored descriptors match 0.1.21 30/30, the dual-SDK differential is 27/27,
> and `live.yml` installs 0.1.21 by default. Counts below are the 23 Dec snapshot.
As of **2026-12-23**. Starting point: [`docs/research/competitors.md`](../competitors.md).

**Headline: the "no Python SDK" gap has closed.** On 22-23 December 2026 boxd
published the official Python SDK, `virtax` on PyPI (0.1.18 on 22 Dec, 0.1.19 on
23 Dec). A strong hackathon entry, Branchbox, also ships a Python SDK, and a
third entry, `virtax-py`, is a thin client. The Python slot is now crowded; the
remaining case for this entry is workflow depth, not being first or only.

Baseline for the comparison (this entry, not a competitor): `virtax-flow` 0.1.0,
import name `virtax_flow` (coexists with the official `virtax` SDK), <https://github.com/tejas0111/virtax-python> - sync + async,
shipped real-socket fake control plane, pytest plugin with warm-VM fixtures,
`speculate`/`race` with `keep_winner`, 930 tests passing against the fake plus 2
cluster tests skipped; `adapt()` runs five workflow families on the official client.

## The short table

| Name | URL | Class | What it actually implements | Depth evidence |
| - | - | - | - | - |
| `virtax` (official Python SDK) | <https://pypi.org/project/virtax/> · <https://docs.virtax.dev/reference/python-sdk> | **Direct** | Every control-API group; `Client` + `AsyncClient`; typed failures; event waits; streams; points (and `image.point()` which copies the boot disk) | Streaming exec/join/tunnel/logs/console/fs; async yes; ~20 test modules; real-socket test fake (not shipped); full reference docs; 17,337 source lines |
| `branchbox` (Branchbox) | <https://github.com/stellarlumens29/branchbox> | **Direct** | A `virtax` Python SDK mirroring the TS surface (177/177 methods) plus a forkable-sandbox layer: checkpoint, fork N, run, diff, meter, `keep_winner`, rollback, egress presets | Sync + async; streams; 129 unittest tests; in-memory fake transport; real-cluster CI verification; prompt-injection harness; docs in repo; not on PyPI |
| `virtax-py` (revan997) | <https://github.com/revan997/virtax-python-sdk> | **Direct** | Generated stubs, `connect()`, TS-shaped namespaces, endpoint rules, six error classes, `FakeTransport` | 8 unittest tests; sync only; no exec streaming; no fork/speculation; README only; never run against a cluster |
| `virtax` (official TypeScript SDK) | <https://www.npmjs.com/package/virtax> · <https://docs.virtax.dev/reference/typescript-sdk> | Adjacent | Reference client: full surface, typed ids/failures, streams, points/forks, shipped `virtax/testing` fake | Async JS; streaming `spawn`/`connect`; fake control plane; docs; npm 0.1.19 |
| `virtax` (official Rust SDK) | <https://crates.io/crates/virtax> · <https://docs.virtax.dev/reference/rust-sdk> | Adjacent | Full surface on tokio: typed ids, builders, typed failures, streams, points/forks | Async; streaming exec/fs/tunnel/console; no fake control plane documented; crates.io 0.1.19 |
| `vx` CLI | <https://docs.virtax.dev/reference/vx> | Adjacent | Every API operation as a subcommand, `--json` for scripts | No types, no streaming API, no error objects - shelling out and parsing JSON |
| `virtx` (brekkylab) | <https://pypi.org/project/virtx/> · <https://virtx.sh/docs/sdk> | Adjacent | Python SDK for a different microVM sandbox platform: sandboxes, jobs, files, images, volumes, projects, packages, port forwarding | Async only ("a call is a coroutine"); job log streaming; docs; different control API and product |
| `boxfork` Python SDK | <https://boxfork.dev/reference/python-sdk> | Adjacent | Sandbox client for boxfork: commands, files, ports, snapshots, `fork(count)`, reset, pools, RL envs | Sync + async; streaming stdout/stderr callbacks; forks keep files, **not processes/memory**; stdlib only; docs; different platform |

## Direct competitors, in detail

### 1. Official Python SDK - `virtax` 0.1.19 (boxd-sh)

- **URLs:** <https://pypi.org/project/virtax/> ·
  <https://docs.virtax.dev/reference/python-sdk> ·
  <https://github.com/boxd-sh/virtax/tree/main/sdk/python>
- **What it implements:** the whole control API in the API's own names -
  machines (lifecycle, devices, resize, move, capture, exec/join/tunnel/logs/
  console, fs), disks, points, networks, ports, hosts, gateways, zones,
  issuers/certificates, secrets, registry credentials, guest/host services,
  access, nodes/cluster, license and usage reports. `virtax.Client` blocks;
  `virtax.AsyncClient` awaits and reads streams with `async for`. Same endpoint
  rules as `vx`, six typed failure classes, event-driven waits, `Arrived` /
  `CalledOff` / `Overtaken` arrivals.
- **Depth evidence:**
  - *Streaming:* yes - `inside.exec`, `join`, `tunnel`, `logs`, `console`, and fs
    read/write streams (`test_inside.py`, `test_fs.py`).
  - *Async:* yes, a parallel `_async/` tree next to `_sync/`.
  - *Points/forks:* yes - `machine.capture`, `point`, `image.point()` (waits for
    the point, copies its boot disk, waits for the copy). There is no named
    `fork` helper: a grep of the 0.1.19 sdist for `fork` finds 0 hits in `src/`.
  - *Tests:* ~20 modules under `sdk/python/tests` (`test_machine`,
    `test_inside`, `test_waits`, `test_fs`, `test_parity`, `test_wire`, ...).
    Its fake is a real gRPC server on `127.0.0.1` (`tests/fake.py`), and
    `conftest.py` also runs the TypeScript fake through `bun` and points both
    clients at it.
  - *Fake:* test-only. There is no `virtax.testing` in the published sdist
    (`find src -type d -name testing` returns nothing).
  - *Docs:* the full reference above, plus PyPI README and published provenance.
  - *Size:* 17,337 lines of Python in the 0.1.19 sdist.
- **Assessment: direct competitor, and the strongest on API surface, docs and
  distribution.** It owns the `virtax` PyPI name (our import name). It has no
  speculative execution, no `keep_winner`, no pytest plugin and no warm-VM
  fixtures (grep for `speculat`, `keep_winner`, `pytest` and `fixture` in its
  `src/` returns 0 each).

### 2. Branchbox - `branchbox` (stellarlumens29)

- **URL:** <https://github.com/stellarlumens29/branchbox> (also a YouTube demo,
  "Branchbox: Fork an AI Sandbox From One Instant | Python SDK for virtax").
- **What it implements:** two packages in one distribution (the PyPI name would
  be `branchbox`, not `virtax`): a full `virtax` Python SDK and the Branchbox
  workflow. The SDK is descriptor-driven rather than codegen'd, with sync and
  async clients, TLS vs plaintext endpoints, and the six failure classes. The
  workflow checkpoints a sandbox to a point, forks N branches from that one
  instant, runs a different attempt per branch with per-branch egress, diffs,
  meters, keeps the winner and rolls back or discards the rest.
- **Depth evidence:**
  - *Streaming:* yes (`src/virtax/streams.py`, bidi handlers for
    console/tunnel/spawn).
  - *Async:* yes (`src/virtax/aclient.py`, `anamespaces.py`).
  - *Points/forks:* yes, and deeper than a plain client: `fork(point, n)`,
    `keep_winner`, `rollback`, `run_all`, `diff`, `meter`.
  - *Tests:* 129 `def test` functions (README says 129; `docs/TESTING.md` says
    122 - the discrepancy is in their own docs). Plain `unittest`, no pytest
    dependency and no pytest plugin entry point.
  - *Fake:* `src/virtax/testing.py` - `FakeTransport` / `AsyncFakeTransport` /
    `InMemoryControl`. It is a transport double, not a socket: no gRPC server,
    no `add_insecure_port`.
  - *Real cluster:* yes - a GitHub Actions workflow installs virtax single-node
    on a KVM runner and runs the whole checkpoint/fork/keep/rollback story.
  - *Docs:* README, `docs/API.md`, `docs/TESTING.md`,
    `docs/PROMPT_INJECTION.md`.
  - *Size:* 8,861 lines of Python under `src/`.
- **Assessment: direct competitor, and the closest to our workflow story.** It
  already has `keep_winner`, fork fan-out, sync + async and a fake. It is not on
  PyPI (404, checked 2026-12-23), has no pytest fixtures and no real-socket fake.

### 3. `virtax-py` - revan997/virtax-python-sdk

- **URL:** <https://github.com/revan997/virtax-python-sdk>
- **What it implements:** generated stubs, `connect()`, namespaces named as in
  the TS SDK, `vx`-style endpoint rules, the six error classes, `image_oci()`,
  `machine.until()`, `disk.wait_ready()` and a `FakeTransport`.
- **Depth evidence:** 8 unittest tests; sync only; no exec streaming; no async;
  no point/fork workflow; README only; its own "honest status" says it has not
  run against a live cluster and that typed ids and exec streaming are next.
- **Assessment: direct but thin.** It fills the "plain Python client" slot, not
  the workflow slot.

## Adjacent, not direct competitors

- **Official TypeScript SDK** (`virtax` on npm, 0.1.19): the reference client.
  Full surface, typed ids/failures, streaming `spawn`/`connect`, points/forks and
  the shipped `virtax/testing` fake control plane. Not Python, so adjacent - but
  it sets the bar every Python SDK is measured against.
- **Official Rust SDK** (`virtax` on crates.io, 0.1.19): async on tokio, full
  surface, typed ids and failures, streaming exec/fs/tunnel/console. Not Python;
  no fake control plane is documented in its reference.
- **`vx` CLI**: adjacent. Covers every API operation with `--json`, but has no
  types, streaming API or error objects; competitors.md is right that parsing it
  from Python is not a client.
- **`virtx` (brekkylab)** on PyPI 0.3.0: a Python SDK for a different microVM
  sandbox product and a different control API (HTTP, `libvirtx_core`). Async
  only, with sandbox/job/file/image/volume namespaces, job log streaming and its
  own docs. It competes for "Python microVM SDK" mindshare, not for virtax API
  coverage.
- **`boxfork` Python SDK**: a self-hosted sandbox platform with a Python SDK
  (sync + async, stdlib only). It can snapshot and `fork(count)`, but a fork has
  the files only, not the processes or memory - the opposite of virtax's
  memory-preserving point. Adjacent product, useful as a comparison for the
  fork UX.
- **Applications built on virtax**, not SDKs: Rewind
  (<https://github.com/khsbory/rewind-virtax>) forks one memory point into
  competing repairs and keeps the uniquely verified winner; XØRATH
  (<https://github.com/zalana28/xorath>) resumes one Python transaction in eight
  VMs and inspects the winning branch; `vx-branch`
  (<https://github.com/mevlanayalcin/vx-branch>) races 16 clones to one release;
  `ramify` (<https://github.com/JahanzaibMohsin9/ramify>) forks a cluster to find
  when it was doomed. Their existence is why fork-and-pick is not a unique idea.

## What this leaves unique to us

| Differentiator | Mark | Why |
| - | - | - |
| Speculative execution over forks | **Shared** | Branchbox does checkpoint -> fork N -> run per branch -> `keep_winner`; Rewind races repairs from one point and adopts the unique verified winner; XØRATH runs one transaction in 8 VMs and keeps the winning branch. Our edge is only that `explore`/`race`/`best` is a general SDK API (sync and async), not an application. |
| Warm-VM pytest kit | **Rare** | None of the competitors has pytest fixtures or a pytest plugin for a golden machine plus a warm fork per test. Official Python SDK: no `pytest11` entry point and no fixtures in its package. Branchbox: plain `unittest`, no pytest dependency. `virtax-py`: unittest. TS/Rust SDKs: not applicable. Ours registers `pytest11` and ships `virtax_client`, `virtax_golden`, `virtax_sandbox` and their async forms. |
| Real-socket fake control plane | **Shared** | The official Python SDK's tests already run a fake gRPC control node on a real socket (`sdk/python/tests/fake.py`, `conftest.py`). Branchbox and `virtax-py` use in-memory transports instead. Our edge is packaging: `virtax.testing.control()` is a shipped, public fake over a real gRPC socket, not a private test helper. |
| `keep_winner` | **Shared** | Branchbox has a literal `keep_winner`; Rewind keeps the unique verified winner; XØRATH keeps the winning branch. Ours is `race(..., keep_winner=True)`. |
| Full sync + async surface | **Table stakes** | The official Python SDK has `Client` and `AsyncClient`; Branchbox has both; `virtx` is async-only; `virtax-py` is sync-only. Against the top two competitors this is expected, not differentiating. |

**Net:** only the warm-VM pytest kit comes out unique. Speculative execution,
`keep_winner` and real-socket fakes are shared with at least one competitor, and
sync+async is table stakes. The honest positioning against the official SDK and
Branchbox is depth of workflow and packaging (public fake, pytest kit,
speculation API), not exclusive capabilities.

## Sources and searches

Checked 2026-12-23. Queries and pages, so the "unique" calls above can be
audited:

**Web searches (exact queries)**

1. "virtax Python SDK control API"
2. "virtax SDK Python GitHub"
3. "virtax pypi python client"
4. "virtax TypeScript SDK npm @virtax"
5. "virtax Rust SDK crates.io"
6. "\"virtax\" Python SDK hackathon Branchbox"
7. "github \"virtax\" python client fork points"
8. "site:github.com virtax python sdk"
9. "Branchbox virtax Python SDK github"
10. "virtax discord python sdk community"
11. "vaartix Python SDK" (ruled out: `vaartix` is an email API, a name collision)
12. "\"virtax\" \"Python SDK\" -hackathon"

**virtax docs and site**

- <https://docs.virtax.dev/llms.txt> (full page index)
- <https://docs.virtax.dev/reference/python-sdk.md>
- <https://docs.virtax.dev/reference/typescript-sdk.md>
- <https://docs.virtax.dev/reference/rust-sdk.md>
- <https://docs.virtax.dev/reference/vx.md>
- <https://github.com/boxd-sh/virtax> (README at main)

**Registries**

- PyPI: <https://pypi.org/project/virtax/> (0.1.19, released 2026-12-23; 0.1.18 on
  2026-12-22). Candidate-name probes over the PyPI JSON API: `virtax` 200;
  `virtax-sdk`, `virtax-py`, `virtax-python`, `pyvirtax`, `virtax-client`,
  `virtax-testing`, `branchbox`, `vxpg`, `rewind-virtax` all 404.
- PyPI: <https://pypi.org/project/virtx/> (0.3.0, brekkylab) via its JSON API.
- npm: <https://registry.npmjs.org/virtax> (0.1.19; exports `./testing`) and the
  npm search API `text=virtax` (1 package).
- crates.io: <https://crates.io/api/v1/crates/virtax> (0.1.19) and
  `keyword=virtax` (5 crates - `virtax`, `virtax-client`,
  `virtax-cluster-proto`, `virtax-control-api`, `virtax-machine` - all from
  boxd-sh).

**GitHub**

- <https://api.github.com/search/repositories?q=virtax> (29 repos, sorted by
  update; our own `tejas0111/virtax-python` excluded as us)
- <https://api.github.com/search/repositories?q=virtax+python> (4 repos:
  `tejas0111/virtax-python`, `stellarlumens29/branchbox`, `zalana28/xorath`,
  `revan997/virtax-python-sdk`)
- <https://github.com/revan997/virtax-python-sdk>
- <https://github.com/stellarlumens29/branchbox> (README, `docs/TESTING.md`,
  `pyproject.toml`, `src/virtax/testing.py`)
- <https://github.com/boxd-sh/virtax/tree/main/sdk/python> (contents of
  `sdk/python`, `sdk/python/tests`, `sdk/python/src/virtax`; README and
  pyproject fetched raw)

**Discord**

The boxd Discord (<https://discord.gg/ka46ermEUB>) is login-gated and could not
be read directly. It was reached only through public search results that quote
the hackathon page and docs. No claim in this document depends on a Discord
message.

**Caveats**

- GitHub code search without a token was not available, so a Python client that
  neither names nor describes itself with "virtax" could be missed; the
  repository search above is name/description level.
- Counts are as of 2026-12-23 and move: the official SDK went 0.1.18 -> 0.1.19 in
  one day, and Branchbox is not yet published.
- "Rare" above means unique among the entries checked in these sources, not
  unique in the world.
