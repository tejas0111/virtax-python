# virtax-flow guest service: consistent capture hooks + in-guest state API

> **Run scope:** this page describes the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The **28 Dec full bundle** uses **0.1.25 / rules 13**; the narrower **31 Dec latest-tested release check** uses **0.1.27 / rules 15**. See [version and reproduction guide](REPRODUCE_ALL.md).

This is a real **virtax guest service** (`[[cluster.guest_services]]`), not a
script uploaded with `Fs/Write`. Virtax init starts it inside every `oci`
machine that is given it, passes the unix socket path as the last argument,
and calls the official `virtax.init.Guest` service from
`proto/virtax/init/guest.proto`:

- `Configure(config_json, machine, why)` when the service starts and whenever
  the machine's per-service config changes;
- `Hook(moment)` for every hook listed in `cluster.toml`:
  `before-capture`, `after-start-from-point`, `after-wake`.

It also serves byte methods through the control API's `Inside/Call`
(`client.machine.call`):

| Method | Request | Response |
| --- | --- | --- |
| `/virtax.flow.State/Inspect` | `{"paths": [...]}` or empty (use config paths) | live `/proc` state snapshot JSON (schema 1) |
| `/virtax.flow.State/Hooks` | empty | configures, hook audit log, active `cut`, `quiesced`, `quiesced_at` |
| `/virtax.flow.State/Quiesce` | `{"cut": "...", "participants": ["mch_...", ...]}` | `{"ok": true, "cut": ..., "machine": ...}` or `{"ok": false, "error": ...}` |
| `/virtax.flow.State/Resume` | `{"cut": "..."}` | `{"ok": true, ...}` or `{"ok": false, "error": ...}` |

`Quiesce` runs the configured `quiesce` command list (same bounded shell
runner as hooks) and owns the cut; a repeated active cut is idempotent, a
different cut returns `ok:false, error:"already quiesced", cut:<owner>`, and a
released cut id is refused if re-prepared. `Resume` runs the resume commands
pinned when the cut was prepared, clears ownership and remembers up to 1,000
released cuts; idle or retried resumes succeed, a different owner is never
released. Both actions are audited as `quiesce`/`resume` entries with the cut id.
`Fleet Cut` (`virtax_flow.fleet.fleet_cut`) coordinates these RPCs across
machines; see [FLEET_CUT.md](FLEET_CUT.md).

`virtax_flow.state.inspect_state` uses this guest-service transport
automatically when the cluster registers `virtax-flow` **and the machine has it attached**
(override with `service=` / `transport="guest"` or `"exec"`); otherwise it
uses `Fs/Write` + `Inside/Exec`. This fallback needs `python3` in the machine.

## Why it matters: consistent captures

A memory-included point captures RAM and disks at one instant. Stateful
applications often need a barrier first (flush write-ahead logs, pause a
consumer, sync filesystems) and a fix-up after resume (rewrite the instance
identity, re-register with service discovery, reset counters). Those are
exactly what virtax's `before-capture` / `after-start-from-point` /
`after-wake` hooks are for.

Configure per machine (JSON passed as the service config):

```json
{
  "paths": ["/etc/app.conf", "/var/lib/app"],
  "before_capture": ["sync", "sh -c 'echo quiesce > /tmp/hook-ran'"],
  "after_start_from_point": ["sh -c 'echo resumed > /tmp/resumed'"],
  "after_wake": ["sh -c 'echo woken >> /tmp/resumed'"],
  "quiesce": ["/opt/orders/bin/stop-admission", "/opt/orders/bin/drain-and-flush"],
  "resume": ["/opt/orders/bin/enable-admission"],
  "hook_timeout_seconds": 4.0,
  "fsync": true
}
```

- On `before-capture`, commands run in order **before** flushing their writes.
  Fsync is best-effort over accessible configured paths
  when enabled. Missing paths appear in `fsync_missing` without failing the
  hook. Other open or fsync errors appear in `fsync_errors` and fail the hook
  (`done=false`). Commands and flushing share a 4 s default budget, capped at
  4.9 s and shortened for RPC deadlines. Init waits 5 s per service; the worker
  waits 10 s in all. A timed-out flush may finish later in the background.
- On `after-start-from-point` and `after-wake`, it runs the matching commands.
- A failing or slow command is recorded in the audit log and reported as
  `done=false`; it never raises out of the hook and virtax continues the
  point/start/wake regardless. Check application consistency separately.
- `/virtax.flow.State/Hooks` returns the last 200 `Configure` calls and the
  last 1000 hook calls.

## Install on a cluster

1. Build and push the service image from the repository root using
   `guest/virtax-flow-guest.Dockerfile`. Use an **OCI machine boot image** with
   `python3` (Python 3.13) and glibc matching the service image, such as
   `python:3.13-slim`, the `guest-hooks` default. EFI machines cannot take
   guest services. Init mounts the image files under `/virtax/services/<name>/`
   without changing the machine root. The machine's interpreter runs the launcher,
   which finds `usr/local/lib/python*/site-packages` under that mount and imports
   `virtax_flow` and its dependencies there. Native gRPC libraries need the matching ABI.
2. In `cluster.toml` on the operator side:

   ```toml
   [[cluster.guest_services]]
   name = "virtax-flow"
   image = "registry.example.com/virtax-flow-guest:0.1.0"
   command = ["/usr/local/bin/python3", "/virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py"]
   hooks = ["before-capture", "after-start-from-point", "after-wake"]
   ```

   Apply with `virtax-install up cluster.toml`. Init appends the socket path;
   the launcher supplies the `guest-service` subcommand.
3. Give machines the service and config:

   ```python
   machine = client.machine.create(
       boot.id, args=["sleep", "3600"],
       services=[("virtax-flow", {"paths": ["/etc/app.conf"],
                                   "before_capture": ["sync"]})],
       wait=True,
   )
   snapshot = inspect_state(client, machine.id, paths=["/etc/app.conf"])
   ```

The service can also be run by hand for development (virtax init passes the
socket as the last argument):

```bash
python -m virtax_flow guest-service /tmp/virtax-flow.sock --paths /etc/hostname
```

## Protocol-faithful verification (no KVM)

`virtax_flow.testing.Control` now models guest services for real:

- `cluster.define_guest_service(name, hooks=[...])` declares a service like
  `cluster.toml` does;
- `cluster.register_guest_service(name, GuestServiceCore(...))` attaches a
  service runtime;
- `Machine/Capture` calls `before-capture` before snapshotting;
  `Machine/Create` from a point calls `after-start-from-point` on the new
  machine; `Hibernate` calls `before-capture`; `Wake` calls `after-wake`;
  `Inside/Call` dispatches to the registered service;
- each hook gets 5 seconds; `cluster.guest_hook_log` records machine, service,
  moment, ok and duration.

`guest-hooks --simulate` records commands without running a host shell. Simple
`exit N` commands model failure; other commands simulate success.

Tests in `tests/test_guest_service.py` cover the mounted launcher with only
`PATH` and the appended socket, the real unix-socket gRPC server
against `virtax.init.Guest` stubs, the CLI entry point, fake hook ordering,
audit logging and the `inspect_state` transport switch.

## Limits

- Local Unix-socket and fake tests do not establish live deployment. In install
  mode `live.yml` registers the optional `guest_service_image`; remote mode
  requires prior registration. Run `guest-hooks` to check the config update,
  separate capture and fork hooks, inherited config and seeded file hash.
  The source cannot answer while asleep, so the verifier checks the ordered
  hibernation and wake entries together after wake. `state-fidelity.json`
  alone cannot establish that hooks ran.
- Hook commands are operator-supplied and run with `shell=True` inside the
  guest; configure them with the same trust as the service image.
- The observer reports real `/proc` state of the machine it runs in; it does
  not read hypervisor memory or VMM internals.

## Real-cluster notes (verified 26 Dec 2026)

The live proof on virtax 0.1.21 (build `8c7846ee18fee6db`) surfaced details
the fake could not:

- **Use image-mount paths and absolute arguments** in `cluster.toml`
  (`/usr/local/bin/python3 /virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py`).
  After editing the service command, restart the worker so cached guest
  metadata is refreshed.
- **Hooks may run in the guest's root PID namespace**, while an `Inside/Exec`
  process sees its own pid namespace. `/run` is shared, but a pid written by
  the machine process can map to an unrelated kernel thread from the hook's
  point of view. The Fleet Cut fence therefore resolves the writer by scanning
  `/proc/*/cmdline` when the pid file's pid does not name the writer.
- **Keep the `Process` object alive** for `spawn(..., keep=True)` writers used
  for long-running workloads; letting it be garbage-collected can close the
  bidi stream and stop the command.
- **`Inside/Call` always needs one request chunk**, even for an empty request.
  A forked guest inherits the parent's configure record and audit seed, so
  verification accepts the inherited machine id on the fork.
- **`guest-hooks` runs real commands:** the verifier configures `true` for all
  three hook moments by default, so `verified` proves both lifecycle dispatch
  and non-empty command execution in the guest.
- **Hooks fire early:** the first `Hooks` call after a machine starts may
  report an empty machine id before `Configure` arrives; configuration checks
  must retry until the id and config settle.
