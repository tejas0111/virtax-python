# Orchestrator state

_Updated: 30 Dec 2026 ~16:10 UTC. Deadline: 2 Jan 2027 23:59 CET / 22:59 UTC (~79 h)._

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
| Public repo | `main` pushed through `9a235c5`; final CI check pending after the cycle 667 log commit | https://github.com/tejas0111/virtax-python |
| Responsive site | v10 concurrent recovery and 2/2 fair immediate splits; Pages built | https://tejas0111.github.io/virtax-python/ |
| Launch film | verified, 8 hashed files, plays `video/mp4` 200 | `assets/live-fleet-0125.mp4`, `verify_evidence.py --film` |
| Clean repo / tests | gate 1,297 passed, 2 skipped, 1 xfailed in 365.31 s (cycle 667) | `scripts/check.sh` |
| Proto/SDK parity | 30/30 descriptors byte-identical to official 0.1.27; 27/27 semantic checks | `scripts/check_proto_parity.py`, `scripts/differential.py` |
| Real 28 Dec bundle | 24 JSON verified; conformance 13/13; Fleet Cut 5,404/5,404/5,404 | `evidence/cluster-2026-12-28-0125/` |
| Concurrent SQLite v10 + recovery + fair control | live verified 149.37 s, cleanup ok; independent 146 vs 289, 173/184 missing web; fair immediate back-to-back diverged 2/2; db-log recovery -> 289/289/289 equal (143 repaired/tier); Fleet Cut 36 busy, 2,617/2,617/2,617 equal; fresh network 2,681/2,681/2,681 | `docs/demo/concurrent-2026-12-30/` |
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

The cycle 667 panel reviewed the **pre-fix** judge path. All three used
`general` because custom judge names were permission-denied. Subsequent work
is Astra/FreeAI only. Astra fixed the stale review guide and test counts in
`9a235c5`; FreeAI returned **READY**. No post-fix panel score is claimed.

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
   equal, fresh batch 2,681 equal; gate 1,297 passed.
2. ~~Merge fail-closed default + recovery changes; full gate; push; verify CI/Pages~~ done (`4c0e01c`).
3. ~~Fresh blind judge panel and judge-path fix~~ done (cycle 667): v10 report and offline verifier first; 1,297 passing tests across judge docs.
4. ~~Refresh ttl.sh guest image tags~~ re-pushed 15:22 UTC same digest `18ce36ba…`; 4h/24h TTL extended.
5. **Final CI**: check the run after the cycle 667 log commit is pushed.
6. **Handoff**: confirm `docs/SUBMISSION_FORM.md` current; user files form.

## Blockers

- Evidence is self-attested; raw rows are available but not a raw v10 run log.
  Two immediate trials demonstrate divergence, not its frequency.
- Single physical worker on boxd org (third machine refused without payment
  method): multi-worker failover untested on real hardware; documented.
- Application-cooperative fence remains required for certified drains;
  documented.
- Official submission form requires the user to file it.
