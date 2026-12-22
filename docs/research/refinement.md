# Refinement cycle: what makes it a surprise, not another SDK

The tweet (and the hackathon page) lists a Python SDK among five ideas, and
says "surprise us". A plain port is the crowded lane. These are the candidates
for a layer on top, generated with **combination** (a virtax primitive x a
workflow) and **analogy** (a pattern from another field applied to VMs).

| # | Candidate | Method | Surprise | Depth on virtax | Can build and test here | Demo in 90s | Verdict |
| - | - | - | - | - | - | - | - |
| 1 | **Speculative execution engine** (`speculate`): fork one machine N ways, run a plan in each, keep the winner | combination: points x CI/agents | high | high (points, forks, disks, ports) | yes (fake + exec handler) | high: "three futures, one winner" | **picked** |
| 2 | `vmgit`: commit/branch/diff/checkout for running machines | analogy: git objects | high | high | yes | medium | backup |
| 3 | Postgres branching manager (a DB VM, forked per PR) | combination: points x dev DBs | medium (on their list) | high | no real DB run | high | not here |
| 4 | AI agent sandbox with memory rollback per tool call | combination: points x agents | medium (crowded) | high | partly | high | not here |
| 5 | Multi-language SDK suite + conformance vectors | inversion: define the spec, not one port | medium | medium | yes | low | weak demo |
| 6 | Warm pool service (pins + placement) | combination: pins x cold start | low | high | no real cluster | medium | no |
| 7 | Metadata host service (169.254.169.254) | combination: host services | low (on their list) | medium | no cluster | low | no |
| 8 | Log-shipper host service | combination: host services | low (on their list) | medium | no cluster | low | no |
| 9 | eBPF egress auditor | combination: eBPF x network policy | medium | high | no (root, kernel) | medium | no |
| 10 | Terraform provider | inversion: IaC instead of API | low | medium | yes | low | no |
| 11 | `vx` TUI | analogy: htop | low | low | yes | medium | no |
| 12 | Flight recorder: continuous points + a rewind UI | analogy: black box | high | high | yes (fake) | high | strong, heavier |
| 13 | Exploit sandbox: point before, run untrusted code, diff after | inversion: security instead of dev | medium | high | yes | medium | good |
| 14 | VM checkout for onboarding: fork a golden dev box, hibernate when idle | combination: templates x dev environments | low | medium | yes | low | no |
| 15 | Placement plugin for spot workers | combination: placement x cost | low | high | no cluster | low | no |

## Why 1 beats 2 and 12

`speculate` is an *engine*, not a UI (2) or a recorder (12): it has measurable
outcomes (which branch won, how long each took), it generalizes to CI, agent
tool calls and canary checks, and its demo is a single sentence a judge can
repeat. It is also the deepest use of the one primitive no other platform
has: a fork of a running machine, memory included.

The SDK stays the foundation (it is what the roadmap asked for); `speculate`
is the surprise on top.
