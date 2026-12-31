# Product spec (one page)

> **Status, 2026-12-25:** this is the original problem framing from before
> boxd released the official `virtax` 0.1.19 Python SDK (which now ships typed
> failures, streaming helpers, waits and its own test fake). The entry pivoted:
> `virtax_flow` installs alongside official `virtax`, `adapt()` runs its
> point-native workflow layer on boxd's client, and its distinctive work is
> speculative execution, the cost-planned bisect, warm-VM pytest fixtures,
> the packaged real-socket fake and the official-proto parity checks. See
> [SDK coexistence](COEXISTENCE.md), [bisect](BISECT.md) and [architecture](ARCHITECTURE.md).

## Problem

virtax has a control API with `vx`, a TypeScript SDK and a Rust SDK. A Python
program that wants to drive a cluster must either shell out to `vx` and parse
JSON, or hand-write gRPC from the protos: no typed failures, no streaming
helpers, no waits, no test double. Python is where automation, data pipelines
and agent tooling live, and it is the client the virtax roadmap lists next.

## User

**Maya, a platform engineer at a 40-person company.** She runs a 3-server
virtax cluster for her team's services and automations. She writes Python:
a deploy script, a nightly snapshot/rollback job, a service that forks a warm
VM per customer, tests for all of it. Today her code is `subprocess.run(["vx",
...])` plus string parsing. She wants a client, and she wants her tests to run
in CI where there is no KVM.

## Core workflow

1. `client = virtax_flow.connect()` (or `AsyncClient`).
2. Make what she needs: `client.image.oci(...)`, `client.network.create(...)`.
3. `client.machine.create(disk, ..., wait=True)`.
4. Reach inside: `client.machine.exec(...)`, `client.machine.fs.write(...)`.
5. Snapshot and branch: `client.machine.capture(...)`, `client.machine.fork(...)`.
6. Expose it: `client.port.allocate(...)`.
7. In tests: `with control() as cluster:` - the same calls, in memory.

## The aha moment

In 30 seconds: a machine is running, a point is captured, a fork is running
from that exact instant, the original and the fork are changed independently,
and a public port is routed to the fork - all from Python, all with typed
objects, all with no cluster behind it in the demo.

## Scope: the cut line

**In v1 (above the line):**

- Sync and async clients with `VIRTAX_API` / `VIRTAX_API_KEY` / `VIRTAX_CA`.
- Typed failures from the details trailer: class, code, fields, type.
- Machines: create, get, list, update, remove, start, stop, pause, resume,
  hibernate, wake, capture, resize, move, until, watch, fork, exec, spawn.
- Disks, points, networks, public ports, hosts (basic), ranges, cluster
  version/events/leader/nodes/totals, access me/keys, secret refs.
- Files in machines: read, write, stat, list, mkdir, remove, rename, realpath.
- Hosts, SSH gateways, zones, certificates and issuers, registry credentials,
  licenses and usage reports; node management; interceptors; `python -m virtax_flow`.
- The fake control plane, the pytest kit and the speculative-execution engine,
  with the suite in `tests/`.

**Below the line (deliberately out of v1):**

- The `U` and `-` rows of `docs/API_COVERAGE.md`: a few individual methods
  without a wrapper or a test, not whole groups.
- Automatic leader discovery is opt-in (`follow_leader=True`).
- Windows/macOS-specific testing (grpc.aio quirks).
- A run on real virtax hardware: this build environment has no KVM, so the
  cluster smoke test is skipped here.
