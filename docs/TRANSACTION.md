# Acknowledged orders across real TCP services and the Fleet Cut fence (fake point bookkeeping)

One background client keeps submitting orders through both capture strategies.
Independent captures restore different ledger prefixes. During Fleet Cut, the
client sees real `busy` replies while the application fence drains admitted
work and refuses new writes. The demo starts **fresh web, db and cache
processes from each set of restored ledger bytes**. The torn stack rejects
web's next order. The coordinated stack accepts it and persists it on all
three tiers. The local control plane simulates point bookkeeping.

Run from the repository root with the project installed on Linux (`/proc`,
`/bin/sh` and standard shell utilities):

```sh
python examples/transaction_fleet.py
```

Observed output (order counts, capture boundaries and refusal counts vary):

```text
acknowledged: 10 orders
torn restore: web=[1, 2, 3] db=[1, 2, 3, 4, 5] cache=[1, 2, 3, 4, 5, 6, 7] missing=[4, 5, 6, 7]
fleet cut under load: restored=[1, 2, 3, 4, 5, 6, 7, 8] equal=True pre_cut_preserved=True busy_refusals=3 resumed_to order 10
torn restored stack: next order 4 rejected (inconsistent ledgers)
fleet restored stack: next order 9 accepted on all three tiers
Real host processes, TCP sockets and guest-service barrier shell commands.
Fake control plane restores ledger bytes only; no VM memory, sockets or real-cluster run.
```

## What an acknowledgement means

Web, db and cache are separate Python processes listening on ephemeral
loopback TCP ports. For `order N`, web sends `apply N` to db, waits for `ok N`,
then does the same with cache. Each tier appends the ID, flushes and calls
`fsync` before replying. Web sends `ack N` only after its own write completes.
The client advances to the next ID only on that exact reply. It retries the
same ID after `busy`, a timeout or a connection failure. Each sequential
server remembers the last applied ID so a lost reply doesn't duplicate a write.

## Two captures under continuous traffic

**Independent points.** After at least three acknowledgements the demo captures
web. It waits for two acknowledgements beyond the last ID in that snapshot
before capturing db, then repeats that rule for cache. This deliberately
spaces the captures while the client runs independently. `missing` counts only
orders already acknowledged immediately before requesting the cache capture
and absent from at least one restored ledger. In the run above, cache contained
order 7 but neither web nor db did. Later orders aren't charged to this window.

**Fleet Cut.** The demo records the acknowledged list just before calling
`virtax_flow.fleet.fleet_cut`. The coordinator invokes `GuestServiceCore`
Quiesce in web, db, cache order. Each shell command checks its child's PID
file, creates a `fence` file, checks twice that `inflight` is zero, sends
`SIGSTOP` and verifies the stopped state in `/proc`. Commands have a four-second
budget. Each server marks itself in flight before checking admission.

Web is the only entry for orders. A write already admitted can finish across
both downstream services before they stop. A new request gets `busy N` without
a ledger write. Web's Quiesce command waits for the client to record its first
refusal before stopping web. This makes contention observable even with a slow
client. While web is stopped, requests can queue or time out instead of
receiving a reply. Each coordinated capture hook checks that **all three**
processes are stopped.

After strict point readiness, Resume removes each fence and sends `SIGCONT`.
Web resumes first and still refuses writes while either downstream fence
exists. The client must acknowledge at least two more orders after `fleet_cut`
returns. All live ledgers must match the final acknowledgement list. All three
restored ledgers must match one another, include every pre-call acknowledgement
and form a strict prefix of that final list. Orders finishing during preparation
can be part of the cut.

## What the points contain

For both strategies the before-capture hook copies raw ledger bytes into
`/ledger` on the corresponding fake `Control` machine. The demo creates a fresh
fake machine from each point and reads `/ledger` via `client.machine.fs.read`.
It copies those bytes directly into separate directories for each restored
stack. Only the ledger is transferred; each process creates new sockets and
its own admission state.

## Restarting the restored stack

Each fresh server validates that its ledger contains consecutive IDs starting
at 1 and uses the last ID as its starting position. The demo waits for all
three listeners, then sends web's next order over TCP.

- **Independent points:** Web ends at 3 and requests `apply 4` from db. Db
  already ends at 5, so 4 is neither its next ID nor a retry of its last ID.
  Db returns `out-of-sequence 4` and web forwards that rejection. The demo
  checks that all three ledgers remain unchanged. A timeout or a dropped
  connection fails the demo rather than counting as a rejection.
- **Fleet Cut:** All three ledgers end at 8. The fresh stack accepts order 9
  through the normal db → cache → web write and `fsync` path. After web replies
  `ack 9`, the demo stops the fresh processes and reads each file back. Each
  must equal its restored contents plus exactly one new record, 9. The original
  stack reached 10 independently; the restarted stack has its own history.

The demo joins the client thread, removes machines and points, and reaps the
original and restarted processes even on failure.

This local demo exercises the coordinator and guest-service shell commands on
the fake control plane. It does not restore VM memory or socket state or
establish crash atomicity for multiple independent writers; the drain relies on
a single sequential client and web as the sole admission path. The real
single-guest run below adds real memory/disk points and the real guest barrier.

## Real-cluster execution (26 Dec 2026)

`python scripts/live_transaction.py --api "$VIRTAX_API" --json transaction-live.json`
runs the same three-tier TCP protocol inside one real `python:3.13-slim` guest
on the virtax 0.1.21 cluster (build `8c7846ee18fee6db`). The guest service
Quiesce command creates `/run/tx.fence`, waits for the client to record a busy
refusal, resolves the guest workload process by command line and verifies it
reaches `State: T`; Resume removes the fence and sends `SIGCONT`. Web holds an
in-flight order for 400 ms between cache and web ledger writes so independent
captures reliably catch a torn stack. Each restored point is a real memory +
disk fork; the in-fork workload is stopped before its ledger files are read,
and `next` starts fresh servers on new ports from the restored bytes.

Recorded run (`evidence/cluster-2026-12-26/transaction-live.json`, 61.9 s,
cleanup ok):

- Two independent real points restored torn ledgers: **web=3, db=4, cache=4**
  and **web=36, db=37, cache=37**. A fresh stack from the torn point accepted
  order 37 (db/cache already had the unacknowledged in-flight order; web caught
  up), so this run tore unacknowledged state rather than losing an acknowledged
  order.
- Fleet Cut returned `consistent` (`cut_id 10529f7511104f9ab12fc10e42b0e047`):
  the restored point's three ledgers were identical **1..69**, contained every
  pre-cut acknowledged order (**68** of them), and formed a strict prefix of
  the **99** orders acknowledged after Resume. A fresh stack started from the
  restored bytes accepted order **70** (`ack 70`) and durably wrote it on all
  three tiers (each 1..70). Original traffic continued independently.

This is one guest holding all three tiers with real memory/disk points and the
real guest-service barrier, not three separate network hosts; fresh processes
still read restored ledger bytes rather than resuming live TCP connections.
The local demo above remains the fake-plane multi-machine choreography.
