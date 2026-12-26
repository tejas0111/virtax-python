# Checkpointed binary search with `virtax_flow.bisect`

`virtax_flow.bisect` finds the first step in a stateful workflow that makes a check
fail — without re-running the prefix from a cold machine. It is a workflow only
virtax's memory-included points make cheap.

```python
from virtax_flow.bisect import bisect, abisect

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
python -m virtax_flow bisect examples/bisect-scenario.json --simulate --json report.json  # fake; omit --simulate and pass --api/VIRTAX_API for a cluster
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
   `check` on a fresh fork from `P(hi-1)`, checking the step's exit code too.
   If `check` passes on that fresh fork, the failure was transient and the
   result is `reproduced=False, confirmed=False`. If the culprit step itself
   exits non-zero on re-run even though it succeeded in the forward chain, the
   original check failure did **not** reproduce: the result is
   `reproduced=False, confirmed=False, first_bad=None` with the reason in
   `Probe.text`, and the health check is not run on that state. A step that exits
   non-zero during the initial checkpoint chain raises `RuntimeError` instead,
   since the check—not a broken command—is the failure predicate. The total number of checks is at most `⌈log₂(N)⌉ + 3` (final state,
   initial state, the search midpoints, and the confirmation probe).

The result carries `probes` (checkpoint index, pass/fail, total wall seconds
including the warm-fork resume plus `check_seconds` for the check alone,
temporary branch id and `cleaned_up` flag, output), `checkpoints` (point ids), `steps`, `checks_run`,
`naive_replay_steps = N(N+1)/2`, `probe_order`, and `as_dict()` / `format()`
for reports and UI visualization. Pass `on_probe=fn` to observe each probe as
it completes.

## What the accounting compares — and when not to use it

There are three honest baselines, all reported by `BisectResult.format()`:

| Strategy | Step executions | Checks | Memory points |
| - | - | - | - |
| Linear in-place (check after every step on one machine) | `N` | `N` | 0 |
| Prefix replay from cold (check only on final state) | `N(N+1)/2` | `N` | 0 |
| `virtax_flow.bisect` (checkpointed binary search + confirmation) | `N` (+1 confirmation step) | `≤⌈log₂(N)⌉+3` | `N+1` |

The linear row is the conceptual baseline on one machine. The `linear` engine
adds one point at step 0 plus an initial check and a fresh confirmation fork
(1 point, 3 forks) so it never mutates the caller's `from_` machine and can
detect transient failures; this small constant is what `planner.py` models.

For the 8-step demo: linear in-place is 8 steps + 8 checks with no points;
prefix replay is 36 step executions; `bisect` is 8 steps + 6 checks + 9 points
and 14 temporary branch resumes. **When the check is cheap and safe to run
after every step on the same machine, linear in-place is simpler and cheaper —
use that.** `bisect` earns its points when `check` is expensive, destructive,
or needs an isolated process/socket state (a test suite, a migration
validation, a health probe that perturbs the machine), or when the steps mutate
live state that cannot be repeated from a cold boot.

Monotonicity is an explicit precondition: once broken, later checkpoints must
stay broken. `confirm=True` re-runs the culprit step and check on a fresh fork
from the previous checkpoint, so a transient failure is reported as
`reproduced=False, confirmed=False` rather than a false cause; it does not
guarantee correctness for non-monotonic failures.

## Machine identity and external side effects

Each probe and confirmation runs on a **new forked machine** with its own
`mch_...` id, resumed from a point. The point carries memory, files, processes,
sockets and device bindings, but not the original machine's identity: a service
that calls `Hosted.WhoIs` or registers itself with an external coordinator under
its hostname/IP will see the fork's identity. Likewise, external side effects
(e.g. charging a payment, sending an email) that a step performs outside the
VM cannot be undone by removing the branch. `bisect` is therefore aimed at
state that lives inside the machine's captured state; for identity-bound or
externally side-effecting steps, use `minimize` with an idempotent check or
provide an isolation layer.

## A cost model for deciding

Let `s` be step cost, `c` check cost, and let virtax's published medians be
`C = 0.118 s` (capture), `D = 0.052 s` (disk copy) and `S = 0.087 s` (start
from point) — the sponsor's hardware, not measurements here.

- Linear in-place: `N·s + N·c`, zero points.
- `bisect`: `N·s` (checkpoint chain) + `(N+1)·C` (points) + `~2N·(D+S)`
  (warm-fork resumes and disk copies) + `(⌈log₂(N)⌉+3)·c`.

So `bisect` wins when checks are expensive or unsafe mid-workflow:

```
c · (N - ⌈log₂(N)⌉ - 3)  >  (N+1)·C + 2N·(D+S)
```

The checkpoint chain also holds `N+1` frozen point disks (and their copied
branch disks) until the run finishes, since each later probe may resume from
any checkpoint; budget for `O(N)` disk copies on the storage pool.

For `N = 8` with those medians, the point/fork overhead is about **3.3 s**, so
a check needs to cost roughly **0.9 s or more** (or be destructive/isolating)
to beat linear in-place. The 8-step demo uses a ~2 ms check, which is why this
doc and the CLI report linear in-place as the cheaper practical baseline.

## Choosing a strategy from measured costs

Rather than hard-coding one regime, `src/virtax_flow/planner.py` turns the cost
model into an executable planner:

* `CostModel.step_seconds` / `point` / `fork` / `check` are **measured on the
  target client** — nothing is hard-coded. `bisect(..., strategy="auto")` runs a
  one-step calibration (two captures — before and after step 1 — one fork,
  one step and one check, averaged and all cleaned up), or callers supply
  `costs=CostModel(...)` for heterogeneous steps.
* `expected_cost(costs, boundaries)` simulates the actual deterministic search
  for every possible culprit step under a uniform prior, counting the forward
  pass, points, forks, prefix step re-executions, checks and confirmation.
* `plan(costs)` evaluates full checkpointing, uniform checkpoint strides, and
  DP-optimized variable partitions (placing checkpoints before expensive
  steps; exhaustive for `N <= 32`), then chooses the minimum expected work.
  For `N > 32`, `plan()` evaluates a geometric ladder of strides and the
  full chain using the same exact per-culprit simulation, so planning
  stays under ~0.2 s even at 256 steps instead of growing as `O(N^3)`.

Three execution strategies share one engine (`src/virtax_flow/planned.py`,
sync and async):

| Strategy | Checkpoints | Search |
| --- | --- | --- |
| `linear` (opt-in) | step 0 only | one disposable branch, check after each step |
| `segmented` | `(0, k, 2k, …, N)` or DP boundaries | binary-search checkpoints, then binary-search within the failing segment by replaying at most `k-1` steps per probe |
| `checkpointed` | `(0, 1, …, N)` | classic full chain, no prefix replay |

The `bisect` CLI defaults to `--strategy auto`; the Python API keeps
`strategy="checkpointed"` for reproducibility with the 204-event trace and the
replay. By default, `auto` chooses between `segmented` and `checkpointed`.
Each probe runs on a fresh fork, so a destructive check can consume a pending
record without hiding it from later steps or probes. A simulated 8-step run
chose `segmented` with boundaries `[0, 4, 8]` and confirmed step 6 with six
checks and three points. Timings and boundaries vary by client and load.

For cheap, idempotent checks that cannot affect subsequent steps or checks,
pass `allow_in_place=True` to `plan`, `bisect` or `abisect` with `strategy="auto"`
to include `linear`, or force it with `strategy="linear"` (`--strategy linear`).
Reusing the branch for a destructive check can hide a failure or misidentify
the culprit. When scoring two boundaries `(0, N)` with `expected_cost`, pass
`strategy=chosen.strategy` to distinguish a single segment from a linear pass.

The cost model is
only as good as its uniform-culprit prior and its step-cost estimate (calibration
measures step 1 and assumes equal step costs unless `costs=` is supplied; if
step 1 already fails or its check is much slower than later checks, pass an
explicit `CostModel` measured on representative steps). **Side-effect caveat:**
calibration executes `steps[0]` and `check` once on a disposable branch even
when `allow_in_place=False`. Branch-local changes are discarded. If the extra
invocation is unsafe, supply `costs=CostModel(...)` to skip calibration.
Forks cannot roll back external effects such as payments or shared database
writes during calibration or the search itself.

## Storage-bounded checkpoint planning (`--max-points`)

The classic full chain holds `N+1` frozen memory points (and their copied
disks) at once, which can exhaust a real storage pool on long workflows.
`bisect(..., max_points=B)` and the CLI `--max-points B` put an explicit
**budget on live frozen points** and let `planner.py` choose the cheapest
strategy that respects it:

- `B = 1`: requires explicit `linear` or `allow_in_place=True` with `auto`.
  Default `auto` raises `ValueError` rather than reusing a branch for checks.
- `B >= 2`: uniform stride `k = ceil(N/(B-1))` (so `ceil(N/k)+1 <= B` frozen
  points), or better DP/strided boundaries that fit within `B`. Each probe
  replays at most `k-1` steps and confirmation at most `k`, while **peak
  frozen point disks stay <= B**.
- Infeasible budgets raise `ValueError` instead of silently exceeding the cap.

`BisectResult.plan["max_points"]` records the budget in JSON reports, and
`live.yml` runs the real-cluster bisect step with `--max-points 4`. This turns
the `O(N)` storage caveat into a tunable, verified invariant rather than prose.

## Provenance

Each captured point is labeled `virtax_flow.bisect.run=<name>` and
`virtax_flow.bisect.step=<index>`, so a chain is inspectable through
`Point/Get` on a real cluster. The fake control plane now preserves
`CaptureRequest.described.labels`/`tags` and emits `PointCaptured.of` and
`PointReady.of`, matching `proto/virtax/control/cluster.proto`.

## Cleanup and limits

- Branches, their copied disks, and (unless `keep_points=True`) all points are
  removed in `finally`, including on a step failure or an exception in `check`.
- With `from_` omitted, `image=` creates a temporary base machine and removes
  it afterwards.
- `keep_points=True` leaves the checkpoint chain for external inspection; the
  copied disks are the frozen disks those points hold, so they stay until the
  caller removes the points (which then releases the disks).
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
divergence). `virtax_flow.bisect` contributes a general step-level ddmin-style
workflow in the Python SDK, with exact work accounting, provenance labels,
sync/async forms and a one-command CLI, usable on arbitrary stateful steps
rather than a purpose-built replay harness.

## Non-monotonic failures: `virtax_flow.minimize`

`bisect` assumes monotonic failure. When two steps interact (step 2 and step 5
together break the check, but either alone is harmless), use
`virtax_flow.minimize(client, steps, check, from_=machine.id)` — Zeller's ddmin
over warm forks of the starting point. It re-runs smaller subsets on fresh
forks and returns a minimal failing subset of 1-based step indices, with a
probe budget (`max_probes`). See `tests/test_minimize.py` for a non-monotonic
interaction test and `python -m virtax_flow minimize examples/bisect-scenario.json --simulate` (or a cluster target with `--api`).
