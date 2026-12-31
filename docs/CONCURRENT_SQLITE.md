# Concurrent SQLite workload (30 December 2026)

[`docs/demo/concurrent-2026-12-30/REPORT.md`](demo/concurrent-2026-12-30/REPORT.md)
records the 30 Dec 2026 real-cluster run (virtax 0.1.25, build
`14b855de77d891b0`, rules 13) using the current 0.1.27-synced source.
The driver finished in **230.917 s** (`status=consistent`, `cleanup_ok=true`,
no errors).

- **Workload:** three real SQLite databases in WAL mode with
  `synchronous=FULL` (web + cache on one guest, db on a second guest), driven
  by eight concurrent TCP clients on a third guest. Every acknowledged order
  commits to db first, then web and cache, and is acknowledged only after all
  three files hold the row; max concurrent active requests observed was **9**.
- **Independent control (spaced):** restored web/cache at **135** rows and db
  at **276** rows; of **154** orders acknowledged during the capture window,
  **145** were missing from web and **4** from db. All 126 pre-capture IDs survived.
- **Immediate control:** **5/5** back-to-back pairs diverged without a
  forced wait. Restored web/cache vs db rows: 921 vs 1,091; 8,938 vs 9,138;
  17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774. These are observations
  on one write stream, not an estimate of failure frequency.
- **Transaction recovery:** starting the restored db guest and replaying its
  durable order log into the restored web/cache SQLite files over the restored
  network repaired the independent fork from 135/135/276 to **276 / 276 / 276**
  equal payload-digested rows (141 repaired into each derived tier, 0
  conflicts). Recovery is idempotent and reports conflicting local payloads
  instead of overwriting them (local process tests). **Replay stops at the
  restored db's durable state.** Of 154 IDs acknowledged during capture,
  4 were missing from db too and remain unrecovered.
  To protect pre-cut orders, coordinate before capture.
- **Fleet Cut:** fail-closed default (quiesce commands executed on every
  guest), atomic lock check/registration (no drain race), closed admission, saw
  **27** client-visible `busy` refusals, drained active requests, and restored
  **42,112 / 42,112 / 42,112** equal rows with the same payload-aware SHA-256 in
  all three SQLite files, covering all **41,984** pre-cut and all **128** window
  acknowledgments.
- **Fresh restored network path:** fresh db + web servers started on the
  restored SQLite files; a 64-order 8-thread client completed over the restored
  network path (`acked=64, errors=0`), leaving **42,176 / 42,176 / 42,176** equal
  rows.

## Inspection boundary

Independent restored guests can execute inherited application code before the
driver stops them for inspection. Fleet Cut forks inherit the admission fence.
Consequently these are **observed post-restore differences**, not an isolated
measurement of capture-time corruption. This applies to both spaced and
immediate controls; removing the forced gap does not remove that inspection
asymmetry. A symmetric read-only inspection of copied disks before any inherited
application execution remains a follow-up. The Fleet Cut equality and retained
acknowledgment counts above are measured results, not a comparative failure rate.

The JSON key `fair.trials` is a historical schema name, not a claim that this
experiment controls every source of divergence.

## Retry semantics

The guest accepts retries only when the payload matches the stored order.
A different payload for the same ID returns an error instead of an acknowledgment.
Local SQLite and TCP tests exercise that conflict path; the live workload
uses unique order IDs.

## Reproduce on a connected cluster

With the SDK installed, `VIRTAX_API` and credentials configured, and the
`virtax-flow` guest service registered, run from the repository root. The
driver creates and cleans up data/client guests, one network and restored forks:

```bash
python3 scripts/live_concurrent_orders.py --api "$VIRTAX_API" \
  --json /tmp/concurrent-orders.json >/tmp/concurrent-orders.log 2>&1
```

The log combines timestamped phase events on stderr with the final stdout
summary. Inspect **your new file** (`/tmp/concurrent-orders.json`):

- Expect `status == "consistent"`, `cleanup_ok == true` and empty `errors`
  and `cleanup_errors` arrays. If unavailable, check `note`.
- Compare `independent.counts` and `digests` across tiers before replay and
  under `independent.recovered` afterward. After replay they should match the
  restored db. Check `independent.window_missing_from_db` for the limit of that repair.
- Compare the five `fair.trials` pairs; record the observed differences rather
  than assuming that a new run must diverge every time.
- In `fleet`, check `covers_pre == true` and matching per-tier `counts` and
  `digests`. In `fleet.fresh`, expect matching tiers again, with counts up by
  64, `client_result.acked == 64` and `client_result.errors == 0`. Timing and
  absolute row counts can differ from the recorded run.

## Verify the committed run offline

The following command checks **only the committed bundle** in
`docs/demo/concurrent-2026-12-30/`, not your new JSON file:

```bash
python3 -B scripts/verify_evidence.py --concurrent --explain
# PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0
```

The verifier checks hashes for the report, run JSON and
[raw driver log (gzip)](demo/concurrent-2026-12-30/raw-run.log.gz) (1,464,790 bytes;
SHA-256 `6a7ffb73239038bac803ee897ab77b8eb05bc53ea63ebaddfd1216f4e7c272de`).
Both payloads are hashed as stored, then decompressed automatically (128 MiB limit each).
`verify_concurrent()` checks the sequence and metrics of all 13 progress
events against the run JSON. Each ISO-8601 timestamp must include a time zone.
Ties are allowed, but timestamps cannot move backwards. After the events,
the verifier reads the driver's stdout JSON summary and checks status, elapsed
seconds, cleanup and errors, independent checkpoints, Fleet Cut and fresh-write
metrics against the run JSON. This compares summary fields, not a second copy
of every row. Seven regression tests cover invalid or out-of-order timestamps,
summary mismatches and missing or malformed summaries.

`--concurrent --explain` prints seven lines covering the
checked split, five immediate trials, recovery, Fleet Cut, fresh writes and
log agreement. See the [full output](VERIFICATION.md).

The operator captured stdout and stderr unchanged and generated the hashes.
This is an integrity check, not external attestation. The JSON contains the
full row and acknowledgment sets for all five immediate trials.

Limit: one physical worker, two data guests (three logical SQLite tiers),
and an
application-cooperative admission fence; the workload is synthetic except for
the SQLite database and network paths. Recovery uses the db tier as a durable
single-writer redo log, not multi-master consensus.
