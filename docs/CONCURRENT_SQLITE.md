# Concurrent SQLite workload (30 December 2026)

[`docs/demo/concurrent-2026-12-30/REPORT.md`](demo/concurrent-2026-12-30/REPORT.md)
records a fresh real-cluster run on the wide-bay box (virtax 0.1.25, build
`14b855de77d891b0`, rules 13) using the current 0.1.27-synced source:

- **Workload:** three real SQLite databases in WAL mode with
  `synchronous=FULL` (web + cache on one guest, db on a second guest), driven
  by eight concurrent TCP clients on a third guest. Every acknowledged order
  commits to all three SQLite files; max concurrent active requests observed
  was **8**.
- **Independent control:** spaced independent captures restored web/cache at
  **132** rows and db at **247** rows; of **141** orders acknowledged during
  the capture window, **132** were missing from web and **17** from db.
- **Fleet Cut:** atomic lock check/registration (no drain race), closed
  admission, saw **24** client-visible `busy` refusals, drained active
  requests, and restored **845 / 845 / 845** equal rows with the same
  payload-aware SHA-256 in all three SQLite files, covering all **687** pre-cut
  and all **158** window acknowledgments.
- **Fresh restored network path:** fresh db + web servers started on the
  restored SQLite files; a 64-order 8-thread client completed over the restored
  network path (`acked=64, errors=0`), leaving **909 / 909 / 909** equal rows.

Reproduce on a connected cluster:

```bash
python scripts/live_concurrent_orders.py --api "$VIRTAX_API" \
  --json concurrent-orders.json
python scripts/verify_evidence.py --concurrent
# PASS: concurrent workload, 2 hashed files, build 14b855de77d891b0
```

The script requires the `virtax-flow` guest service registered; it creates
and cleans up two data guests, one client guest and one network. The run JSON
is committed in `docs/demo/concurrent-2026-12-30/`. Limit: one physical
worker, two data guests (three logical SQLite tiers), and an
application-cooperative admission fence; the workload is synthetic except for
the SQLite database and network paths.
