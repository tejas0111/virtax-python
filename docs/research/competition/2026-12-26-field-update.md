# Field update · 26 December 2026

**Lead with the customer's receipt.** Can the restored application account for every order it acknowledged, accept the next one, and still serve those orders after rollback? That is the release decision virtax-flow tests with real memory points.

**[Official rules](https://virtax.dev/hackathon/#rules):** 21 December 2026–2 January 2027, closing 23:59 CET. Teams of 1–4 build on virtax. [Submit](https://virtax.dev/hackathon/submit) a public repo with README (purpose, run instructions, new work) and a required video showing it run in ≤3 minutes. Prizes: $10,000 / $3,000 / $2,000. Judges assess use of virtax, difficulty and engineering quality. [Event brief](../../brief.md).

## What the recorded runs establish

On one virtax 0.1.21 node with one worker, three TCP guests (web, db, cache) flushed each order before web acknowledged it. A fourth guest outside the cut recorded the receipts. [Method](../../TRANSACTION.md) · [Fleet evidence](../../../evidence/cluster-2026-12-26/transaction-fleet.json)

| Capture | Restored ledger ends: web / db / cache | Client history | Next write on a fresh stack |
| --- | --- | --- | --- |
| Independent points, back-to-back (~4.1 s span) | 5 / 25 / 45 | 111 orders acknowledged during the capture window; **110 missing from the earliest restored tier**; 0 of 4 pre-capture acknowledgments missing. | Rejected order 6 as out of sequence; ledgers unchanged. |
| Independent points, spaced (separate arm) | 2,314 / 2,885 / 3,464 | **1,146 acknowledged orders missing** (IDs 2315–3460). | Rejected order 2,315 unchanged. |
| Fleet Cut closed admission and fenced writers through capture | 4,663 / 4,663 / 4,663 | Identical ledgers include **all 4,649 pre-cut acknowledgments** and form a strict prefix of the **6,257** orders sampled after Resume; 1 busy reply during the fence. | Accepted order **4,664**; all three files contained it. |

The next-write checks ran three fresh loopback services on one guest using ledger bytes read from separate forks. This tests a serial admission path, not live TCP continuity or physical-worker failover. Cleanup succeeded (232.74 s). A separate real-fork run resumed the three stopped Fleet Cut forks through the guest service and accepted order 210 equally on all three tiers while the original fleet kept advancing (`fork-continue-live.json`). Three coordinator SIGKILL recovery drills recovered in 83, 259 and 204 ms.

**[SQLite rollback](../../../evidence/cluster-2026-12-26/horizon-sqlite.json):** the forward reader passed all four boundaries. The old reader missed acknowledged `order-42` at boundary 2 and saw it again at 3. Dual-writing passed all four. Eight real points and eight forks across both runs preserved the in-memory session; cleanup succeeded.

**Supporting runs** in the [evidence directory](../../../evidence/cluster-2026-12-26/): `fleet-cut.json` and `fleet-cut-fenced.json` cover three real writers fenced, restored and advancing; `state-fidelity-server.json` records LISTEN on 18123 and an identical file hash. `transaction-live.json` is the single-guest predecessor. Schedule replays cover pass and fail. The rules-10 capacity gate reported a deficit (pool 4/6, warm 0/6). From the repo root, `python3 scripts/verify_evidence.py` passed 23 JSON files offline. It checks the records, not a new cluster run.

## Public projects reviewed · 26 December

Research only, **not an official gallery**, eligibility list or ranking. Earlier competition notes are historical snapshots. Results below are project-reported, not reproduced head-to-head. The last column proposes comparable tests; raw counts depend on workload and timing.

| Source | Strength | Our angle | Fair test |
| --- | --- | --- | --- |
| [Stack Point](https://github.com/Thirumurugan-12/stack-point) | App, Postgres and Redis on three machines; independent captures miss 7–10 rows; 478 ms fence. | External receipts plus next-write validation. | Match traffic, capture spacing and fence timing; check receipts and next commit. |
| [Blackout](https://github.com/swiftbotlabs/blackout) | Database power-loss combinations and upstream fixes. | Check application visibility across versions. | Read the same committed IDs after recovery with both readers. |
| [Ramify](https://github.com/JahanzaibMohsin9/ramify) | Whole-cluster forks, 48/48 TCP checks, coordinator self-release. | Measure ledger agreement separately from connection survival. | Interrupt coordination; score release, session continuity and receipts separately. |
| [XØRATH](https://github.com/zalana28/xorath) | Postgres checkout, controller crashes and `audit.py`. | Follow receipts through capture and rollback. | Compare independent audits at the same crash boundary. |
| [Pennyglass](https://github.com/aliiqbal24/pennyglass) | SQLite migration exposes 4,719 wrong invoices. | Locate the unsafe interval and retest a repair. | Run both readers at every boundary before and after repair. |
| [Splitbrain](https://github.com/satanrayshe/splitbrain) | 170 forked trials. | Replay a passing and a failing schedule. | Fix the initial state and trial budget; repeat the failing order. |
| [Understudy](https://github.com/VladimirRadev/understudy) | 52 power cuts. | Check continued writes after recovery. | Compare the receipt prefix and next write under the same fault. |
| [Branchbox](https://github.com/stellarlumens29/branchbox) | 284 tests; no live guest service in the reviewed evidence. | Demonstrate guest hooks fencing live writers. | Require a real hook trace and fork readback. |
| [ForkProof](https://github.com/ledondev520/ForkProof) | Lost-reply retries and duplicate sales. | Check agreement across three ledgers. | Retry one ID and count effects on every tier. |
| [WarmBranch](https://github.com/itsolaph/warmbranch) | Warm Postgres forks and recovery journal. | Judge the branch by customer-visible history. | Measure first-query time and correct results separately. |
| [Restore Drill](https://github.com/maziazi-labs/virtax-restore-drill) | Tests whether ready points actually boot. | Extend boot checks through the first write. | Boot, read receipts, then commit. |
| [Shortest Failure](https://github.com/zalana28/shortest-failure) | Minimizes double-charge reproductions. | Identify when rollback becomes safe again. | Replay the same failure and repaired case. |
| [Later](https://github.com/duongnq2798/later) | Finds future time-dependent failures. | Scan migration steps instead of elapsed time. | Hold input constant and isolate the first bad boundary. |

Adjacent references, not presumed entrants: [Firecracker](https://github.com/firecracker-microvm/firecracker) snapshots, [CRIU](https://criu.org/) process checkpointing and [Antithesis](https://antithesis.com/) deterministic testing. Compare what state each restores or replays and which application assertions the user must supply. A larger missing-order count alone says nothing about relative quality.
