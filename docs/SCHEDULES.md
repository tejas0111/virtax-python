# Schedule Explorer: find a failing interleaving of concurrent actors

`python -m virtax_flow schedules` turns virtax memory points into a bounded model checker
for multi-actor workflows. You give it:

- two or more **actors**, each an ordered list of steps;
- optional **dependency edges** (`requires`: step A must finish before step B);
- an **invariant** that must hold after every actor has finished.

It enumerates every legal interleaving (linear extension of the actor orders +
dependency DAG), runs each on a fresh fork of a warm machine, and reports

- pass / fail / invalid counts, how many legal schedules exist, and what was
  left unexplored under `--max-forks`;
- a failing **witness** schedule;
- when an adjacent passing/failing pair is present among checked schedules,
  the **one adjacent swap** of independent steps that changes the result;
- how many step executions prefix checkpoint caching saved under
  `--max-points`.

Unlike `speculate` (which evaluates plans you supply) or `bisect` (which
locates a failure in one fixed sequence), this **generates the failing input**
before anyone has observed a trace.

## Demo: lost update

`examples/schedules-lost-update.json` models two consumers incrementing a
counter stored in a guest file (`/count`) with read and commit steps:

```text
$ python -m virtax_flow schedules examples/schedules-lost-update.json --simulate  # expected exit 1
virtax schedules (model check)
  result   violation: 2 pass, 4 fail, 0 invalid (6/6 schedules checked)
  work     19 step executions, 3 cache hits, 3 checkpoints
  witness  fail  A.read B.read A.commit B.commit
           /count='1' expected '2'
  swap     pass  A.read A.commit B.read B.commit
           fail  A.read B.read A.commit B.commit
           adjacent swap at index 1
```

Add `{"requires": [["A.commit", "B.read"]]}` and the race disappears: one
legal schedule, `all-pass`. Replay a single order from a fresh fork with:

```text
python -m virtax_flow schedules examples/schedules-lost-update.json --simulate \
  --replay A.read,B.read,A.commit,B.commit  # expected exit 1
```

With `--replay`, exit 1 means the selected order reproduced the violation.
On a real cluster omit `--simulate` and pass `--api` or set `VIRTAX_API` /
`VIRTAX_API_KEY`. The steps use SDK-native operations (guest file copy,
increment, write, exec), so the same scenario runs unchanged against virtax's
`Fs` and `Inside/Exec` APIs.

## Python API

```python
from virtax_flow.schedules import explore_schedules, replay_schedule

client.machine.fs.write(machine.id, "/count", "0")
report = explore_schedules(
    client,
    actors={
        "A": [
            {"id": "A.read", "copy": ["/count", "/tmp/A.read"]},
            {"id": "A.commit", "increment": ["/tmp/A.read", "/count"]},
        ],
        "B": [
            {"id": "B.read", "copy": ["/count", "/tmp/B.read"]},
            {"id": "B.commit", "increment": ["/tmp/B.read", "/count"]},
        ],
    },
    invariant={"equals": ["/count", "2"]},
    from_=machine.id,          # or an existing point id ("pnt_...")
    requires=[],               # or [["A.commit", "B.read"]]
    max_forks=32, max_points=3,
)
print(report.format())
```

Step actions: `{"cmd": [...]}` (exec), `{"copy": [src, dst]}`,
`{"increment": [src, dst]}`, `{"write": [path, text]}`. Example invariants include
`{"cmd": [...]}` (exit 0 passes), `{"equals": [path, expected]}`, or
`{"fs_exists": path}`. Step ids are unique; `after: [ids]` adds per-step
edges. The Python API checks for cycles and unknown ids before any cluster
mutation; the CLI validates the scenario before provisioning.

For `lines_present`, a missing acknowledgement ledger makes the schedule
or replay outcome `invalid`. An existing empty ledger means no IDs are due.

## Engine and safety

- **Bounded**: `max_forks` bounds complete schedules executed; schedules are
  enumerated deterministically (actor name order) and `complete=False` plus
  `unknown` is reported when the budget cuts exploration short.
- **Prefix checkpoint cache**: the most valuable shared prefixes (frequency ×
  length, count ≥ 2) are captured as memory points up to `max_points`, then
  reused by later schedules that start with that prefix. Remaining unexplored
  work is still reported honestly; no percentage is fabricated.
- **Classification**: a step that fails (non-zero exit, unreadable file,
  non-integer increment) makes the schedule `invalid`, never a violation.
  Only the invariant failing counts as `fail`.
- **Cleanup**: the explorer attempts to release every branch, copied disk,
  cached point and owned root point. It reports failures with `cleanup_ok=false`
  and CLI exit 4.
- **Exit codes**: `0` all checked schedules pass; `1` invariant violation
  found; `2` invalid input/target; `3` incomplete/invalid exploration; `4`
  cleanup failure.

## Live proof

Both `.github/workflows/live.yml` and `scripts/prove-live.sh` run the lost-update
scenario against the cluster and require exit 1. They validate `schedules.json`:
`status="violation"`, `total_legal=6`, `pass_count=2`, `fail_count=4`, non-null
`witness` and `swap`, `cleanup_ok=true` and `backend.simulated=false`.
The [real run](../evidence/cluster-2026-12-26/schedules.json) met these criteria.
Uncached replays from fresh roots confirmed the [failing witness](../evidence/cluster-2026-12-26/schedules-replay-fail.json)
and [passing neighbor](../evidence/cluster-2026-12-26/schedules-replay-pass.json).

These six schedules enumerate a bounded example. The [paired Fleet Cut benchmark](FLEET_CUT.md#paired-live-benchmark) instead sampled ten pairs under traffic: first reads diverged on five independent restores and matched on all ten coordinated restores.

From the repository root, `python scripts/verify_evidence.py` checks the saved bundle (23 JSON files). See [verification scope](../evidence/README.md#verify-offline).

## Limits

- It explores declared actor orders and dependencies only; steps that are not
  atomic in the guest (e.g. a single shell command that reads and writes
  internally) are not split further.
- The search is bounded by `max_forks`; large actor sets explode
  combinatorially, and `total_legal` is reported as unknown above 200,000
  orders.
