# Capacity gate: N-1 warm fleet

## Supported cluster rules

The gate supports **rules 1–13 and 15** (including virtax **0.1.27**).
This is the **latest tested** compatibility boundary, not newest-release
support: upstream **0.1.30 / rules 16** exists but is unvalidated here. Rules 16
fails closed as `unsupported_version` (unknown, exit 3), even if the endpoint
answers other RPCs. See [upgrade notes](UPGRADE_NOTES.md).
Rules 10 retain their existing behavior; rules 13 uses the stricter layer-accounting
guard below. Rules **14**, absent/default
rules (`0`), and unreviewed future generations fail closed: `decision=unknown`,
exit **3**, issue `unsupported_version`, no scenarios or advice. A blank build
also fails this validation. The issue's `field` is
`build_nonblank_and_rules_1_to_13_or_15`, identifying the accepted version input;
support is an explicit allowlist, not “every version >=10”. Manifest `version: 1`
is a separate report/input schema version, not the cluster rules number.

Rules **13 and 15** report `layer_accounting="conservative_shared_layers"`.
For a worker with complete RAM/policy data and **both `memory_given=0` and
`memory_in_use=0`**, subtract one slot per distinct demanded point from its
RAM-derived slot count, clamp at zero, then cap known/possible slots at demand.
This reserves the requested point layers, not layers beneath existing machines.

**Existing-layer guard:** if either RAM counter is nonzero or absent on a
candidate worker, public inventory cannot establish that worker's existing
underlying-layer commitments. The gate adds
`existing_layer_accounting_unavailable`, sets `slots_exact=null` and
`slots_known=0`, and retains only an optimistic `slots_possible` bound. This
incompleteness vetoes an overall `fit`, even if other workers suffice. If any
warm scenario falls short even with possible slots, the result is still
`deficit` (exit 1); otherwise it is `unknown` (exit 3), not a proven fit.
Missing required RAM/policy data likewise cannot prove a fit.
Pin consistency, disk `lost`/failed/doubtful blockers, CPU/architecture checks,
the two-pass drift check and N−1 losses remain enabled.

For example, two workers each reporting 8 GiB total, 2 GiB in use and 2 GiB
given, with a pinned 2-GiB point requesting two forks, now yield `unknown`.
On either survivor, a compatible hidden state can require 2 GiB for an existing
machine, 2 GiB for its underlying layer, 2 GiB for the requested point layer,
and 4 GiB for the forks: **10 GiB on an 8-GiB worker**. Subtracting only the
requested point layer would incorrectly report two confirmed slots. Both rules
are covered by the synthetic
[hidden-layer regression](../tests/test_core_interrupt_regressions.py).

**Put-away guard:** on rules 15, a candidate worker with `put_away_room` present
(even zero) makes the report `unknown`, exit 3, with issue
`put_away_accounting_unavailable` and no scenarios/advice. Since rules 14,
upstream placement can use `memory_kept + memory_put_away + put_away_room`, but
the control API deliberately omits `memory_kept`. Using host free RAM here can
misstate both fits and deficits. The gate refuses to certify that inventory;
it does not silently drop the worker or assume zero keep. Already excluded,
dead or draining workers do not trigger this guard. Rules 1–13 are unchanged.

**Review basis (source, not live validation):** upstream v0.1.27
[`apply/place.rs`](https://github.com/boxd-sh/virtax/blob/v0.1.27/cluster/src/apply/place.rs)
(`puts_away`, `put_away_file`, `under_point`, `reckoned`) and
[`placement_point_tests.rs`](https://github.com/boxd-sh/virtax/blob/v0.1.27/cluster/src/apply/placement_point_tests.rs)
retain rules-13 shared-layer reckoning and additionally count the hidden memory
carried by points captured from hibernated machines under rules 15. The same
full-point reservation is retained, not removed for such points. The upstream
[`Member` definition](https://github.com/boxd-sh/virtax/blob/v0.1.27/cluster/proto/virtax/cluster/cluster.proto)
documents `memory_kept` as internal-only. Rules 14 remains unvalidated and is
intentionally not accepted merely because rules 15 is supported.

Rules-15 manifest and auto-discovery paths are tested through the real client
and a **synthetic** loopback control plane in
[`test_capacity_rules.py`](../tests/test_capacity_rules.py); the rules-13
accounting and incomplete-telemetry regressions also run under rules 15. This
does not establish live multi-worker placement or put-away compatibility.
Historical rules-10/13 evidence below remains pinned to its recorded builds.

## Try it offline first (synthetic, no cluster)

From the repository root, with Python 3.10+ and the package installed:

```bash
# One-time setup if needed (dependency installation may require network access):
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"

# Everything below runs offline: no API address, key, KVM or real VMs required.
python3 examples/capacity-fleet-demo.py                 # expected exit 1: deficit
python3 examples/capacity-fleet-demo.py --workers 3     # expected exit 0: fit
pytest -q tests/test_capacity_example.py
```

The [demo script](../examples/capacity-fleet-demo.py) seeds the existing fake
control plane with the exact IDs in [capacity-fleet.json](../examples/capacity-fleet.json),
then calls the **real `capacity_gate()` implementation** over a loopback gRPC
socket. It permits only the gate's four read-only RPC methods. It explicitly
sets the local endpoint and a dummy key, ignoring `VIRTAX_API` and
`VIRTAX_API_KEY`; it neither contacts nor modifies a real cluster. The fake
server is closed at command exit. Run the two commands separately if your shell
uses `set -e`: the first command's exit 1 is the intended failure demonstration.

**Synthetic inventory:** two ready 1 GiB points requesting 4 + 2 simultaneous
forks, whole copies on every worker, 512 MiB safety margin per worker. Each
worker has 6.5 GiB total RAM, zero `memory_in_use` and zero `memory_given`. Under the deliberately
selected rules-13 conservative shared-layer model, subtracting the margin and
reserving two distinct point layers leaves **4 confirmed slots per worker**.
This illustrates that model, not current cluster inventory or a hardware test.

Expected results (all generated afresh; not recorded real-cluster evidence):

| Command | Baseline warm flow | After any one worker loss | `report.decision` | `report.advice.additional_workers` | Exit |
| --- | ---: | --- | --- | ---: | ---: |
| Default (2 workers) | 6/6 | 4/6; 2 missing | `deficit` | 1 | 1 |
| `--workers 3` | 6/6 | 6/6; 0 missing | `fit` | 0 | 0 |

Stdout is a JSON **demo envelope**, not the bare CLI report:
`{"simulated": true, "exit_code": 1, "report": {...}}` (default case).
The nested report includes actual solver assignments, per-loss minimum cuts,
`issues: []`, `rules: 13`, and `layer_accounting: "conservative_shared_layers"`.
Its build is `virtax-fake-capacity-demo`; both timestamps are the fixed synthetic
fixture time `2026-01-01T00:00:00.000000Z`, not measured wall-clock times. Output is
deterministic across runs. Adding the third **simulated** worker remedies the
N−1 capacity shortage; no worker is provisioned and no VM is launched.

**Real-cluster boundary:** `capacity-gate` itself has no `--simulate` flag.
The manifest's `pnt_demo_web` and `pnt_demo_db` are intentionally synthetic
IDs backed by this demo, not usable IDs on your cluster. For a real deployment,
use discovery below to generate a manifest from existing ready points, or
replace both IDs with your own. The fake models API behavior, not actual VM
resume, copy latency, scheduling or multi-worker failover.

> **Run scope:** this page describes the **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`) and the **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`). The 28 Dec bundle has 24 JSON files including its rules-13 capacity artifacts. The detailed rules-10 walkthrough remains the earlier pinned measurement (see [README](../README.md)).

> **Historical rules-13 live measurement (28 Dec 2026; before the existing-layer guard):** two real equal-640 MiB points
> (6 forks each = demand 12, 512 MiB margin; points created for the gate and
> removed after) returned `decision=deficit`, exit 1, `issues=[]`,
> `layer_accounting="conservative_shared_layers"`. `worker-0` reported
> `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool
> **fit** (flow **12**, missing **0**), warm flow **0** (missing **12**), and
> losing `worker-0` left **12 missing** (warm and pool deficit 12). `advice`:
> `slots_needed_min {warm:12, pool:12}`,
> `max_confirmed_slots_per_worker=12`, `additional_workers=1`,
> `copy_points_for_warm` both point IDs, `warm_copy_targets` both point IDs →
> `worker-0`, `warm_copies_for_added_workers` both point IDs,
> `drain_safe_workers=[]`. The report and manifest are in
> [`evidence/cluster-2026-12-28-0125/`](../evidence/cluster-2026-12-28-0125/capacity-gate.json).

> **Measurement context:** the real-cluster numbers below come from a
> **single-node, one-worker** KVM cluster (build `8c7846ee18fee6db`, rules 10);
> the 28 Dec rules-13 run was also single-worker.
> The solver and `advice` block accept up to 128 points/workers and multi-worker
> fits/losses are covered by the exhaustive oracle and unit tests, but
> multi-worker placement/failover is **untested on real hardware**.

> **Real-cluster note (26 Dec 2026):** rules 10 was reviewed against virtax
> 0.1.21; rules 11 (0.1.22) and 12 (0.1.23) were reviewed on 27 Dec 2026.
> Rules 10 adds capture-layer reporting, 11 changes hold/record rules, and 12
> adds `Disk.lost`: a point over a disk whose worker lost its newest writes is
> blocked with issue `disk_lost` (`DiskLost`), because such a disk cannot be
> copied or start a machine. One-command discovery skips such points and an
> explicitly named one is refused with `point_disk_lost`. Discovery also skips
> failed or doubtful points (rules 5+: a disk that cannot be vouched for);
> naming one raises `point_not_ready`. The gate accepts rules 1–13 and 15
> (rules 14 and unreviewed generations still fail closed; see the policy above).
> Current rules 13 and 15 use the existing-layer guard above: the demanded-point
> reserve alone cannot establish known capacity for workers with nonzero or
> absent RAM counters. Such workers have null `slots_exact`, zero `slots_known`,
> and only an optimistic possible bound. Node inventory exposes no layer graph;
> live `memory_given` counts machine RAM rather than all underlying shared layers.
> Saved evidence below is historical, not output regenerated under this guard.
> On the earlier real
> cluster with two equal-640 MiB points and 6 requested forks (3 + 3), the
> one-command discovery flow generated the manifest and the gate returned
> `decision=deficit` (exit 1, `issues=[]`): the single worker `worker-0`
> reported 6 exact slots, so the baseline pool and warm both fit 6/6 after
> both points were pinned/copied to `worker-0` (`whole_on=["worker-0"]`,
> `issues=[]`); the `worker-0` loss scenario still has 6 missing. `advice`
> recommends 1 additional worker (6 confirmed slots), with
> `copy_points_for_warm=[]` and `drain_safe_workers=[]`. The
> manifest and report are in
> [`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/capacity-gate.json).

Can the cluster place **all requested additional forks at once**, using whole
local copies, both now and if any one candidate worker disappears before launch?
The gate finds a fresh placement for each scenario. It reserves nothing, starts
no forks and never relocates existing machines.

## Run the gate on a real cluster

[Configure the SDK](RUNNING_ON_A_CLUSTER.md). The fastest path is one command
with no hand-written manifest: pass `--forks` and let the gate list ready
points (read-only `Point.List`), pick the largest group sharing one positive
memory size and run the proof. Add `--write-manifest` to save the generated
manifest for a later audit:

```bash
python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 \
  --safety-margin-bytes 536870912 --write-manifest capacity-manifest.json
```

Use `--points pnt_a,pnt_b` (or repeat `--points`) to choose points explicitly;
all must be ready, usable and share one memory size. With no `--points`, the
largest ready usable same-memory group wins (ties: smaller memory, then sorted
point id); the chosen points are sorted by id so the manifest is deterministic.
Discovery never mutates the cluster. Points with `failed` or `doubtful` set are
treated as not ready (`point_not_ready` when named); under rules 12 a point over
a `lost` disk is skipped and naming it raises `point_disk_lost`.

Add `--apply-warm-copies` to the discovery command to apply
`advice["warm_copy_targets"]`, wait for the copies, and re-evaluate once in the
same run (it never adds workers; if capacity is still short the final report
keeps the remaining advice). Entries with an empty target list (no confirmed
compatible worker) are skipped instead of failing the run; call
`apply_warm_copies` directly only with non-empty lists. If a pin is still
waiting when the wait timeout expires, the run keeps the pre-apply report
without re-evaluating; inspect the pending pin and re-run once it completes. You can still supply a manifest file, for example the
[example manifest](../examples/capacity-fleet.json) after replacing its
synthetic demo IDs with your own real point IDs (four forks of one point, two
of another, 512 MiB margin). The unchanged file is runnable only through the
offline demo above, which supplies those synthetic points:

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"
```

Optional `--timeout` sets a finite positive deadline in seconds **per RPC**
(default 5). Read the JSON `decision` on stdout or use the exit code:

| Exit | Decision | Meaning |
| ---: | --- | --- |
| 0 | `fit` | Every warm scenario has a confirmed placement and candidate capacity data is complete. |
| 1 | `deficit` | At least one warm scenario falls short even under optimistic assumptions. |
| 2 | `invalid` | Bad invocation, manifest, attestation reference or mixed point memory sizes. |
| 3 | `unknown` | Evidence is insufficient, inventory changed, or collection failed. |

## Manifest v1

Use a UTF-8 JSON object up to 1 MiB. Unknown fields and duplicate keys are
errors. Numbers must be integers, with no floats, strings or booleans substituted.

- `version`: required, `1`.
- `points`: 1–128 entries with exactly `point` (unique `pnt_` ID with a
  nonempty suffix) and `forks` (positive integer). Total demand cannot exceed
  2³¹−1. Use points with the same positive current `shape.memory`; CPU counts
  may differ. IDs and worker names are case-sensitive, without whitespace or
  control characters.
- `safety_margin_bytes`: optional integer from 0 to 2⁶⁴−1, default 0. Deducted
  once per worker, not per fork.
- `arm_compatible`: optional array, default `[]`. Each entry has exactly
  `point` (in this manifest), `worker` (inventory name) and `evidence` (nonblank
  reference). Each pair must be unique. This is your attestation that the ARM
  CPU model can resume that point. The gate does not verify the reference or
  print it in the report.

## What counts as capacity

**Read-only allowlist:** each of two passes calls `Cluster.Version`,
`Cluster.Nodes`, `Point.Get` for each requested point, then `Disk.Get` once per
distinct referenced disk. Discovery mode (`--forks` without a manifest) adds
one read-only `Point.List` call before the two passes. No writes, retries or
leader fallback. The gate
compares normalized inputs; drift, structural inventory errors, unsupported rules,
more than 128 workers or more than 512 distinct disks yield `unknown`.
Matching typed missing-resource responses in both passes block the affected
point instead. Its demand stays in the calculation.

- **Resources:** points and all named disks must be ready, neither failed nor
  doubtful. Disks must also be frozen and not waiting. The point needs a boot
  mapping and a mapping for each block device.
- **Workers:** confirmed matches require serving, alive, included workers.
  Draining, drained, dead and excluded workers are out. Uncertain statuses
  (including absent placement) count only toward possible matches. Every
  worker not ruled out by status gets a loss scenario, even an unused spare.
  Ingress and control nodes contribute no slots.
- **Hardware:** CPU count must suffice per fork; the gate does not sum vCPUs.
  Architectures must match (default x86-64). ARM64 needs a compatible interrupt
  controller (default GICv3); GICv2 permits at most eight CPUs including the
  declared maximum. Without pair-specific attestation, an otherwise compatible
  ARM match is only possible. Attestation cannot override a mismatch.
- **RAM:** start with `memory_total - memory_in_use`. For a finite positive
  overcommit multiplier, take the smaller of that and
  `floor(memory_total × times) - memory_given`. Explicit `disabled=true` uses
  only the physical bound. Subtract the margin, clamp at zero and divide by
  full point RAM, rounding down to whole slots. Missing required RAM or policy
  data gives zero known slots; possible slots retain available upper bounds.
   Under rules 13 and 15, reserve one slot per distinct demanded point (`P`)
   from the RAM-derived slot count and cap at demand (clamped at zero).
   This can establish known slots only with complete RAM/policy data and both
   existing RAM counters equal to zero. If `memory_given` or `memory_in_use`
   is nonzero or absent, additionally set `slots_exact=null`, `slots_known=0`
   and issue `existing_layer_accounting_unavailable`; retain the computed
   possible bound, never a positive known bound. Subtracting `P` alone does
   **not** account for layers beneath existing machines. The report records
   `layer_accounting="conservative_shared_layers"` (null under older rules).
   A sufficient possible flow with insufficient evidence gives `unknown`;
   an insufficient possible flow still gives `deficit`. Rules-15
  candidate put-away workers instead fail closed as documented above.
- **Locality:** under rules 9, warm placement requires the worker in the
  point's `pinned.on`. Targets, requested counts and disk pins do not qualify.
  A consistent partial pin confirms just the workers already in `on`, even
  while waiting. `workers` must equal the number of distinct `to` targets, or
  all same-architecture workers (including excluded workers) if `to` is empty.
  A count mismatch, duplicate or unknown name in either list, or an `on` worker
  outside those targets raises `pin_inconsistent`. For that point only,
  `whole_on` still lists distinct `on` workers found in inventory, but they
  contribute **only possible** warm matches. The scenario is `unknown` if
  possible placement succeeds and `deficit` otherwise.
  Rules below 9 cannot confirm pins, so only the possible warm graph can use pool
  matches. The **pool** comparison ignores locality. A pool fit never passes
  the warm gate.

## Read the proof

The solver uses integral maximum flow: each point supplies its requested forks,
eligible pairs connect points to workers, and each worker shares one slot budget
across all points. This catches shortages that separate per-point checks miss.
For a short flow, the minimum cut identifies a group of points whose combined
`required` forks exceed the `available` slots on their eligible workers.

Each scenario solves both warm and pool placement twice. **Known** uses only
confirmed matches and capacity. **Possible** includes uncertain matches and
optimistic capacity. Full known flow proves fit; a cut in the possible graph
proves deficit. Anything between is unknown. Across scenarios, deficit takes
precedence over unknown, then fit. **Use `decision`, not `warm_status`:**
missing CPU or required RAM/policy data, or unavailable existing-layer accounting
on rules 13/15, on any candidate vetoes a warm fit
(`unknown`), even if other workers suffice. A proven deficit still stands.

The JSON v1 report has these fields (`?` means nullable; byte values are
decimal strings, counts are integers):

```text
report   = {version, decision, started_at?, finished_at?, build?, rules?,
            memory_bytes?, safety_margin_bytes?, demand?, warm_status?, pool_status?,
            layer_accounting?,
            points:[{point,forks,whole_on}], workers:[{worker,candidate,slots_exact?,slots_known,slots_possible}],
            issues:[{code,point?,disk?,worker?,field?}], scenarios:[scenario], advice:advice|null}
scenario = {lost?, warm:result, pool:result}
result   = {status, missing_min, missing_max, known:proof, possible:proof}
proof    = {flow, assignment:[{point,worker,forks}], cut:cut|null}
cut      = {points, workers, required, available, cut_capacity, deficit}
advice   = {slots_needed_min:{warm,pool}, max_confirmed_slots_per_worker:count|null,
            additional_workers:count|null, copy_points_for_warm:[point],
            warm_copy_targets:{point:[worker]}, warm_copies_for_added_workers:[point],
            drain_safe_workers:[worker]}
```

`lost: null` is the baseline, followed by each candidate name in sorted order.
`missing_min` is demand minus possible flow; `missing_max` is demand minus known
flow. A full flow has `cut: null`. For invalid input or a global collection
failure, inspect `issues` instead of the empty `scenarios` array.

## Act on the result

`advice` turns the proof into compact, model-relative next steps for the
current snapshot. It is advisory only: the gate still reserves nothing, starts
no forks and never relocates existing machines.

- **`slots_needed_min`** — the worst proven minimum slot shortfall across the
  baseline and every candidate-worker loss scenario (`0` when all fit).
- **`max_confirmed_slots_per_worker`** — the largest confirmed slot count a
  candidate worker can contribute to this request (capped at total demand), or
  `null` when no worker has confirmed capacity.
- **`additional_workers`** — minimum number of workers to add so one candidate
  worker can be lost without a deficit. This estimate assumes each added worker
  contributes `max_confirmed_slots_per_worker`, is eligible for every requested
  point, and holds whole copies for warm placement. `0` means the current
  confirmed pool already survives one loss; `null` means the estimate cannot be
  made (no confirmed slot count or more than 128 would be needed).
- **`copy_points_for_warm` / `warm_copy_targets`** — for a baseline warm
  deficit, the cut points lacking whole-copy coverage and the confirmed
  compatible workers to copy each point to. Copying alone leaves pool capacity
  unchanged, so `additional_workers` may still be non-zero.
- **`warm_copies_for_added_workers`** — when `additional_workers > 0`, every
  requested point ID whose whole copy should exist on each added worker so warm
  placement survives a loss under the same assumptions; empty when no workers
  are recommended (or the estimate is unavailable).

Points blocked by an issue (`point_failed`, `point_doubtful`, `disk_lost`, …)
cannot be copied or started from and no added worker rescues them: their
blocker is reported in `issues` and their demand still counts in
`slots_needed_min`, but they are excluded from `copy_points_for_warm`,
`warm_copy_targets`, `warm_copies_for_added_workers` and the
`additional_workers` sizing total.
- **`drain_safe_workers`** — candidate workers whose loss scenario still fits
  both warm and pool placement; under this model they can be drained, removed
  or returned to a spare pool without creating a deficit.

Reading the warm fields together: `points[*].whole_on` lists the workers that
already hold a whole copy for each point; `copy_points_for_warm` and
`warm_copy_targets` list only the **remaining baseline gaps** (so `{}` means the
baseline warm scenario is already covered, not that copies are unnecessary);
and `warm_copies_for_added_workers` lists the points to copy onto every newly
added worker when `additional_workers > 0`.

`advice` is `null` for invalid reports and when collection yields no scenarios.
The current CLI emits it on every evaluated report, and the saved 26 Dec
real-cluster `capacity-gate.json` includes its real `advice` block.

### Worked examples (model-checked)

These examples are verified by `tests/test_capacity_advice.py` and the exhaustive
oracle; they use synthetic inventories, not extra hardware.

| Inventory | Demand | Decision | `advice` |
| --- | ---: | --- | --- |
| 1 worker × 4 slots, points with `whole_on=[]` | 6 forks (2 + 4) | `deficit` (pool 4/6, warm 0/6) | `slots_needed_min {warm:6, pool:6}`, `max_confirmed_slots_per_worker 4`, `additional_workers 2`, both points in `copy_points_for_warm` with target `["worker-0"]`, `drain_safe_workers []` |
| 2 workers × 4 slots, whole copies on both | 5 forks | `deficit` (losing either worker leaves 4 slots) | `slots_needed_min {warm:1, pool:1}`, `additional_workers 1`, `drain_safe_workers []` |
| 3 workers × 4 slots, whole copies on all three | 5 forks | `fit` | `slots_needed_min {warm:0, pool:0}`, `additional_workers 0`, `drain_safe_workers ["x","y","z"]` |

For the real 26 Dec snapshot (`capacity-gate.json`: one `worker-0` with 6 slots,
two 640 MiB points, demand 6, both pinned/copied on `worker-0` so
`whole_on=["worker-0"]`) the report's own `advice` block is:
`slots_needed_min {warm: 6, pool: 6}` (baseline pool and warm are both 6/6 fit;
the worst case is losing the only worker), `max_confirmed_slots_per_worker: 6`,
`additional_workers: 1`, `copy_points_for_warm: []`,
`warm_copy_targets: {}`, `warm_copies_for_added_workers` = both point IDs, and
`drain_safe_workers: []`.

To apply the warm-copy remedy: copy each listed point to the target workers and
include those workers in the point's `pinned.on` so rules 9+ confirm
`whole_on`. The helper below performs the pin/copy call for every entry in
`advice["warm_copy_targets"]` and waits for each pin fetch to finish (it does not
add workers or change the manifest):

```python
from virtax_flow import connect
from virtax_flow.capacity import apply_warm_copies

with connect() as client:
    result = apply_warm_copies(client, report["advice"]["warm_copy_targets"])
    assert result["complete"], result["pending"]
```

Entries with an empty worker list mean no confirmed compatible worker; filter
them out before calling the helper (the built-in `--apply-warm-copies` flow
does this automatically). Worker lists must be non-empty, duplicate-free lists
of strings; a bare string such as `"worker-0"` is rejected. `timeout` and `poll`
must be finite positive numbers.

With a manifest file only `--api` and `--timeout` apply; discovery-only flags
(`--forks`, `--points`, `--safety-margin-bytes`, `--write-manifest`,
`--apply-warm-copies`) are rejected as `invalid_invocation` rather than ignored.

Then add the recommended workers (each matching the confirmed slot count; once
they exist, call `apply_warm_copies(client, {point: new_workers for point in
advice["warm_copies_for_added_workers"]})` to copy/pin the listed points onto
them) or lower `safety_margin_bytes` if the real cluster has free RAM to recover
pool slots. Re-run
`python -m virtax_flow capacity-gate --api … --forks N --write-manifest …` to
verify the new inventory. Expect `fit` and non-empty `drain_safe_workers` only
when known capacity and all other evidence suffice; adding workers or copying
points does not resolve unavailable existing-layer accounting. The
gate itself never adds workers or changes pins automatically.

### Pairing the advice with Fleet Cut

The capacity gate is read-only; Fleet Cut is the runtime barrier that uses the
guest service's quiesce/resume hooks (see [FLEET_CUT.md](FLEET_CUT.md)). Use the
gate first to decide whether the fleet can place all forks and survive one
worker loss: if `advice.additional_workers > 0` or `copy_points_for_warm` is
non-empty, add the recommended workers and call `apply_warm_copies` (or pin the
points) and re-evaluate. If existing-layer accounting remains unavailable,
inspect the `unknown` result rather than treating sufficient possible slots as
approval. Once the gate reports `fit`, configure Fleet Cut on the machines
that host those points; the gate never writes guest-service configuration or
adds workers itself.

## Evidence and limits

The local capacity tests cover [parsing, collection, eligibility and rules-13
conservative accounting](../tests/test_capacity_gate.py) with stubs and a
socket fake, [pin consistency](../tests/test_capacity_pins.py), and an
[independent exhaustive placement oracle](../tests/test_capacity_flow.py)
for small graphs, worker losses, assignments, cuts and uncertainty bounds.

Warm deficit means insufficient pinned coverage under this model. Cached copies
or pool reads may still allow launches. Pool fit assesses compute capacity only.
Two equal reads are not an atomic snapshot. A fit does not guarantee scheduler
choice, pool survival, launch latency or successful resume. The historical
[rules-13 cluster run](../evidence/cluster-2026-12-28-0125/capacity-gate.json),
recorded before the existing-layer guard,
used two equal-640 MiB points (demand 12) and reported a conservative deficit:
12 known/possible slots, baseline pool fit (flow 12, missing 0), warm flow 0
(missing 12), losing `worker-0` leaves 12 missing (warm and pool deficit 12),
and `advice` recommends 1 additional 12-slot worker with both points copied to
`worker-0` (no drain-safe workers).
Live `memory_given` increments one `shape.memory` per live machine regardless
of shared point layers; the historical report's positive slot counts must not
be treated as current proof of layer-inclusive capacity. Current rules 13/15
instead discard positive known bounds for workers whose existing layers cannot
be accounted for, as described above. The
[rules-10 cluster run](../evidence/cluster-2026-12-26/capacity-gate.json)
found baseline pool and warm both fit 6/6 (both points pinned/copied to
`worker-0`), but its loss scenario is missing 6 because there is only one
worker; `advice` recommends 1 additional 6-slot worker and no remaining warm
copies.
The solver and advice logic are not limited to one worker: a manifest may name
up to 128 points, collection accepts up to 128 workers, and the exhaustive
oracle tests cover multi-worker fits and worker-loss certificates (a property
test also verifies that adding `additional_workers` turns deficit cases to
fit); on 26 December only a single-worker cluster was available, so the
real-cluster run exercises deficit detection rather than a positive
multi-worker fit. Multi-worker placement and failover remain untested on real
hardware. See the [architecture](ARCHITECTURE.md) for deployment boundaries.
