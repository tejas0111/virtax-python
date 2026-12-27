# Judge Score

## Scores (1-10, starting at 5 base)

| Criterion | Score | Evidence |
|---|---|---|
| **Evidence Integrity** | **8/10** | 24/24 JSON files pass `verify_evidence.py` (build `8c7846ee18fee6db`); comprehensive real-cluster coverage (conformance 13/13, benchmark, differential, capacity-gate, fleet-cut, horizon, schedules, guest-hooks, session-continue-live, transaction-fleet, transaction-live, lineage); tamper tests exist; backward compat: 0.1.23 client speaks 0.1.21 protocol on real hardware (13/13 conformance passed). Pinned to 0.1.21 rules; not re-capturable on 0.1.23 without cluster rebuild. |
| **Fleet Cut Correctness** | **8/10** | Real-cluster proven: 4,649/4,649 pre-cut acknowledgments preserved across three tiers; restored forks resume live processes and accept order 210 equally on all tiers; established TCP connection (port 53518, acks 183→203) survives fork restore with all three ledgers equal; 3 SIGKILL recovery drills each recovered twice with both writers advancing; documented capture policy: back-to-back independent captures lose 110/111 orders from earliest tier (~4.1s apart) — expected without Fleet Cut. |
| **Capacity Gate** | **6/10** | Rules 1–12 supported; real-cluster deficit detection with `advice` recommending 1 additional worker; min-cut explanation with flow values; inventory tests and exhaustive oracle check small cases; rules 11/12 handled (disk_lost, doubtful blockers). Minus: single-worker real cluster limits multi-worker placement/failover validation; rules 11+ add `disk_lost`/`point_disk_lost` complexity. |

## 3 Worst Flaws

1. **Evidence pinned to virtax 0.1.21 (rules 10)** — not re-capturable on 0.1.23 without full cluster rebuild; upgrade notes confirm irreversible rules progression (10→11→12) and worker host module swaps required.
2. **Single-worker real cluster** — multi-worker capacity gate placement/failover untested on real hardware; all real-cluster numbers (including capacity deficit) come from one KVM host with one worker.
3. **Back-to-back independent captures inherently lose acknowledged orders** — 110/111 capture-window acks lost from earliest tier even ~4.1s apart; this is expected/documented but means independent captures are not a restore strategy for order preservation.

## Rank

**Top tier** — this is a strong hackathon entry that addresses all three core criteria with real-cluster evidence, comprehensive 24-report verifier, and innovative Fleet Cut + capacity gate design. Ranks among the highest-per submissions.

## One Feasible Improvement

**Re-capture evidence on virtax 0.1.23 real cluster** — demonstrate full backward/forward compatibility, validate rules-12 capacity gate features (disk_lost, doubtful, point_disk_lost), and re-capture the 24 JSON reports on the target build. This would lift the evidence criterion from 8→9/10 and validate the claimed 0.1.23 synergy across all three official criteria.