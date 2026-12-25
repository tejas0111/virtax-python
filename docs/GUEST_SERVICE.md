# virtax-flow guest service: consistent capture hooks + in-guest state API

This is a real **virtax guest service** (`[[cluster.guest_services]]`), not a
script uploaded with `Fs/Write`. Virtax init starts it inside every `oci`
machine that is given it, passes the unix socket path as the last argument,
and calls the official `virtax.init.Guest` service from
`proto/virtax/init/guest.proto`:

- `Configure(config_json, machine, why)` when the service starts and whenever
  the machine's per-service config changes;
- `Hook(moment)` for every hook listed in `cluster.toml`:
  `before-capture`, `after-start-from-point`, `after-wake`.

It also serves two byte methods through the control API's `Inside/Call`
(`client.machine.call`):

| Method | Request | Response |
| --- | --- | --- |
| `/virtax.flow.State/Inspect` | `{"paths": [...]}` or empty (use config paths) | live `/proc` state snapshot JSON (schema 1) |
| `/virtax.flow.State/Hooks` | empty | configures + hook audit log |

`virtax_flow.state.inspect_state` uses this guest-service transport
automatically when the cluster offers a guest service named `virtax-flow`
(override with `service=` / `transport="guest"` or `"exec"`); otherwise it
keeps the `Fs/Write` + `Inside/Exec` fallback so it works on clusters where
the operator has not registered the service.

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
  "hook_timeout_seconds": 4.0,
  "fsync": true
}
```

- On `before-capture`, the service fsyncs each existing configured path and
  runs `before_capture` commands in order until the hook budget (default 4 s,
  under init's 5 s limit; the worker waits 10 s in all).
- On `after-start-from-point` and `after-wake`, it runs the matching commands.
- A failing or slow command is recorded in the audit log and reported as
  `done=false`; it never raises out of the hook and virtax continues the
  point/start/wake regardless.
- Every hook call and Configure is recorded (bounded to the last 1000 hooks)
  and readable via `/virtax.flow.State/Hooks`.

## Install on a cluster

1. Build and push the image (`guest/virtax-flow-guest.Dockerfile`), or use any
   OCI image that has `pip install virtax-flow` and Python.
2. In `cluster.toml` on the operator side:

   ```toml
   [[cluster.guest_services]]
   name = "virtax-flow"
   image = "registry.example.com/virtax-flow-guest:0.1.0"
   command = ["python", "-m", "virtax_flow", "guest-service"]
   hooks = ["before-capture", "after-start-from-point", "after-wake"]
   ```

   Apply with `virtax-install up cluster.toml`.
3. Give machines the service and config:

   ```python
   machine = client.machine.create(
       boot.id,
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

Tests in `tests/test_guest_service.py` cover the real unix-socket gRPC server
against `virtax.init.Guest` stubs, the CLI entry point, fake hook ordering,
audit logging and the `inspect_state` transport switch.

## Limits

- This is verified against a protocol-faithful fake and real local gRPC, not
  yet on a real virtax cluster; only `live.yml` / `prove-live.sh` with the
  service registered can produce real-cluster capture-hook evidence.
- Hook commands are operator-supplied and run with `shell=True` inside the
  guest; configure them with the same trust as the service image.
- The observer reports real `/proc` state of the machine it runs in; it does
  not read hypervisor memory or VMM internals.
