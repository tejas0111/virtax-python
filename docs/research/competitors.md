# Competitors and adjacent products

Target user / core workflow / time to value / wow moment / pricing / the gap a
judge would notice.

## The virtax family

**1. `vx` CLI** - virtax's own command line.
- User: operators and devs on a cluster.
- Workflow: every API operation as a subcommand, `--json` for scripts.
- Time to value: minutes after a cluster exists.
- Wow: `vx machine capture` + `vx machine create --point` is a fork in two commands.
- Pricing: free with virtax.
- Gap: shelling out and parsing JSON from Python is not a client; no types, no streaming API, no error objects.

**2. TypeScript SDK (`virtax` on npm)** - the reference client.
- User: Node/Bun developers.
- Workflow: `connect()`, namespaces, typed ids, `virtax/testing` fake.
- Wow: the fake control plane, and `machine.exec` streaming.
- Pricing: free.
- Gap: no Python. Python is the roadmap's next client.

**3. Rust SDK (`virtax` on crates.io)** - the low-level client.
- User: systems developers, host services.
- Workflow: async tokio, typed ids and failures.
- Wow: directness; it is the same shape as the API.
- Pricing: free.
- Gap: not the language of data/automation/ML glue.

**3b. `revan997/virtax-python-sdk`** - another Python SDK entry
(<https://github.com/revan997/virtax-python-sdk>, read 2026-12-23).
- User: Python developers who want the control API without `vx`.
- Workflow: generated stubs, `connect()`, namespaces named as the TS SDK,
  endpoint rules, error classes, a `FakeTransport` for tests.
- Time to value: clone, generate stubs, write a script.
- Wow: it already fills the plain "Python client" slot.
- Gap: it is a thin client - its README says "8 tests", and it does not have
  streaming exec, async, points/forks, a fake control plane over a real
  socket, speculative execution or warm-VM test fixtures. This entry's edge
  is depth and the virtax-native workflows, not being the only Python SDK.

## Virtualization and sandbox products

**4. libvirt + `virsh`** - the classic Linux VM layer.
- User: sysadmins, cloud builders.
- Workflow: XML domain definitions, one host or a cluster.
- Time to value: hours (XML, networks, storage pools).
- Wow: ubiquity, not UX.
- Pricing: free.
- Gap: no memory-aware instant fork; snapshot/clone workflows are heavy and host-bound.

**5. Multipass** - Ubuntu VMs in one command.
- User: developers who want a Linux VM quickly.
- Workflow: `multipass launch`, shell in.
- Time to value: seconds-minutes.
- Wow: one command.
- Pricing: free.
- Gap: local dev only, no control API for a cluster, no points/forks.

**6. Lima** - Linux VMs on macOS.
- User: Mac developers running containers/Linux.
- Workflow: YAML config, `limactl`.
- Pricing: free.
- Gap: desktop-scoped, not a programmable cluster.

**7. Proxmox VE** - full virtualization platform with a web UI.
- User: homelabbers, SMB infra.
- Workflow: GUI + API, snapshots, HA.
- Time to value: hours.
- Wow: complete platform.
- Pricing: free core; subscription support.
- Gap: heavyweight; snapshots are not memory-forks with a clean SDK.

**8. Incus / LXD** - containers and VMs with a REST API.
- User: platform teams.
- Workflow: `incus launch`, REST.
- Pricing: free.
- Gap: REST resources, not a single gRPC control plane; memory forks are not the core primitive.

**9. Firecracker** - microVM engine.
- User: cloud builders.
- Workflow: a VMM library, not a platform.
- Gap: you build everything (networking, storage, orchestration) yourself.

**10. QEMU/KVM** - the raw engine.
- User: systems engineers.
- Gap: power without a product.

**11. Fly.io Machines** - microVMs as an API.
- User: app developers.
- Workflow: `fly machine run`, API.
- Pricing: pay per second.
- Gap: hosted only, not your own servers.

**12. Modal Sandboxes / E2B / Daytona** - sandboxes for AI agents.
- User: agent builders.
- Workflow: SDK → sandbox → run code.
- Wow: fast sandboxes with snapshots (some).
- Pricing: per CPU-second.
- Gap: hosted; virtax's point is your own hardware, and its memory forks are deeper than most of these.

**13. Testcontainers** - real dependencies in tests.
- User: every backend developer.
- Workflow: a container per test.
- Wow: tests against real Postgres.
- Gap: containers, not VMs; no snapshot-with-memory; no cluster API.

## The gap that matters for this entry

Python teams have `vx` (subprocess + JSON), a thin community Python client, or
they hand-write gRPC from the protos. The TS and Rust SDKs show what a good
client looks like. What is still missing is a Python client with the same
error model, event waits, streaming and async surface - and a *Python* fake
control plane to test against without KVM, plus workflows that use virtax's
points and forks rather than treating it as generic VM CRUD. That is the gap
this entry fills.
