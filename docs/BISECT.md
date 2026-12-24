# Checkpointed binary search with `virtax.bisect`

`virtax.bisect` finds the first step in a stateful workflow that makes a check
fail — without re-running the prefix from a cold machine. It is a workflow only
virtax's memory-included points make cheap.

```python
from virtax.bisect import bisect, abisect

result = bisect(
    client,
    steps=[
        ["migrate", "1", "ok"],
        ...
        ["migrate", "6", "bad"],
        ...
        ["migrate", "8", "ok"],
    ],
    check=["health"],
    from_=running_machine.id,
)
assert result.first_bad == 6
assert result.culprit == ["migrate", "6", "bad"]
print(result.format())
```

Or from a JSON scenario with the bundled CLI:

```bash
python -m virtax bisect examples/bisect-scenario.json --json report.json
# on a real cluster: add --api https://api.example.com
```

## The algorithm

Let there be `N` steps and a predicate `check` that passes on the initial state
and fails on the final state. Steps may mutate live processes, sockets, heap
state and files — they cannot be assumed pure or repeatable from a clean boot.

1. **Checkpoint chain.** Capture point `P0` of the starting machine. For each
   step `i` in `1..N`: resume a temporary branch from `P(i-1)` (copy the
   point's boot disk with `Disk/Copy`, start a machine from the point with
   `Machine/Create`), run step `i` on it, capture `Pi` from that branch, and
   remove the branch. Every step executes **exactly once**.
2. **Warm-fork probes.** To probe checkpoint `k`, resume a branch from `Pk` and
   run `check` on it. No prefix is replayed.
3. **Binary search.** With `lo = 0` (passes) and `hi = N` (fails), probe
   `mid = (lo + hi) // 2`; if it passes set `lo = mid`, else set `hi = mid`.
   Returns `first_bad = hi`, the 1-based index of the step that broke the
   check.
4. **Confirmation.** With `confirm=True` (the default), re-run step `hi` and
   `check` on a fresh fork from `P(hi-1)`. A transient failure that does not
   reproduce returns `reproduced=False, confirmed=False` instead of blaming a
   step. The total number of checks is at most `⌈log₂(N)⌉ + 3` (final state,
   initial state, the search midpoints, and the confirmation probe).

The result carries `probes` (checkpoint index, pass/fail, wall seconds, temporary
branch id and `cleaned_up` flag, output), `checkpoints` (point ids), `steps`, `checks_run`,
`naive_replay_steps = N(N+1)/2`, `probe_order`, and `as_dict()` / `format()`
for reports and UI visualization. Pass `on_probe=fn` to observe each probe as
it completes.

## What the accounting compares

`naive_replay_steps` is the cost of re-executing prefixes `1..k` from a cold
machine for each candidate `k` when the check can only be run on a final state
(1 + 2 + ... + N = N(N+1)/2 step executions). For `N = 8`, that is 36 step
executions versus **8 step executions and 6 checks** with checkpoints (5 search
checks plus 1 confirmation). If your
check is cheap and safe to run after every step on one machine, a linear pass
is simpler; `bisect` is for checks that are expensive, destructive, or require
a fresh process/socket state.

## Provenance

Each captured point is labeled `virtax.bisect.run=<name>` and
`virtax.bisect.step=<index>`, so a chain is inspectable through
`Point/Get` on a real cluster. The fake control plane now preserves
`CaptureRequest.described.labels`/`tags` and emits `PointCaptured.of` and
`PointReady.of`, matching `proto/virtax/control/cluster.proto`.

## Cleanup and limits

- Branches, their copied disks, and (unless `keep_points=True`) all points are
  removed in `finally`, including on a step failure or an exception in `check`.
- With `from_` omitted, `image=` creates a temporary base machine and removes
  it afterwards.
- `keep_points=True` leaves the checkpoint chain for external inspection; the
  caller is responsible for removing the points.
- `check` is a command (exit code 0 = passes) or a callable taking the branch
  machine and returning a truthy value for "passes". Async forms accept async
  callables.
- The precondition is monotonicity: once broken, every later checkpoint must
  also fail. If the final state passes, `reproduced=False`; if the initial
  state already fails, `first_bad=0`. Non-monotonic bugs need `explore` or a
  custom search.

## Prior art in the field

Time-oriented bisection over snapshots exists in other hackathon entries
(`later` bisects to the second a check begins to fail; `Ramify` walks back to
when failure became certain; `Multiverse` bisects three snapshots on traffic
divergence). `virtax.bisect` contributes a general step-level ddmin-style
workflow in the Python SDK, with exact work accounting, provenance labels,
sync/async forms and a one-command CLI, usable on arbitrary stateful steps
rather than a purpose-built replay harness.
