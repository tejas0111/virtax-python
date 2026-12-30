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
  instead of overwriting them (local process tests). **Replay stops at the
  restored db's durable state.** Of 184 IDs acknowledged during capture,
  30 were missing from db too and remain unrecovered.
  To protect pre-cut orders, coordinate before capture.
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

## Post-run source hardening

The guest now accepts retries only when the payload matches the stored order.
A different payload for the same ID returns an error instead of an acknowledgment.
The 30 Dec run predates this change and used unique, monotonically assigned
order IDs, so its recorded rows and acknowledgments are unaffected. Local SQLite
and TCP tests cover the change; there was no fresh cluster run.

## Reproduce on a connected cluster

With the SDK installed, `VIRTAX_API` and credentials configured, and the
`virtax-flow` guest service registered, run from the repository root. The
driver creates and cleans up data/client guests, one network and restored forks:

```bash
python3 scripts/live_concurrent_orders.py --api "$VIRTAX_API" \
  --json /tmp/concurrent-orders.json
```

Inspect **your new file** (`/tmp/concurrent-orders.json`):

- Expect `status == "consistent"`, `cleanup_ok == true` and empty `errors`
  and `cleanup_errors` arrays. If unavailable, check `note`.
- Compare `independent.counts` and `digests` across tiers before replay and
  under `independent.recovered` afterward. After replay they should match the
  restored db. Check `independent.window_missing_from_db` for the limit of that repair.
- In `fleet`, check `covers_pre == true` and matching per-tier `counts` and
  `digests`. In `fleet.fresh`, expect matching tiers again, with counts up by
  64, `client_result.acked == 64` and `client_result.errors == 0`. Timing and
  absolute row counts can differ from the recorded run.

## Verify the committed run offline

The following command checks **only the committed bundle** in
`docs/demo/concurrent-2026-12-30/`, not your new JSON file:

```bash
python3 -B scripts/verify_evidence.py --concurrent --explain
# PASS: concurrent workload, 2 hashed files, build 14b855de77d891b0
```

Limit: one physical worker, two data guests (three logical SQLite tiers),
and an
application-cooperative admission fence; the workload is synthetic except for
the SQLite database and network paths. Recovery uses the db tier as a durable
single-writer redo log, not multi-master consensus.
