# Concurrent SQLite order workload — real cluster, 30 Dec 2026

Run JSON: [`concurrent-orders.json`](concurrent-orders.json) ·
Workload: [`guest/concurrent_orders.py`](../../../guest/concurrent_orders.py) ·
Driver: [`scripts/live_concurrent_orders.py`](../../../scripts/live_concurrent_orders.py)

Real single-node virtax **0.1.25** cluster (build `14b855de77d891b0`, rules 13,
one worker, KVM 8 vCPU / 32 GiB; boxd box `wide-bay`), with the current
repository source synced to official **0.1.27** protobuf descriptors. Two data
guests ran three logical SQLite tiers in WAL mode with `synchronous=FULL`
(`web` and `cache` SQLite files on one guest, `db` on the second) and eight
concurrent TCP client threads on a third guest. Every acknowledged order
commits to all three SQLite files first; the web guest closes admission on
`/run/cx.fence`, refuses new requests with `busy`, drains active requests to
zero, and only then lets the guest-service hook `SIGSTOP` it. `max_active`
observed during the run was **9** requests, so the workload is genuinely
concurrent rather than one-at-a-time.

| Check | Result |
| - | - |
| Run status / cleanup | `consistent`, 0 errors, `cleanup_ok=true`, **97.14 s** |
| Independent back-to-back (spaced) points | web/cache **137**, db **246** → unequal (`equal=false`) |
| Acknowledged during the independent capture window | **148** acks; **139** missing from web, **30** missing from db |
| Independent restores kept all pre-capture acks | yes (`covers_pre_web=true`, `covers_pre_db=true`) |
| Fleet Cut quiesce commands executed | `true` (`quiesce_commands_executed=true`) |
| Fleet Cut admitted pre-cut acks | **662** |
| Fleet Cut window acks / busy refusals | **127** acks, **26** `busy` refusals |
| Fleet Cut restored ledgers | **789 / 789 / 789** equal across web.sqlite, cache.sqlite and db.sqlite |
| Fleet Cut covers pre-cut acks | `true`; all 127 window acks in restored SQLite (same-drain boundary) |
| Fresh concurrent batch on restored files | **64** orders on 8 threads, **853 / 853 / 853** equal on all three tiers |
| Restored set digests | web = cache = db `f61ecea6…`; after fresh batch web = cache = db `2af5c864…` |

The independent control shows the failure mode on real SQLite tables: the
earliest captured guest missed 139 of 148 acknowledged orders observed during
the capture window and restored a 137-row set against the db guest's 246 rows.
Fleet Cut closed admission, drained the 9 overlapping requests, refused new
work, and restored the same 789-row set with an identical SHA-256 in all
three SQLite files; a fresh concurrent 64-order batch on the restored files
kept all three equal at 853 rows.

Limit: one physical worker, two data guests (three logical SQLite tiers), and
a deliberately application-cooperative fence. The SQLite tables are the real
database state; `payload` is a small synthetic order payload.
