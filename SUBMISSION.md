# Submission

> The repository and site are public; the final hand-in is the submitter's.
> Live-cluster verification steps are in `docs/FINAL_HANDOFF.md`.

## Title

**virtax-flow — checkpoint-native correctness and operations for virtax**

## Hook

A migration can pass every new-reader check while the old reader silently
misses an acknowledged order. `virtax_flow` lets teams prepare the guest for
capture, then fork each checkpoint to find exactly when rollback breaks and
when it works again. The same toolkit finds lost updates, checks whether a
warm fleet can survive a worker loss and diagnoses a dead worker behind a
listening port. `fleet-cut` also fences application writers across machines
through the guest service, captures every tier behind one barrier and safely
resumes or rolls back partial failures.

## What is new

The [competition survey](docs/research/competition/differentiators.md) found
prior art for individual fork workflows. What distinguishes this entry among
the surveyed projects is the combination of guest-side capture controls,
repeatable failure diagnosis and read-only placement checks in Python.
The workflows were built during the hackathon using the vendored virtax protos.

### 1. [Fleet Cut](docs/FLEET_CUT.md)

`python examples/fleet_cut.py` restores independent and coordinated points of
three tiers under one live writer. Independent captures restore
`web=1, db=2, cache=3` (torn). `fleet_cut()` sends `/virtax.flow.State/Quiesce`
to every guest service, captures all three machines only after every barrier
acknowledges the same cut, waits for strict point readiness, then sends
`/Resume`: the restored points all show epoch 3 and the machines continue at 4.
A failed prepare resumes acknowledged guests without capturing; a failed capture
removes only points issued by the attempt and resumes everyone; a failed resume
keeps the complete point set and reports `resume-incomplete`. The guest barrier
is implemented in the real guest service and tested over Unix-socket gRPC; the
three-tier demo runs on the protocol-faithful fake. A durable journal (`--journal`)
and `fleet-cut --recover` reconcile a crashed coordinator: they query every
original guest's Hooks, resume only the matching cut owner, report conflicts,
and retain or clean recorded points idempotently. The live proof additionally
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
and durably apply it on all three tiers of the Fleet Cut stack. Point bookkeeping is the fake control
plane and restoration reads ledger bytes only; process memory and sockets are
not restored. Real-cluster validation is pending.

### 2. [Guest service and consistent capture](docs/GUEST_SERVICE.md)

The service implements `virtax.init.Guest` over gRPC. `Configure` sets the
application commands and paths. `Hook` can quiesce writers and flush files
before capture, then run recovery commands after resume. The verifier checks
`before-capture`, `after-start-from-point` and `after-wake`. Local tests use
Unix-socket gRPC and fake lifecycle dispatch. Try `python -m virtax_flow guest-hooks --simulate`.
The `guest-hooks.json` live report distinguishes verified hooks from an
unavailable service; `fleet-cut.json` runs a three-machine cut against
registered guests and records the audit, points and cleanup, or `unavailable`
when the service is not registered. Real-cluster validation is pending.

### 3. [Schedule Explorer](docs/SCHEDULES.md)

`python -m virtax_flow schedules examples/schedules-lost-update.json --simulate`
checks all six legal orders on forks: 2 pass and 4 lose an update (expected
exit 1). A failing witness and a passing neighbor isolate one adjacent swap.
`--max-points` bounds the cache of shared prefixes.

### 4. [Rollback Horizon](docs/HORIZON.md)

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
   `strategy="auto", allow_in_place=True`. The film and 204-event trace show
   `--strategy checkpointed`, which is the
   Python API default. `virtax_flow.lineage` reconstructs a Mermaid provenance
   graph from `Cluster/Events` and powers `replay.html`.
6. **Cross-SDK wire check**: `scripts/differential.py` runs this SDK and
   the official `virtax` 0.1.21 SDK against the same fake — 27/27 semantic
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
`virtax` (protos updated to `0.1.21`, 30/30 shared descriptors byte-identical to official `0.1.21`), with three
documented rpc/return name fixes so `protoc` can read them.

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

## Honest notes

The hermetic suite recorded **967 passed, 2 skipped**. The workflow demos
above use the fake control plane.

- This package installs as `virtax_flow` and coexists with the official
  `virtax` PyPI SDK in one environment. `virtax_flow.adapt(official_client)`
  runs the workflow layer on boxd's client; `tests/test_compat.py` exercises
  bisect, explore, compare, canary and lineage that way. See
  `docs/COEXISTENCE.md`.
- No real cluster was available in this build environment (no `/dev/kvm`;
  Google Colab was checked too and also lacks KVM — see `docs/COLAB_KVM.md`).
  The SDK is tested against the fake and the official protos. To verify it on
  virtax, either click **Actions → "live cluster proof" → Run workflow** with
  `VIRTAX_API` / `VIRTAX_API_KEY` secrets (default `mode=remote`, no KVM needed on the
  runner; `mode=install` provisions a real virtax 0.1.21 cluster on a
  KVM-capable runner), or run `./scripts/prove-live.sh` locally with those two
  variables set. A successful proof produces ten reports: `conformance.json`,
  `benchmark.json`, `differential.json`, `bisect.json`, `state-fidelity.json`,
  `lineage.json`, `schedules.json`, `horizon.json`, `guest-hooks.json` and
  `fleet-cut.json`.
  Both proof paths require schedules and horizon to exit 1, reproduce the
  expected failures and clean up on a non-simulated backend. `guest-hooks --optional`
  distinguishes `verified` from `unavailable` when the service is absent.
  Install mode can register the service via `guest_service_image`.
  Both Actions modes also record the
  cluster build, rules and member count via the SDK in `cluster-info.txt`.
  Every number shown in the film
  and replay is from the fake control plane, not a measurement on virtax hardware.
- The film is narrated by a neural synthetic voice (Edge TTS) with burned-in
  captions and matching SRT/VTT files; both the 54 s and 81 s cuts are narrated.
- The repository and site are public. The final hand-in is the submitter's.

## Links

- Repository: https://github.com/tejas0111/virtax-python
- Film (54 s cut): `docs/demo/virtax-python-film-short.mp4`
  Chapters: torn checkpoint, Fleet Cut barrier and restore, Schedule Explorer,
  Rollback Horizon, capacity gate, evidence and limits
  (`docs/demo/virtax-python-film-short.chapters.txt`); full-cut chapters:
  `docs/demo/virtax-python-film.chapters.txt`
- Film (81 s full cut): `docs/demo/virtax-python-film.mp4`
- Captions: `docs/demo/virtax-python-film.srt`
- Cover: `docs/demo/cover.jpg`
- Landing page: https://tejas0111.github.io/virtax-python/
- Interactive replay: https://tejas0111.github.io/virtax-python/replay.html
- Fleet Cut step-through: https://tejas0111.github.io/virtax-python/fleet.html
