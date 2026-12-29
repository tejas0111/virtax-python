# Acknowledged orders across real TCP services and the Fleet Cut fence

> **Run scope:** the top of this page reports the latest **28 December 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`, single-node 8 vCPU / 32 GiB with one worker). The earlier **26 December 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`) is recorded below under [Earlier run — 26 December 2026 (virtax 0.1.21, rules 10)](#earlier-run--26-december-2026-virtax-0121-rules-10).

## Three networked guests on the real cluster · 28 December 2026

Web, db and cache ran on separate virtax machines on a single-node 8 vCPU /
32 GiB cluster with one worker (build `14b855de77d891b0`, rules 13). A fourth
machine, outside the cut, continuously submitted one order at a time. Web
acknowledged each ID only after db, cache and web had each flushed and `fsync`ed
it. The client retried the same ID on `busy` or a lost reply.

| [Recorded result](../evidence/cluster-2026-12-28-0125/transaction-fleet.json) | Independent points, back-to-back (1.044 s span) | Fleet Cut |
| --- | --- | --- |
| Restored ledger ends (web / db / cache) | 6 / 34 / 42 | 5,404 / 5,404 / 5,404 |
| Before capture: preserved / acknowledged | 6 / 6 | 5,396 / 5,396 |
| During capture / cut window | 43 additional acks; 43 missing from earliest tier | 10 acks and 1 busy refusal in the matched 1.914 s window; restored ledgers include 8 of those 10 acks (5,396 + 8 = 5,404) and every pre-snapshot ack; the other 2 are not in the restored ledgers and their order numbers (5,405–5,406) follow the restored prefix; admission is closed until Resume, so they are acknowledged after Resume and appear among the 7,258 post-Resume orders (client acks at cut return: 5,396 + 10 = 5,406 > restored 5,404); Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced window saw 1 busy refusal |
| Fresh stack, next ID after web's last | `out-of-sequence 7`; no ledger changed | `ack 5405`; all three files read back as 1–5,405 |

The `back_to_back` arm takes the three real points immediately one after the
other (capture span **1.044 s**). Its restored ledgers diverge (6 / 34 / 42) and
all **43 acknowledged orders** present during the window are missing from the
earliest tier; **43** orders were acknowledged during that window. The **6 / 6**
pre-capture acknowledgments were retained. A separate **staggered** independent
run restored **2,672 / 3,347 / 4,011** and missed **1,337** acknowledged orders
(range 2,673–4,009); its fresh stack rejected `out-of-sequence 2673`.

**Verification versus reproduction.** `python scripts/verify_evidence.py`
checks the recorded control without a cluster. The verifier recomputes the
three prefix hashes and checks the rejected next write. It cannot independently
observe the clock or establish when the client acknowledged each order.

The current [runner](../scripts/live_transaction_fleet.py) reconstructs the
back-to-back procedure; the original capture script for this arm was not
retained. It samples the client's status immediately before and after three
blocking capture calls, then restores the ledgers. The timer measures the
calls alone; the samples include status-read latency. No artificial waits,
restores or client reads occur between captures. A run that does not tear is
retained as a failed reproduction, not retried until it tears. The current runner ran
on hardware for the checked 28 Dec bundle (back-to-back 6/34/42, capture
window 1.044 s, 43 of 43 capture-window acknowledgments missing from the
earliest tier) and again in the separate 29 Dec live film run (6/38/46,
1.244 s, 49 of 50 missing;
[`live-transaction-fleet.json`](demo/live-fleet-0125/live-transaction-fleet.json)).
Do not expect identical counts. The recorded Fleet Cut now has a matched cut-window
measurement: between the pre-snapshot and the return of the Fleet Cut call
(quiesce → capture → resume, **1.914 s**), the client received **10** further
acknowledgments and **1** `busy` refusal; the restored ledgers include **8**
of those 10 acknowledgments (**5,404 = 5,396 + 8**) and every pre-snapshot
acknowledgment. The other 2 are not in the restored ledgers and their order
numbers (5,405–5,406) follow the restored prefix; admission is closed until
Resume, so they are acknowledged after Resume and appear among the 7,258
post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 >
restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced
window observed **1** `busy` refusal. This is
not a claim of zero acknowledgments during the whole call.

For Fleet Cut, web closed admission and waited for a refusal before the hook
stopped its serial request loop. The hooks verified each tier was stopped
before capture. The client observed one `busy` refusal and received 10
acknowledgments in the matched 1.914 s cut window; the restored files contain
8 of those 10 acknowledgments (5,404 = 5,396 + 8) plus all 5,396 pre-snapshot
acknowledgments. The other 2 are not in the restored ledgers and their order
numbers (5,405–5,406) follow the restored prefix; admission is closed until
Resume, so they are acknowledged after Resume and appear among the 7,258
post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 >
restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced
window saw 1 `busy` refusal. All three restored files had the same SHA-256 (**5,404** orders) and formed a strict
prefix of the **7,258** orders observed after Resume. A fresh guest running
three loopback TCP services from those files accepted and persisted order
**5,405** on all three tiers (`ack 5405`, exit 0). This tests recovery from
ledger bytes with one admission path, not restoration of live TCP sessions,
concurrent writers or failover between physical workers.

The three real-cluster checks are complementary: the fresh-stack test resumes
only ledger bytes, the fork-continue test resumes stopped processes in three
restored tier forks and accepts a new TCP connection (order 209), and the
session-continue test resumes the same established TCP connection (local port
41222, acks 171 → 183) alongside the restored fork. Together they separate
ledger-byte recovery, live process/listening-socket resumption, and
established-connection continuity.

A separate real-fork test
([fork-continue-live.json](../evidence/cluster-2026-12-28-0125/fork-continue-live.json))
restored each of the three Fleet Cut points into a real fork. Each fork kept
the cut ownership and its live tier process was confirmed stopped (`State: T`)
before Resume; the guest service Resume call then woke those restored processes
(no restart from ledger bytes), and an external client sent order **209 over
TCP** to the restored web fork. All three restored forks durably accepted it,
with final ledgers equal at **209** each. The run took **107.9 s**.

**Session continuity: the established TCP connection persisted.** A real
restored fork resumed the same established TCP session on local port **41222**,
with contiguous acknowledgments **171 → 183**, while the original machine kept
serving to **251**
([session-continue-live.json](../evidence/cluster-2026-12-28-0125/session-continue-live.json)).

```sh
python scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json
python scripts/live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json
```

With the `virtax-flow` guest service registered on build `14b855de77d891b0`
(one worker), the transaction run took **205.4 s**, including cleanup. The
report records `status=consistent`, `busy_replies=1` and successful cleanup.
Check the recorded ledger hashes and counts offline with
`python scripts/verify_evidence.py`. Counts vary with traffic. Both live proof
runners require `consistent` when `VIRTAX_FLOW_GUEST_SERVICE_IMAGE` is set; an
unregistered service otherwise produces `unavailable` before provisioning
machines.

## Local demo (fake point bookkeeping)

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

The coordinator and guest service may also use the reference transactional fence
adapter from `src/virtax_flow/fence.py` (see `docs/FENCE_ADAPTER.md`) which
provides an explicit protocol (close admission, drain in-flight, publish token
+ sequence, resume on agreement) usable from a guest service command, CLI or
test. The adapter's invariants – busy refusals during drain, zero-drain
guarantee, durable flush, monotonic token + committed sequence, quorum‑agreed
resume, idempotent re‑runs, timeout honesty and crash‑safe store – give a
stdbasis for integrating application fencing without shell‑command guesswork.

## Earlier run — 26 December 2026 (virtax 0.1.21, rules 10)

Evidence: `evidence/cluster-2026-12-26/`, virtax **0.1.21** (build
`8c7846ee18fee6db`, rules 10). These are the historical 26 Dec measurements.

### Three networked guests on the real cluster · 26 December 2026


Web, db and cache ran on separate virtax machines. A fourth machine, outside
the cut, continuously submitted one order at a time. Web acknowledged each ID
only after db, cache and web had each flushed and `fsync`ed it. The client
retried the same ID on `busy` or a lost reply.

| [Recorded result](../evidence/cluster-2026-12-26/transaction-fleet.json) | Independent points, back-to-back (~4.1 s) | Fleet Cut |
| --- | --- | --- |
| Restored ledger ends (web / db / cache) | 5 / 25 / 45 | 4,663 / 4,663 / 4,663 |
| Before capture: preserved / acknowledged | 4 / 4 | 4,649 / 4,649 |
| During capture | 111 additional acks; 110 missing from earliest tier | Not measured on the same boundary |
| Fresh stack, next ID after web's last | `out-of-sequence 6`; no ledger changed | `ack 4664`; all three files read back as 1–4,664 |

The `back_to_back` arm takes the three real points immediately one after the
other (4133.492 ms end-to-end). Its restored ledgers diverge (5 / 25 / 45) and
**110 acknowledged orders** present in the earliest tier's later history are
missing from it. A separate **spaced-capture** (`independent`, `mode:
staggered`) run restored 2,314 / 2,885 / 3,464 and missed **1,146** acknowledged
orders (IDs 2315–3460); its fresh stack rejected `out-of-sequence 2315`.
Missing-order counts are reported separately for the two arms.

**Verification versus reproduction.** `python scripts/verify_evidence.py`
checks the recorded control without a cluster. With contiguous IDs, the
window contains 115 − 4 = 111 acknowledgments. Web ends at 5, leaving
115 − 5 = 110 missing from that window. The verifier recomputes the three
prefix hashes and checks the rejected next write. It cannot independently
observe the clock or establish when the client acknowledged each order.

The current [runner](../scripts/live_transaction_fleet.py) reconstructs the
back-to-back procedure; the original capture script for this arm was not
retained. It samples the client's status immediately before and after three
blocking capture calls, then restores the ledgers. The timer measures the
calls alone; the samples include status-read latency. No artificial waits,
restores or client reads occur between captures. A run that does not tear is
retained as a failed reproduction, not retried until it tears. The current runner ran
on hardware for the checked 28 Dec bundle (6/34/42) and the 29 Dec live run
(6/38/46; [`live-transaction-fleet.json`](demo/live-fleet-0125/live-transaction-fleet.json)).
Do not expect identical counts. The recorded Fleet Cut's post-resume total is not a
capture-window measurement.

For Fleet Cut, web closed admission and waited for a refusal before the hook
stopped its serial request loop. The hooks verified each tier was stopped
before capture. The client observed one `busy` reply. All three restored files
had the same SHA-256 (4,663 orders) and formed a strict prefix of the **6,257**
orders observed by the time we sampled after Resume. A fresh guest running
three loopback TCP services from those files accepted and persisted order
**4,664** on all three tiers (`ack 4664`, exit 0). This tests recovery from
ledger bytes with one admission path, not restoration of live TCP sessions,
concurrent writers or failover between physical workers.

The three real-cluster checks are complementary: the fresh-stack test resumes
only ledger bytes, the fork-continue test resumes stopped processes in three
restored tier forks and accepts a new TCP connection (order 210), and the
session-continue test resumes the same established TCP connection (port 53518,
acks 183 → 203) alongside all three equal ledgers in a restored fork. Together
they separate ledger-byte recovery, live process/listening-socket resumption,
and established-connection continuity.

A separate real-fork test (`fork-continue-live.json`) restored each of the
three Fleet Cut points into a real fork. Each fork kept the cut ownership and
its live tier process was confirmed stopped (`State: T`) before Resume; the
guest service Resume call then woke those restored processes (no restart from
ledger bytes), and an external client sent order **210 over TCP** to the
restored web fork. All three restored forks durably accepted it (equal ledgers
209 → 210) while the original fleet kept advancing (325 → 336). Cleanup
succeeded in 96.72 s.

**Session continuity: the established TCP connection persisted.** A real restored
fork resumed the same established TCP connection (local port 53518, contiguous
acks 183 → 203, no errors) with all three ledgers equal, while the original
machine kept serving (183 → 383). The restored process memory and its established TCP socket survived the fork alongside all three ledgers.

```sh
python scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json
python scripts/live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json
```

With the `virtax-flow` guest service registered on build `8c7846ee18fee6db`
(one worker), the transaction run took **232.74 s**, including cleanup. The
report records `status=consistent`, `quiesce_commands_executed=true`,
`busy_replies=1` and successful cleanup for cut
`714325b322cb4e52ad4dfe9051de6b64`. Check the recorded ledger hashes and
counts offline with `python scripts/verify_evidence.py`.
Counts vary with traffic. Both live proof runners require `consistent` when
`VIRTAX_FLOW_GUEST_SERVICE_IMAGE` is set; an unregistered service otherwise
produces `unavailable` before provisioning machines.

### Single-guest real-cluster execution (26 Dec 2026)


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
