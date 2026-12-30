# Orchestrator state

_Updated: 30 Dec 2026 ~18:55 UTC. Deadline: 2 Jan 2027 23:59 CET / 22:59 UTC (~76 h)._

## Bet

Win the virtax holiday hackathon by proving **consistent, application-aware
checkpoint/restore of concurrent stateful workloads across networked
microVMs** on real virtax clusters: Fleet Cut + transactional fence +
concurrent SQLite recovery, verified by reproducible offline artifacts and a
real single-node cluster, packaged with an SDK, site, film and submission.

Official rules summary: `docs/brief.md`. No STOP file present.

## Release status

| Item | State | Evidence |
| - | - | - |
| Public repo | `main` pushed through `6371348`; GitHub Actions CI verified `success` | https://github.com/tejas0111/virtax-python |
| Responsive site | `gh-pages` pushed through `5d07e72`; Pages verified `built`, live v11 homepage checked | https://tejas0111.github.io/virtax-python/ |
| Launch film | verified, 8 hashed files, plays `video/mp4` 200 | `assets/live-fleet-0125.mp4`, `verify_evidence.py --film` |
| Clean repo / tests | ALL CHECKS PASSED: 1,317 passed, 2 skipped, 1 xfailed in 339.97 s (1,320 collected, cycle 672) | `scripts/check.sh` |
| Proto/SDK parity | 30/30 descriptors byte-identical to official 0.1.27; 27/27 semantic checks | `scripts/check_proto_parity.py`, `scripts/differential.py` |
| Real 28 Dec bundle | 24 JSON verified; conformance 13/13; Fleet Cut 5,404/5,404/5,404 | `evidence/cluster-2026-12-28-0125/` |
| Concurrent SQLite v11 | `wide-bay` consistent in 230.917 s, cleanup ok, 0 errors; spaced 135 vs 276, 145/154 missing web, 4/154 missing db; 5/5 immediate pairs diverged; replay 276/276/276 equal (141 repaired/tier, 0 conflicts) | `docs/demo/concurrent-2026-12-30/` |
| Fleet Cut v11 | 27 busy refusals; 42,112 equal rows per tier covering 41,984 pre-cut + 128 window acks; 64 fresh orders → 42,176 equal per tier | `docs/CONCURRENT_SQLITE.md` |
| Concurrent verifier | PASS, 3 hashed files (JSON, report, raw log); 13 ordered events, timestamps and stdout summary checked; 149 verifier tests passed; FreeAI READY | `scripts/verify_evidence.py --concurrent --explain` |
| Fail-closed Fleet Cut default | code + tests + docs + recording regenerated; reviewer signed off | `src/virtax_flow/fleet.py`, `docs/FLEET_CUT.md`, `tests/test_fleet_cut.py` |
| Submission package | draft ready; user must file official form (never auto-submit) | `docs/SUBMISSION_FORM.md` |
| Useful extra | CLI, SDK, verifier `--film`/`--concurrent`, reconciler/fence/capacity tools | `README.md`, `src/virtax_flow/` |

## Recent judges (fresh blind panels)

| Cycle / HEAD | Sponsor (30) | Veteran (30) | Skeptic |
| - | - | - | - |
| 658 `4553cda` | 26 (9/9/8) | 23 (8/7/8) | 8.3/10 |
| 662 `c588449` | 27 (9.5/9/8.5) | 25 (8/8/9) | 8.7/10 |
| 663 `0e40a0b` | judge spawn permission-rejected | — | — |
| 667 `a4a4fbb` | 25 (9/8/8) | 25 (9/8/8) | 7.0/10 |
| 668 `8f15b42` | 26 (9/9/8) | 22 (7/8/7) | 8.3/10 |
| 670 `8cc3703` | 27.5 (9.5/9/9) | 23 (8/7/8) | 8.4/10 |
| 672 `8dc50f1` | 26 (9/9/8) | 23 (8/7/8) | 8.6/10 |

Final blind panel: Astra (sponsor and skeptic), FreeAI (veteran). Mean
~24.9/30 before `6371348`. No competitor rank is supported.

## Decisions

- Protos/stubs synced to official **virtax 0.1.27 (rules 15)**; live evidence
  remains pinned to historical 0.1.25/rules-13 and 0.1.21/rules-10 bundles and
  clearly labeled.
- `fleet_cut()` now defaults `require_quiesce_commands=True` (fail-closed);
  protocol-only callers must pass `require_quiesce_commands=False` /
  `--checkpoint-only`. Commands still prove execution, not app consistency.
- Concurrent workload stores raw `(id, payload)` rows + ack id sets in run JSON;
  verifier independently recomputes digests, counts, coverage and retained
  payloads.
- Transaction recovery: db is the durable write-ahead log; restored web/cache
  replay missing rows over the restored network (idempotent, conflict-reporting).
- Never auto-submit; never expose secrets; no fabricated metrics.

## Backlog (ranked by expected judge gain)

1. ~~v9 recovery + v10 fair immediate concurrent control~~ done: live 149.37 s,
   fair 2/2 diverged, recovery 146/146/289 -> 289/289/289, Fleet Cut 2,617
   equal, fresh batch 2,681 equal.
2. ~~Merge fail-closed default + recovery changes; full gate; push; verify CI/Pages~~ done (`4c0e01c`).
3. ~~Fresh blind judge panel and judge-path fix~~ done (cycle 667): v10 report and offline verifier first.
4. ~~Refresh ttl.sh guest image tags~~ re-pushed 15:22 UTC same digest `18ce36ba…`; 4h/24h TTL extended.
5. ~~Cycle 668 verifier and docs fixes~~ done (`69cd4d8`): unique, disjoint
   Fleet Cut acknowledgment IDs with matching counts and restored coverage;
   three tamper tests; explicit db-log limits, `python3` quickstarts, live vs
   committed evidence instructions, refreshed screenshots and test counts.
6. ~~Fix duplicate-ID false acknowledgments~~ done (`a4a6260`): conflicting
   payloads rejected, identical retries idempotent. Local TCP regression checks
   passed; FreeAI verifier **READY**. The v10 run predates this fix.
7. ~~Confirm final CI and Pages~~ done: CI `success`, Pages `built`.
8. ~~Live v11 rerun, raw log and five fair trials~~ done (`cae74d2`):
   hardened guest on `wide-bay`, driver stdout/stderr retained, published and verified.
9. ~~Blind panel on `8cc3703` and skeptic fixes~~ done (`5db081c`): streamed
   log cross-check, checked `--explain` results, four tests, corrected submission
   chronology, v11 homepage with raw log link and refreshed screenshots.
10. ~~Final panel and verifier hardening~~ done (`6371348`): non-decreasing
    ISO-8601 timestamps, stdout summary checks, seven regression tests,
    refreshed docs and screenshots, CI and Pages verified.
11. **Next: final handoff.** Recheck public links and `docs/SUBMISSION_FORM.md`;
    the user files the official form.

## Blockers

- Repair cannot restore the 4 of 154 window IDs absent from the db checkpoint.
- The operator captured the raw log and generated the hashes; no external attestation.
  The comparison is asymmetric: five immediate independent trials on one stream
  versus one coordinated cut, not a frequency estimate.
- Single physical worker on boxd org (third machine refused without payment
  method): multi-worker failover untested on real hardware; documented.
- The workload requires a cooperative fence that refuses new requests with `busy`.
- Official submission form requires the user to file it.
