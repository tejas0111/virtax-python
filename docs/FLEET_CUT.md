# Fleet Cut: checkpoint an application across machines

A restored web tier might remember submitting an order that the restored database
has never seen. Even if every individual memory point is valid, independent
captures can straddle a transaction. Fleet Cut creates an interval in which all
participating applications promise to hold their state still. Every capture
starts and becomes ready inside that interval.

## Try it locally

```sh
python examples/fleet_cut.py
python -m virtax_flow fleet-cut --simulate --json /tmp/fc.json
```

An interactive step-through of the torn, consistent, prepare-failure and
capture-failure runs is on the site at `site/fleet.html` (published under
`/fleet.html`).

The example prints the machine-to-point map, then:

```text
independent captures: web=1,db=2,cache=3 (inconsistent)
fleet cut: web=3,db=3,cache=3 (consistent), resumed -> web=4,db=4,cache=4
```

Three fake guest writers advance together between independent captures. During
the coordinated run each before-capture hook attempts a write through the
application's admission gate. The gate refuses it until Resume. The example
boots machines from all six points and reads `/epoch` from the restored disks;
the file records the writer's state, not the fence. The simulated control plane
and its points are disposable. This exercises the SDK, Inside/Call and fake point
restore; real-cluster validation is pending.

## Configure the application fence

Register the `virtax-flow` guest service on every participating OCI machine and
include it in each machine's `services`. Example per-machine configuration
(replace these commands with your application's own tools):

```json
{
  "quiesce": ["/opt/orders/bin/stop-admission", "/opt/orders/bin/drain-and-flush"],
  "resume": ["/opt/orders/bin/enable-admission"],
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
registered it writes `status: "unavailable"` and creates nothing. The proof's
`sync` commands only verify the RPC/audit path; they do not fence an application.

## Run against a cluster

```sh
python -m virtax_flow fleet-cut --api "$VIRTAX_API" \
  --machines mch_web,mch_db,mch_cache --service virtax-flow \
  --timeout 60 --json report.json
```

Replace the example IDs with distinct running machine IDs. The CLI also reads
`VIRTAX_API` and `VIRTAX_API_KEY`. Simulation creates its own target and machines.
The JSON includes `backend`, `cut_id`, `machines`, `prepared`, `points`, `removed`,
`resumed`, `status`, `errors`, `cleanup_ok`, `cleanup_errors` and `seconds`.

```python
import virtax_flow
from virtax_flow.fleet import fleet_cut

with virtax_flow.connect() as client:
    report = fleet_cut(client, ["mch_web", "mch_db", "mch_cache"], timeout=60)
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

To retry a failed release after checking ownership, use the original cut ID:

```python
import json

reply = client.machine.call(mid, "virtax-flow", "/virtax.flow.State/Resume",
                            json.dumps({"cut": report.cut_id}).encode(), timeout=60)
print(json.loads(reply))
```

The coordinator is not an atomic control-plane transaction. A crash can leave
guests fenced; query Hooks on the participants and reconcile application state.
Barrier ownership is in guest memory, not a durable lease. A restored memory
point can itself contain a fenced application. Restore in isolation and check
the guest and application before releasing restored writers or admitting traffic.

Ramify's group forks focus on preserving a running cluster and its connections
for fault exploration. Fleet Cut instead asks each application to establish a
safe boundary through guest RPCs and retains ordinary, independently usable
memory points. It does not freeze network packets, align virtual clocks, or
guarantee that restored TCP sessions survive.
