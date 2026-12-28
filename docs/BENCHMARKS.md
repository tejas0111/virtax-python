On three guests per trial, independent captures always ran first. The first
reads after restore agreed on all three epochs in **5/10 independent trials**
and **10/10 Fleet Cuts**. This is not a capture-time tear rate: independent
consumers could advance before the read, while fenced writers waited for
Resume. It is not an order check; those results come from another experiment
below.

| Timed phases (n=10 per arm) | Independent | Fleet Cut |
| --- | ---: | ---: |
| Combined median | 3.200 s | 4.784 s |
| Combined p95 | 3.473 s | 8.260 s |

The ratio of the two sample medians implies **49.5% more combined time**,
not a production overhead estimate. [Trial data and metric definition](../evidence/cluster-2026-12-26/fleet-paired-benchmark.json).

## Acknowledged-order outcomes

Both strategies preserved all pre-capture acknowledgments. Independent
captures left ledgers at 5/25/45 (same pre-capture counts, no next write).
Fleet Cut ledgers ended 4,663/4,663/4,663 with order 4,664 persisted on
all three tiers.

## First-read epoch agreement

Both methods started with identical pre-capture epochs. After restore:
- Independent: 5/10 pairs had matching epochs across all three tiers
- Fleet Cut: 10/10 pairs had matching epochs across all three tiers
- The difference reflects fenced writers waiting for Resume vs independent
  consumers potentially advancing before the read — not a capture-time tear
  rate.

[Trial data and metric definition](../evidence/cluster-2026-12-26/fleet-paired-benchmark.json).
