# Concurrent SQLite order workload — real cluster, 30 Dec 2026

[Run JSON (gzip)](concurrent-orders.json.gz) · [Raw driver output (gzip)](raw-run.log.gz) ·
[SHA-256 manifest](MANIFEST.json) · [Guest workload](../../../guest/concurrent_orders.py) ·
[Driver](../../../scripts/live_concurrent_orders.py)

**Provenance:** operator-run integrity hashes and operator-captured log, not external attestation.
The manifest hashes the gzip files as stored and records the original SHA-256 values for reference.
The verifier decompresses both files automatically. `raw-run.log.gz` combines UTC progress events on stderr with the driver's final JSON
summary on stdout. The summary includes the spaced control, recovery and Fleet Cut
(including fresh writes); the five immediate trials appear in the progress events.
For the full rows and acknowledgment IDs from every trial, use `concurrent-orders.json.gz`.

**All five immediate independent capture pairs restored unequal ledgers.**
Fleet Cut restored **42,112 matching rows per tier**, including all **41,984**
pre-cut acknowledgments. Fresh servers accepted **64** more orders and all
three files still agreed at **42,176** rows.

Run: 17:22:12–17:26:03 UTC, **230.92 s** including cleanup. Driver exit 0,
`status=consistent`, no driver or cleanup errors, `cleanup_ok=true`.

## Workload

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

## Independent captures under load

For each pair the driver sampled acknowledged IDs, captured web (including
cache), then db, then sampled acknowledgments again. “Window” means IDs added
between those samples; “missing” counts window IDs absent from the indicated
restored file. All pairs kept every pre-capture acknowledgment. Web and cache
agreed in each pair, but neither matched db.

| Pair | Pre-capture acks | Web/cache rows each | Db rows | All equal? | Window acks | Missing web | Missing db |
| --- | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| Spaced | 126 | 135 | 276 | No | 154 | 145 | 4 |
| Immediate 1 | 891 | 921 | 1,091 | No | 260 | 230 | 60 |
| Immediate 2 | 8,910 | 8,938 | 9,138 | No | 273 | 245 | 45 |
| Immediate 3 | 17,124 | 17,151 | 17,296 | No | 228 | 201 | 56 |
| Immediate 4 | 25,120 | 25,152 | 25,315 | No | 296 | 264 | 102 |
| Immediate 5 | 33,503 | 33,537 | 33,774 | No | 337 | 303 | 66 |

The spaced control required at least 12 acknowledgments beyond the initial
sample before the db capture. The immediate trials requested db capture as
soon as web capture returned, without a growth check or deliberate delay.
The driver inspected and removed each pair of immediate forks before the
next trial while the original clients kept writing. These are five observations
on one stream, not independent experiments or a failure-rate estimate.
Independent forks can advance before their workload is stopped for inspection;
these counts describe restored files, not a timestamped capture boundary.

## Repair stops at the restored db

On the spaced forks, a new db server sent its durable order log over the
restored network. Replay added **141 rows each** to web and cache, taking
web/cache/db from **135 / 135 / 276** to **276 / 276 / 276**, with **0 conflicts**
and one SHA-256 over IDs and payloads (`264cd695…`). **Four of the 154 window
acknowledgments were missing from db too and remain unrecovered.** Matching
files do not prove all acknowledged orders survived. This is single-source
redo, not multi-master consensus.

## Fleet Cut and fresh writes

The web handler checks the fence and registers active work under one lock.
The drain monitor checks the fence and active count under that same lock.
Refusals do not decrement the count. The driver recorded **27 `busy` replies**
on both client and server and `quiesce_commands_executed=true`.

The three restored files held **42,112 / 42,112 / 42,112** matching rows:
all **41,984** pre-cut IDs plus **128 of 128** IDs acknowledged in the measured
window. Their common ID-and-payload SHA-256 was
`5f3206dd5ece7d51697a226b0490d9b605dcce9e7c467236c5cd616cd23db669`.
The window includes the cut call's return; this observation does not guarantee
that writes accepted after Resume will be present in a restored point.

The driver killed inherited processes and started fresh db and web servers
on the restored SQLite files. An eight-thread client on the web fork sent
orders to local web, which contacted db across the restored network.
**64 acknowledged, 0 errors, 0 busy**; web/cache/db finished at
**42,176 / 42,176 / 42,176**, with equal payload digests (`4e6c6ac4…`).
This tests fresh processes, not continuity of an existing TCP connection.

## Verify offline

From the repository root, run `python3 -B scripts/verify_evidence.py --concurrent --explain`.
The verifier checks all three file hashes and requires a nonempty log. It
recomputes counts, payload digests and acknowledgment coverage from the JSON,
including all five immediate pairs, and checks retained payloads after fresh
writes. It does not authenticate the operator or independently observe the
cluster. Results are limited to one worker, two data guests, small synthetic
order payloads and an application that cooperates with the admission fence.
