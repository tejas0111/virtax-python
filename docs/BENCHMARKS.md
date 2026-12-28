# Measured numbers

## Latest run — 28 December 2026 (virtax 0.1.25, build `14b855de77d891b0`, rules 13)

Single-node KVM host (8 vCPU / 32 GiB), 2 members (`worker-0` + `ingress-0`),
one worker. Verified offline as 24 JSON files, including the rules-13
capacity-gate report and manifest. Reports are in
[`evidence/cluster-2026-12-28-0125/`](../evidence/cluster-2026-12-28-0125/).

### Paired live benchmark

Ten trials ran with arm order alternating by trial (odd: independent then
Fleet Cut; even: Fleet Cut then independent). The first reads after restore
agreed on all three epochs in **6/10 independent trials** and **10/10 Fleet
Cuts**; independent epochs diverged in **4/10**, Fleet Cut in **0/10**. This is
not a capture-time tear rate: independent consumers could advance before the
read, while fenced writers waited for Resume. It is not an order check; those
results come from the transaction-fleet experiment below.

| Timed phases (n=10 per arm) | Independent | Fleet Cut |
| --- | ---: | ---: |
| Median total | 1.423 s | 2.220 s |
| p95 total | 1.663 s | 2.378 s |

The sample is small and the ratio of sample medians is not a production
overhead estimate. [Trial data and metric definition](../evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

Honest run note: the first paired-benchmark attempt stopped at pair 6 on a
transient guest quiesce timeout (`proof-extras-partial.log`); the operator
retried the benchmark from scratch and the committed
`fleet-paired-benchmark.json` is that complete 10-trial run
(`proof-remaining.log`). The aborted attempt's partial data is not used.

### Acknowledged-order outcomes

Both strategies preserved all pre-capture acknowledgments. Independent
back-to-back points across a 1.121 s span left ledgers at 6 / 40 / 47 and
rejected order 7; 50 of 50 capture-window acknowledgments were missing from the
earliest tier (0 of 6 pre-capture acks lost). A separate staggered run restored
2,790 / 3,461 / 4,118, lost 1,326 acknowledged orders (range 2,793–4,118), and
rejected order 2,793. Fleet Cut restored 5,569 / 5,569 / 5,569, covering all
5,559 pre-snapshot acknowledgments, formed a strict prefix of 7,515 post-Resume
orders, and persisted order 5,570 equally on all three tiers. A matched
cut-window measurement from the pre-snapshot to the Fleet Cut call's return
(1.986 s) observed 12 further acknowledgments and 2 busy refusals; the restored
ledgers include 10 of those 12 acknowledgments (5,569 = 5,559 + 10) and every
pre-snapshot acknowledgment. The other 2 are not in the restored ledgers and
their order numbers (5,570–5,571) follow the restored prefix; admission is closed
until Resume, so they are acknowledged after Resume and appear among the 7,515
post-Resume orders (client acknowledgments at cut return: 5,559 + 12 = 5,571 >
restored 5,569), so no acknowledged order is lost. That timing is inferred from
order numbering and the fence protocol, not from per-ack timestamps; the fenced
window observed 2 busy replies.

### Other measured artifacts

- Benchmark medians: cold boot **1.848 s**, capture **0.0946 s**, disk copy
  **0.00205 s**, start from point **0.0231 s** (3 rounds).
- Conformance **13/13** checks passed; live dual-SDK differential against the
  official `virtax` 0.1.25 SDK reported **0 differences**.
- Schedules: violation, **2 pass / 4 fail** across 6 legal orders.
- Rollback Horizon: status `rollback-window`, first failure boundary **2**,
  recovery at **3**. SQLite horizon: consistent, old reader missed `order-42`
  at boundary 2 and recovered at 3; dual-write repair passed all four.
- Guest hooks: verified (default and command-executing follow-up).
- Fleet Cut: consistent, 3 points; fenced run **88.23 s**. Restored forks
  accepted order **209** over TCP (208 → 209 on all tiers). Established TCP
  session continued on local port **41222** with contiguous client acks
  **2–251 (251)** and restored ledgers equal.
- Coordinator recovery drills: **0.55 s** (preparing, 0 points), **0.75 s**
  (capturing, 1 point), **1.13 s** (resuming, 2 points); every journaled point
  set certified.
- Lineage: **596 events / 152 nodes**.
- Rules-13 capacity gate (conservative shared-layer accounting, two real
  equal-640 MiB points, 6 forks each = demand 12, 512 MiB margin): `deficit`,
  `issues=[]`, `layer_accounting=conservative_shared_layers`; `worker-0`
  `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool fit
  (flow 12, missing 0), warm flow 0 (missing 12), losing `worker-0` leaves 12
  missing (warm and pool deficit 12); advice `slots_needed_min {warm:12, pool:12}`,
  `max_confirmed_slots_per_worker=12`, `additional_workers=1`, both points in
  `copy_points_for_warm` and `warm_copies_for_added_workers`, both
  `warm_copy_targets` on `worker-0`, `drain_safe_workers=[]`. The points were
  created for the gate and removed afterward. The model computes physical
  slots minus distinct demanded points, then caps at demand; live node inventory increments
  `memory_given` by exactly one `shape.memory` per live machine regardless of
  shared point layers, so this is a conservative bound, not exact cluster
  fit.

## Earlier pinned run — 26 December 2026 (virtax 0.1.21, build `8c7846ee18fee6db`, rules 10)

Kept pinned for reproducibility in
[`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/) (24 JSON
files; KVM Linux 6.18, 2 vCPU / 8 GiB, 2 members, one worker).

On three guests per trial, independent captures always ran first. The first
reads after restore agreed on all three epochs in **5/10 independent trials**
and **10/10 Fleet Cuts**. This is not a capture-time tear rate: independent
consumers could advance before the read, while fenced writers waited for
Resume. It is not an order check; those results come from another experiment.

| Timed phases (n=10 per arm) | Independent | Fleet Cut |
| --- | ---: | ---: |
| Combined median | 3.200 s | 4.784 s |
| Combined p95 | 3.473 s | 8.260 s |

The ratio of the two sample medians implies **49.5% more combined time**, not a
production overhead estimate. [Trial data and metric definition](../evidence/cluster-2026-12-26/fleet-paired-benchmark.json).

Both strategies preserved all pre-capture acknowledgments. Independent
captures left ledgers at 5/25/45 (same pre-capture counts, no next write).
Fleet Cut ledgers ended 4,663/4,663/4,663 with order 4,664 persisted on all
three tiers. After restore, independent epochs matched in 5/10 pairs and Fleet
Cut in 10/10; the difference reflects fenced writers waiting for Resume vs
independent consumers potentially advancing before the read — not a
capture-time tear rate. Benchmark medians were cold boot 1.815 s, capture
0.168 s, disk copy 0.005 s, start from point 0.044 s; the real rules-10
capacity gate returned `deficit` (baseline pool and warm both 6/6 fit on
`worker-0`, one-worker loss leaves 6 missing, advice: 1 additional worker).
