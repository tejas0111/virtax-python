# Concurrent SQLite workload (30 December 2026)

[`docs/demo/concurrent-2026-12-30/REPORT.md`](demo/concurrent-2026-12-30/REPORT.md)
records a fresh real-cluster run on the wide-bay box (virtax 0.1.25, build
`14b855de77d891b0`, rules 13) using the current 0.1.27-synced source:

- **Workload:** three real SQLite databases in WAL mode with
  `synchronous=FULL` (web + cache on one guest, db on a second guest), driven
  by eight concurrent TCP clients on a third guest. Every acknowledged order
  commits to all three SQLite files; max concurrent active requests observed
  was **9**.
- **Independent control:** spaced independent captures restored web/cache at
  **137** rows and db at **246** rows; of **148** orders acknowledged during
  the capture window, **139** were missing from web and **30** from db.
- **Fleet Cut:** closed admission, saw **26** client-visible `busy` refusals,
  drained active requests, and restored **789 / 789 / 789** equal rows with the
  same SHA-256 in all three SQLite files, covering all **662** pre-cut and all
  **127** window acknowledgments.
- **Fresh stack after restore:** a 64-order concurrent batch ran against the
  restored SQLite files on 8 threads and left **853 / 853 / 853** equal rows.

Reproduce on a connected cluster:

```bash
python scripts/live_concurrent_orders.py --api "$VIRTAX_API" \
  --json concurrent-orders.json
```

The script requires the `virtax-flow` guest service registered; it creates
and cleans up two data guests, one client guest and one network. The run JSON
is committed in `docs/demo/concurrent-2026-12-30/`. Limit: one physical
worker, two data guests (three logical SQLite tiers), and an
application-cooperative admission fence; the workload is synthetic except for
the SQLite database and network paths.
