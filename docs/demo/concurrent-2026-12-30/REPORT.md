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
commits to db first, then to web and cache, and is acknowledged only after all
three files hold the row. The web guest closes admission on `/run/cx.fence`,
refuses new requests with `busy`, drains active requests to zero, and only then
lets the guest-service hook `SIGSTOP` it. `max_active` observed during the run
was **9** requests, so the workload is genuinely concurrent rather than
one-at-a-time. `fleet_cut()` runs with its fail-closed default
(`require_quiesce_commands=True`), so capture is allowed only after every guest
reports executing its quiesce command.

| Check | Result |
| - | - |
| Run status / cleanup | `consistent`, 0 errors, `cleanup_ok=true`, **149.37 s** |
| Independent back-to-back (spaced) points | web/cache **146**, db **289** → unequal (`equal=false`) |
| Acknowledged during the independent capture window | **184** acks; **173** missing from web, **30** missing from db |
| Independent restores kept all pre-capture acks | yes (`covers_pre_web=true`, `covers_pre_db=true`) |
| Transaction repair from the restored db log | restored independent web/cache **146** replayed from restored db **289** over the restored network → **289 / 289 / 289** equal, same payload digest `530a02ac…`; repaired **143** rows into each derived tier, 0 conflicts |
| Fair immediate back-to-back concurrent control | **2 trials, 2 diverged** (no forced wait between the web and db captures): trial 1 web/cache **1,137** vs db **1,275**; trial 2 web/cache **1,752** vs db **1,916**; window missing from web 189 of 229 and 208 of 241 |
| Fleet Cut quiesce commands executed | `true` (`quiesce_commands_executed=true`) |
| Fleet Cut admitted pre-cut acks | **2,480** |
| Fleet Cut window acks / busy refusals | **137** acks, **36** `busy` refusals both server-side and in client status |
| Fleet Cut restored ledgers | **2,617 / 2,617 / 2,617** equal across web.sqlite, cache.sqlite and db.sqlite |
| Fleet Cut covers pre-cut acks | `true`; all 137 window acks in restored SQLite (same-drain boundary) |
| Restored payload-aware digests | web = cache = db `ef42bb4f…` (SHA-256 over id + payload rows) |
| Fresh restored network path | fresh db + web servers started on restored SQLite files; 8-thread client sent **64** orders through restored network path (`acked=64, errors=0`) → **2,681 / 2,681 / 2,681** equal on all three tiers, digest `8b8f6044…` |

Before starting the fresh servers on the restored forks, the inherited stopped
workload processes are killed so no captured SQLite handle can remain open.
The fence check and active-request registration are one atomic lock section in
`guest/concurrent_orders.py`; the drain monitor tests the fence and
`active == 0` under the same lock, so it cannot declare drainage between a
request's admission check and its registration. Refused `busy` requests return
before the `try/finally`, so they never decrement the active counter (covered
by a deterministic SIGSTOP regression test). `sha256` covers the id and payload
of every SQLite row, not only identifiers.

The run JSON embeds the acknowledged id sets and the `(id, payload)` rows of
all restored SQLite files for the spaced, fair and Fleet Cut arms; `--concurrent`
recomputes each digest, count, coverage boolean and missing-window count from
those rows rather than trusting the summary fields, and also checks that
retained rows keep their original payloads across the fresh batch.

Verify offline with `python3 -B scripts/verify_evidence.py --concurrent` →
`PASS: concurrent workload, 2 hashed files, build 14b855de77d891b0`
(manifest `MANIFEST.json` hashes this report and run JSON; payload and
count/equality invariants are checked against the run JSON).

The spaced independent control shows the capture-window failure mode on real
SQLite tables: the earliest captured guest missed 173 of 184 acknowledged
orders observed during the window and restored a 146-row set against the db
guest's 289 rows. The **fair immediate back-to-back control** removes the
deliberate gap — two captures launched one after the other while eight clients
keep writing — and still restored different prefixes in both trials (1,137 vs
1,275; 1,752 vs 1,916). The spaced arm is therefore a deterministic baseline
for a failure mode; the fair arm shows it also occurs without an injected wait
on this workload (two trials only, not a frequency estimate).

**Partial-commit recovery:** a real restored db server on the db fork serves
the durable order log over the restored network; `recover` on the web fork
replays missing rows into web.sqlite and cache.sqlite, reporting 143 repaired
rows per derived tier and converging all three to 289 rows with one payload
digest. **Equal files reflect only the restored db's durable state.** Of 184
IDs acknowledged during the spaced capture, 30 were missing from db too
(`independent.window_missing_from_db`) and remain unrecovered.

Local process tests show that replay is idempotent (second run repairs 0)
and reports conflicting local payloads instead of overwriting them. It can
also repair a partial commit if db committed a row before web or cache
crashed. An order is never acknowledged before all three commits.

**To preserve pre-cut orders, coordinate before capture.** Fleet Cut retained
all 2,480 pre-cut acknowledgments. It closed admission, drained active requests
(with 36 client-visible busy refusals), and restored the same 2,617-row payload
set across all three SQLite files; fresh web/db servers started on those
restored files then served a concurrent 64-order batch over the restored
network path, leaving all three equal at 2,681 rows.

Limit: one physical worker, two data guests (three logical SQLite tiers), and
a deliberately application-cooperative fence. The SQLite tables are the real
database state; `payload` is a small synthetic order payload. The spaced
independent control deliberately lets acknowledgments accrue between the web
and db captures to exercise the capture-window failure mode; the fair control
uses two immediate trials and is not a frequency estimate. The db tier is the
durable commit log for recovery; this is single-writer redo recovery, not
multi-master consensus.
