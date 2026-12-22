# virtax performance, as the sponsor measured it

Source: <https://docs.virtax.dev/internals/performance.md>, read 2026-12-22.
Build `e446862e`, measured December 2026 by virtax's nightly suite on their own
cluster: two AMD EPYC 9354 workers (755 GiB each), one EPYC 4245P control and
ingress host, NVMe/TCP shared storage. These are **the sponsor's published
medians**, not measurements of ours. Their page also says a single slow run can
move a median of three, and gives each figure's number of runs.

## The figures that matter for this entry

| Action | Median | Note |
| - | - | - |
| Cold boot, `oci` | 0.685 s | 1 processor, 2 GiB, until it answers |
| Start a stopped machine | 0.709 s | until it answers |
| **Capture a point** | **0.118 s** | a snapshot with memory, until ready |
| **Start from a point** | **0.087 s** | until it answers with the point's memory |
| **Disk copy** | **0.052 s** | a 10 GiB disk with 2 GiB written |
| Hibernate, wake | 0.155 s, 0.093 s | 2 GiB machine |
| Move (live migration) | 0.124 s | idle 2 GiB; paused 18.0 ms |
| Exec | 6.4 ms | `vx machine exec ... true` |

Under an hour of concurrent load (29,965 calls): create from a point p50
0.32 s, capture p50 0.15 s, disk copy p50 0.15 s.

## Why this matters

A fork in this SDK is capture, disk copy and start from the point. By the
sponsor's own medians those are 0.118 s, 0.052 s and 0.087 s, against 0.685 s
for a cold boot - and the fork resumes with the processes that were running,
which a boot cannot. That is the argument for a warm VM per test, and for
running a plan in several branches: the alternatives are cheap.

I quote each figure as published and do not add them up in the README, because
a sum of medians is not a measured median.
