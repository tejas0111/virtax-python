# Orchestrator state

_Updated: 30 Dec 2026 ~17:20 UTC. Deadline: 2 Jan 2027 23:59 CET / 22:59 UTC (~78 h)._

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
| Public repo | `main` pushed through `a4a6260`; GitHub Actions CI verified `success` | https://github.com/tejas0111/virtax-python |
| Responsive site | `gh-pages` pushed through `ae87c78`; Pages verified `built` | https://tejas0111.github.io/virtax-python/ |
| Launch film | verified, 8 hashed files, plays `video/mp4` 200 | `assets/live-fleet-0125.mp4`, `verify_evidence.py --film` |
| Clean repo / tests | ALL CHECKS PASSED: 1,302 passed, 2 skipped, 1 xfailed in 265.53 s (cycle 669) | `scripts/check.sh` |
| Proto/SDK parity | 30/30 descriptors byte-identical to official 0.1.27; 27/27 semantic checks | `scripts/check_proto_parity.py`, `scripts/differential.py` |
| Real 28 Dec bundle | 24 JSON verified; conformance 13/13; Fleet Cut 5,404/5,404/5,404 | `evidence/cluster-2026-12-28-0125/` |
| Concurrent SQLite v10 + recovery + fair control | live verified 149.37 s, cleanup ok; independent 146 vs 289, 173/184 missing web, 30/184 missing db and unrecovered; fair immediate back-to-back diverged 2/2; db-log recovery -> 289/289/289 equal (143 repaired/tier); Fleet Cut 36 busy, 2,617/2,617/2,617 equal; fresh network 2,681/2,681/2,681 | `docs/demo/concurrent-2026-12-30/` |
| Fail-closed flock / recovery verifier | verifier passes concurrent artifact; focused tests 167 passed | `scripts/verify_evidence.py --concurrent` |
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

Cycle 668 used Astra (sponsor and skeptic) and FreeAI (veteran) only. Mean
~24.3/30, **before** `69cd4d8`. FreeAI verifier: **READY**. All 17 tests
collected in the project venv; the three system-Python collection errors
were specific to the preinstalled `~/.local` SDK.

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
8. **Next:** evaluate a fresh live run with a retained raw execution log and
   a larger fair-control sample.
9. **Handoff**: confirm `docs/SUBMISSION_FORM.md` current; user files form.

## Blockers

- Repair cannot restore the 30 of 184 window IDs absent from the db checkpoint.
- Evidence is self-attested; raw rows are available but not a raw v10 run log.
  Two immediate trials demonstrate divergence, not its frequency.
- Single physical worker on boxd org (third machine refused without payment
  method): multi-worker failover untested on real hardware; documented.
- Application-cooperative fence remains required for certified drains;
  documented.
- Official submission form requires the user to file it.
