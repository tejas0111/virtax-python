# Measured numbers

The tables below are the **28 Dec full-bundle measurements**, not the latest-tested
release check. For **31 Dec 0.1.27 / rules 15** compatibility/transaction/recovery
evidence and the separate **30 Dec concurrent workload**, see [Reproduce all](REPRODUCE_ALL.md).

## Full-bundle run — 28 December 2026 (virtax 0.1.25, build `14b855de77d891b0`, rules 13)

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

**Overhead disclosure.** On this sample Fleet Cut is slower: its median total
time is **2.220 s vs 1.423 s** for independent points (**+0.797 s**, the cost of
the coordinated fence, drain, capture and resume path), while independent
first reads diverged in **4/10** trials and Fleet Cut's in **0/10**. That is the
reliability–latency trade-off. The sample is small (10 trials, one three-guest
trio) and the ratio of sample medians is not a production overhead estimate.
[Trial data and metric definition](../evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

Honest run note: the first paired-benchmark attempt stopped at pair 6 on a
transient guest quiesce timeout (`proof-extras-partial.log`); the operator
retried the benchmark from scratch and the committed
`fleet-paired-benchmark.json` is that complete 10-trial run
(`proof-remaining.log`). The aborted attempt's partial data is not used.

### Acknowledged-order outcomes

Both strategies preserved all pre-capture acknowledgments. Independent
back-to-back points across a 1.044 s span left ledgers at 6 / 34 / 42 and
rejected order 7; 43 of 43 capture-window acknowledgments were missing from the
earliest tier (0 of 6 pre-capture acks lost). A separate staggered run restored
2,672 / 3,347 / 4,011, lost 1,337 acknowledged orders (range 2,673–4,009), and
rejected order 2,673. Fleet Cut restored 5,404 / 5,404 / 5,404, covering all
5,396 pre-snapshot acknowledgments, formed a strict prefix of 7,258 post-Resume
orders, and persisted order 5,405 equally on all three tiers. A matched
cut-window measurement from the pre-snapshot to the Fleet Cut call's return
(1.914 s) observed 10 further acknowledgments and 1 busy refusal; the restored
ledgers include 8 of those 10 acknowledgments (5,404 = 5,396 + 8) and every
pre-snapshot acknowledgment. The other 2 are not in the restored ledgers and
their order numbers (5,405–5,406) follow the restored prefix; admission is closed
until Resume, so they are acknowledged after Resume and appear among the 7,258
post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 >
restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced
window observed 1 busy reply.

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
  accepted order **209** over TCP (208 → 209 on all tiers). A restored fork
  continued the same established TCP session on local port **41222** from ack
  **171 to 183** (contiguous 172–183, total 183, no client errors) with restored
  ledgers equal (171 → 183); the original machine kept serving to **251**.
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
