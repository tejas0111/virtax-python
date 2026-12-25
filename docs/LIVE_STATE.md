# Diagnosing a dead worker behind a listening port

At step 3 the worker disappears. TCP 8080 still listens, and every file written
by the migrations has the same contents as at step 2. Neither a port check nor
a disk diff can distinguish the healthy checkpoint from the broken one.

Run [the example](../examples/memory_live_state.py) from the repository root
after installing the SDK. It starts a local fake control plane.

```console
$ python examples/memory_live_state.py
fake-plane: base files=[]
disk-only: worker=absent tcp:8080=closed files=[]
warm fork: worker=running tcp:8080=LISTEN files=[]
step 2: worker=running tcp:8080=LISTEN
step 3: worker=absent tcp:8080=LISTEN (all 3 file hashes unchanged)
first_bad=3 culprit=kill worker (confirmed)
```

## Same disk, different starting state

`spawn worker` and `listen 8080` change only the fake guest's process and
socket tables. `machine.fork` captures a point and resumes it with a writable
disk copy. The example also boots another copy of that point's boot disk
without resuming the point. Only the warm fork has the worker and listener.
`files=[]` means no modeled guest writes, not an empty BusyBox image. The
example records these inventories before `inspect_state` uploads its observer.

`bisect_state` starts from the running base and checks for **both** the worker
and the listener on warm forks. Two successful migrations write `/etc/app.conf`,
`/etc/migrate/step-1` and `/etc/migrate/step-2`. `kill worker` succeeds without
changing any of their hashes. The fake models the listener independently of
the worker, so it stays open. Migration 4 succeeds but never restarts the
worker, keeping the failure monotonic. Bisect confirms the diagnosis by
repeating `kill worker` on a fresh fork of step 2.

## What needs a real cluster

A memory-included point is designed to resume CPU and device state alongside
RAM and disks. RAM includes process heaps and the guest kernel's socket state.
A cold boot can start a new service, but it cannot recover an unpersisted heap
or tell whether the original worker was alive at capture time.

This example exercises the SDK over gRPC. The fake copies dictionaries and
simulates inspection; it does not execute BusyBox or restore real CPU registers,
heap pages or TCP sockets. To test continuity on a real cluster, run a worker
that keeps a random value only in memory and serves it on a listening socket.
After resuming a point, verify that the worker returns the original value
without a restart. Test established connections separately: a listening port
alone says nothing about whether an external peer stayed connected.
