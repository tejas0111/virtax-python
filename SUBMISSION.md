# Submission draft

> Draft for the submitter. The repository and site are public; the final
> hand-in is the submitter's.

## Title

**virtax-python: many futures from one running machine - speculative execution and warm-VM tests for virtax**

## Hook

The official Python SDK now covers the API. This entry covers the workflow a
client does not: fork one running machine into many futures, keep the winner,
give every test a warm fork, and run all of it in CI against a
protocol-faithful fake control plane.

## Problem

Python teams can now call virtax through the official SDK. But trying several
migrations, configurations or fixes from one running state still means booting
copies or doing them one after another; a test still needs a cluster or a cold
boot; and CI has nothing to talk to. The hard part is not another client - it
is making futures cheap and testable.

## Approach

Use the official protos as the contract (generate the stubs, never invent a
schema); use the API's own words (`machine`, `point`, `disk`, `until`,
`ready`); make failures typed by unpacking `google.rpc.Status` details; follow
`Cluster/Events` for waits instead of polling; prove all of it against an
in-memory control plane that serves the real services over a real socket.

## What was built

1. **The SDK** (`virtax`, sync, and `virtax.aio`, async), covering the whole
   control API: machines and their lifecycle, disks and OCI images, points,
   forks, branches, networks, public ports, hosts, ranges, SSH gateways, DNS
   zones, certificates and issuers, registry credentials, secret stores,
   licenses and usage reports, cluster nodes (join, drain, exclude, leave) and
   events, streaming `exec`/`spawn`/`logs`/`join`/`call`/`tunnel`/`console`,
   file read/write/stat/list/mkdir/remove/rename/realpath inside machines, and
   the guest/host service catalogs. Every service group has a sync and an
   async form.
2. **Typed failures**: `MissingError`, `ConflictError`, `UnavailableError`, …
   with the API's code, fields and message type.
3. **Production behaviour**: retries with backoff for failures that changed
   nothing (never `outcome-unknown`), leader discovery and reconnect,
   `ClientConfig`/`Retry`, a user-agent, logging, and timeouts.
4. **`virtax.testing`**: a fake control plane (machines, disks, points,
   networks, ports, ranges, hosts, secrets, access, events, exec, fs) with
   scheduled readiness, called-off operations and permanent failures; plus a
   pytest plugin - `virtax_golden` (one machine per session), `virtax_sandbox`
   (a warm fork per test), and their async forms.
5. **`virtax.speculate`**, **`virtax.compare`** and **`virtax.canary`**:
   `explore()` forks one machine per plan and collects the outcomes; `race()`
   runs them at once and keeps the fastest success; `canary()` routes the
   winner to a public port behind a probe and rolls back on rejection;
   `compare()` diffs the files two branches changed. Async forms included.
6. **`virtax.conformance`**: 13 named semantic checks with a pass/fail table
   and `--json report.json`, runnable against the fake or a real cluster, plus
   an on-demand GitHub Actions workflow that uploads the report.

## How virtax is used

Every call is a method of `virtax.control.*` served by a cluster (or by the
fake when there is no cluster). The fork workflow uses the documented four
steps - `Machine/Capture`, `Point/Ready`, `Disk/Copy`, `Machine/Create` from
the point. Waits use `Cluster/Events` plus `Machine/Get`, reopening the stream
from the last event if it ends. `exec` is the bidirectional `Inside/Exec`;
files are `Fs/Read` and `Fs/Write`. The protos are the official ones from
`virtax` (vendored at `0.1.16`, checked unchanged against `0.1.18`), with three
documented rpc/return name fixes so `protoc` can read them.

## The surprise: many futures, one winner

```python
with explore(client, machine.id, {
    "a": ["sh", "-c", "migrate --variant a"],
    "b": ["sh", "-c", "migrate --variant b"],
}) as run:
    winner = run.best()          # fastest success, or fastest if none
    client.port.point(port.id, to=(winner.branch.id, "eth0", 8080))
```

Each branch resumes from the same running memory; the alternatives cost a
copy-on-write disk, not a boot. The branches are removed at the end of the
block.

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

## What is new

Everything in the repository was written during the hackathon. Earlier work:
the virtax protos themselves (vendored, third-party, under their license).

## Honest notes

- No real cluster was available in this build environment (no `/dev/kvm`).
  The SDK is tested against the fake and the official protos;
  `docs/RUNNING_ON_A_CLUSTER.md` is the ten-minute path to verify it on a
  server.
- The video is narrated by a synthetic voice (gTTS) and captioned; the 55 s
  cut is narrated too.
- The repository and site are public. The final hand-in is the submitter's.

## Links

- Repository: https://github.com/tejas0111/virtax-python
- Video: `docs/demo/virtax-python.mp4` (86 s)
- Short cut: `docs/demo/virtax-python-short.mp4` (55 s)
- Landing page: https://tejas0111.github.io/virtax-python/ (source in `site/`)
