# Submission draft

> Stop before submitting. Paste this into the hackathon form; the repo and the
> video still need to be pushed and attached by the submitter.

## Title

**virtax-python: a real Python client for virtax - and a cluster for your tests**

## Hook

Python teams running virtax had two options: shell out to `vx` and parse JSON,
or hand-write gRPC from the protos. This is the third: a typed, streaming
Python SDK - and a protocol-faithful fake control plane, so the tests run in CI
with no KVM, no root and no server.

## Problem

The virtax roadmap lists a Python SDK as the next client, and Python is where
the automation, data and agent code around a virtualization platform lives.
Without a client, every Python integration re-implements the same gRPC
plumbing: endpoint rules, auth, waiting for phases, streaming exec, and parsing
failure details out of a trailer. And nobody can test any of it without a
server.

## Approach

Read the official protos and the Control API docs; generate stubs from the
protos rather than inventing a schema; wrap them in the same words `vx` and the
TypeScript SDK use (`machine`, `point`, `disk`, `until`, `ready`); make failures
typed by unpacking `google.rpc.Status` details; follow `Cluster/Events` for
waits instead of polling; then prove the whole thing with an in-memory control
plane that serves the real services over a real socket.

## What was built

- `virtax` (sync) and `virtax.aio` (async) clients for Python 3.10+.
- Machine lifecycle, points, forks, `fork_many`/`branches`, disks, networks,
  public ports, hosts, ranges, cluster events/leader/version, secrets, access.
- Streaming `exec`/`spawn` and file read/write/stat/list/mkdir/rename/remove.
- Typed failures: class, code, fields and the API's message type, as exception
  subclasses (`MissingError`, `ConflictError`, ...).
- Production behaviour: retries with backoff for failures that changed
  nothing, leader discovery and reconnect, `ClientConfig`/`Retry`, logging.
- `virtax.testing.control()`: the fake control plane, with an event log,
  scheduled phase and readiness changes, called-off operations, machine files,
  and the API's typed failures.
- A pytest plugin: `virtax_golden` (one machine per session) and
  `virtax_sandbox` (a warm fork per test).
- 89 tests, property-based tests, 86% coverage of the hand-written client,
  and a real-cluster smoke test (skipped unless `VIRTAX_API`); CI, docs, ADRs,
  the landing page and a captioned demo video.

## How virtax is used

The entry is built on the virtax control API, for real: every call is a method
of `virtax.control.*` served by the cluster (or by the fake when there is no
cluster). Points and forks use `Machine/Capture`, `Disk/Copy` and
`Machine/Create` from a point, exactly the four-step recipe in the docs. Waits
use `Cluster/Events` plus `Machine/Get`. `exec` uses the bidirectional
`Inside/Exec`; files use `Fs/Read` and `Fs/Write`. The protos are the official
ones from `virtax@0.1.16`.

## What is new

Everything in the repository was written during the hackathon. Earlier work:
the virtax protos themselves (vendored, third-party, under their license).
The README says this too, as the rules require.

## What I learned

- The details trailer is the API's real error model: a gRPC code is a class,
  the `Any` detail is the exact failure, and unpacking it is what makes an SDK
  pleasant.
- Event-first waits are subtle: you must open the stream before the call you
  wait on, and a gRPC iterator cannot be abandoned on a deadline (hence a
  follower thread in the sync client and `asyncio.wait_for` in the async one).
- Reserved protobuf field names (`from`, `as`) are invisible until you set
  them; the generated Python API uses `getattr`/`setattr`.
- A fake control plane is worth more than mocks: it caught the `spawn`
  deadlock and the `grace` units.

## Links

- Repository: https://github.com/your-org/virtax-python (to push)
- Video: `docs/demo/virtax-python.mp4` (71 s, attached to the submission)
- Landing page: `site/index.html` (static; no public URL in this environment)

## Honest notes for the judges

- No real cluster was available in the build environment (no `/dev/kvm`). The
  SDK is tested against the fake and the official protos; `docs/RUNNING_ON_A_CLUSTER.md`
  is the ten-minute path to verify it on a server.
- The video is captioned, not narrated: no text-to-speech engine was available.
- The public repository and the submission must be created by the submitter;
  this environment has no GitHub credentials.
