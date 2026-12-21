# Decision: what to build

## Scores of the 8 survivors (1-10 each)

Criteria follow the brief: fit to the hackathon's stated judging (weighted as
equal, since it gives no weights), novelty against the winners and competitors
researched, sponsor-tool depth, 90-second demo impact, real-world usefulness
with a named user, feasibility in the remaining time, and memorability.

| Idea | Fit | Novelty | Sponsor depth | Demo | Useful | Feasible | Memorable | Total |
| - | - | - | - | - | - | - | - | - |
| **1. Python SDK + fake control plane** | 9 | 6 | 9 | 7 | 9 | 9 | 7 | **56** |
| 5. Branchable agent sandbox | 9 | 9 | 9 | 9 | 8 | 3 | 9 | 56 |
| 2. Fork-per-shard CI | 8 | 7 | 8 | 6 | 8 | 4 | 6 | 47 |
| 4. Memory-snapshot debugger | 9 | 8 | 9 | 7 | 7 | 4 | 8 | 52 |
| 3. Preview environments from points | 7 | 5 | 6 | 6 | 6 | 5 | 5 | 40 |
| 6. Point diff | 8 | 7 | 8 | 5 | 6 | 5 | 5 | 44 |
| 7. Database branches | 7 | 5 | 7 | 5 | 7 | 3 | 4 | 38 |
| 9. Pinned warm pool | 7 | 5 | 7 | 4 | 5 | 5 | 4 | 37 |

## The pick: Python SDK + fake control plane

It ties on raw points with the agent sandbox, and wins on the tie-breaker the
rules imply: an entry must **run**. Feasibility is a gate, not a nice-to-have;
the sandbox idea is more novel on paper but cannot be finished, demonstrated or
verified without a real cluster (this build environment has no KVM). The SDK
ships, runs and is proven end to end today, and it is the one entry the
sponsor's own roadmap explicitly asks for.

It also contains the best moment of the flashier ideas: the demo forks a
running machine from a point, changes the fork, compares both, and routes a
public port to the fork - the branch workflow - inside a real, tested client.

## The backup: "Branch", a branchable agent sandbox

A Python library on top of virtax: each agent step runs in a VM, every tool
call is a point, and a failed step rolls back or branches to try another
approach. It is the most memorable idea, and it becomes buildable the moment
there is a real virtax cluster. Kept as the backup because its demo needs one.

## Rejected, and why

- **Terraform provider** - a mapping exercise over one gRPC surface.
- **eBPF auditor** - cannot run or be shown here; needs root and a cluster.
- **Host metadata service** - cloud-init already exists.
- **Metering / chargeback** - invisible in 90 seconds.
- **Rollback-as-a-service** - two `vx` commands with a script.
- **GitHub Action, one-command fork CLI, TUI** - packaging, not engineering.
- **Preview environments, DB branches** - good products, but crowded and unverifiable here.
- **Point diff, warm pool** - deep but weak in a 90-second demo.

## Pre-mortem: the 7 most likely reasons this loses

1. **"It is just a port."** Judges see two SDKs already exist.
   *Change:* lead with what Python never had - bidi `exec`, typed details,
   event waits - and with the fake control plane, which no SDK ships in Python.
2. **"It never ran on virtax."** No cluster in this environment.
   *Change:* be explicit in the README; keep the client protocol-faithful and
   test against the real protos over real sockets; give a one-command path to a
   real server; never claim a cluster run that did not happen.
3. **"The demo is a terminal with no story."** 
   *Change:* the demo is a scenario (fork, change, compare, expose) with
   captions, not a feature list.
4. **"It is generated code."** 
   *Change:* document the proto pipeline, the three name fixes, and keep the
   hand-written core (errors, waits, streaming, fake) the center of the README.
5. **"Fresh clone does not work."** 
   *Change:* CI on four Python versions, a fresh-clone check, and the demo in
   CI with no cluster.
6. **"Breadth over depth: everything half-done."** 
   *Change:* the README lists what is *not* covered; the covered flows are
   tested end to end, not stubbed.
7. **"I cannot tell what is new."** 
   *Change:* a "what is new" section in the README naming every artifact, as
   the rules require, and an honest note on what is borrowed (the protos).
