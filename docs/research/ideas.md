# Idea generation and the adversarial filter

Methods: **C** combination (sponsor capability × pain), **I** inversion,
**X** constraint (90 seconds / one screen / zero setup), **A** analogy from
another field. Generated during this hackathon, filtered below.

## 43 raw ideas

| # | Idea | Method |
| - | - | - |
| 1 | Python SDK over the control API, with a fake control plane for tests | C |
| 2 | Fork-per-shard CI: fork a warm VM for each test shard | C |
| 3 | Instant preview environment from a template point for each PR | C |
| 4 | Memory-snapshot debugger: capture on crash, inspect offline | C |
| 5 | Agent sandbox with a checkpoint after every tool call | C |
| 6 | Warm database branches from a point of a database VM | C |
| 7 | Hibernating dev boxes, woken by a request to their host | C |
| 8 | Point diff: what changed between two points of a machine | C |
| 9 | Placement plugin for spot/interruptible workers | C |
| 10 | Guest service that flushes writes before a capture | C |
| 11 | Host metadata service at 169.254.169.254 | C |
| 12 | eBPF egress auditor for a network | C |
| 13 | Metering / chargeback plugin | C |
| 14 | Terraform provider from the control API | C |
| 15 | Pinned-layer warm pool for instant starts | C |
| 16 | GitHub Action that runs jobs in virtax VMs | C |
| 17 | Rollback-as-a-service with a traffic switch | C |
| 18 | Log-shipper host service | C |
| 19 | A `vx` TUI | C |
| 20 | Disk/layer garbage collector for unused disks | C |
| 21 | A debugger that explains instead of finds | I |
| 22 | A deploy tool that never redeploys: switch traffic to a fork | I |
| 23 | A backup that is a machine you can wake | I |
| 24 | An environment that forgets nothing: fork from any past point | I |
| 25 | A sandbox that starts before you ask (pre-warm from pins) | I |
| 26 | A CI that reruns only the failed step, from its point | I |
| 27 | A cloud you can unplug: a single-server virtax appliance | I |
| 28 | A mock that is the real API (the fake control plane) | I |
| 29 | One-command `fork` CLI | X |
| 30 | Zero-setup GitHub Action | X |
| 31 | One-screen VM timeline UI | X |
| 32 | A 90-second demo-only entry | X |
| 33 | One-file homelab installer | X |
| 34 | SDK demo with no cluster at all | X |
| 35 | A single Python file: fork, compare, expose a port | X |
| 36 | Git for VMs: branch, diff, merge points | A |
| 37 | Game-replay scrubber for a machine's timeline | A |
| 38 | Accounting ledger for points | A |
| 39 | Aviation checklist for the VM lifecycle | A |
| 40 | Air-traffic-control placement view | A |
| 41 | Flight recorder for a machine | A |
| 42 | Undo button for production | A |
| 43 | Checkpoint/restore HPC pattern for CI | A |

## Themes

- **Client and tooling** (1, 14, 19, 28, 29, 34, 35): make virtax usable from
  Python and testable without a cluster.
- **Branch and fork workflows** (2, 3, 4, 6, 8, 17, 21, 22, 23, 24, 26, 36, 37,
  41, 42, 43): points are the primitive no other platform has; everything here
  is a different user of "fork a running machine".
- **Agent sandboxes** (5, 15, 25): checkpoint/branch the environment, not just
  the process.
- **Platform extensions** (9, 10, 11, 12, 13, 18, 20): host/guest services,
  placement, metering.
- **Single-server and homelab** (27, 33).
- **Scheduling and observability** (38, 40).

## Top 15, attacked as a judge who has seen 200 submissions

| # | The strongest objection | Answer in one sentence, or kill |
| - | - | - |
| 1 | "It is a port of two SDKs that already exist; where is the hard part?" | Python has no client at all, and this one implements the hard semantics (bidi exec, typed details, event waits) plus a protocol-faithful fake nobody has in Python. **Survives.** |
| 2 | "CI sharding is a crowded market; the VM is just the runtime." | The fork skips environment setup, which is most of CI time, and only virtax can fork a warm VM. **Survives**, but needs a real workload to prove it. |
| 3 | "Vercel-style preview environments are solved." | The preview is a *fork of production state*, memory included, not a rebuild. **Survives, weak.** |
| 4 | "Where is the actual bug it catches?" | It catches any bug that only reproduces once, because the memory is captured, not replayed from logs. **Survives**, but the demo needs a real failure. |
| 5 | "Agent sandboxes are the most crowded AI demo of the year." | Ours branches a VM mid-run, which container sandboxes cannot do. **Survives**, but it is an app, not the platform. |
| 6 | "Diffing disks is slow and the output is noise." | The point's layers are copy-on-write, so a diff is cheap; show one config drift in 90 seconds. **Survives, demo-weak.** |
| 7 | "Neon already branches Postgres." | It is a database product; virtax can branch *any* machine, but this needs a real DB to be convincing. **Survives, unverifiable here.** |
| 8 | "A Terraform provider is boilerplate over one gRPC API." | Killed: the API is one surface and a provider is a mapping exercise. |
| 9 | "Cold starts are a benchmark, not a demo." | Pins make a start instant on every worker, which is a number a judge understands. **Survives, demo-weak.** |
| 10 | "cloud-init already does metadata." | Killed: no new capability. |
| 11 | "eBPF needs root and a cluster; can you even run it?" | Not in this environment, and it cannot be demonstrated without a real cluster. **Killed on feasibility.** |
| 12 | "Billing is boring in a demo." | Killed: a judge cannot feel it in 5 seconds. |
| 13 | "That is two `vx` commands with a script." | Killed: no new primitive. |
| 14 | "A GitHub Action is a wrapper around the CLI." | Killed: it is packaging, not engineering. |
| 15 | "A CLI wrapper is a weekend project." | Killed: no depth. |

Survivors: 1, 2, 3, 4, 5, 6, 7, 9. Scored in
[decision.md](decision.md).
