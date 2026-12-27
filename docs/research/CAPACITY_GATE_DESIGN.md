# N−1 warm-fleet capacity gate

Proposed v1 contract for [production gap #1](PRODUCTION_GAPS.md). A release passes only if the entire requested mix of **additional, simultaneous** forks has a whole-pin placement now and after the loss of each candidate worker. The placement may differ in every scenario. Solve again allowing pool reads to distinguish a locality shortfall from a placement shortfall. Pool success never turns the warm gate green.

This is a feasibility proof for the reported state and an explicit full-RAM budget. It reserves nothing, starts nothing, and does not relocate existing machines. It does not predict scheduler choices, page sharing, launch latency, network/device availability, storage headroom, pool survival or whether a VM will resume. In particular, a loss is simulated **before** launching this batch. Keeping surviving forks fixed after a loss would be a different problem.

## Interface and validation

`virtax-flow capacity-gate fleet.json [--api ENDPOINT] [--timeout 5]` (also `python -m virtax_flow`). Timeout is finite positive seconds per unary call. Use the client's normal endpoint, CA and API-key resolution; require an actual endpoint, never silently substitute a fake. Emit one JSON document on stdout. Example input:

```json
{
  "version": 1,
  "safety_margin_bytes": 536870912,
  "points": [
    {"point": "pnt_a", "forks": 3},
    {"point": "pnt_b", "forks": 3}
  ],
  "arm_compatible": []
}
```

Strict UTF-8 JSON object, closed keys at every level. Reject duplicate JSON keys, non-finite constants, nulls, type coercion, booleans as integers, floats and unknown versions. Required: integer `version=1`, nonempty array `points` of objects with exactly `point` (validated by `ids.point`) and `forks` (1…2³¹−1 integer). Reject repeated point IDs, even with identical counts. IDs and worker names are case-sensitive, nonempty strings without whitespace or control characters; no trimming or alias resolution. Reject unpaired surrogates. Optional:

- `safety_margin_bytes`: integer 0…2⁶⁴−1, default 0, deducted **once per worker**. All memory fields are bytes.
- `arm_compatible`: default `[]`; each entry has exactly `point`, `worker`, `evidence` (nonblank reference string, e.g. `inventory-2026-12-25/host-17`). Unique pairs only. Point must be in the manifest. This is an operator attestation that this particular worker's processor model can resume this particular ARM point, not an architecture override. Reject non-ARM or nonexistent worker references after a stable read. Ignore attestations on excluded workers. Never print evidence contents. Without evidence a matching ARM pair is uncertain, not a confirmed match.

Reject malformed input before connecting wherever possible. Bound v1 work: 1 MiB manifest, 128 points, 512 distinct fetched disks, 128 worker records, 2³¹−1 total forks. Exceeding input limits is invalid; exceeding inventory limits is unknown, never truncate. Use integer capacities, never allocate an object per fork. All points must have the same positive current `shape.memory` M; reject mixed positive sizes as `mixed_memory` even if groups fit separately. Different CPU counts and architectures are allowed. Separate flows per size would double-spend shared RAM; byte flows could split a VM.

## Read boundary and snapshot

Use a dedicated synchronous `Client(..., timeout=..., retry=Retry.off(), follow_leader=False)` in a context manager (`client.py`, `config.py`). No automatic `Leadership` fallback. Expose only four methods to the collector. These are the complete wire allowlist; each name has a leading slash:

| gRPC path | Existing call | Response used |
|---|---|---|
| `/virtax.control.cluster.Cluster/Version` | `client.cluster.version()` | `VersionAnswer`: build, rules, differing, optional `raise` |
| `/virtax.control.cluster.Cluster/Nodes` | `client.cluster.nodes()` | `NodesAnswer.members`; controls and leader are not placement capacity |
| `/virtax.control.point.Point/Get` | `client.point.get(id).raw` | `machine.Point` via `GetRequest(point=id)` |
| `/virtax.control.disk.Disk/Get` | `client.disk.get(id).raw` | `machine.Disk` via `GetRequest(disk=id)` |

`proto/virtax/control/cluster.proto` defines both Nodes and Node; there is no `control/nodes.proto`. `NodeAnswer.node` selects control/member, but individual Node calls are unnecessary. `cluster/cluster.proto` defines `Member.node` as **Learner**, not the separate `Node` oneof. `Overcommit`, `Pin` and `PinnedSaid` live in imported `cluster/changes.proto`. `Pin.thing` selects disk/point, `pinned` and `to` describe intent; internal changes and layer reports are not control reads. `control/{point,disk}.proto` Pin requests call their targets `on`; do not confuse these with observed `machine.Pinned.on`.

1. Record UTC `started_at`. Read Version, Nodes, every Point/Get in sorted ID order, then Disk/Get once per distinct valid `Point.disks[].disk` in sorted order, including additional blocks. Repeat the whole pass independently; record `finished_at`. Sort and freeze values immediately, not references to mutable protobufs. Do not call Ready, List, Totals, Pool, Events, Pin, Copy, Create, Drain or any repair helper.
2. Compare canonical input projections across passes: version/build/rules/differing and raise state (including blockers and due), identities, member build/status, all consumed capacity values with presence and oneof cases, capabilities, point shape/most/block names, disk mapping, requirements, pin sets/count/waiting presence, resource flags, disk architecture, and matching typed absence. Sort repeated unordered fields; preserve duplicates for validation. Ignore unrelated labels, guest state and ordering. Any observed change invalidates the run (`snapshot_drift`, unknown, no assignments). This includes a one-byte change even if slots round identically. Two equal reads cannot rule out stale data or intervening changes; there is no transactional snapshot or per-counter freshness guarantee. No infinite resampling.
3. Matching typed `no-such-point` / `no-such-disk` from the corresponding Get in both passes is a known blocker. Other `VirtaxError`s, authentication, timeouts, decode failures, wrong response IDs, unidentifiable or duplicate workers, unusable version information and incomplete reads give global unknown. Never replace an RPC error with an empty list. A new enum can cause `Disk.from_proto` to raise during conversion; fail closed or use a narrow raw Get adapter with the same deadlines/auth. Do not parse exception prose.
4. `Point.from_proto` collapses duplicate names into a dict; inspect `.raw.disks` first. Require one `boot`, unique nonblank names, valid `ids.disk` references, and a named mapping for each `shape.devices` block (compare names, not source vs frozen IDs). Allow extra named entries; some shapes omit devices. Reject duplicate block names or unrecognized device cases as malformed inventory (unknown). Deduplicate disk reads across references, not fork demand. Validate every referenced disk for every dependent point. Never infer boot from list position.
5. A point must be ready, with neither optional `failed` nor `doubtful` present. Every named disk must be ready and frozen, without `failed`, `doubtful` or `waiting`. Test presence, including present-empty reasons. Missing required boot/block mapping, missing resources, failed, doubtful, pending or unfrozen resources are **blocked now**: keep demand, omit all edges for that point in both graphs and report the specific blocker. A present but malformed ID, ambiguous mapping, missing shape, zero memory/CPU on an otherwise usable point, or contradictory metadata is global unknown. If all points are blocked and no size is available, set M null and solve with no edges and zero usable slots. A missing disk architecture is valid; explicit boot architecture conflicting with point needs is inconsistent (unknown). Do not infer machine architecture from data disks.

Never serialize raw answers, `Point.inside`, commands, labels, addresses, free-form failure text, exception strings, credentials or API metadata. Project only the fields below. The SDK's `.ready` methods wait and `.pin` methods write; neither belongs here.

## Build two nested eligibility graphs

Classify each condition as yes, no or uncertain. A definite no dominates uncertainty. The **known** graph requires all yes; the **possible** graph permits uncertainty but never a no. Track stable reason codes per worker and pair. Compute one baseline worker list and reuse it for both modes and bounds.

- Inspect `member.node.WhichOneof("kind")`. Ignore ingress and `NodesAnswer.controls`; key workers by `member.node.worker.name`, never `at`. An unset kind is malformed. Require `MEMBERSHIP_SERVING`, `HEALTH_ALIVE`, `PLACEMENT_INCLUDED`. Draining, drained, dead or explicitly excluded means no. Membership and health are nonoptional with zero meaning serving/alive. `placement` is optional: absent is uncertain pending server confirmation, not implicit inclusion. Unknown enum numbers are uncertain, not zero. Candidate loss set = every worker not definitely rejected by those status checks, including uncertain, unpinned, unused and zero-slot workers. Extra irrelevant losses are harmless and make coverage auditable. Never lose ingress/control. Empty candidate set still requires baseline.
- Require present `member.cpus >= point.shape.cpus` **per fork**, not a sum of vCPUs across jobs. Present zero cannot host a positive shape; absent is uncertain. No utilization, growth or CPU reservation inferred from `shape.most`.
- From `machine/model.proto` Needs/Has and `machine/machine.proto` enums: absent `point.needs` or `member.has` means x86-64, as does architecture zero. Require equality. x86 needs no interrupt controller; contradictory x86 controller metadata is uncertain. For ARM64 absent `needs.interrupt_controller` means GICv3; empty `has.interrupt_controllers` means **only** GICv3. Otherwise use explicit set membership, not ordinal comparison. GICv2 cannot exceed 8 CPUs at start or declared `shape.most.cpus`. A known mismatch is no. Unknown architecture/controller values cannot establish a match. Require the pair-specific ARM attestation in addition to these checks. Neither Needs nor Has identifies a CPU model. Rules before 8 imply x86 only; conflicting ARM metadata is unknown.
- **Pool** uses the preceding edges without pin restrictions. **Warm** additionally requires membership in the point's whole-copy set `point.pinned.on`. Under rules ≥9 an absent `pinned` or empty `on` gives no confirmed or possible pin edges. `to`, `workers` and `waiting` are diagnostics only. A partial pin admits each actual `on` worker even if waiting; never expand empty `to` into achieved coverage. Use sets, never multiply capacity by duplicate names; warn on duplicates, orphan names or count/target inconsistencies. Ignore names outside inventory. Disk pins cannot substitute for a point pin; do not intersect independently requested disk pins with the point set. Under rules <9, pin reporting is unsupported: use no known warm edges and all otherwise possible pool edges as the warm upper bound; report `pin_reporting_unsupported`. Never infer local copies from old responses. Rules 9 is from `changes.proto`, not the fake's default Version. Report differing builds and pending raises as diagnostics; use agreed `rules`, not proposed `raise.to`. Treat an unvalidated newer rules generation (>12 in v1) as global unknown until reviewed. Rules 10 was reviewed against virtax 0.1.21: it adds capture-layer reporting (`ReadyDisk.layer`, `HeldCapture`, `TakenDisk.top`, frozen-layer `holds_nothing`) and leaves the capacity, pin and placement inputs used here unchanged. Rules 11 (0.1.22) changes hold and record rules; rules 12 (0.1.23) adds `Disk.lost` (a disk whose worker lost its newest writes), so a point over such a disk is blocked with `disk_lost` and supplies no slots. Both were reviewed on 27 Dec 2026.

## Capacity bounds

Use protobuf `HasField` on optional values and `member.overcommit.WhichOneof("most")`. For an eligible worker let T = `memory_total`, U = `memory_in_use`, G = `memory_given`, S = margin, D = total demand. The exact full-RAM model is:

```text
physical = T - U
commit   = floor(T * times) - G            # only for times
budget   = max(0, min(physical, commit) - S)
slots    = budget // M
```

Only an explicitly selected `disabled=true` removes the commit bound (physical still applies; G then unnecessary). For finite positive `times`, use its exact wire double `as_integer_ratio()` → `(n,d)` and `T*n // d` with Python integers. No floating-point multiplication, decimal rounding, unsigned wrap, reclaimable/put-away credits, page-sharing discount, aggregate Totals or pool bytes. U or G beyond its bound exhausts that bound. Present zero use/given is valid. Treat zero total as suspect telemetry, not an available worker.

Unknown T, U, required G, missing/empty overcommit, `disabled=false`, or nonpositive/nonfinite multiplier: known slots 0, **not a claim of zero capacity**. Possible slots use every known upper bound: if T unavailable use D; otherwise use T−(U if present else 0) and, for valid times, `T*n // d − (G if present else 0)`, omitting the commit bound only for the optimistic calculation when policy is unknown. Apply S and clamp as above. Cap both graph capacities at D (retain uncapped exact slots in diagnostics). Missing CPU affects edges, not RAM. Track `capacity_incomplete` for missing CPU or required RAM/policy data on any status candidate. As a strict CI completeness rule, this vetoes a green gate even if other workers alone suffice; expose the independent flow result. Excluded/dead/nonworkers do not trigger it. A proved shortfall even with optimistic data remains a deficit.

## Solver, certificate and decision

Run baseline (`lost=null`) then one independent scenario for each candidate in sorted name order. Delete that worker and all its incident edges in **both** bounds and modes. Preserve all demand and other workers' counters. No repinning or spending failed workers' memory. Never stop at the first failure.

For each of four graphs per scenario build a fresh integral residual network:

```text
source -> point p         capacity forks[p]
point p -> worker w       capacity D+1 if eligible in this graph
worker w -> sink          capacity slots[w] in this bound
```

Use deterministic Dinic: assign source, sorted point IDs, sorted worker names, sink distinct integer IDs; insert the three edge groups in order, middle edges sorted by `(point,worker)`, append reverse edges immediately. FIFO BFS, blocking-flow DFS in insertion order with current-edge cursors and reverse residual updates. Complexity per graph O(V²E) worst case, O(V+E) working memory. Never use greedy first-fit: a flexible point may have to move for a constrained one. Integrality yields whole forks; one sink edge per worker prevents double spending. Report positive net middle-edge flows as `(point,worker,forks)` even on partial results. Only known assignments are confirmed; optimistic ones are hypothetical.

If flow F < D, traverse all positive residual edges from source, including reverse edges. Let A and B be reachable points and workers. The trivial source cut costs D, so no D+1 edge crosses a minimum cut. Thus B is exactly the surviving neighborhood of A (including zero-slot neighbors). Emit:

```text
required = sum(forks[p] for p in A)
available = sum(slots[w] for w in B)
cut_capacity = D - required + available = F
deficit = required - available = D - F > 0
```

This is a joint bottleneck, not proof that any particular unmatched job must lose. Empty B is valid. A cut in the known graph alone explains lack of proof; only a possible-graph cut proves impossibility. Example: A and B each need 3 and are whole on W and C (4 slots each); X has 4 slots but neither pin. After losing C each point fits individually, yet `{A,B}` needs 6 on `{W}` with 4. Warm deficit 2; pool can place 4 on W and 2 on X. Adding two arbitrary slots outside that neighborhood cannot repair warm coverage.

For each mode/scenario let L and H be known and possible max flow. Assert `0 ≤ L ≤ H ≤ D`. Fit if L=D, deficit if H<D, unknown otherwise. Missing forks range `[D-H,D-L]`. Summarize each mode over baseline and all losses: any deficit wins, otherwise any unknown wins, otherwise fit. Top-level decision uses the warm summary with the completeness veto above. Global collection or drift errors invalidate all scenarios, rather than mixing a stale proof with fresh data.

| Exit | `decision` | Meaning |
|---:|---|---|
| 0 | `fit` | complete telemetry and every warm scenario proved |
| 1 | `deficit` | at least one warm scenario impossible even optimistically, including hard resource blockers |
| 2 | `invalid` | bad invocation, manifest, evidence reference or unsupported mixed sizes |
| 3 | `unknown` | insufficient evidence, incomplete capacity, drift or operational failure |

## JSON v1

Always include these fields. `?` means nullable, arrays may be empty. Use integers for counts and decimal strings for byte quantities (uint64-safe). IDs below are strings. `status` is the flow verdict before the completeness veto.

```text
report = {version:1, decision, started_at?, finished_at?, build?, rules?,
          memory_bytes?, safety_margin_bytes?, demand?, warm_status?, pool_status?,
          points:[{point,forks,whole_on:[worker]}],
          workers:[{worker,candidate,slots_exact?,slots_known,slots_possible}],
          issues:[{code,point?,disk?,worker?,field?}], scenarios:[scenario]}
scenario = {lost?, warm:result, pool:result}
result = {status, missing_min, missing_max, known:proof, possible:proof}
proof = {flow, assignment:[{point,worker,forks}], cut:cut|null}
cut = {points:[point], workers:[worker], required, available, cut_capacity, deficit}
```

`slots_exact` null for uncertain RAM; when M is unavailable use null exact and zero graph slots. Cut null iff full. On global unknown or invalid return null mode summaries, empty inventory/scenarios, null unavailable scalars and a diagnostic. Use stable snake_case codes (e.g. `disk_doubtful`, `not_whole`, `cpu_too_small`, `arch_mismatch`, `gic_mismatch`, `arm_model_unverified`, `placement_absent`, `capacity_incomplete`, `rpc_unavailable`, `snapshot_drift`); include subject IDs and field paths where applicable. Record exclusions and unknowns even if other edges suffice. Avoid listing every absent pin edge: `whole_on` already supplies that matrix. Emit `arm_attested` for used evidence pairs.

Canonical UTF-8 JSON, `sort_keys=True`, `separators=(",",":")`, `ensure_ascii=False`, `allow_nan=False`, one trailing LF. Sort IDs by Unicode code point, assignments by point then worker, issues unique by `(code,point,disk,worker,field)` with null first. Baseline first. UTC RFC3339 timestamps with six fractional digits and `Z`, injectable clock; null before collection. Same normalized input and clock ⇒ identical bytes; across live reads compare excluding timestamps. Catch CLI parsing errors for this command to preserve the JSON error contract; help stays conventional. No tracebacks on stdout.

## Implementation boundaries and fake

- Add `src/virtax_flow/capacity.py` for typed immutable projections, manifest parsing, collector, eligibility, aggregation and report rendering; `_capacity_flow.py` for a pure integer solver returning flow, assignments and residual reachability. Keep `evaluate(manifest, snapshot)` free of RPCs, clocks and CLI concerns. Register the command and exit mapping in `__main__.py` (`main` already backs the console script). Existing `client.py`, `models.py`, proto files and generated stubs suffice. No scheduler, new server RPC or graph dependency required.
- `testing/fake.py` `Control` currently seeds two serving/alive workers without placement, CPUs, RAM, overcommit or Has, plus ingress. Nodes also returns a control. Version hardcodes rules 8. Drain goes directly to drained; Include/Exclude set placement. Totals/Pool are synthetic. Capture reuses and freezes source disk IDs, does not provide realistic Needs or pin progress, and removal can unfreeze those IDs. Point and Disk Pin/Unpin just copy their object. Never establish test coverage by invoking them.
- Add an opt-in test fixture `Control.seed_capacity(*, version, members, points, disks)` before serving requests. Under `_lock`, deep-copy real `control.cluster.VersionAnswer`, `cluster.Member` with `Learner(worker=Worker(...))`, `machine.Point` and `machine.Disk` messages via `CopyFrom`. Replace the inventory, key by worker/ingress name and resource ID, reject duplicate keys, preserve field absence/zero and oneofs. Version must return the seeded copy. Seed explicit included placement, counters, `changes_pb2.Overcommit`, capabilities, point `Pinned(on,to,workers,waiting)` and distinct frozen boot/data disks for positive cases, rules 9. Keep existing defaults for other tests. Use scripted response overrides for malformed duplicate nodes, drift or failures; hook `_maybe_fail` into all four reads (currently not wired to these). Copy responses under lock. No pin-completion simulation needed.
- Add an optional thread-safe `grpc.ServerInterceptor` ahead of `_Auth` in `Control` that records **every attempted method path only**, including denied/streaming calls, and rejects nonallowlisted paths before any handler executes. Preserve normal authentication. Assert exact paths and multiplicities, not just successful calls; compare deterministic serialized fixture state before/after. Use direct fixture seeding, then run the real client and CLI against the socket. No test setup RPCs inside the observation window.

## Acceptance matrix

| Layer | Required cases and assertions |
|---|---|
| Parser/CLI | Valid defaults and explicit margin; malformed UTF-8/JSON, duplicate keys/IDs, wrong prefix, whitespace, missing/extra fields, unsupported version, empty list, zero/negative/bool/float/oversized counts, oversized input, evidence duplicates/stale references, invalid timeout. Preflight failures make zero calls. Mixed M invalid; mixed CPU counts valid. Check all four exits and JSON on both entry points. |
| Collection | Two passes, sorted IDs, repeated shared disk fetched once per pass, boot plus multiple named disks, duplicate names before dict conversion, shape block missing from mapping, extra net device, missing boot, malformed ID, missing shape, zero M/CPU, wrong response ID. Pending, failed, doubtful, empty-present failure, disk waiting, unfrozen, typed missing point/disk; a blocked point keeps demand even beside healthy points. |
| Membership | Controls/ingress with huge counters never counted. Serving vs draining/drained, excluded, dead, absent placement, unknown enums, missing kind, duplicate worker names. Empty, single, unused and zero-slot workers; every candidate loss tested exactly once. Missing fields on excluded workers harmless. |
| Capacity | T−U and T×times−G each binding, exact M and ±1 byte, margin once, >2⁵³ arithmetic, fractional multiplier, U>T, G above limit, zero counters vs absent, zero T, each missing required field, empty oneof, disabled true without G, disabled false, NaN/±infinity/nonpositive times. Check known and possible caps and strict veto with redundant known workers. No reclaim credits. Per-VM CPU equality, too few, missing and several forks sharing CPU eligibility. |
| Architecture | Absent Needs/Has and explicit x86 zero, cross-arch rejection, old rules, unknown enum, ARM implicit V3, explicit V2/V3/both, V2-only vs implicit V3, 8/9 CPU and most boundaries, absent/wrong-pair/valid evidence, evidence cannot bypass mismatch, boot vs data architecture. |
| Locality | Missing pin under rules 9, unsupported rules 8, partial `on` with waiting, `to` only, empty targets, stale names, duplicate names, independent disk pins, worker loss removes a whole copy. Verify warm ≤ pool for both bounds. Stock fake with an otherwise valid point never passes. |
| Solver | Shared bottleneck above, all points individually fit but jointly fail, greedy trap (A→W,X; B→W; one each), disconnected and empty neighborhoods, ties, saturation, huge counts, baseline fit/loss deficit, baseline deficit, uncertain split, deficit plus unknown precedence, pin-only vs pool deficit. Check partial witnesses and every cut identity. |
| Snapshot/errors | Inject changed pins, resources, capacity, version/rules, membership, evidence-relevant capabilities and typed disappearance between passes → unknown. Reorder only → same output. At each RPC inject unavailable, deadline, denied and unexpected error; no leader lookup, waits or retries. Inventory limits, malformed telemetry and stale rules fail closed. |
| Wire/report | Exact `2 × (2 + points + distinct disks)` successful unary calls for a stable valid fixture. Negative interceptor test rejects a disallowed read and a write before dispatch. Assert no state change. Golden bytes under frozen clock across permutations, hash seeds and repeated runs; sentinel guest secrets, labels, reason prose, API keys and evidence references absent even on errors. |

**Independent exhaustive oracle.** For 1–3 points and 0–3 workers enumerate every binary edge mask, every demand vector in `{1,2}^P` and every slot vector in `{0,1,2}^W`. For baseline and each deletion, recursively process individual jobs, branching on skipping or placing on every allowed worker with remaining capacity; memoize by job index and remaining capacities. Maximize placed count, never call flow code. Cache identical reduced topologies. Compare exact F, validate every positive assignment against edges, demand, capacity, conservation and lost-worker absence. Independently enumerate all point subsets S and verify `max(0, max_S(demand(S)−slots(N(S)))) = D−F`; recompute emitted B from A and verify cut cost, deficit and reachability-derived closure. Do not require a particular optimum from the oracle.

Separately exhaust up to 2×2 ternary edges (no/possible/known), all intervals `0 ≤ low ≤ high ≤ 2` per worker and all pin masks. Enumerate completions of uncertain edges and slot intervals and solve by that same independent recursion. Check bounds enclose every completion and attain extrema for independent uncertainties; fit implies every completion fits, deficit implies none fit. Check deletion never increases flow, adding a slot/edge never decreases it, known ≤ possible and warm ≤ pool. Test aggregation and the telemetry veto separately from graph mathematics. Shard exhaustive tests by dimensions if needed for the repository's test timeout; no random sampling in place of enumeration.

## Real-cluster checks before relying on v1

Confirm absent placement semantics, the encoding of disabled overcommit, multiplier rounding and `memory_given` accounting with real worker reports. Confirm that rules 9 `Point.pinned.on` vouches for **all** frozen blocks plus state and how quickly lost copies disappear; a local cache is not a reservation. Validate `boot` naming, optional flags and hardware compatibility evidence against actual captured OCI/EFI and ARM points. Check whether mixed builds, `held`, firmware, CPU limits or other scheduler policies add constraints beyond this model. Measure counter churn and collection time: repeated snapshots can legitimately produce frequent unknowns. Record these as deployment limitations, not as facts established by the socket fake. No real-cluster execution is implied by this design.
