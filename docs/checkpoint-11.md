# Checkpoint 11 — 30 December 2026 (cycle 654)

Working checkpoint after the 25-subagent audit waves, public release, second audit
round, and upstream virtax 0.1.27 source sync. Deadline: **2 Jan 2027 23:59 CET**
(22:59 UTC). No STOP file; work continues.

## Public state

- Repository: <https://github.com/tejas0111/virtax-python> — public `main` and
  `gh-pages`, Pages `status=built`; site, docs, fleet, replay, both MP4s
  (`200 video/mp4`), poster, captions VTT verified on 29 Dec; CI green through
  cycle 654. Latest work at cycle 654 (`7069530`).
- Primary film: <https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4>
  (1:49 actual screen recording, live 29 Dec 0.1.25/rules-13 run).
- Evidence: 24 JSON reports on real 0.1.25/rules-13 (build `14b855de77d891b0`)
  and earlier pinned 0.1.21/rules-10 bundle; both pass offline verifier; film
  manifest passes 8 hashed files (exact REPORT row validation).
- Test suite: **1,297 passed, 2 skipped, 1 xfailed** (1,298 collected); gate
  `scripts/check.sh` ALL CHECKS PASSED at cycle 654 in 215.4 s.

## Source sync

- Vendored protos and generated stubs synced to upstream `v0.1.27` (30 Dec
  2026, rules 15); `check_proto_parity.py` → 30/30 descriptors byte-identical
  to official 0.1.27; `differential.py` → 27/27 checks agree against official
  0.1.27; dev pin `virtax==0.1.27`.
- Live evidence stays pinned to 0.1.25/rules-13 historical run; capacity gate
  supports rules 1–13, newer rules fail closed `unsupported_version`.
- Fresh boxd live checks on wide-bay (0.1.25/rules-13, current source/scripts):
  conformance 13/13; guest-hooks verified; `live_fleet_recovery.py` consistent;
  `live_transaction_fleet.py` consistent in 204.42 s (pre-cut 5,391 → restored
  5,399 equal → next 5,400 accepted; independent missing 1,313; cleanup ok).
  `live_fork_continue.py` consistent in 107.998 s (205 → 206 over TCP) and
  `live_session_continue.py` consistent in 37.789 s (session continued 162 →
  166 while the original reached 260); `live_transaction.py` consistent
  61.58 s; `live_fleet_cut.py` consistent with 3 points; new concurrent SQLite
  workload consistent in 149.37 s (8 clients/max 9 active; independent 146 vs
  289 rows with 173/184 window acks missing from web and 30 from db; fair
  immediate back-to-back trials 2/2 diverged (1,137 vs 1,275; 1,752 vs 1,916);
  restored db log replayed over the restored network repaired the fork to
  289/289/289 equal payload-digested rows (143 repaired per derived tier, 0
  conflicts); Fleet Cut 36 client-visible busy refusals, restored equal 2,617
  payload-digested rows, fresh restored network path 64-order batch to equal
  2,681 rows; run JSON embeds raw rows, drain-race regression, recovery
  idempotence and conflict reporting tested locally).

## Cycle 651–654 changes

- Reference admission fence hardened (ownership during quiesce, certified
  resume, membership binding, replay rejection, fail-closed corrupt state,
  persisted transitions, expired-deadline failure) with regression tests.
- Guest service: RPC deadline begins before `_operation` acquisition; pinned
  compensation timeout across reconfiguration; full clone history.
- Client: async fork `keep_point`/`point_out`, fork cleanup on boot-disk
  validation failure, async exit-status cache immediate return.
- Live scripts: refusal-gated stops, cleanup registration ordering, torn flag
  accumulation, non-positive busy check, status timeout/error retention.
- Site: copy commands only, replay probe parents/lane/ranks/confirmation and
  tab focus/arrow navigation, captions tracks, mobile overflow/scroll offsets,
  disclosure of rolled-back 11th ack, refreshed screenshots.
- Docs/verifier/packaging: corrected TCP 2–251 claim, horizon false claim,
  recovery timing labels, quickstart cleanup, REPRODUCE staging, exact REPORT
  row validation, sdist inclusion/skip guards, OFL licenses, CI launcher path,
  proto/adapter wording.

## Judge panel (fresh three-subagent, cycle 654)

- Cycle 657 sponsor **26/30** (use 9, difficulty 9, build 8), veteran **9/8/8
  = 25/30**, skeptic **8.3/10** after the concurrent SQLite addition; top flaws
  fixed in cycle 658 (atomic fence lock, payload digests, client-visible busy
  count, fresh restored network path) and rerun live: 8 clients/max 9 active,
  independent 146 vs 289 rows with 173/184 window acks missing from web and 30
  from db, db-log recovery repaired 146/146/289 -> 289/289/289 equal, fair
  immediate back-to-back 2/2 diverged, Fleet Cut 36 client-visible busy
  refusals and equal 2,617 payload-digested rows, fresh restored network path
  64-order batch to equal 2,681 rows.
- Cycle 658 panel: sponsor **26/30** (9/9/8), veteran **23/30** (8/7/8), skeptic **8.3/10** overall; verifier checks, payload-digest test, report contradiction and demo output fixed in cycle 660.
- Cycle 654 sponsor engineer: **25/30** (use 9, difficulty 8, build 8) — strongest: Fleet
  Cut + 208→209 restored-fork continuation. Worst flaws: workload too
  accommodating/serial (suggest real concurrent multi-guest DB workload); TCP
  continuity headline is one-guest loopback; paired benchmark confounded.
- Skeptical user: overall **8/10** (use 9, difficulty 9, quality 8.5, usability/
  trust 6) — worst flaws: guarantee wording ahead of evidence; proof combines
  distinct experiments; presentation buries product; live site clarity.
- Veteran judge (replacement): **9/8/9 = 26/30**; original veteran **8/8/8 = 24/30** (both from scratch; 0.1.27 source sync included).

## Highest-value next targets

1. ~~Real concurrent/multi-writer database workload on the real cluster~~ —
   shipped cycle 657 and hardened cycles 658/661: eight concurrent clients,
   three SQLite WAL files, atomic drain, raw-row verifier evidence, equal
   2,617-row restore and fresh restored-network 64-order batch to 2,681 rows;
   recovery from restored db log repairs partial commits (146/146/289 -> 289).
2. Finish fresh fork/session live rechecks and record in `evidence/README.md`
   source-delta note.
3. Reduce first-screen overload on README/site (one primary proof path, less
   duplicate historical evidence); keep quickstart and verification immediate.
4. If billing/API allows a second host, multi-worker Fleet Cut/capacity proof;
   otherwise keep the disclosed single-worker scope.
5. Rebuild/push a fresh guest-service image mirror from current source and note
   expiry; ttl.sh tags are temporary.
