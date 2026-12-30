# Final status report (draft for STOP / deadline)

_Last verified: 30 December 2026, ~18:55 UTC (cycle 672)._ Written so the required
on-stop / on-deadline report is ready; the submission itself is filed by the
submitter at <https://virtax.dev/hackathon/submit>.

## Entry

- **Repository:** <https://github.com/tejas0111/virtax-python> — public `main`
  verified at `6371348`; GitHub Actions CI verified `success`.
- **Live site:** <https://tejas0111.github.io/virtax-python/> — `gh-pages` pushed
  through `5d07e72`; Pages verified `built`. Live homepage checked 30 Dec:
  1,317 tests, 42,112 rows, 5/5 splits, `raw-run.log` and timestamp checks.
  Previously verified 29 Dec 2026 (site, docs, fleet, replay,
  both MP4s `200 video/mp4`, poster, captions VTT).
- **Videos:**
  - 1:49 live-run film `docs/demo/live-fleet-0125/live-fleet-0125.mp4` (site
    copy `site/assets/live-fleet-0125.mp4`) — primary; actual screen recording
    of a live 29 Dec 2026 Fleet Cut run (run JSON in that folder).
  - 87 s summary film `docs/demo/winning-proof-0125.mp4` (site copy
    `site/assets/winning-proof-0125.mp4`) — companion; motion reconstruction of
    the 28 Dec 2026 virtax 0.1.25 / rules 13 run (build `14b855de77d891b0`),
    scoped as such everywhere; public site copy verified `200 video/mp4`.
  - Earlier 87 s proof film `docs/demo/winning-proof.mp4` (site copy
    `site/assets/winning-proof-87s.mp4`) — motion reconstruction of the 26 Dec
    2026 virtax 0.1.21 / rules 10 run; kept for comparison.
  - 139.87 s live terminal archive `docs/demo/live-run.mp4` — transaction
    passed, recovery failed with `wrong-phase`; archive only, disclosed.
  - 58 s / 89 s overview films — simulated fake-plane, labelled.
- **Submission draft:** `docs/SUBMISSION_FORM.md` (paste-ready fields) and
  `SUBMISSION.md`.
- **Verification:**
  - `python3 scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain`
    → `PASS: 24 JSON files passed, build 14b855de77d891b0` (virtax 0.1.25, rules 13).
  - `python3 scripts/verify_evidence.py` → `PASS: 24 JSON files passed, build 8c7846ee18fee6db`
    (earlier pinned 26 Dec 0.1.21 / rules 10 bundle).
  - `python3 -B scripts/verify_evidence.py --concurrent --explain` →
    `PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0`
    (v11: raw-row digests/counts/coverage, recovery, five fair trials,
    retained payloads and hashes of the report, JSON and `raw-run.log`).
    `verify_concurrent()` checks all 13 progress events against the run JSON
    for phase order and metrics. ISO-8601 timestamps must include a time zone
    and be non-decreasing. The verifier discards row arrays while parsing the
    trailing stdout JSON summary and checks it against the run for status, elapsed seconds, cleanup, independent checkpoints,
    Fleet Cut and fresh writes. The seven-line `--explain` output covers the split,
    five immediate trials, recovery, Fleet Cut, fresh writes and log agreement.
    Seven new regression tests cover invalid and out-of-order timestamps,
    summary mismatches and missing or malformed summaries (1,320 tests collected
    across the suite).
    The operator captured driver stdout/stderr (20,446,685 bytes, SHA-256
    `ab467120…`). `tests/test_verify_evidence.py`: 149 passed. FreeAI verifier:
    READY, no defects found.
  - `python3 scripts/verify_evidence.py --film` →
    `PASS: film artifacts, 8 hashed files, build 14b855de77d891b0`.
  - `bash scripts/check.sh` → **ALL CHECKS PASSED** —
    **1,317 passed, 2 skipped, 1 xfailed** in 339.97 s. Secret scan clean.
    Use a roomy `TMPDIR`, e.g. `/dev/shm`, if `/tmp` is small.
  - Fresh 30 Dec live rechecks on the same 0.1.25 cluster with 0.1.27-synced
    source: conformance 13/13, guest-hooks verified, recovery consistent,
    transaction-fleet consistent in 204.42 s (5,399 equal → 5,400 accepted),
    fork-continue consistent (205 → 206 over TCP, 107.998 s), session-continue
    consistent (channel 162 → 166, original 260, 37.789 s). All cleanup ok.
  - Concurrent SQLite v11 on `wide-bay` (single worker, hardened guest):
    consistent in 230.917 s (0 errors, 8 clients/max 9 active; all 126
    pre-capture acknowledgments retained; independent web/cache 135 vs db
    276 rows, 145/154 window acks missing from web; fair immediate back-to-back
    trials diverged 5/5; db-log replay restored web/cache to the db checkpoint
    (276/276/276 equal, 141 repaired per derived tier, 0 conflicts),
    leaving 4 of 154 window IDs absent from db unrecovered;
    Fleet Cut 27 busy refusals, equal 42,112 rows including all 41,984 pre-cut
    and 128 window acks (digest `5f3206dd…`); fresh batch over the restored
    network: 64 acknowledged, 0 errors, 42,176 equal rows per tier), cleanup ok.

## Earlier evidence (28 Dec 2026, virtax 0.1.25, build `14b855de77d891b0`, rules 13)

One single-node KVM host (8 vCPU / 32 GiB), one `virtax-worker` (`worker-0`),
one ingress (`ingress-0`); three tier guests plus an external client.

- Independent back-to-back points restored web / db / cache at **6 / 34 / 42**;
  43 of 43 capture-window acknowledgments missing from the earliest tier;
  fresh stack rejected order 7.
- Staggered independent run: ledgers end 2,672 / 3,347 / 4,011; **1,337**
  missing; next order 2,673 rejected.
- Fleet Cut: 5,396 pre-snapshot acknowledgments preserved; restored equal
  **5,404 / 5,404 / 5,404**; strict prefix of 7,258 post-resume orders; fresh
  stack persisted order **5,405** on all three tiers.
- Matched Fleet Cut cut window 1.914 s: 10 acknowledgments, 1 `busy` refusal;
  8 of those 10 acks are in the restored ledgers, the other two (order numbers
  5,405–5,406) follow the prefix (per-ack timestamps in `cut_window_ack_times` show the first 8 acks, orders 5,397–5,404 matching the restored prefix, within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acks, 5,405–5,406, at the cut's return after Resume — `cut_returned_after_seconds` 1.911, 1.914 s window; `cut_window_acks_in_restored` = 8; consistent with post-Resume acknowledgment).
- Restored forks resumed stopped processes and accepted order **209** over TCP
  (208 → 209); an established TCP session continued on port 41222 from ack
  171 to 183 (original reached 251).
- Three coordinator SIGKILL full drills took 0.55 s / 0.75 s / 1.13 s (first recovery calls 0.084 / 0.245 / 0.211 s).
- Paired benchmark (observational only; 10 trials, arm order alternating):
  first-read epoch divergence 4/10 independent vs 0/10 Fleet Cut; total
  median 1.423 s vs 2.220 s. It is a first-read metric, not a capture-time
  consistency rate.
- Rules-13 capacity gate (conservative shared-layer accounting,
  `layer_accounting="conservative_shared_layers"`): two 640 MiB points,
  demand 12 → slots_exact 42, slots_known/possible 12, baseline pool fit
  (flow 12), warm deficit 12, worker loss 12/12; advice 1 additional worker.

## Blind judge panels (fresh subagents; only submission + official three criteria)

| Cycle | Sponsor engineer | Veteran judge | Skeptical user | Mean /30 |
| --- | ---: | ---: | ---: | ---: |
| 597 (pre-0.1.25) | 25 | 26 | 26 | 25.7 |
| 598 (fresh 0.1.25 bundle) | 9/9/8 = 26 | 8/8/7 = 23 | 7/6/8 = 21 | 23.3 |
| 599 (rules-13 capacity) | 9/9/7 = 25 | 9/8/7 = 24 | 6/5/7 = 18 | 22.3 |
| 600 | 9/8/8 = 25 | 8/7/7 = 22 | 7/8/6 = 21 | 22.7 |
| 601 (matched cut window) | 9/9/8 = 26 | 8/7/7 = 22 | 8/7/8.5 = 23.5 | 23.8 |
| 603 (film scoping) | 9/8/8 = 25 | 9/7/7 = 23 | 7/8/6 = 21 | 23.0 |
| 604 | 9/9/7 = 25 | 8/8/6 = 22 | 7/7/8 = 22 | 23.0 |
| 611 (0.1.25 film) | 9/9/8 = 26 | 7/7/8 = 22 | 8/9/7 = 24 | 24.0 |
| 612 (staggered-ledger fix) | 9/9/8 = 26 | 8/7/6 = 21 | 9/8/9 = 26 | 24.3 |
| 614 (timestamped cut window) | 9/9/8 = 26 | 9/8/7 = 24 | 8/7/7 = 22 | 24.0 |
| 616 (make_manifest + reproduce docs) | 9/9/8 = 26 | 8/8/7 = 23 | 8/8/9 = 25 | 24.7 |
| 618 (evidence-number tests) | 9/9/8 = 26 | 8/7/7 = 22 | 7/8/6 = 21 | 23.0 |
| 620 (rules-13 incomplete-RAM fix) | 8/9/7 = 24 | 8/8/6 = 22 | 8/9/8 = 25 | 23.7 |
| 622 (cleaned state) | 8/8/7 = 23 | 8/8/6 = 22 | 8/7/9 = 24 | 23.0 |
| 624 (blind panel; verifier/site hardening queued) | 7/8/6 = 21 | 9/8/7 = 24 | 7/8/6 = 21 | 22.0 |
| 625 (verifier provenance + site readability) | 8/7/7 = 22 | 8/8/7 = 23 | 6/7/6 = 19 | 21.3 |
| 627 (actual live screen-recording film) | 8/8/7 = 23 | 8/7/7 = 22 | 8/9/8 = 25 | 23.3 |
| 629 (benchmark/session docs + overhead disclosure) | 8/8/7 = 23 | 8/7/6 = 21 | 8/8/8 = 24 | 22.7 |
| 630 (current screenshots, trimmed package, refreshed image tags) | 8/8/8 = 24 | 8/7/8 = 23 | 8/8/7 = 23 | 23.3 |
| 631 (film manifest + --film verifier; live timeout fix) | 8/7/7 = 22 | 9/7/8 = 24 | 8/8/7 = 23 | 23.0 |
| 632–633 (raw-log cross-checks, boundary wording, committed raw capture) | 8/8/8 = 24 | 8/8/7 = 23 | 8/7/7 = 22 | 23.0 |
| 634 (final wording; raw-log extras + TRANSACTION fix queued) | 8/6/7 = 21 | 9/8/8 = 25 | 9/8/7 = 24 | 23.3 |
| 636 (raw-log cross-checks + docs audit fixes; stray log removed in 455462a) | 8/7/5 = 20 | 9/8/8 = 25 | 8/8/6 = 22 | 22.3 |
| 637 (site branding fix; clean tree; 1,290 tests) | 8/7/7 = 22 | 9/8/8 = 25 | 8/6/7 = 21 | 22.7 |
| 638 (README slimming + explore timeout hardening queued) | 9/7/7 = 23 | 8/7/7 = 22 | 7/6/7 = 20 | 21.7 |
| 639 (source-delta note; README 291 lines; clean gate) | 9/7/8 = 24 | 8/7/7 = 22 | 9/8/8 = 25 | 23.7 |
| 640 (raw-capture manifest consistency; site API table names) | 8/8/8 = 24 | 7/7/8 = 22 | 8/7/6 = 21 | 22.3 |
| 641 (rerun-duration note, broken links, spec command name) | 8/7/7 = 22 | 8/7/8 = 23 | 7/7/6 = 20 | 21.7 |
| 642 (primary narrative stripped of 26 Dec numbers) | 8/6/6 = 20 | 9/7/8 = 24 | 8/8/5 = 21 | 21.7 |
| 643 (manifest regeneration note; no old-number drift) | 8/8/7 = 23 | 8/7/7 = 22 | 8/7/8 = 23 | 22.7 |
| 644 (make verify; log terminology; session-doc reconciliation) | 8/8/7 = 23 | 8/7/8 = 23 | 8/7/7 = 22 | 22.7 |
| 645 (corrupted fence doc fixed; corruption scan; fresh guest-hooks recheck) | 7/7/5 = 19 | 8.5/8/8 = 24.5 | 9/8/7 = 24 | 22.5 |
| 646 (film REPORT claims cross-checked against run JSON) | 8/8/7 = 23 | 9/8/8 = 25 | 7/6/6 = 19 | 22.3 |
| 647 (verifier/site audits queued; clean tree) | 8/7/7 = 22 | 8/7/8 = 23 | 8/7/7 = 22 | 22.3 |
| 648 (interactive replay/fleet UX fixes from browser audit) | 8/8/7 = 23 | 6/7/5 = 18 | 8/7/7 = 22 | 21.0 |
| 649 (fresh recovery recheck; workspace cleanup; no code drift) | 9/9/7 = 25 | 8/8/7 = 23 | 8/8/7 = 23 | 23.7 |
| 650 (five runtime audit fixes: recovery certification, clone count, barrier budget, unfence error, point cleanup) | 7/7/7 = 21 | 8/8/8 = 24 | 8/7/7 = 22 | 22.3 |
| 654 (0.1.27 sync + fresh live rechecks) | 9/8/8 = 25 | 9/8/9 = 26 | 8/10 (~24) | 25.0 |
| 657 (concurrent SQLite Fleet Cut workload live) | 9/9/8 = 26 | 9/8/8 = 25 | 8.3/10 (~25) | 25.3 |
| 658 (concurrent hardening) | 9/9/8 = 26 | 8/7/8 = 23 | 8.3/10 (~25) | 24.7 |
| 662 (before recovery/fail-closed/fair fixes) | 9.5/9/8.5 = 27 | 8/8/9 = 25 | 8.7/10 (~26) | 26.0 |
| 667 (`a4a4fbb`, before judge-path fix) | 9/8/8 = 25 | 9/8/8 = 25 | 7.0/10 (~21) | 23.7 |
| 668 (`8f15b42`, before verifier and recovery wording fixes) | 9/9/8 = 26 | 7/8/7 = 22 | 8.3/10 (~25) | 24.3 |
| 670 (`8cc3703`, v11 before log and chronology fixes) | 9.5/9/9 = 27.5 | 8/7/8 = 23 | 8.4/10 (~25) | 25.2 |
| 672 (`8dc50f1`, final panel before timestamp and stdout checks) | 9/9/8 = 26 | 8/7/8 = 23 | 8.6/10 (~25.8) | 24.9 |

Criteria in order: what it does with virtax, problem difficulty, engineering
quality. Skeptic scores are overall /10 and approximated to /30 in the mean.
The cycle 667 panel flagged stale results in the judge guide. `9a235c5`
pointed judges to the 30 Dec v10 concurrent-SQLite report and verifier.
Cycle 668 reviewed that judge path before `69cd4d8` tightened Fleet Cut
acknowledgment checks and clarified the limits of db-log repair.
The cycle 670 panel reviewed v11 before `5db081c` added the semantic log
check and seven-line explanation, corrected submission chronology and made
the v11 report and raw log the homepage focus. All three final reviewers
verified v11 results, docs and site on `8dc50f1`. The sponsor reran pytest
(1,310 passed before hardening), and the veteran verified all evidence sets
with `make verify`. The skeptic's feedback led to the timestamp and stdout
checks in `6371348`. See `docs/PROGRESS.md`.

**Rank:** no rank is claimed. No judge could support a competitor ranking from
independent evidence; their remarks about other public entries varied by
judge and are not used as a ranking.

## Remaining weaknesses (documented in the repository)

1. Single-worker real hardware — no multi-worker placement/failover evidence
   on real machines. Blocked: the second boxd machine runs a different kernel
   without virtualisation host-module headers; the org machine limit is 2/2
   and a request to raise it to 4 is pending.
2. Fleet Cut requires an application admission fence; without it `consistent`
   certifies the protocol, not transactional integrity.
3. Paired benchmark first-read metric favours stopped consumers; now labelled
   observational, not a capture-time consistency rate.
4. Cut-window acknowledgment timing uses per-ack timestamps (`cut_window_ack_times`) and
   `cut_returned_after_seconds` (first 8 acks within ~0.13 s, then a ~1.75 s gap, final 2 at cut
   return; `cut_window_acks_in_restored` = 8); there is no separate server-side admission log.
5. Evidence hashes are self-attested (operator-generated manifest/verifier).
6. Rules-13 capacity layer accounting is a conservative bound (inventory has
   no layer graph); incomplete inventory can yield `deficit` by tested design.
7. The 1:49 live-run film (primary) is an actual screen recording of a live 29 Dec 0.1.25 run; the 87 s summary film illustrates the checked 28 Dec 0.1.25 bundle; the earlier 26 Dec 0.1.21 film is kept for comparison. All are scoped as such.
8. The v11 artifact includes raw rows and an operator-captured driver log,
   not external attestation. The comparison is asymmetric: five immediate
   independent pairs on one write stream versus one coordinated cut do not
   establish a divergence rate. This workload requires `busy` refusals at
   the fence. Replay cannot recover the 4 of 154 window acknowledgments
   whose orders were absent from the restored db.
9. Cycle 669 fixed false acknowledgments for duplicate IDs with different
   payloads (`a4a6260`). Local TCP tests exercise conflicting payloads;
   v11 uses unique IDs. See `docs/CONCURRENT_SQLITE.md`.

## Submitter actions still needed

1. Recheck the public links, then file the official form with
   `docs/SUBMISSION_FORM.md` values at <https://virtax.dev/hackathon/submit>.
2. Optionally approve/provision a second boxd host for two-worker evidence.
