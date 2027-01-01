# Fleet Cut: checkpoint an application across machines

> **Run scope:** this page reports the **28 December 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`, single-node 8 vCPU / 32 GiB with one worker). The **26 December 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`) appears under [Earlier run — 26 December 2026 (virtax 0.1.21, rules 10)](#earlier-run--26-december-2026-virtax-0121-rules-10). The separate [30 Dec concurrent SQLite run](CONCURRENT_SQLITE.md) tests eight concurrent clients and db-log repair.

A restored web tier might remember submitting an order that the restored database
has never seen. Even if every individual memory point is valid, independent
captures can straddle a transaction. Fleet Cut creates an interval in which all
participating applications promise to hold their state still. Every capture
starts and becomes ready inside that interval.

## Full-bundle run — 28 December 2026 (virtax 0.1.25, rules 13)

### Did acknowledged orders survive?

In the [networked proof](TRANSACTION.md), a fourth guest sent orders to web,
db and cache on three guests sharing one physical worker (single-node 8 vCPU /
32 GiB, one worker). Back-to-back independent points (capture span **1.044 s**)
restored **6 / 34 / 42**: all **6 / 6** pre-capture acknowledgments were
retained, while **43** orders were acknowledged during the window and **43**
were missing from the earliest tier. A fresh stack rejected the next order with
`out-of-sequence 7` (unchanged). A separate staggered independent run restored
**2,672 / 3,347 / 4,011** and missed **1,337** acknowledged orders (range
2,673–4,009); its fresh stack rejected order **2,673**.

Fleet Cut restored equal ledgers **5,404 / 5,404 / 5,404**, including all
**5,396** pre-snapshot acknowledgments, and formed a strict prefix of **7,258**
orders observed after Resume. Fresh services persisted order **5,405** on all
three tiers from those restored bytes. In the matched cut-window measurement,
between the pre-snapshot and the Fleet Cut call's return (quiesce → capture →
resume, **1.914 s**), the client received **10** further acknowledgments and
**1** `busy` refusal. The restored ledgers include **8** of those 10
acknowledgments (**5,404 = 5,396 + 8**) and every pre-snapshot acknowledgment;
the fenced window observed **1** `busy` refusal (`busy_replies=1`). The other
2 are not in the restored ledgers and their order numbers (5,405–5,406) follow
the restored prefix; admission is closed until Resume, so they are acknowledged
after Resume and appear among the 7,258 post-Resume orders (client
acknowledgments at cut return: 5,396 + 10 = 5,406 > restored 5,404). **Guarantee
boundary:** no order acknowledged before admission closes at Quiesce is lost;
the 2 late acks are post-Resume writes outside the captured point and are
rolled back by the restore. The restored ledgers retain all 5,396 pre-snapshot
acknowledgments and 8 of the 10 cut-window acknowledgments; the JSON records
client timestamps, not an independent Resume clock or server-side admission
log. The horizon experiment is a separate SQLite schema-migration compatibility
check, not evidence about post-Resume writes. Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments. The
transaction run took **205.4 s** (including cleanup).

The three-machine Fleet Cut checks were `consistent` at 3 points; the fenced
run took **88.23 s**, and guest-hooks were verified
([fleet-cut.json](../evidence/cluster-2026-12-28-0125/fleet-cut.json),
[fleet-cut-fenced.json](../evidence/cluster-2026-12-28-0125/fleet-cut-fenced.json),
[guest-hooks.json](../evidence/cluster-2026-12-28-0125/guest-hooks.json)).

**Restored forks continue live processes and sockets.** A separate real-fork
check ([fork-continue-live.json](../evidence/cluster-2026-12-28-0125/fork-continue-live.json))
restored the three real cut points into forks, confirmed each fork kept the cut
ownership and its tier process was stopped (`State: T`), resumed the live
processes through the guest service, and accepted order **209 over TCP** on the
restored web fork with final ledgers equal on all three tiers (209 each). The
run took **107.9 s**.

**Session continuity: the established TCP connection persisted.** A real
restored fork continued the same established TCP session on local port
**41222**, with contiguous acknowledgments **171 → 183** and equal restored
ledgers, while the original machine kept serving to **251**
([session-continue-live.json](../evidence/cluster-2026-12-28-0125/session-continue-live.json)).

## Capture policy

| Capture strategy | Use it when | Measured cost on acknowledged orders (28 Dec 2026) |
| --- | --- | --- |
| **Fleet Cut** (barrier + application fence + drain) | Production/stateful restore where every order confirmed before admission closes at Quiesce must survive | **0 of 5,396** pre-snapshot acknowledgments lost; restores identical ledgers (5,404) |
| **Independent points, back-to-back** | Disposable/dev snapshots where losing in-flight orders is acceptable | 43 of 43 capture-window acks missing from earliest tier (1.044 s span; ledgers 6/34/42) |
| **Independent points, staggered** | Diagnostic baseline to expose torn restores, not a restore strategy | 1,337 acknowledged orders missing (range 2,673–4,009) |
| **Fresh stack from ledger bytes** | Disposable validation stack: inspect restored ledgers, then attempt a fresh durable write; does not resume existing sockets | rejects the next order on a torn stack (order 7) |
| **Restored forks + guest-service Resume** | Continue stopped live processes / established TCP sessions after a cut | accepts order 209 equally on all three restored forks; same TCP connection continues 171 → 183 |

## Quiesce commands: execution vs. drain

`quiesce_commands_executed` records whether every configured quiesce command ran.
**It proves command execution, not semantic drain.** A command may run and exit
while in-flight transactions finish, or new traffic may be admitted if the
application's admission gate is not integrated with the fence. The application‑
specific fenced workload is the stronger live check; `quiesce_commands_executed`
alone cannot certify that the drain completed or that epochs are synchronized.

For a certified drain, the application must route writes through the fence
(`admit()`/`begin()` / `admission()`), so that `close_admission()` causes every
subsequent `admit()` to return `allowed=False` with an explicit `busy`/`refused`
reply. Only then does the fence guarantee that in‑flight work has drained to zero
before capture.

**The real networked transaction run applies this drain.** The web tier checks
`/run/tx.fence` on every order, writes `/run/tx.refused` and replies `busy` once
the fence closes; the quiesce hook waits for that refusal *before* stopping the
request loop. In the 28 Dec run, `transaction-fleet.json` records a
matched 1.914 s cut window with 10 acknowledgments and 1 `busy` refusal
(restored ledgers include 8 of those 10 acknowledgments, 5,404 = 5,396 + 8,
and every pre-snapshot acknowledgment; the other 2 are not in the restored
ledgers and their order numbers (5,405–5,406) follow the restored prefix;
admission is closed until Resume, so they are acknowledged after Resume and
appear among the 7,258 post-Resume orders, so client acks at cut return
5,396 + 10 = 5,406 > restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments. The restored-fork run then resumes the stopped tier processes;
the established-session run keeps one client TCP connection across the fork.
SIGSTOP/CONT is the last step after the application refused new work, not a
substitute for admission control.

## Reference transactional fence adapter

Fleet Cut provides a stdlib‑only reference adapter in `src/virtax_flow/fence.py`
that turns arbitrary shell commands into an explicit, auditable protocol. It can
run inside a guest service command, as a CLI, or directly in tests.

* **AdmissionFence** – the core object managing the state machine
  (OPEN → CLOSING → FENCED → RESUMED).
* **FenceStore** – directory‑backed atomic JSON state with fsync'd durability,
  usable as the persistent state backend.
* **CLI** – `python -m virtax_flow.fence` with `quiesce`, `resume` and `status`
  subcommands, wrapping `AdmissionFence` and `FenceStore` for shell‑based guest
  services.

See the full protocol and invariants in `docs/FENCE_ADAPTER.md`.

Illustrative configuration only: commands must reach the same running application
gate. A separate fence CLI does not close an existing server's in-memory gate.
Collect actual participant tokens and committed sequences; do not synthesize peer
agreement from local state. See the [adoption boundary](INTEGRATION.md#adoption-boundary-at-each-step).

Here `/opt/orders/bin/fence-admin` is an application-owned admin RPC client,
**not a bundled executable**; its subcommands and flags illustrate an interface
you must implement. Deploy an authenticated listener in the running service that
owns the shared gate used by every writer. Quiesce must close that gate, drain
and flush, then publish the actual cut owner, token and committed sequence.
Before releasing any gate, the application must collect and retain certified
state from every configured participant for that cut and reject missing,
duplicate, wrong-owner or disagreeing state. Resume must use that real peer
snapshot, target the matching owner and be safe to retry. Both commands must
exit nonzero on rejection or timeout; this configuration does not supply the
listener, membership discovery or authentication.

```json
{
  "quiesce": [
    "/opt/orders/bin/fence-admin quiesce --cut=\"$VIRTAX_CUT\" --timeout 3"
  ],
  "resume": [
    "/opt/orders/bin/fence-admin resume --cut=\"$VIRTAX_CUT\" --timeout 3"
  ],
  "hook_timeout_seconds": 4
}
```

The application must route writes through the fence (`admit()`/`begin()`) for the
refusal to be meaningful; the adapter cannot intercept arbitrary code or stop
external non‑participants.

## Paired live benchmark

In the 28 Dec run, ten trials ran on three real guests sharing one worker,
with arm order alternating by trial (odd: independent then Fleet Cut; even:
Fleet Cut then independent). First read after restore diverged in **4/10**
independent pairs, while Fleet Cut showed **0/10 divergence (10/10 equal)**.
Total time median was **1.423 s** for independent and **2.220 s** for Fleet Cut;
p95 was **1.663 s** and **2.378 s** respectively. [Raw pairs and timings](../evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json),
build `14b855de77d891b0`.

**How to read it.** This is a first-read epoch metric on a small, fixed-order-alternating
sample: independent restored forks keep running and their consumer may advance the epoch
before the operator reads it, while Fleet Cut forks wait for Resume. It is therefore not a
capture-time tear rate or a general consistency guarantee. The restored-ledger
comparison in [TRANSACTION.md](TRANSACTION.md) (6 / 34 / 42 vs 5,404 equal)
also measures observed restored state, not isolated capture-time state: inherited
application code can run before inspection. Symmetric read-only inspection
before inherited execution remains a follow-up.

Reproduce with `VIRTAX_API`, `VIRTAX_API_KEY` and the registered
`virtax-flow` service:
`python scripts/live_fleet_benchmark.py --trials 10 --json fleet-paired-benchmark.json`.

## Earlier run — 26 December 2026 (virtax 0.1.21, rules 10)

Evidence: `evidence/cluster-2026-12-26/`, virtax **0.1.21** (build
`8c7846ee18fee6db`, rules 10). These are the historical 26 Dec measurements.

### Did acknowledged orders survive?

In the [networked proof](TRANSACTION.md), a fourth guest sent orders to web,
db and cache on three guests sharing one physical worker. Back-to-back
independent points (~4.1 s apart) restored **5 / 25 / 45** and lost 110 of 111
capture-window acknowledgments from the earliest tier; a separate spaced run
restored **2,314 / 2,885 / 3,464** and missed **1,146** acknowledged orders. A
fresh stack rejected the next order without writing. The client saw one `busy`
reply during Fleet Cut. The cut restored identical ledgers through **4,663**,
including all **4,649** pre-cut acknowledgments. Fresh services persisted
**4,664** on every tier from those files. That fresh-stack check covers
ledger-byte recovery; a separate restored-fork check
(`fork-continue-live.json`) restores the three real cut points into forks,
confirms each fork's tier process is stopped (`State: T`) while it still owns
the cut, resumes the live processes through the guest service, and accepts
order **210 over TCP** on the restored web fork with identical ledgers on all
three tiers (209 → 210); the original fleet keeps advancing (325 → 336).

Both the [order proof](../evidence/cluster-2026-12-26/transaction-fleet.json)
and [writer follow-up](../evidence/cluster-2026-12-26/fleet-cut-fenced.json)
record `quiesce_commands_executed=true`. The ledger comparison checks what
those commands achieved for this single admission path.

**Session continuity: the established TCP connection persisted.** A real restored
fork resumed the same established TCP connection (local port 53518, contiguous
acks 183 → 203, no errors) with all three ledgers equal, while the original
machine kept serving (183 → 383). The restored process memory and its established TCP socket survived the fork alongside all three ledgers.

### Capture policy (26 Dec 2026)

| Capture strategy | Use it when | Measured cost on acknowledged orders |
| --- | --- | --- |
| **Fleet Cut** (barrier + application fence + drain) | Production/stateful restore where every order confirmed before admission closes at Quiesce must survive | **0 of 4,649** pre-cut acknowledgments lost; restores identical ledgers (4,663) |
| **Independent points, back-to-back** | Disposable/dev snapshots where losing in-flight orders is acceptable | 110 of 111 capture-window acks missing from earliest tier (~4.1 s span; ledgers 5/25/45) |
| **Independent points, spaced** | Diagnostic baseline to expose torn restores, not a restore strategy | 1,146 acknowledged orders missing (IDs 2315–3460) |
| **Fresh stack from ledger bytes** | Disposable validation stack: inspect restored ledgers, then attempt a fresh durable write; does not resume existing sockets | rejects the next order on a torn stack (order 6) |
| **Restored forks + guest-service Resume** | Continue stopped live processes / established TCP sessions after a cut | accepts order 210 equally on all three restored forks; same TCP connection continues 183 → 203 |

### Quiesce commands and drain (26 Dec 2026)

`transaction-fleet.json` records `quiesce_commands_executed=true` and
`busy_replies=1`, and its restored ledgers contain all 4,649 pre-cut
acknowledgments. The restored-fork run then resumes the stopped tier processes;
the established-session run keeps one client TCP connection across the fork.

### Paired live benchmark (26 Dec 2026)

On three real guests sharing one worker, the first reads after independent restores showed unequal epochs in **5/10** trials. Fleet Cut restored the same epoch on all three guests in **10/10**, matching each guest’s fence. All 30 restored writers processed another input after Resume, and all original writers advanced after every cut. For example, pair 2 started at `[617, 617, 617]`, restored independently at `[617, 618, 618]`, then fenced and restored at `[924, 924, 924]`.

| Seconds, median / p95 (n=10) | Independent | Fleet Cut |
|---|---:|---:|
| Capture through ready (Fleet includes drain, fence and Resume) | 1.856 / 2.356 | 2.617 / 6.457 |
| Parallel restore through first read on all forks | 1.128 / 1.871 | 1.160 / 5.613 |
| Sum of timed phases per trial | 3.200 / 3.473 | 4.784 / 8.260 |

Both arms submitted three captures back-to-back before waiting for readiness. Independent went first in each pair on the same three `python:3.13-slim` guests. The driver issued 6,005 numbered rounds at a minimum 50 ms interval. Each writer applied every input through its latest delivered number. During capture, guest I/O that returned `wrong-phase` backed off four seconds before retry; other replicas could continue. The first Fleet quiesce hook closed admission and drained pending inputs before the standard SIGSTOP/CONT fences. This application-specific drain makes epochs comparable; stopping unrelated counters alone does not synchronize them.

The artifact’s `independent_torn_count` measures first-read divergence after restore. It cannot establish whether the epochs differed at capture time. Independent forks could finish pending inputs before those reads. Delivery skew can predate capture, so the result measures the recovered workload, not storage corruption. Verification, fork Resume tests and teardown are outside the timed phases. This is a small fixed-order sample on one cluster, with nearest-rank p95 equal to the maximum. Full runtime: 383.751 s. Cleanup verified all 63 owned machines, 60 points and 63 disks absent; zero machines and points remained. Two disks remained outside the owned set.

With `VIRTAX_API`, `VIRTAX_API_KEY` and the registered `virtax-flow` service, reproduce with `python scripts/live_fleet_benchmark.py --trials 10 --json fleet-paired-benchmark.json`. [Raw pairs and timings](../evidence/cluster-2026-12-26/fleet-paired-benchmark.json), build `8c7846ee18fee6db`.

### Coordinator crash recovery (26 Dec 2026)

On real cluster build `8c7846ee18fee6db`, two machines ran `guest/fleet_writer.py` under the registered `virtax-flow` service. We sent **SIGKILL** to a separate Python coordinator immediately after each selected journal write reached disk. The parent verified exit `-9` and called `recover_fleet_cut(..., cleanup_points=True)` twice on the same journal.

| Durable checkpoint | Action | First recovery call |
| --- | --- | ---: |
| First Quiesce acknowledged | Resumed the fenced writer; sent a compensating release to the idle guest | 86 ms |
| First point recorded | Resumed both writers; removed one point | 315 ms |
| Both points ready, first Resume acknowledged | Resumed the remaining writer; released the idle guest; removed both points | 884 ms |

All six calls returned `recovered`. After each call, both guests reported `cut: null` and `quiesced: false`, and both original writers advanced. For example, at the capture crash the writers were fenced at epochs 121 and 35; by the second check they reached 125 and 38. Each replay found zero fenced guests. `removed` is cumulative journal history. A separate point on the same source survived all six calls. Teardown verified absence of all fixture points, machines, and boot disks. No errors were reported. Total run: 36.20 s, including provisioning and cleanup.

Every recovery result now also carries a `point_set` certificate: `journaled` count, `verified` point IDs, `issues`, and `certified`. A point verifies when it exists (or was already recorded as removed on an earlier pass), belongs to the journal machine, and carries the journal cut's `virtax_flow.fleet_cut` label. All six recovery calls certified their set: 0/0 at the prepare crash, 1/1 at the capture crash, and 2/2 at the resume crash, with `issues: []`; the live script and offline verifier require this certificate.

[Live evidence](../evidence/cluster-2026-12-26/fleet-recovery-live.json) · [Drill script](../scripts/live_fleet_recovery.py)

To reproduce with `VIRTAX_API` and `VIRTAX_API_KEY` set and the guest service registered:

```sh
python scripts/live_fleet_recovery.py --json fleet-recovery-live.json
```

From the repo root, `python scripts/verify_evidence.py` checks the [published bundle](../evidence/README.md), including both live reports.

## Try it locally

```sh
python examples/fleet_cut.py
python -m virtax_flow fleet-cut --simulate --json /tmp/fc.json
```

An interactive step-through of the torn, consistent, prepare-failure and
capture-failure runs is on the site at `site/fleet.html` (published under
`/fleet.html`). For a real-process three-tier TCP demo with continuous traffic, acknowledged
orders and an application admission fence, see [TRANSACTION.md](TRANSACTION.md)
and `python examples/transaction_fleet.py`.

The example prints the machine-to-point map, then:

```text
independent captures: web=1,db=2,cache=3 (inconsistent)
fleet cut protocol: web=3,db=3,cache=3 (points ready), resumed -> web=4,db=4,cache=4
```

Three fake guest writers advance together between independent captures. During
the coordinated run each before-capture hook attempts a write through the
application's admission gate. The gate refuses it until Resume. The example
boots machines from all six points and reads `/epoch` from the restored disks;
the file records the writer's state, not the fence. The simulated control plane
and its points are disposable. This exercises the SDK, Inside/Call and fake point
restore. The example runs on the fake plane; the real-cluster live proof separately fenced and restored each writer at its own fence epoch (latest `evidence/cluster-2026-12-28-0125/fleet-cut.json`; earlier `evidence/cluster-2026-12-26/fleet-cut.json`).

## Configure the application fence

Register the `virtax-flow` guest service on every participating OCI machine and
include it in each machine's `services`. The reference adapter in
`src/virtax_flow/fence.py` and `docs/FENCE_ADAPTER.md` provides stdlib‑only
quiesce/resume commands that turn arbitrary shell commands into an explicit,
auditable protocol.

Illustrative configuration only: commands must reach the same running application
gate. A separate fence CLI does not close an existing server's in-memory gate.
Collect actual participant tokens and committed sequences; do not synthesize peer
agreement from local state. See the [adoption boundary](INTEGRATION.md#adoption-boundary-at-each-step).

This repeats the application-owned admin-client interface described under
[Reference transactional fence adapter](#reference-transactional-fence-adapter),
not a ready-to-run integration. Implement that listener and real peer collection
before using these commands; replace paths with your deployment location:

```json
{
  "quiesce": [
    "/opt/orders/bin/fence-admin quiesce --cut=\"$VIRTAX_CUT\" --timeout 3"
  ],
  "resume": [
    "/opt/orders/bin/fence-admin resume --cut=\"$VIRTAX_CUT\" --timeout 3"
  ],
  "hook_timeout_seconds": 4
}
```

Quiesce must stop new work, finish or account for in-flight work, and return
success **only when the fence holds until explicitly released**. Use a database
write fence, application lock or a supervised pause of an already drained
process. A signal alone does not drain transactions. Keep the guest service
itself runnable. Resume must be safe after partial preparation and safe to retry.
Both command lists are optional and default to empty: the service alone cannot
intercept exec, stop external writers or establish transaction boundaries.
Without application enforcement `consistent` certifies only the RPC protocol.
`FleetCutReport.quiesce_commands_executed` (and the JSON field) is `true` only
when every Quiesce acknowledgement reports at least one configured command ran;
`false` marks an empty-command protocol-only barrier; `null` means the older
guest service did not report counts or Hooks was unreadable. It is evidence
that a command executed, **not** proof that the command drained transactions;
the application-specific fenced workload is the stronger live check.

Choose an order that lets upstream tiers drain while downstream tiers can still
serve them. Both preparation and release follow input order. If necessary, hold
external traffic until every tier has resumed. Coordinate replication, queues,
other external systems and lifecycle hooks with the same fence. Virtax may
continue a capture after a failed lifecycle hook; put mandatory checks in
`quiesce`, where the coordinator can abort.

## Live proof

`scripts/live_fleet_cut.py --api "$VIRTAX_API" --json fleet-cut.json` (also run
by `live.yml` and `prove-live.sh`) boots three disposable machines from
`python:3.13-slim` when `virtax-flow` is registered, configures the barrier,
runs `fleet_cut`, verifies each point's label and readiness and each guest's
quiesce/resume audit, then removes everything it created. If the service is not
registered it writes `status: "unavailable"` and creates nothing.

With the default workload mode, each machine uploads the packaged `fleet_writer.py` (also at `guest/fleet_writer.py`),
starts a continuously incrementing writer (`spawn(keep=True)`), and configures
the guest service with a real shell fence: Quiesce resolves the writer process
by command line when guest hooks run in the guest's root PID namespace, sends
`SIGSTOP`, waits for `/proc/<pid>/status` to show `State: T` (bounded to 2 s),
then snapshots `/run/fleet.epoch` to `/run/fleet.fence`; Resume sends
`SIGCONT`. After a consistent cut the proof restores every point, checks the
restored guest still owns that cut in Hooks, requires the restored epoch to
equal the point's fence epoch, then releases the restored fence through
`/Resume` and requires the restored writer to advance past the fence. It also
polls each original live writer until it advances past the fence.
`fleet-cut.json` carries `workload.enabled`, per-machine `writer_pid`,
`fence_epoch`, `live_after_epoch`, `restored_epoch`,
`restored_live_after_epoch`, `restored_equal` and `resumed_advanced`; any
mismatch or restored writer that does not advance marks the proof failed, and
`live.yml`/`prove-live.sh` assert the workload results. When
`VIRTAX_FLOW_GUEST_SERVICE_IMAGE` is configured, both paths require
`fleet-cut.json` status `consistent` rather than `unavailable`. `--no-workload`
keeps the protocol-only `sync` path, and fake backends force protocol-only.
A stopped writer proves a real process was fenced and restored at the same
epoch; it does not establish application transaction invariants, which depend
on the configured quiesce commands.

## Real-process fence demo (no VM)

```sh
python scripts/fence_workload_demo.py
```

The demo starts three real Linux `guest/fleet_writer.py` processes and runs the
exact same `/bin/sh` fence commands used by the live guest service: it samples
epochs sequentially while writers run (torn), fences all three, verifies
`State: T` and unchanged epochs over 250 ms, resumes them until epochs advance,
and reaps every process. Example output:

```text
independent: sequential samples [2, 4, 5]
fenced: stable for 250 ms [12, 6, 10]; resumed: [13, 7, 11]
reaped: 1883448 1883449 1883450
```

This exercises real OS processes and the real shell fence without KVM; it does
not test VM memory points or a cluster.

## Run against a cluster

```sh
python -m virtax_flow fleet-cut --api "$VIRTAX_API" \
  --machines mch_web,mch_db,mch_cache --service virtax-flow \
  --timeout 60 --journal orders.cut.json --json report.json
```

Replace the example IDs with distinct running machine IDs. The CLI also reads
`VIRTAX_API` and `VIRTAX_API_KEY`. Simulation creates its own target and machines.
The JSON includes `backend`, `cut_id`, `machines`, `prepared`, `points`, `removed`,
`resumed`, `quiesce_commands_executed`, `points_ready`, `application_consistency`,
`status`, `errors`, `cleanup_ok`, `cleanup_errors` and `seconds`, plus `journal`
when `--journal` is used. Recovery JSON adds `guest_states`, `retained`/`points`
and `removed`; `guest_states` records the observed ownership before release and
the outcome for each original machine.

The CLI defaults to refusing a live cut unless every guest confirms at least one
configured quiesce command; use `--checkpoint-only` for an infrastructure-only
barrier. `fleet_cut()` now defaults to requiring quiesce commands from every guest
(fail-closed: without positive quiesce command counts from every guest, it aborts
before capture as prepare-failed with a ValueError error); callers can pass
`require_quiesce_commands=False` or use `--checkpoint-only` for protocol-only
cuts that skip the quiesce command check. `application_consistency` is always
`unverified` because a generic barrier cannot inspect application invariants.

```python
import virtax_flow
from virtax_flow.fleet import fleet_cut

with virtax_flow.connect() as client:
    report = fleet_cut(client, ["mch_web", "mch_db", "mch_cache"], timeout=60,
                       journal="orders.cut.json")
    print(report.format())
    if report.status == "consistent":
        print(report.points)  # machine ID -> retained memory point ID
```

`timeout` is per RPC attempt (default 60 seconds), including cleanup, rather than
a fleet-wide deadline. Allow for SDK retries and sequential calls. Point.Ready
blocks server-side; `poll` is reserved. Each guest command list shares one hook
budget (default 4 seconds, maximum 4.9). Use a fresh cut ID for every attempt;
the API generates one by default.

## Protocol and recovery

1. Send JSON bytes `{"cut":"abc","participants":["mch_web","mch_db"]}` to
   `/virtax.flow.State/Quiesce` on every participant via `client.machine.call`.
   Only a JSON `ok: true` acknowledgement passes. A repeated active cut succeeds
   without re-running commands. Another cut gets `ok: false`, `error: "already quiesced"`
   and the owning `cut`. Malformed requests are gRPC `INVALID_ARGUMENT`.
2. After all acknowledgements, issue `capture(wait=False)` for each machine,
   labeling points `virtax_flow.fleet_cut=<cut_id>`. Record each ID immediately,
   then wait for all via `point.ready(strict=True)`.
3. Send `{"cut":"abc"}` to `/virtax.flow.State/Resume` on every attempted guest.
   Idle guests acknowledge retries. A different owner is never released.
   Guest `/virtax.flow.State/Hooks` shows `cut`, `quiesced`, `quiesced_at` (Unix
   seconds) and command audit entries. A cut with no confirmed fence can mean a
   partially failed command list: retry Resume, not capture. The guest remembers
   up to 1,000 released IDs to reject late prepares.

| Status | Action | CLI exit |
| --- | --- | --- |
| `consistent` | All points ready and originals resumed. Caller owns the points. | 0 |
| `prepare-failed` | No captures. Resume acknowledged guests and the failed or timed-out guest. | 1 |
| `capture-failed` | Resume everyone and remove only points returned by this attempt. Python `keep_on_failure=True` retains partial results for diagnosis. | 1 |
| `resume-incomplete` | Keep the complete ready set. Check `errors` and retry Resume on missing guests. | 1 |

Invalid arguments, target or report output give exit 2. Failed rollback or an
uncertain capture outcome overrides the phase exit with 4. `points` records
issued IDs even after rollback; subtract `removed` to find known survivors.
If a capture reply was lost, inspect the cut label and machine ownership before
deleting anything. Labels alone cannot prove ownership. No prior point is
removed by discovery.

## Recover after a coordinator crash

**Saved live evidence · 28 Dec · 0.1.25 / rules 13 · build `14b855de77d891b0`.**
The [three coordinator SIGKILL drills](../evidence/cluster-2026-12-28-0125/fleet-recovery-live.json)
record these fields directly. Recovery is an **explicit operator invocation**,
not automatic failover. This is separate from concurrent SQLite, process/session
continuation and host power-loss; see the [run provenance map](VERIFICATION.md#run-version-and-claim-provenance).

In this report, `point_set.certified` concerns the **journaled inventory and
recorded ownership checks** (including previously verified removed points on
retry), not application correctness or proof that an unknown, unjournaled
capture never happened. Inspect application invariants separately.

| Kill point → `journal_phase` | `child_returncode` | `status` / `recovery.status` / `second_recovery.status` | `writers_advanced` | `guests_idle` | `unrelated_point_preserved` | `cleanup_ok` | `cleanup_errors` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| First Quiesce acknowledgment → `preparing` | -9 | recovered / recovered / recovered | true | true | true | true | [] |
| First **journaled** point → `capturing` | -9 | recovered / recovered / recovered | true | true | true | true | [] |
| First Resume acknowledgment, all points ready → `resuming` | -9 | recovered / recovered / recovered | true | true | true | true | [] |

Full-drill `seconds` are 0.5538 / 0.7505 / 1.1314; first
`recovery.seconds` are 0.0839 / 0.2447 / 0.2108. These different timing
fields are **not an RTO**. Both writers advanced after release; the report's
top-level `cleanup_ok=true` and `cleanup_errors=[]` include drill teardown.
The separate [31 Dec 0.1.27 release bundle](../evidence/cluster-2026-12-31-0127/README)
is not a rerun of the concurrent workload.

[Drill script](../scripts/live_fleet_recovery.py) ·
[Matching recovery tests](../tests/test_fleet_recovery.py): `test_partial_prepare`,
`test_partial_points`, `test_guest_failure` (including wrong owner),
`test_failed_cleanup_retry`, `test_recovery_certifies_removed_point_on_second_pass`
and `test_real_coordinator_sigkill_releases_lock_and_recovers`.
The last uses a real child-process kill with a local test control plane, not KVM.

To reproduce with `VIRTAX_API` and `VIRTAX_API_KEY` set and the guest service registered:

```sh
python scripts/live_fleet_recovery.py --json fleet-recovery-live.json
```

From the repo root, `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain` checks this [saved bundle](../evidence/README.md), including recovery. It does not execute new drills.

The drill covers coordinator process death with a surviving journal. Recovery removes only journaled points; an unacknowledged capture whose ID never reached disk requires separate inspection.

Use `--journal PATH` before starting a cut. Choose a fresh path on persistent
POSIX storage in a trusted, writable directory. Keep it separate from `--json`,
which writes a final report including the journal path. The version 1 journal
uses an exclusive sibling `.lock` file (kept on disk to avoid an inode race; it
holds no data), atomic replacement and file and directory fsync. It records participants before fencing, acknowledgements, returned point
IDs and removals as the cut proceeds. A new cut refuses an active journal.
Only a cleanly completed journal (`phase: done`, `status: consistent`,
`cleanup_ok: true`) can be replaced by a new cut on the same path. Active,
aborted, recovered and `recovery-incomplete` journals are kept: use a fresh path
for the next attempt, or resolve/recover the old one first. Keep the file until
all failures and point ownership are resolved.
`--simulate --journal demo.json` exercises recording with disposable resources.

After the coordinator stops, use the **original real cluster** and its credentials.
The journal identifies resources, not the cluster. Check the target before running:

```sh
python -m virtax_flow fleet-cut --api "$VIRTAX_API" \
  --recover orders.cut.json --timeout 60 --json recovery.json
```

Recovery reads Hooks on **every** original guest, including any whose prepare
reply was lost. It sends Resume for the matching cut, even if preparation was
partial (`quiesced: false`). It also sends the idempotent Resume to apparently
idle guests: the guest records the cut as released, so a delayed Quiesce that
arrives after the Hooks snapshot is refused instead of fencing the guest behind
recovery's back. An in-progress Quiesce is serialized with that Resume by the
guest's operation lock and then released. An unreachable guest, different
owner or rejected Resume leaves that guest unresolved; recovery still checks
the others. `guest_states` shows the observed ownership before release and the
outcome (`ok`, `error`). `resumed` lists guests that owned the cut and were
released; `released` lists idle guests compensated against a delayed prepare.
The service defaults to the recorded name; `--service` overrides it. Once the
journal has been read and validated, later journal persistence failures do not
stop guest recovery: it continues releasing every participant, records the
first `journal write failed` error and reports `recovery-incomplete` (nonzero
exit) because durability of the new state could not be recorded.

By default recovery checks and retains recorded points. **Recovered does not
certify a consistent point set.** To discard the recorded points, rerun with
`--cleanup-points`; this also applies to complete sets and runs even if a guest
is unreachable. Already removed IDs are safe to retry. The journal keeps the
original point map and stores the latest recovery report under `recovery`.
In Python use `recover_fleet_cut(client, "orders.cut.json", cleanup_points=False)`
from `virtax_flow.fleet`. Exit 0 means `recovered`, 1 means `recovery-incomplete`,
2 means invalid input, target or output, and 4 indicates point cleanup errors.
Resolve conflicts or connectivity problems and repeat with the same journal.
Tests cover lost replies, partial captures, failed cleanup, conflicting owners
and a real `SIGKILL` of a child coordinator blocked inside its first Quiesce:
recovery acquires the lock the dead process released, resumes the one fenced
guest and advances the journal to `recovered`.

A crash between a server action and its journal update can leave an unknown
point ID. Inspect the cut label as described above. Recovery's Resume call for
idle guests closes the delayed-prepare window in a journaled run; without a
journal, retry a failed release after checking ownership using the original cut
ID:

```python
import json

reply = client.machine.call(mid, "virtax-flow", "/virtax.flow.State/Resume",
                            json.dumps({"cut": report.cut_id}).encode(), timeout=60)
print(json.loads(reply))
```

### Restoring fenced points

Barrier ownership is in guest memory, not a durable lease. Recovery addresses
only the original machine IDs. A restored point can still contain a fenced
application. Restore in isolation, query Hooks on each **restored** machine ID,
and reconcile application state. If the original cut still owns the fence, use
the Resume call above with that restored ID and cut ID. Verify application
admission before routing traffic; never release a different owner's fence.

Ramify's group forks focus on preserving a running cluster and its connections
for fault exploration. Fleet Cut instead asks each application to establish a
safe boundary through guest RPCs and retains ordinary, independently usable
memory points. It does not freeze network packets, align virtual clocks, or
guarantee that restored TCP sessions survive.
