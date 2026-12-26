# Does an acknowledged order survive a Fleet Cut?

Order 7 was acknowledged, but restoring three independently captured points
puts it in cache only. Restoring the coordinated points puts it in all three
ledgers, along with every earlier acknowledgement in the original order.

Run from the repository root on Linux with the project installed, `/proc`
mounted and `/bin/sh` available:

```sh
python examples/transaction_fleet.py
```

Observed output:

```text
acknowledged orders (7): [1, 2, 3, 4, 5, 6, 7]
torn restore: web=[1, 2, 3] db=[1, 2, 3, 4, 5] cache=[1, 2, 3, 4, 5, 6, 7] missing=[4, 5, 6, 7]
fleet cut: web=[1, 2, 3, 4, 5, 6, 7] db=[1, 2, 3, 4, 5, 6, 7] cache=[1, 2, 3, 4, 5, 6, 7] consistent=True resumed order 8
Real host processes, TCP sockets and guest-service barrier shell commands.
Fake control plane for point bookkeeping; no virtax memory points or real-cluster run.
```

`missing` lists acknowledged IDs absent from **at least one** restored tier.
The example exits unsuccessfully if the expected torn restore, process fence,
live advance or coordinated restore fails verification.

## What happens

1. Three Python processes listen on separate ephemeral loopback TCP ports.
   The client sends `order 7` to web. Web sends `apply 7` to db, waits for
   `ok 7`, then does the same with cache. Each tier appends the ID to its own
   ledger, flushes and calls `fsync` before replying. Only after its own write
   does web return `ack 7`. The client records each acknowledgement before
   placing another order.
2. For the independent restore, the client captures web after order 3, db
   after 5 and cache after 7. All three points are individually valid, but
   their ledgers describe different moments. No race is needed to reproduce it.
3. With the same seven orders acknowledged, `virtax_flow.fleet.fleet_cut`
   calls the real `GuestServiceCore` Quiesce RPC implementation. Its shell
   commands check each child's PID file, send `SIGSTOP` to that child and wait
   for Linux to report it stopped. Each coordinated before-capture hook checks
   **all three** process states. The coordinator waits for strict point readiness
   and calls Resume, whose shell commands send `SIGCONT`.
4. The client places order 8 and checks that every live ledger advanced.
   It then restores the coordinated points and compares each restored ledger
   with the exact pre-cut acknowledgement list. Order 8 must be absent.

## What restoration means here

The local `Control` simulates machines and points. For both scenarios, a
before-capture hook copies the real ledger bytes into the fake machine's
`/ledger`. The demo creates a fresh fake machine from each point and reads
`/ledger` through `client.machine.fs.read_text`. It removes those machines and
points and reaps the host processes, including on failure.

This checks application data across real communicating processes and exercises
the coordinator and shell fences. It does not restore process memory, open
sockets or VM state, and it has not run on a real cluster. The synchronous
client leaves no requests in flight at capture. Stopping processes alone does
not drain concurrent requests or make a partially applied order atomic.
