# Concurrent SQLite workload (30 December 2026)

[`docs/demo/concurrent-2026-12-30/REPORT.md`](demo/concurrent-2026-12-30/REPORT.md)
records a fresh real-cluster run on the wide-bay box (virtax 0.1.25, build
`14b855de77d891b0`, rules 13) using the current 0.1.27-synced source:

- **Workload:** three real SQLite databases in WAL mode with
  `synchronous=FULL` (web + cache on one guest, db on a second guest), driven
  by eight concurrent TCP clients on a third guest. Every acknowledged order
  commits to db first, then web and cache, and is acknowledged only after all
  three files hold the row; max concurrent active requests observed was **9**.
- **Independent control (spaced):** restored web/cache at **146** rows and db
  at **289** rows; of **184** orders acknowledged during the capture window,
  **173** were missing from web and **30** from db.
- **Fair immediate concurrent control:** two back-to-back capture trials with no
  forced wait also diverged in **2/2** (web/cache 1,137 vs db 1,275; 1,752 vs
  1,916).
- **Transaction recovery:** starting the restored db guest and replaying its
  durable order log into the restored web/cache SQLite files over the restored
  network repaired the independent fork from 146/146/289 to **289 / 289 / 289**
  equal payload-digested rows (143 repaired into each derived tier, 0
  conflicts). Recovery is idempotent and reports conflicting local payloads
  instead of overwriting them (local process tests).
- **Fleet Cut:** fail-closed default (quiesce commands executed on every
  guest), atomic lock check/registration (no drain race), closed admission, saw
  **36** client-visible `busy` refusals, drained active requests, and restored
  **2,617 / 2,617 / 2,617** equal rows with the same payload-aware SHA-256 in
  all three SQLite files, covering all **2,480** pre-cut and all **137** window
  acknowledgments.
- **Fresh restored network path:** fresh db + web servers started on the
  restored SQLite files; a 64-order 8-thread client completed over the restored
  network path (`acked=64, errors=0`), leaving **2,681 / 2,681 / 2,681** equal
  rows.

Reproduce on a connected cluster:

```bash
python scripts/live_concurrent_orders.py --api "$VIRTAX_API" \
  --json concurrent-orders.json
python scripts/verify_evidence.py --concurrent
# PASS: concurrent workload, 2 hashed files, build 14b855de77d891b0
```

The script requires the `virtax-flow` guest service registered; it creates
and cleans up data/client guests, one network and the restored forks. The run
JSON is committed in `docs/demo/concurrent-2026-12-30/`. Limit: one physical
worker, two data guests (three logical SQLite tiers), and an
application-cooperative admission fence; the workload is synthetic except for
the SQLite database and network paths. Recovery uses the db tier as a durable
single-writer redo log, not multi-master consensus.
