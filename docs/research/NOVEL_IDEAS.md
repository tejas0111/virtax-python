# What should virtax_flow make possible after fork?

**Build the schedule explorer first.** Give it two ordered lists of operations and a business invariant. It returns two executions from the same warm machine, one correct and one broken, with the exact ordering that separates them. The developer supplies neither a failing trace nor a list of candidate fixes. That is a new job for this SDK.

The other finalists answer different questions: **Can we still roll back after the new version has written data?** and **Which workers have actually restored this point and passed an application check?** Pick one product to ship. Each produces a decision, a reproducible witness and an explicit account of what remains unknown.

Research proposal, 2026-12-25. All commands, results and APIs below are designs, not existing features or measurements. The [brief](../brief.md#what-the-page-says-as-of-today) emphasizes use of virtax, difficulty and engineering quality, with a three-minute video. I favored a defect an audience can verify over a speed claim the fake can't support.

## What is already taken

I checked module names, definitions and searched `src/virtax_flow` (excluding generated stubs), `tests`, `examples`, `README.md` and research notes for interleavings, permutations, confluence, model checking, rollback, downgrade, reversibility, migration labs, restore matrices, worker coverage, N−1, reconciliation and related terms. These are the closest hits, not a claim of universal novelty:

| Present today | What would have to be new |
|---|---|
| [speculate](../../src/virtax_flow/speculate.py), [compare](../../src/virtax_flow/compare.py), [promote](../../src/virtax_flow/promote.py): try supplied plans, compare files, move a port, commit or roll back | Generate legal schedules; test whether old code understands **new writes**. Switching the port back doesn't transfer those writes. |
| [bisect](../../src/virtax_flow/bisect.py), [minimize](../../src/virtax_flow/minimize.py), [planner](../../src/virtax_flow/planner.py), [planned](../../src/virtax_flow/planned.py): locate/reduce failures in supplied sequences under checkpoint constraints | Search a branching space before a failure is known; track coverage of legal alternatives. A reducer deleting steps can violate actor order or prerequisites. |
| [state](../../src/virtax_flow/state.py), [lineage](../../src/virtax_flow/lineage.py), [conformance](../../src/virtax_flow/conformance.py), [benchmark](../../src/virtax_flow/benchmark.py): inspect guest fidelity, trace ancestry, check protocol behavior and measure runs | Maintain expiring application-level restore evidence by point **and destination**, then solve a maintenance decision. |
| [Original 43 ideas](ideas.md), [refinement](refinement.md), [competition audit](competition/differentiators.md#summary-table) | Skip generic Git-for-VMs, best-of-N, fixture, SDK, fake, warm pool and traffic-switch pitches. Even stronger variants have direct competitors. |

## 24 candidates under pressure

**N/P/D/V** = novelty relative to the surveys, pain if unresolved, implementation difficulty, visual demo strength; 1 low to 5 high, so high D costs more. Scores are judgment calls. Last column names the real primitive and a no-KVM acceptance test: **F** stock fake, **H** its public `exec_handler` with a fixture workload, **R** recorded or constructed protobuf cases for fields the fake doesn't produce, alongside socket tests. No production code reads fake internals. A weak fit or dependency on unsimulated behavior counts against an idea.

| # · lens | Product and user pain | N/P/D/V | Strongest objection | Primitive → fake demonstration |
|---|---|---|---|---|
| 1 · model checking | **Schedule explorer** finds lost updates before anyone has a failing trace | 5/5/4/5 | Combinatorial growth; only declared boundaries count | Capture/Create + Fs → F six schedules, four lost updates |
| 2 · invert deploy | **Rollback horizon** tells release engineers exactly which step strands the old reader | 5/5/4/5 | A shallow health check misses silent loss | Point forks + Exec → H old reader silently drops one acknowledged record |
| 3 · Kubernetes operator | **Restore coverage** blocks a drain that removes the only tested destination | 5/5/4/5 | Evidence ages; cannot reserve capacity | Nodes + Create.on + Events → F exclude one of two workers and recompute |
| 4 · Git merge queue | Find the smallest pair of individually green patches that fails together before merge | 3/4/3/5 | Pair testing misses triples; ordinary CI can do it cold | Point + Exec → H incompatible configuration pair, green singles |
| 5 · database constraints | Foreign-key checker for deployment manifests referencing points, workers, disks and ingress | 2/4/2/3 | Mostly a linter; reads can race | Get/List + Point.disks → F stale point ID with exact dependents |
| 6 · invert retries | Retry contract lab: compare one application request with two bearing the same request ID | 4/5/3/5 | Cannot simulate a real transport partition or external side effects | Sibling forks + Exec → H duplicate local ledger entry |
| 7 · time-travel debugging | Find the earliest state where **a remedy stops working**, rather than when symptoms start | 4/4/3/5 | Non-monotone remedies need a scan; adjacent to #2 | Capture + Exec → H early repair succeeds, later repair fails |
| 8 · CI fleet | Detect order-dependent test pollution by swapping adjacent tests from shared prefixes | 3/4/3/5 | Specialized #1; flaky suites confound causality | Fork + Fs → F leftover file changes next test |
| 9 · database of VM state | Query historical points by a newly written predicate, lazily materializing answers | 4/4/4/4 | Querying a thousand points means real restores; cache invalidation | Point.List + Create + Fs → F query by config value, skip removed rows |
| 10 · supply chain | Invalidate warm build seeds when a declared input digest changes; report affected CI jobs | 3/4/3/4 | Declared inputs are incomplete; no trusted attestation | Capture labels + Fs.Read → F mutate lockfile, reject reuse |
| 11 · observability | Explain stalled captures by correlating failure, readiness and disk ownership with a timeline | 2/4/2/4 | Events show correlation, not root cause; near lineage | Events + Get → F failed point after stream cut |
| 12 · policy engine | Rehearse a proposed retention policy against historical recovery requirements | 4/4/3/4 | Missing history cannot be inferred from lifecycle events | Point.List + local inventory snapshots → F policy removes last good sample |
| 13 · constrain storage | Retain the fewest points covering all observed failure signatures within a cap | 4/3/4/4 | Equivalent symptoms need not mean equivalent causes | Point + Exec → H exact small set-cover oracle vs greedy |
| 14 · Git cherry-pick | Transplant approved file edits onto a fresh fork with base-hash conflict checks | 3/4/3/5 | File-only; no live memory merge or atomic multi-file update | Fs.Read/Write + fork → F refuse stale base |
| 15 · developer experience | A bug ticket that includes a point reference, expectation and expiring reproduction check | 3/4/2/5 | Not portable off cluster; replay alone is crowded | Point.Get + Exec → F stale ticket vs reproduced failure |
| 16 · constrain compute | Compile a CI matrix into a prefix trie; trade frozen points against repeated setup | 4/4/4/4 | Only explicitly reusable prefixes; planner already solves linear case | Capture + Copy → F count setup operations under two caps |
| 17 · operator inversion | Explain which machines **cannot** be evacuated before maintenance | 3/5/4/4 | Incomplete placement data; mock can't prove migration | Nodes + Machine.List → F/R infeasible capacity witness, advisory only |
| 18 · Stripe-style operations | Durable resource receipts for interrupted fork batches with explicit ambiguous outcomes | 3/5/4/4 | Rewind has journaling; no server idempotency key | Disk.Copy + List → F interrupt after copy, reconcile known IDs |
| 19 · differential testing | Compare two builds against a **corpus** of historical warm states, grouping failures by state | 4/5/4/5 | Requires a representative corpus and install contract | Point.List + Exec → H only legacy tenant state fails |
| 20 · policy as data | Show which declared workloads must refresh after secret-store metadata changes | 3/4/3/3 | No proof of which value is resident in memory | Store metadata + Changed + inventory → F/R invalidate dependencies without reading values |
| 21 · observability inversion | Find the smallest probe set that distinguishes known bad states from healthy ones | 4/3/4/4 | Can overfit yesterday's failures | State inspection + point forks → F select file and socket predicates |
| 22 · database durability | Test export/import round trips against the warm source's semantic manifest | 3/5/3/4 | Requires app adapters; not a crash test | Exec + Fs + sibling fork → H importer loses nullable field |
| 23 · deployment controller | Detect split routing when host and public port disagree after partial rollout | 3/5/3/5 | No atomic cross-resource write; report only | Host.Get + Port.Get → F change one target and flag divergence |
| 24 · constrain trust | Verify cleanup from an independent run manifest, including disks left by machine removal | 2/4/2/4 | Hygiene, not a flagship; can't identify unrecorded resources | RemoveAnswer.left + Disk.Get → F catch one orphan, ignore unrelated disk |

Why these three: #1 creates new failing inputs, #2 changes a release decision, #3 changes a maintenance decision. #19 is the strongest runner-up but needs curated history; #1 and #2 work from a single warm seed. #18 and #24 belong inside all three.

## Shared execution contract

* **One path on both endpoints.** Use the existing [client](../../src/virtax_flow/client.py) against `testing.control()` or an operator-supplied cluster. [Machine.Capture/Create](../../proto/virtax/control/machine.proto) and [Point.Ready/Get](../../proto/virtax/control/point.proto) are the basis of a fork. Reject failed, doubtful or unready points; use the underlying protobuf if a wrapper drops optional fields. Copy every named [PointDisk](../../proto/virtax/machine/model.proto) via [Disk.Copy/Ready](../../proto/virtax/control/disk.proto), pass the boot copy in `Start.point.disk` and attach other copies by device name. Wait for running and bounded guest readiness. Never reuse a writable disk across trials.
* **Use prepared, fork-safe test workloads.** A resumed machine can inherit network devices, timers and external clients. Require a self-contained fixture without external writes or production credentials. No promise of isolation from adding a network, deterministic system time, transparent TCP replay or atomic snapshots across VMs. Use [Fs](../../proto/virtax/control/fs.proto) and [Inside.Exec](../../proto/virtax/control/inside.proto) with finite deadlines. `Inside.Call` exists, but [the fake](../../src/virtax_flow/testing/fake.py) echoes chunks; `GuestService.List` isn't a service installer. No finalist needs a new guest daemon.
* **Control cost and cleanup.** Bound concurrent machines, total forks, live owned points, copied disks and elapsed time. Journal intent before each mutation and returned IDs immediately in local SQLite; separate borrowed from owned IDs. On restart reconcile reads before retrying. A lost create reply is ambiguous: surface candidates by run-specific name, never delete by name or blindly issue another create. Stop/wait/remove owned children, release owned points after their consumers, then remove only owned, unreferenced copies; retry blocked cleanup, report remaining IDs. `Machine.RemoveAnswer.left` means disks survive removal. A pin is placement, not a deletion lock.
* **Acceptance for each:** use the real gRPC socket, delayed readiness, `fail_next_point`, `fail_next_disk`, `fail_next("Machine.Create", …)`, cancellation and controller restart. Compare machine/point/disk IDs with baseline, including a multi-disk seed and unrelated resources. Require zero unreported leftovers. Keep output to IDs, command/spec digests, normalized assertions, counts and cleanup status. Return distinct CI states for witnessed failure, complete success and incomplete evidence. The fake models files, processes and sockets across points; it does not validate VM timing, RAM fidelity, physical placement or real application behavior. These are controller tests, not live benchmarks.

## 1. Schedule explorer — find a failing history from a passing one

**Story.** A maintainer sees two queue consumers pass individually. Once a month both acknowledge a write but only one update sticks. They expose `read` and `commit` as application steps. Flow enumerates the allowed interleavings while keeping each consumer's program order. It can test an already-warmed service without implementing its state machine in Python.

```text
python -m virtax_flow schedules checkout.json --max-forks 32 --max-points 3
6/6 schedules checked · 4 violate count == 2 · 0 unknown
pass  A.read A.commit B.read B.commit  → 2
fail  A.read B.read A.commit B.commit  → 1
swap         ^^^^^^^^^^^^^^^            witness.json
python -m virtax_flow schedules replay witness.json
```

Proposed Python: `explore_orders(client, point, actors, *, requires, invariant, limits) -> ScheduleReport`. A step has a stable ID, prerequisites and an argv or file operation. The example stores each read in a different **guest** scratch file, so checkpoints include pending work. An invariant reads selected state and returns typed observations. Run-local host variables must not silently cross branches.

**Engine.** Compile actor order and explicit edges into a DAG; reject cycles before mutation. Walk enabled steps in stable order. At a shared prefix, capture a point and fork each continuation. With no free checkpoint slot, reconstruct the prefix from its closest retained ancestor and compare declared prefix observations; flag divergence. Preserve the original root for replay. Never merge states on equal file hashes. Count legal schedules by memoizing actor positions for small DAGs; otherwise report tested paths and open frontier, not a fabricated percentage. Stop at a budget with `incomplete`. Among observed passing and failing paths look for one adjacent legal swap; replay both from the same prefix twice. If none exists report the actual pair or just the failing path. If results vary, label unstable. Witness includes root ID, DAG, ordered steps, observation hashes, cost and spec version; missing root means expired.

**No-KVM proof.** Implement the counter example using only `Fs.Read/Write` and host integer arithmetic as a fixture adapter. Independently enumerate all six shuffles: two serialized passes and four overlapping failures. Compare the exact result set under root-only and cached-prefix budgets; check fewer repeated prefix operations on a deeper fixture. Add `A.commit → B.read` and require one pass. Cut the run after one path; it cannot report green. Use `exec_handler` for an unstable observation. The same file fixture works on a real writable guest; production actors can use application commands instead.

**Competitive test.** [PandaStack, crucible, FlashVMM and peers](competition/differentiators.md#claim-1-speculative-execution-over-memory-included-forks) evaluate supplied alternatives. [Rewind and PARADOX](competition/hackathon-entries.md) add recovery and in-flight branching. Give every tool only the two actor programs and property. The differentiator is generating all six legal orders, returning a one-swap counterexample and accounting for unexplored work. This is bounded application schedule testing, not CPU instruction scheduling or a proof of race freedom.

## 2. Rollback horizon — test the old binary against tomorrow's data

**Story.** A release engineer has a green migration and a working port rollback. The new writer starts emitting a format the old reader silently skips. The release needs a concrete stopping point before enabling that writer.

```text
python -m virtax_flow horizon release.json --point pnt_seed --output horizon.json
boundary          new reader    old after rollback    missing acknowledged IDs
0 baseline        pass          pass                  —
1 expand          pass          pass                  —
2 write v2        pass          FAIL                  order-42
3 backfill v1     pass          pass                  —
continuous rollback window ends after 1; compatibility returns at 3
```

Proposed Python: `rollback_horizon(client, point, steps, *, acknowledge, downgrade, read_old, read_new, limits) -> HorizonReport`. The spec identifies installed old/new reader commands, forward steps, optional reverse steps and the canonical business projection (IDs **and values**, plus expected deletions). Store expected observations independently of either reader. Redact sensitive identifiers in normal output.

**Engine.** Fork a private forward runner; take a boundary point at zero and after each completed step with its acknowledgment manifest. From that exact state run two disposable children: new-reader control and rollback recipe followed by the actual old reader. Compare both to the manifest. Include an old-reader baseline so a broken harness cannot masquerade as regression. Classify forward failure, rollback failure, semantic mismatch and unavailable evidence separately. A failing control makes attribution inconclusive. Release children and boundary point before advancing. Scan every boundary: reversibility can return after backfill, so binary search is unsound. Persist the longest contiguous passing prefix and all later passing islands; stop the guaranteed-by-test prefix at any unknown. Never switch traffic or claim recovery of writes made outside the fixture.

**No-KVM proof.** Use a tiny versioned JSON ledger with two reader implementations. Run their pure functions in an `exec_handler` backed by the fake's per-machine files and test the same command entry points locally on temporary files. Package those commands in the real fixture image; controller and manifest stay identical. Also run a stock-fake file adapter for the table above. Check exit-zero omission, altered amount with same ID, missing acknowledgment, failed reverse command, broken new-reader control, restoration at step 3 and no mutation of the root. Independently assert old-reader output at each boundary, not just the aggregate status.

**Competitive test.** [vxpg, WarmBranch, pgvx and BranchDB](competition/hackathon-entries.md) make database branches, migration trials or restores useful. [Branchbox](competition/python-sdks.md) and this repo already have rollback mechanisms. Ask for the first step where a successful downgrade loses an acknowledged write **and** a later step that restores compatibility. The output is a release gate across application versions, usable beyond Postgres. It is only as strong as the supplied records and readers.

## 3. Restore coverage — maintenance based on observed restores

**Story.** Before draining worker A, an operator needs to know whether the remaining workers have ever resumed each critical warm template and served the right data. `ready` and `pinned` answer different questions. A green check should carry a destination, a probe and an expiry.

```text
python -m virtax_flow coverage verify fleet.json --max-parallel 2 --ttl 6h
point         worker-1    worker-2     fresh passing destinations
checkout      PASS        PASS         2
catalog       PASS        FAIL:probe   1
python -m virtax_flow coverage plan --without worker-1 --require 1
BLOCK catalog: 0 verified destinations remain; rerun catalog × worker-2
```

Proposed Python: `verify_restores(client, points, *, workers, probe, ttl, limits) -> Coverage`; `coverage.without(nodes).require(k=1)`. `plan` is read-only. The fleet file supplies point IDs, expected probe results and optionally operator-defined failure domains. Don't infer racks from names.

**Engine.** Join [Cluster.Nodes/Version](../../proto/virtax/control/cluster.proto), [Member](../../proto/virtax/cluster/cluster.proto) and point metadata. Filter nonworkers, dead, draining and excluded members; respect `Needs`/`Has` architecture and interrupt-controller compatibility including documented defaults. Separate known incompatible from unknown. For each candidate, request `Machine.Create(on=worker)` from independent copies, verify returned and final placement, and run a bounded semantic probe (for example read the seed revision and execute a lookup). Record point ID, worker name/build, cluster context, rules, probe digest, timestamp and result. A placement mismatch never credits the requested worker. Store latest attempt per cell; supersede a pass on failure or uncertainty.

Use `Cluster.Events(after, follow)` as invalidation hints for node, point and machine changes. Persist the cursor with updates, tolerate repeated events, and relist on startup, disconnect and periodically. Events lack full state; never assume contiguous indices. Recheck inventory before reporting; expire on TTL, changed inputs or uncertain continuity. Prioritize untested rows with the fewest surviving passes. For each proposed outage subtract removed destinations, count fresh passes per row, and show the exact deficit. For single-worker loss tolerance each row needs two distinct passing workers before removal. This tests individual recoverability, not simultaneous capacity, future availability or automatic failover.

**No-KVM proof.** The fake starts with two workers and honors `Create.on`. Use two seed files and an `exec_handler` that returns a wrong revision only for catalog on worker-2; assert the matrix, then remove worker-1 from the hypothetical plan with no mutation RPCs. Exercise `Cluster.Exclude` and relist even without an event, fake-clock expiry, `cut_events_once`, `abort_events_once`, removal of a borrowed point by its owner and a failed copy. Feed constructed `Member.has`/`Point.needs` messages to the eligibility function for mixed architectures. Check the plan against brute-force removal of each worker on small synthetic matrices. No hardware fault or actual drain required.

**Competitive test.** [Understudy and As You Were](competition/hackathon-entries.md) target continuity after a host failure; Forkpool targets warm provisioning. The test here is whether an operator can name the exact point a proposed outage would strand, show fresh per-destination application evidence and rerun just the missing cell **before** touching membership. A pass is narrower than Understudy's live power-cut evidence, but answers a different operational question.

## Decision rule

The [SDK survey](competition/python-sdks.md), [sandbox survey](competition/sandbox-apis.md), [entry inventory](competition/hackathon-entries.md) and [differentiators audit](competition/differentiators.md) document ingredients, not the three complete acceptance tests above. That is the defensible comparison across the surveyed field, not a claim that nobody else could implement them. If a competitor can produce the same witness from the same inputs, drop the novelty claim. For the first demo, show the six schedules, add one dependency, rerun, then show the inventory returning to baseline. That makes both the bug and the cost of finding it inspectable without KVM.
