# Measured numbers (real cluster, 26–27 December 2026)

Every figure below comes from the committed reports in
[`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/) and can be checked
offline with `python3 scripts/verify_evidence.py` (24 JSON reports, build
`8c7846ee18fee6db`, rules 10). They were measured on one KVM-hosted single-node
virtax 0.1.21 cluster with **one worker** (2 vCPU / 8 GiB host); small samples and
single-worker scope apply. Nothing here is extrapolated to multi-worker clusters.

## Primitive timings (3 rounds, `benchmark.json`)

| Primitive | Median |
| --- | ---: |
| Cold boot to running | 1.815 s |
| Memory-point capture | 0.168 s |
| Disk copy | 0.005 s |
| Start from point | 0.044 s |

## Independent capture vs Fleet Cut (10 paired trials, `fleet-paired-benchmark.json`)

| Metric (n=10) | Independent | Fleet Cut |
| --- | ---: | ---: |
| Capture through ready, median / p95 | 1.856 / 2.356 s | 2.617 / 6.457 s |
| Parallel restore through first read, median / p95 | 1.128 / 1.871 s | 1.160 / 5.613 s |
| Combined timed phases, median / p95 | 3.200 / 3.473 s | 4.784 / 8.260 s |
| Trials with epoch disagreement at first restored read | 5 / 10 | 0 / 10 (all 10 matched) |

The metric is `restored_first_read_divergence` (epoch disagreement across restored
forks at each fork's first read; see the report's `metric_scope`). Fleet Cut's
coordinated drain/fence costs more wall time in this fixed-order sample and removes
the first-read disagreement.

## Acknowledged-order outcomes (`transaction-fleet.json`)

| Arm | Restored ledger ends (web / db / cache) | Capture-window outcomes |
| --- | --- | --- |
| Back-to-back independent points (~4.13 s span) | 5 / 25 / 45 | 111 acks in window; **110 missing** from earliest tier; 0 of 4 pre-capture acks missing; fresh stack rejected order 6 unchanged |
| Spaced independent points (separate run) | 2,314 / 2,885 / 3,464 | **1,146 missing** (IDs 2315–3460); fresh stack rejected 2,315 unchanged |
| Fleet Cut (`714325b322cb4e52ad4dfe9051de6b64`) | 4,663 / 4,663 / 4,663 (same SHA-256) | All **4,649** pre-cut acks preserved; strict prefix of **6,257** post-Resume orders; 1 `busy` reply; fresh stack persisted order **4,664** on all three tiers; 232.74 s total including cleanup |

## Restored state and recovery

| Proof | What was measured | Result | Duration |
| --- | --- | --- | ---: |
| `fork-continue-live.json` | Real forks from all three Fleet Cut points: stopped (`State: T`) → guest-service Resume → external client order over TCP | All tiers accepted **209 → 210** with equal ledgers; original fleet kept advancing 325 → 336 | 96.72 s |
| `session-continue-live.json` | One guest, three loopback tiers, one persistent TCP client; restored fork resumes the same connection | Same local port **53518**; contiguous acks **183 → 203**; no errors; all three ledgers equal 183 → 203; original kept serving 183 → 383 | 32.82 s |
| `fleet-recovery-live.json` | SIGKILL coordinator after first Quiesce ack / first journaled point / first Resume ack | Recovery **86 / 315 / 884 ms**; all recoveries and second passes certified their journaled `point_set` (0/0, 1/1, 2/2); writers advanced | 36.20 s |
| `horizon-sqlite.json` | SQLite migration rollback across 8 real memory points/8 warm forks | Old reader missed acknowledged `order-42` at boundary 2, recovered at boundary 3; dual-write repair passed all four boundaries for both readers | 112.95 s |
| `fleet-cut.json` | Three real guests running fenced writers | Restored epochs equal fence epochs 168 / 88 / 9; restored writers advanced to 169 / 89 / 10 after Resume; originals to 176 / 93 / 11 | 83.41 s |
| `bisect.json` | 8-step migration, cost-planned `segmented` strategy | First bad step 6 with **6 health checks / 3 points** vs 36 prefix replays (the docs’ 9-point example is the `checkpointed` strategy on the same scenario; see [BISECT.md](BISECT.md)) | 95.8 s |
| `capacity-gate.json` | One-command discovery (`--forks 3 --safety-margin-bytes 536870912 --write-manifest`) on two real 640 MiB points, 6 requested forks (3+3), one worker | `deficit`: worker has 6 slots so baseline pool and warm both fit 6/6 (both points pinned/copied to `worker-0`, `whole_on=["worker-0"]`, `issues=[]`); losing the only worker leaves 6 missing; `advice`: `additional_workers 1`, `max_confirmed_slots_per_worker 6`, `copy_points_for_warm []`, `warm_copies_for_added_workers` both point IDs, `drain_safe_workers []` | read-only |

## Multi-worker capacity model checks (synthetic inventories, not hardware)

The real cluster had one worker, so multi-worker placement is validated at the model level by automated tests:

| Check | Inventory | Result |
| --- | --- | --- |
| `test_additional_workers_recommendation_actually_resolves_deficits` | Property sweep: 1–3 workers × 1–4 slots each × demand 1–8 | Every deficit case turns to `fit` (and `additional_workers == 0`) after adding exactly the recommended workers with `max_confirmed_slots_per_worker` slots and whole copies on all workers |
| 3-worker fit (`test_three_worker_fit_survives_each_loss_and_lists_all_drain_safe`) | 3 workers × 4 slots, demand 5, whole copies on all three | `decision=fit`, `slots_needed_min {warm:0, pool:0}`, `additional_workers 0`, `drain_safe_workers ["x","y","z"]` |
| 2-worker loss deficit (`test_loss_deficit_recommends_one_more_worker`) | 2 workers × 4 slots, demand 5, whole copies on both | `decision=deficit`, `slots_needed_min {warm:1, pool:1}`, `additional_workers 1` |
| Full-stack rules-12 two-worker check (`test_real_client_rules_twelve_two_worker`) | Real `Client` over the fake control plane's socket at rules 12; 2 workers × 4 slots | Demand 4: `fit`, both workers `drain_safe_workers`; demand 5: `deficit`, missing 1, `additional_workers 1`, `issues []` |
| Full-stack rules-12 auto discovery (`test_real_client_auto_discovery_rules_twelve`) | Real `Client` + fake socket; `Point.List` + `Disk.List` | Normal disk: manifest written, `fit`, drain-safe `["x","y"]`; lost disk: `no_ready_points` (exit 2), no manifest written |
| Full-stack rules-12 warm-copy remediation (`test_real_client_apply_warm_copies_rules_twelve_full_stack`) | Real `Client` + fake socket; unpinned point; `apply_copies=True` | Starts deficit, `Point.Pin` runs, re-evaluated report `fit` with `whole_on ["x","y"]`, empty copy advice, both drain-safe |
| Real 1-worker snapshot | 1 worker × 6 slots, two 640 MiB points, demand 6 (3+3), pinned/copied to `worker-0` | Baseline pool+warm 6/6 fit; losing `worker-0` leaves 6 missing; `advice`: `additional_workers 1`, `warm_copies_for_added_workers` both IDs, `drain_safe_workers []` |

These are model checks, not real-cluster measurements; multi-worker placement/failover remains untested on physical hardware.

## Reproduce

```bash
python scripts/verify_evidence.py            # offline, stdlib only
python scripts/live_fleet_benchmark.py --trials 10 --json fleet-paired-benchmark.json
python scripts/live_fleet_recovery.py --json fleet-recovery-live.json
python scripts/live_fork_continue.py --json fork-continue-live.json
python scripts/live_session_continue.py --json session-continue-live.json
```

See [REPRODUCE_ALL.md](REPRODUCE_ALL.md) for the full 24-report procedure and
[evidence/README.md](../evidence/README.md) for scope and limitations.
