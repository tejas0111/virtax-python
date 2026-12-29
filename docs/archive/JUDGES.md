# Judge simulation

Three personas score the three criteria the rules state: **what it does with
virtax**, **how hard the problem is**, **how well it is built**. Each writes
the single biggest objection. Then the lowest item is fixed and everyone
re-scores. Scores are 1-10.

> **Supersession notice (26 Dec 2026):** Iterations 1-182 predate the
> real-cluster run. The historical "never ran on a real cluster" objection is
> closed by the ten JSON reports, transcript and cluster metadata in
> [`../evidence/cluster-2026-12-26/`](../../evidence/cluster-2026-12-26/):
> conformance 13/13, live dual-SDK differential identical, guest hooks
> verified (follow-up run executes real `true` hook commands), Fleet Cut
> consistent with real writers restored at fence epochs 168/88/9 and restored
> forks advancing to 169/89/10 after Resume, a real rules-10 capacity deficit
> (4 slots vs 6 forks), two cluster smoke tests passed. The earlier scores and rankings
> below are kept as a historical log; see Iteration 183 for the post-proof
> review.

## Iteration 1

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer (virtax team) | 8 | 8 | 8 | 8.0 | "It never ran on a real cluster. The fake could be lying about the API." |
| Senior developer, serial hackathon judge | 8 | 7 | 8 | 7.7 | "A Python port is useful, but the TS and Rust SDKs already exist. Where is the new idea?" |
| Skeptical product person | 7 | 6 | 8 | 7.0 | "The video has no voiceover, and there is no live site or public repo link." |

Lowest: the product person's 6 on difficulty, then 7 on virtax fit.

### Fixes made (and the evidence)

1. **Read the virtax source instead of guessing.** `cli/src/machine.rs` shows
   `stop.grace(Duration::from_secs(grace))`; the SDK had sent nanoseconds.
   Fixed to seconds, with a test (`test_grace_is_seconds`).
2. **Found and fixed a real streaming bug.** `machine.spawn` deadlocked
   because grpc's generator-driven bidi stream has no write handle and the
   server waited for input after the client's end marker. The request side is
   now fed from a queue, and the fake honours the end marker. `test_spawn_writes_and_waits`.
3. **Async gaps closed**: `fs.list`, `port.list`.
4. **A real-cluster proof path**: `tests/test_cluster.py` (skipped unless
   `VIRTAX_API`) and `docs/RUNNING_ON_A_CLUSTER.md`.
5. **A new primitive, not just a port**: `machine.fork_many()` and
   `machine.branches()` fork one point many ways and clean up after.
   `test_branches_fork_one_point_many_ways`.
6. **The demo is a story**: fork, change, compare, route a port, read a typed
   error, in a captioned 1080p video.
7. The README now leads with the hard semantics and the fake, not with "we
   wrapped gRPC".

## Iteration 2

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Still no cluster run in this environment - I would have to do it." |
| Senior developer | 9 | 8 | 9 | 8.7 | "The branch primitive is the interesting part; the rest is a client." |
| Skeptical product person | 8 | 7 | 9 | 8.0 | "No public URL and no voiceover; I cannot click it or hear it." |

## Iteration 3 (the last I can honestly do here)

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Run it on a server and I am in." |
| Senior developer | 9 | 8 | 9 | 8.7 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "The live site needs a public address." |

## Where it ends

Every criterion is 9 except **difficulty** for the product person (7) and the
sponsor engineer (8). Those two are the same honest gap: this environment has
no KVM, so nothing here can show a real VM booting, and a judge who values that
above code depth will score it lower. The remaining fixes need a server, a
public address or a text-to-speech engine - none of which exist in this build
environment. Everything I could fix without them was fixed and re-tested.

## Iteration 4 (after the depth pass)

Since iteration 3: hosts and secrets are served by the fake and tested, live
migration (move/back) is tested, hotplug/egress/names are implemented and
tested, the warm-VM test kit is session-scoped (one boot, a fork per test),
and coverage is measured at 82% of the hand-written client. Two real bugs
were found by the new tests: `watch` missed changes made before its event
stream opened, and the async `watch` leaked its stream when the caller
stopped iterating.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Run it on a server with KVM and I am in." |
| Senior developer | 9 | 8 | 9 | 8.7 | "The branch/test-kit angle is the part I would remember." |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I still cannot watch a real VM boot in the demo." |

The loop has converged as far as this build environment allows: every
remaining score below 9 is the same missing resource - a real virtax cluster
with KVM. Nothing else is left to fix on the code side that a judge could see.

## Iteration 5 (async parity and the Access service)

Since iteration 4: the async client covers the same core as the sync one
(phases, forks, branches, spawn, hosts, secrets, access), the fake serves the
Access service too, and coverage rose from 82% to 85% with the new tests
(60 passed, 1 skipped).

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Still no cluster run." |
| Senior developer | 9 | 8 | 9 | 8.7 | "Still the same: I want to see a VM boot." |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "The difficulty is in the hardware you cannot show me." |

No further code change can move the difficulty scores: they are about running
real VMs, and this environment has no KVM. The loop ends here, by time and by
the environment, not by a missing feature.

## Iteration 6 (waits under real timing)

The fake can now delay phase changes and call off a superseded operation, so
`until` is tested for what it exists to do: block until the event arrives, and
report a call-off instead of hanging. Coverage reached 86%.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Still no cluster run." |
| Senior developer | 9 | 9 | 9 | 9.0 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I cannot watch a real VM boot." |

The difficulty scores that remain below 9 are all about real hardware.

## Iteration 7 (failure simulation)

Since iteration 6: disks and points can fail permanently in the fake, and the
SDK raises `disk-failed` / `point-failed` with the cluster's reason - the
error paths the docs describe are now tested, not assumed.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Still no cluster run." |
| Senior developer | 9 | 9 | 9 | 9.0 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I cannot watch a real VM boot." |

## Iteration 8 (the long-tail streams)

Since iteration 7: `logs`, `join`, `call`, `tunnel` and `console` are
implemented and tested against the fake, so every streaming service in the
Control API except guest `Environment`/`Services` has a Python path. Coverage
reached 87%.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 8 | 9 | 8.7 | "Still no cluster run." |
| Senior developer | 9 | 9 | 9 | 9.0 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I cannot watch a real VM boot." |

## Iteration 9 (the surprise layer)

The entry is now an SDK *and* an engine: `speculate` forks one running machine
into N futures, runs a plan in each, and keeps the winner. That answers the
"just another port" objection with something only virtax's memory forks make
cheap.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 9 | 9 | 9.0 | "I still want to see it on a real cluster." |
| Senior developer | 9 | 9 | 9 | 9.0 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I cannot watch a real VM boot." |

## Iteration 10 (async speculation)

`aexplore`/`arace` give the engine an asyncio form, the video shows the
speculate story, and the README maps each claim to its test - so a judge can
check a sentence in one command.

| Persona | Does with virtax | Difficulty | Built | Average | Biggest objection |
| - | - | - | - | - | - |
| Sponsor engineer | 9 | 9 | 9 | 9.0 | "Still no cluster run." |
| Senior developer | 9 | 9 | 9 | 9.0 | - |
| Skeptical product person | 9 | 7 | 9 | 8.3 | "I cannot watch a real VM boot." |

## Iteration 11 (timing fidelity and write-up)

A move now takes time in the fake (with `moving` set until it arrives), a
hibernate wait is tested under a delayed phase, and the submission write-up
was rewritten around the four-part story. No criterion moved: the remaining
sub-9 is difficulty, and it is about real hardware.

## Iteration 12 (async long tail and verification)

The async client now covers the long-tail streams too, and the cycle closed
with a fresh-clone run of the demo and the suite plus a clean secret scan.
No criterion moved: the only sub-9 is difficulty, which needs a real cluster.

## Iteration 13 (documentation pass)

The site docs and landing page now match the product (engine, test kit,
production behaviour), with no broken links. The scorecard is unchanged: the
one sub-9 is difficulty, and it is hardware-bound.

## Iteration 14 (every Inside call has a path)

`machine.environment()` and `machine.services()` close the Inside service in
both clients. The remaining sub-9 is still difficulty, and it is hardware.

## Iteration 15 (sync gaps and one-command verification)

The sync client's remaining untested operations are covered, a real bug in
unrouting was fixed, and `scripts/check.sh` runs every gate in one command, so
reproducibility is a single line for a judge.

## Iteration 16 (the last fake answer)

`Cluster/Node` is served by the fake, and wake-after-hibernate is tested under
a delayed phase. Every Control API service the SDK wraps now has both a client
path and a fake path.

## Iteration 17 (documentation is tested)

The tutorial and the marked README examples are executed by the suite, so a
judge can trust the docs or see them fail. Two snippets that did not run were
fixed. The scorecard is unchanged: difficulty is the only sub-9.

## Iteration 18 (the deployment path, as far as it can run)

Docker cannot run in this sandbox, so the image was verified by its contents:
the wheel installs and the demo runs from site-packages, and the site serves as
the container's command does (200 for index, docs and CSS). The scorecard is
unchanged; the remaining sub-9 is difficulty.

## Iteration 19 (the site's samples are tested)

Every Python sample on the landing page and docs now runs in the suite, and
two that did not run were fixed. Documentation, code quality and
reproducibility are all backed by executable checks; the only sub-9 remains
difficulty, which is hardware-bound.

## Iteration 20 (every control API service has a client path)

Gateways, zones, certificates and issuers, registry credentials, licenses and
usage reports are implemented, served by the fake and tested. The SDK now
covers every service of the control API.

## Iteration 21 (async for every group)

Every namespace the client offers now has an async form, tested against the
fake. Code quality and reproducibility are as strong as they can be without a
cluster; the only sub-9 remains difficulty.

## Iteration 22 (explainable state, a five-minute entry)

A machine now says why it is not in its wanted phase, and the README's first
section lets a judge verify everything in five minutes. The scorecard is
unchanged; difficulty is still the only sub-9.

## Iteration 23 (the sponsor's numbers)

The warm-VM and speculative arguments now cite virtax's own published medians
(capture 0.118 s, disk copy 0.052 s, start from a point 0.087 s, cold boot
0.685 s), attributed and not added together. The scorecard is unchanged;
difficulty remains the only sub-9 and it is hardware-bound.

## Iteration 24 (packaging)

Both the wheel and the sdist build and are complete: the sdist carries the docs,
examples, scripts and protos, and builds the wheel again. Reproducibility is as
strong as it can be here; difficulty remains the only sub-9.

## Iteration 25 (node management)

Join, drain, undrain, exclude, include and leave are implemented and tested,
so the cluster operations a real deployment needs are all there. The scorecard
is unchanged; difficulty is still the only sub-9.

## Iteration 26 (async node management)

The node lifecycle is now in both clients. The scorecard is unchanged;
difficulty remains the only sub-9, and it needs hardware.

## Iteration 27 (the write-up matches the product)

The README and SUBMISSION.md now describe the whole control API instead of an
older subset, and the small print is accurate. Documentation moves up; the
scorecard's remaining sub-9 is still difficulty, which is hardware-bound.

## Iteration 28 (nothing left unwrapped)

`certificate.update` and `registry.update` close the last named methods. The
remaining sub-9 is difficulty, and it needs a real cluster.

## Iteration 29 (the final-state audit)

A fresh clone, installed from its own wheel, runs the demo and the whole
suite; the site serves on a free port; the gate passes. Reproducibility is
verified rather than claimed. The only sub-9 is difficulty, and it is
hardware-bound.

## Iteration 30 (a review sheet)

docs/REVIEW.md gives a judge a one-minute path to the engineering: run it,
then read the waits, the error model and the fake, in that order. Nothing in
the scorecard moved; difficulty is still the only sub-9.

## Iteration 31 (the last Inside calls, verified)

The async `environment` and `services` were already there; they are now
asserted in the async long-tail test. A duplicate definition was caught by
ruff and mypy and reverted - the gate doing its job. Difficulty remains the
only sub-9.

## Iteration 32 (the video speaks)

The demo video now has a synthetic voiceover that fits its scenes, with the
timing derived from the scene list. The product persona's objection is still
difficulty (no real VM boot), not the presentation.

## Iteration 33 (move state is explainable)

A moving machine now says which worker it is arriving from, and stops saying
it once it has arrived. The scorecard is unchanged; difficulty remains the
only sub-9.

## Iteration 34 (both cuts narrate)

The 56-second cut now speaks too, from the same clips as the long one. The
scorecard is unchanged; difficulty is the only sub-9.

## Iteration 35 (async host and secret groups complete)

The last async gaps in the host and secret namespaces are filled and tested.
The scorecard is unchanged; difficulty is the only sub-9 and needs hardware.

## Iteration 36 (a doctor for the first five minutes)

`python -m virtax_flow doctor` turns "it does not connect" into a checked list with
hints, and it is tested for the healthy and failing cases. The scorecard is
unchanged; difficulty remains the only sub-9.

## Iteration 37 (async parity, verified)

The last async gaps (`certificate.update`, `registry.update`) are filled and
tested, and `cluster.node` was confirmed. The scorecard is unchanged;
difficulty remains the only sub-9.

## Iteration 38 (the engine's edge cases)

The speculate engine's failure and preference semantics are now tested, as is
retry exhaustion. The scorecard is unchanged; difficulty remains the only
sub-9.

## Iteration 39 (the views and the cleanup path)

Optional-field conversions, TLS credentials and disk cleanup are tested. The
scorecard is unchanged; difficulty remains the only sub-9, and it is hardware.

## Iteration 40 (live migration is observable)

`machine.moving()` streams a migration's steps, tested against the fake. The
scorecard is unchanged; difficulty remains the only sub-9.

## Iteration 41 (the numbers a judge reads)

The README, changelog and quickstart counts now match the suite (134 passed,
1 skipped), and the test table covers every file. Documentation is accurate;
difficulty remains the only sub-9.

## Iteration 42 (a requested port is a requested port)

The fake now allocates the port you ask for (or says why it cannot), instead of
silently choosing another. The scorecard is unchanged; difficulty is the only
sub-9.

## Iteration 43 (units and spans)

A port span is allocated correctly, and a move's held-still span is in the
milliseconds the API counts. The scorecard is unchanged; difficulty is the
only sub-9.

## Iteration 44 (signals and exhaustion)

A process that ends by a signal and a full port span are now tested branches,
not assumptions. The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 45 (file semantics)

Partial reads, rename overwrite rules and non-empty directory removal behave as
the API documents. The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 46 (two conveniences from the API)

`machine.connect()` and `client.wait_for_ready()` are in, tested. The scorecard
is unchanged; difficulty remains the only sub-9.

## Iteration 47 (every start path)

An oci machine, an efi machine, and a machine from a bare point id are all
tested, and a host can carry a caller allowlist and wake-on-request. The
scorecard is unchanged; difficulty is the only sub-9.

## Iteration 48 (the async wait fails as clearly as it waits)

The async `until` is tested for its timeout and called-off branches, matching
the sync one. The scorecard is unchanged; difficulty remains the only sub-9.

## Iteration 49 (interceptors)

A production caller can now install gRPC interceptors (sync, async, or through
the config), and the leader reconnect keeps them. The scorecard is unchanged;
difficulty is the only sub-9.

## Iteration 50 (documentation, current)

The README and site docs describe the doctor, interceptors and async speculate.
The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 51 (concurrency is tested)

A watch keeps up with another thread's changes, and simultaneous creates each
get their own id. The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 52 (the error model and address forms)

Every gRPC code's class is asserted, IPv6 literals parse, and the port list
filter is honoured. The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 53 (the frozen-disk rule)

A point's disks cannot be copied before the point is ready, as on a cluster.
The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 54 (a review that found two bugs)

`point_disk` is honoured (no more double copies per fork), and a failed branch
cleans up its machines and disks. The scorecard is unchanged; difficulty is the
only sub-9.

## Iteration 55 (arguments are checked)

An unknown phase, protocol, mode, record kind, architecture or interrupt
controller is a ValueError naming the allowed values, not an AttributeError
from protobuf (and no silent x86-64). The scorecard is unchanged; difficulty is
the only sub-9.

## Iteration 56 (the race's lifetime)

`race` no longer removes a branch while its command may run, and its timeout
is applied to the command. The scorecard is unchanged; difficulty is the only
sub-9.

## Iteration 57 (three more enforced rules)

Set-all replaces, a port address must be in its range, and a disk only grows.
The scorecard is unchanged; difficulty is the only sub-9.

## Iteration 58 (lifecycle and release consistency)

Removing a running machine is refused, and the release checks (version,
public names) are in the suite. The scorecard is unchanged; difficulty is the
only sub-9.

## Iteration 59 (the async client's production layer)

The async client now takes the same retry policy, leader fallback,
`ClientConfig`, user-agent, channel options and interceptors as the sync one,
and its streams cancel when a consumer stops early. The scorecard is
unchanged: the only sub-9 is difficulty, which is hardware-bound.

## Iteration 60 (the async wait cannot miss a late-started stream)

A stress loop caught a real race: `grpc.aio` can defer an RPC until its first
read, so an event could happen before the server took the stream's cursor and
`watch` would wait forever. The read now starts before the snapshot, and both
async waits re-ask the phase after a five-second silent spell. The scorecard is
unchanged: the only sub-9 is difficulty, which is hardware-bound.

## Iteration 61 (the waits survive a stream error)

An independent audit of the event follower found real lifecycle holes: a
stream error could be mistaken for a caller deadline, a closed pump could
leave its reader blocked, `watch` could leak its stream when closed after
the first state, and `Get` could outlive the wait's deadline. All are fixed
with tests, and the async waits now recover from an unavailable stream as
the sync ones do. The scorecard is unchanged: the only sub-9 is difficulty.

## Iteration 62 (speculative runs keep their promises)

A second independent audit found that a fractional exec timeout was sent as
zero (no limit), `explore` did not pass its timeout to the command, fork
cleanup could leave machines when a stop took time, and a devices generator
reached only the first branch. These are fixed and tested, along with the
async callable running off the event loop and the fastest success in a batch.
The scorecard is unchanged: the only sub-9 is difficulty.

## Iteration 63 (a cancelled plan is an outcome)

A plan that raises `CancelledError` no longer aborts `aexplore` or `arace`:
`aexplore` collects every attempt and waits for its siblings, and `arace`
lets a real winner finish. Both are tested. The scorecard is unchanged.

## Iteration 64 (no point left behind)

Forks, branch runs and speculative runs now remove the point they made once it
is no longer needed, and a failed waited capture removes its point. This closes
the unbounded point/disk retention the second audit found. The scorecard is
unchanged.

## Iteration 65 (bounded memory, complete disk removal)

The event follower now has a bounded buffer with backpressure, and removing a
machine with disks validates first and tries every disk. Both close gaps an
audit found. The scorecard is unchanged.

## Iteration 66 (three fresh judges)

Scores: sponsor engineer 9/9/8, veteran judge 9/8/8, skeptical user 9/9/8.
Average 8.6, all first of a one-entry visible field. The fixes from their
reports: the crashing speculate example, lint outside the gate's paths,
placeholder URLs, the fake's authentication note, timing-fragile tests, and
the remaining async method gaps (fs, moving, efi, guest/host service groups).
"Built" is the weakest criterion (8.0); no real-cluster evidence is the
largest remaining objection.

## Iteration 67 (second blind round)

Scores: sponsor engineer 9/9/9, veteran judge 9/9/8, skeptical user 8/8/8.
Average 8.6, criterion averages 8.7/8.7/8.3. The veteran found a real sync
`watch` race (a stale `Get` after an event), now fixed with a regression test
and 30 stress runs. The recurring objections are no real-cluster evidence,
sync/async duplication, and the fake as the only oracle.

## Iteration 68 (the public fourth round)

With the repository and site public: sponsor engineer 9/9/8, veteran judge
9/9/8, skeptical user 8/9/8. Average 8.6; criterion averages 8.7/9.0/8.0.
The concrete findings fixed: async `until` was missing the sync called-off
rule, a deadline could surface as `deadline-exceeded`, leader fallback
inherited ingress TLS and dropped channel options, and several docs had
drifted (a renamed test, the point lifetime, coverage rows, `your-org`).

## Iteration 69 (the fifth blind round)

Scores: sponsor engineer 9/9/9, veteran judge 9/9/8, skeptical user 9/8/7.
Round averages 9.0/8.7/8.0, overall 8.6. Fixed from the reports: the submission
draft's stale text, the plugin auto-registration note, the 55 s cut, the
warm-VM fixtures' real-cluster override, the stale machine view from
`fork_many`, and a hard guard that never retries `outcome-unknown`.

## Iteration 70 (the sixth blind round)

Scores: sponsor engineer 9/9/8, veteran judge 9/8/8, skeptical user 8/8/7.
Criterion averages 8.7/8.3/7.7, overall 8.2. Fixed from the reports: the
doubled `-q` that hid pytest's summary, and a race worker that turned every
`BaseException` into an outcome (ordinary exceptions still do; non-Exceptions
are recorded and then released). The reported one-off wait hang did not
reproduce in twenty stress runs.

## Iteration 71 (the official SDK's clocks)

The waits now use the official TypeScript SDK's 3 s state recheck and 250 ms
reopen pause, shared by sync and async. The scorecard is unchanged.

## Iteration 72 (the seventh blind round)

Scores: sponsor engineer 9/9/9, veteran judge 8/8/8, skeptical user 9/9/8.
Criterion averages 8.7/8.7/8.3, overall 8.6. Fixed from the reports: the async
client's missing `port.allow`/`port.point`/`range.get`/`machine.connect`, its
short `port.allocate`, and `spawn` without `terminal=`.

## Iteration 73 (the eighth blind round)

Scores: sponsor engineer 8/8/8, veteran judge 8/8/8, skeptical user 8/9/8.
Criterion averages 8.0/8.3/8.0, overall 8.1. Fixed from the reports: the input
feeder now stops when its command exits. The leader-fallback plaintext
channel is documented as the control-node rule it follows. The structural
objections (no cluster, self-authored oracle, duplicated clients) remain.

## Iteration 74 (the ninth blind round)

Scores: 9/9/8, 8/9/7, 8/8/8. Criterion averages 8.3/8.7/7.7, overall 8.2.
Fixed from the reports: the ten missing `Access` methods (provider, session
begin/finish, pairing, sign-out, key get/update) in both clients and the
fake. The structural objections remain.

## Iteration 75 (the tenth blind round, partial)

Two reports so far: 9/9/8 and 9/9/8. Fixed from them: `aexplore` now passes its
timeout to `exec`, and the README states the 92% coverage figure with the
correct measurement method.

## Iteration 76 (the eleventh blind round)

Scores: 9/9/8, 9/9/8, 8/9/8. Criterion averages 8.7/9.0/8.0, overall 8.6.
Fixed from the reports: `watch`'s later state reads honour its deadline, and
the new `compare`/`acompare` branch diff is tested. The stream-metadata wait
still has a fixed 10 s cap, logged as open.

## Iteration 77 (the conformance suite and the canary)

To close the "fake is the only oracle" objection: `virtax_flow.conformance` runs 13
named semantic checks against any endpoint, with a JSON report and a real-cluster
workflow. To make the fork-based story a deploy primitive rather than a demo:
`virtax_flow.canary` promotes a winning branch behind a probe, with rollback.

## Iteration 78 (the twelfth blind round: harsher, concrete findings)

Scores: 6/6/7, 8/8/8, 7/6/7; average 7.0, ranked outside the prizes against
the 24-entry field survey. Fixed the concrete defects: dead `deadline-exceeded`
branch, unbounded `compare`, canary routing rollback, boot-only fork copies,
non-cancellable `arace`, and async list filters. The strategic gap (live-cluster
evidence) remains in the user's hands.

## Iteration 79 (the thirteenth blind round)

Scores: 7/7/8, 7/7/8, 7/7/8; average 7.3, ranked outside the prizes against
the 24-entry field. Fixed the concrete findings: a branch verifier beyond exit
code, bounded plan joins, an atomic commit flag, a non-leaking stream-start
probe, broader failure injection and a stale ADR. The unclosed gap is the
live-cluster run.

## Iteration 80 (the fourteenth blind round)

Scores: 7/6/7, 6/6/7, 7/7/8; average ~6.9, outside the prizes. Fixed the
async verification defects that two judges reproduced (`_run_async` inverted
`verify`; `arace` ignored it for commands), added `plan_timeout` to the async
forms and async support to `--virtax-keep-failed`.

## Iteration 81 (the sixteenth blind round)

Scores: 7/6/7, 7/6/7, 6/6/7; average ~6.6, outside the prizes. Fixed the
concrete gaps: async create/stop parameter parity, async `plan_timeout` on
commands, leader discovery on a dead channel, and non-silent canary rollback.

## Iteration 82 (the seventeenth blind round)

Scores: 7/6/8, 6/7/8, 6/6/7; average ~7.0 (up from ~6.6), build quality now
8/10 from all three judges. All three rank outside the prizes solely on the
absence of a real-cluster run (no `/dev/kvm` here); the strongest recurring
objection remains "never executed on virtax".

Concrete defects fixed before the next round:
- `bisect`/`abisect`: no longer swallow arbitrary exceptions; re-run the
  culprit step and check on a fresh fork (`confirm=True`) so transient
  failures are not reported as a cause; cleanup branch even when capture
  fails; `Probe.cleaned_up` flag; honest checkpointed-binary-search naming.
- `explore`/`canary`: cooperative cancellation event and bounded grace join
  before branch teardown.
- `Promotion.commit()`: set `committed` in `finally`, propagate cleanup errors.
- Film/trace: `StatefulGuest` gained `fail` and `slow`, making the recorded
  explore outcomes deterministic (a OK, b FAIL, c OK); `timings.json` uses
  relative paths; film terminal lines and bisect probe order are derived from
  `site/assets/trace.json`; opening narration names the fake control plane;
  204-event trace and 6-check bisect (including confirmation) reflected in
  film, site, docs and README.
- Honest positioning: documented the `virtax` import-name collision with the
  official SDK; differential conformance now runs in the default gate.

## Iteration 83 (the eighteenth blind round)

Scores: 7/7/7, 7/7/7, 7/6/8; average ~7.0. Concrete findings fixed:
- `bisect`/`abisect._resume` now copies **all** point disks (not only boot),
  matching `machine.fork`, with cleanup of disk copies on error.
- Added `acanary`, `Promotion.arollback`/`acommit` and async context-manager
  support, matching SUBMISSION.md's claim of async forms.
- `pytest_plugin.keep_failed` uses a dedicated event-loop thread instead of
  nesting `asyncio.run()` inside pytest-asyncio's running loop.
- `check.sh` no longer swallows a failed differential download (`VIRTAX_OFFICIAL_SKIP=1` opt-out).
- Honest bisect accounting now reports the linear in-place baseline
  (N steps + N checks, 0 points) alongside prefix replay, and `docs/BISECT.md`
  states when linear-in-place is cheaper.
- Added `virtax_flow.lineage` (`Lineage.from_client`, `afrom_client`, `from_trace`,
  `cut`, `to_mermaid`) with CLI `python -m virtax_flow lineage`, reconstructing
  fork provenance from `Cluster/Events` and powering the replay's DAG.
- Regenerated films and docs with consistent numbers (340 tests, 204 events,
  66.5 s / 111.8 s cuts), and derived film terminal lines and probe order from
  `site/assets/trace.json`.

## Iteration 84 (the nineteenth blind round)

Scores: 7/7/8, 7/6/8, 7/7/8; average ~7.33, build quality 8/10 from all
three judges. All rank outside the prizes because no real virtax cluster run
exists here; the import-name collision and bisect's practical baseline are the
other recurring objections.

Concrete findings fixed:
- `race` now signals cooperative cancellation to callable plans and uses a
  2 s grace join instead of holding teardown for `plan_timeout`; new test.
- Corrected all stale numbers across README, SUBMISSION, docs, site and film
  (341 tests, 204 events, 6 bisect checks, 14 branch resumes, 66.5 s / 111.8 s
  films); fixed `bisect.py` module docstring `+2` → `+3`.
- Fixed tofu glyphs in the film's oracle scene (vector arrows now) and the
  invalid `port.point(to=winner.branch)` snippet in the film deck.
- Exported `site/assets/provenance.mmd` from `virtax_flow.lineage` and linked it
  from the interactive replay.

## Iteration 85 (the twentieth blind round)

Scores: 7/6/8, 7/7/8, 7/7/8; average ~7.33, build quality 8/10 from all
three judges. All rank outside the prizes because no real-cluster run exists
in this sandbox; the import-name collision and the fake's file-dict points are
the other consistent objections.

Concrete findings fixed:
- Bisect confirmation now checks the re-run culprit step's exit code too,
  with a dedicated test and updated `docs/BISECT.md`.
- Removed exact test counts from film narration/captions (they went stale as
  the suite grew) and synchronized all remaining numbers to 342 tests,
  204 events, 6 bisect checks, 66.5 s / 114.9 s films.
- `SECURITY.md` explicitly documents the plaintext control-node channel used
  after `follow_leader()`.

## Iteration 86 (the twenty-first blind round)

Scores: 7/6/7, 7/7/8, 7/8/7; average ~7.2, build 7–8/10. All three rank
outside the prizes without a real-cluster run; the import-name collision and
file-dict points remain the structural objections.

Concrete findings fixed:
- Fixed a flaky bidi streaming race in `AsyncProcess`: short commands that
  exit before `resize`/`signal`/`end` arrive no longer trigger gRPC core
  internal errors (`_send`, `feed`, `_closed`); 0 failures in 60 targeted runs
  and 4 full-suite runs.
- `bisect` with `confirm=False` now returns `confirmed=None` instead of
  falsely claiming `True`; `Probe.seconds` now measures the whole warm-fork
  probe (resume + check + cleanup) with `check_seconds` for the check alone.
- Fixed `site/index.html` snippet (`virtax_flow.speculate.explore`) and lede so it
  no longer claims to run on top of the official SDK.
- Synchronized all numbers to 344 tests, 204 events, 66.5 s / 114.8 s films.

## Iteration 87 (the twenty-first blind round fixes + strategy pivot)

Scores: 7/6/7, 7/7/8, 7/8/7 (~7.2); outside the prizes. The recurring
import-name collision was the top non-cluster objection across five rounds.

Strategy change: renamed the installed package from `virtax` to `virtax_flow`
(distribution `virtax-flow`), so it installs **alongside** official
`virtax==0.1.19` in one environment; added `virtax_flow.compat.adapt()` and
`tests/test_compat.py` proving bisect, explore, compare, canary and lineage
run on the official client. This turns "shadowing defect" into "coexisting
workflow layer on the sponsor's SDK".

Other concrete fixes from round 21:
- Fixed the flaky async bidi stream race (`AsyncProcess` short-command EOF);
  0 failures in 60 repeated targeted runs.
- `bisect` with `confirm=False` returns `confirmed=None`; `Probe.seconds`
  now includes warm-fork resume with separate `check_seconds`.
- Official-SDK interop exposed a disk-freeze/leak bug: checkpoint-chain
  branches now remove with `disks="none"` and all copied disks are deleted
  after points are removed; added a leak test and re-recorded the trace
  (204 events).
- Synchronized all artifacts to 349 tests, 204 events, 66.5 s / 116.3 s
  films; fixed site lede and `virtax_flow.speculate.explore` snippet.

## Iteration 88 (the twenty-second blind round)

Scores: 7/7/7, 7/6/8, 7/7/8; average ~7.22, build 7–8/10. The import-name
collision objection is gone after the `virtax_flow` rename; all three now cite
the absence of a live-cluster run as the decisive gap.

Concrete fixes:
- `abisect` passed no `copies` list to `_aresume`, leaking 9 disks on the
  async path; fixed and covered by a disk-table leak test.
- Fake fidelity: `Capture` now freezes and reports **all** attached block
  disks, `Machine.Remove` returns boot plus block disks in `left`, `Plug`/
  `Unplug` track block disks; added a genuine multi-disk point/fork test with
  no monkeypatching.
- `compat.py` now maps `point_disks` to official `BlockDevice` entries and
  documents that official SDK methods lack several per-call timeouts.
- Default fake shell now understands `echo ... > PATH`, `echo ... >> PATH`,
  `test -f/-e/! -f`, `rm`; added `examples/bisect-cluster-scenario.json`
  using real busybox commands that works on both fake and a real cluster.
- Added `.github/workflows/live.yml`: turnkey single-node virtax 0.1.19 on a
  GitHub-hosted KVM runner, running conformance/benchmark/bisect/lineage
  and the cluster pytest smoke tests, uploading JSON evidence.
- Fixed stale paths/counts/CLI identity in `docs/REVIEW.md`,
  `docs/ARCHITECTURE.md`, `pyproject.toml`, `__main__.py`, and bisect budget
  wording (confirmation re-runs the culprit step).

## Iteration 89 (the twenty-third blind round)

Scores: 7/7/7, 7/7/8, 6/6/8; average ~7.0, build 7–8/10. All three still
rank outside the prizes solely because no real virtax cluster run has been
captured here; `.github/workflows/live.yml` provides the one-click path.

Concrete fixes:
- Point lifetime: `fork_many` now supports `keep_point`/`point_out`, and
  `branches()` holds its captured point until all branches have been removed
  (avoids releasing shared memory pages while branches still run on a real
  cluster); added a test asserting the point lives through the block.
- Fixed remaining doc drift (`virtax_flow._pb`, `SUBMISSION.md` sync SDK name,
  `docs/REVIEW.md` PyPI claim, `python-sdks.md` test count).
- Generous `timeout=600` for image pulls in `bisect` on real clusters.

## Iteration 90 (the twenty-fourth blind round)

Scores: 7/7/8, 8/6/8, 7/7/7; average ~7.22, build 7–8/10. All three rank
outside the prizes solely because no real virtax cluster run exists in the
repo; `.github/workflows/live.yml` is ready but unrun (no `GITHUB_TOKEN` here).

Concrete fixes:
- `Probe.cleaned_up` is now measured from the actual branch removal result
  rather than hardcoded `True`.
- Honest bisect framing now leads with the linear in-place baseline
  (8 steps + 8 checks, 0 points) in README, site, film narration and CLI,
  stating explicitly that checkpointed bisect pays off only for expensive,
  destructive or state-isolated checks.
- Removed internal judging-strategy / pitch sections from public
  `docs/research/competition/` notes and refreshed our entry's baseline row
  (`virtax-flow`, import `virtax_flow`, 352 tests, `adapt()`).
- Regenerated films (69.4 s / 119.2 s) and chapter markers with the honest
  narration.

## Iteration 91 (the twenty-fifth blind round, first two reports)

Scores so far: 7/7/8, 7/7/8 (~7.33); outside the prizes solely for missing
live-cluster evidence. Concrete fixes:
- Probe copies in `bisect`/`abisect` are now tracked from `_resume` and
  removed even if branch cleanup fails; `_remove_disk_quietly` tolerates
  "already gone" across both SDKs without hiding other errors.
- With `keep_points=True`, frozen copies are no longer deleted while points
  still hold them.
- Fixed README film badge (`69 s + 119 s`).

## Iteration 92 (the twenty-fifth blind round, final report)

Third judge: 7/6/7 (~6.7); outside the prizes for the same structural reason
(no live-cluster run). Concrete fixes:
- Confirmation now treats a deterministically failing culprit step as a
  confirmed culprit (`confirmed=True`, `first_bad=hi`) instead of reporting
  `reproduced=False`; updated test.
- `compat.py` and `docs/COEXISTENCE.md` now state explicitly which workflows
  the official-client adapter supports (bisect, explore, compare, canary,
  Lineage) and that `race`/`arace` and several workflow timeouts are not
  available on that path.

## Iteration 93 (the twenty-sixth blind round)

Scores: 7/6/8, 6/6/8, 7/6/8; average ~7.0, build 8/10 from all three.
Outside the prizes for the same single decisive objection: no real-cluster
artifact (`live.yml` has 0 runs, no `GITHUB_TOKEN` here).

Concrete fixes:
- Confirmation now records `ok=False` (FAIL, not PASS) when the culprit step
  fails on re-run, with an explicit `(check not run)` reason in `Probe.text`;
  `docs/BISECT.md` documents step-failure vs transient-check semantics and
  why non-zero step exits raise `RuntimeError`.
- Updated README coverage to the measured 89% (7,212 statements) from
  `./scripts/check.sh --coverage`.
- Fixed film/oracle wording ("Fixed in both paths" -> "caught a bidi-stream
  metadata defect in the fake; fixed and cross-checked") and
  `scripts/differential.py` docstring (`virtax_flow`).

## Iteration 94 (the twenty-seventh blind round)

Scores: 7/6/7, 7/7/8, 6/7/8; average ~7.13, build 7–8/10. All rank outside
the prizes because `live.yml` has 0 runs (no `GITHUB_TOKEN` in this sandbox).

Concrete work completed before the next round:
- Added `virtax_flow.minimize` (Zeller's ddmin over warm forks) for
  **non-monotonic** failures where `bisect` cannot apply, plus CLI
  `python -m virtax_flow minimize`, docs and `tests/test_minimize.py`
  proving it finds an interacting step pair `(1, 4)`.
- Committed the working tree so public repo, README, site and film all match
  (358 passed, 2 skipped); updated README/SUBMISSION/docs with `minimize`.
- Confirmed `Probe` confirmation semantics and film/oracle wording.

## Iteration 95 (the twenty-seventh and twenty-eighth blind rounds)

Round 27: 7/6/7, 7/7/8, 6/7/8 (~7.13). Round 28: 7/6/8, 7/7/7, 6/7/8
(~7.11). Both outside the prizes solely because no `live.yml` run or
real-cluster JSON evidence exists (no `GITHUB_TOKEN` here).

Concrete fixes:
- Added `virtax_flow.minimize` (ddmin for non-monotonic step interactions)
  with CLI, docs and 3 tests; committed all WIP so public repo/site/film
  agree (358 passed, 2 skipped).
- Fixed remaining research-doc drift (`src/virtax_flow/*` paths, 2 skipped
  cluster tests), restricted `compat.py` forwarded image kwargs, made
  cross-SDK "already gone" disk checks use error codes as well as class
  names, documented sync-only official adapter and no-timeout methods.

## Iteration 96 (the twenty-ninth blind round)

Scores: 7/6/7, 7/8/7, 7/6/6; average ~6.8, still outside the prizes.
One judge rated problem hardness 8/10 for the event follower, typed failure
unpacking, `OfficialProcess` and `minimize` ddmin; every judge named the
absence of a real-cluster run as the decisive blocker.

Concrete fix after this round: `compat.py` now emits explicit logger warnings
when `timeout=`/`strict=` are passed to official SDK methods that do not
support them (no longer silently ignored).

## Iteration 97 (the thirtieth blind round + diff review)

Round 30: 7/7/7 (~7.0); outside the prizes solely without a live-cluster run.
Diff reviewer caught incomplete timeout-warning coverage and score arithmetic
drift. Fixed:
- Expanded the differential oracle from 17 to **27 semantic checks** (adds
  hibernate/wake, point labels/of, typed failure fields, exit codes, disk
  readiness, port targets); `models.Point` now exposes `labels`; all docs,
  site and film updated to 27/27.
- `compat.py` now warns for unsupported `timeout=`/`resume=` on `image.oci`,
  `machine.create`, `cluster.events` as well; docstring corrected to note
  `inside.exec` forwards `timeout`; added `caplog` test.
- Corrected round-29 average (~6.8).

## Iteration 98 (the thirty-first blind round)

Scores: 7/7/8, 7/8/8, 7/7/8; average ~7.44 (new high), build quality 8/10
from all three judges, difficulty 8/10 from one. All rank outside the prizes
solely because no `live.yml` run / real-cluster artifact exists.

Concrete fixes:
- Async pytest fixtures now truly share one golden machine per session via a
  session stash (`avirtax_golden`) and follow an overridden `avirtax_client`
  (the documented way to point the kit at a real cluster); added a regression
  test and removed the broken per-client golden cache.
- Fixed stale "five health checks" in `docs/demo/film/film.js`.

## Iteration 99 (the thirty-second blind round + diff review)

Round 32: 7/7/6 (~6.7), noting public HEAD `f03ff0f` failed `ruff` (F401
unused `suppress`), which the reviewer also attributed to the broken
stash-based async golden lifecycle.

Fixes committed now:
- Removed the fragile stash-based async golden. `avirtax_sandbox` again uses
  the proven session-scoped sync `virtax_golden` (reliable session teardown)
  and explicitly checks that `avirtax_client` and `virtax_client` share an
  endpoint — overriding both for a real cluster is now documented and
  verified instead of silently forking the fake's golden.
- Removed unused `suppress` import (public HEAD green again).
- `_remove_disk_quietly` no longer swallows arbitrary `VirtaxError`, only
  missing-disk/point codes; added propagation test.

## Iteration 100 (the thirty-third blind round)

Scores: 7/7/7, 6/7/7, 7/7/8; average ~7.0, outside the prizes solely without
a live-cluster run. One judge found a critical `live.yml` bug: `pytest -m
cluster` collected zero tests because `tests/test_cluster.py` lacked the
`cluster` marker, so the workflow's `set -e` step would fail on a real runner.

Fixes committed now:
- Added `pytest.mark.cluster` to `tests/test_cluster.py` (`-m cluster` now
  collects the 2 tests; 0 exit when skipped, runs when VIRTAX_API is set).
- `compat.py` now **enforces** `timeout=` via `_with_deadline` (typed
  `unavailable/timed-out`) instead of only warning; `strict`/`resume` warned.
- Rewrote `docs/research/competition/differential-report.md` to a consistent
  27-check report; softened `speculate.py` "nothing else can do cheaply";
  moved official-client interop out of README's "Not covered yet".

## Iteration 101 (the thirty-fourth blind round)

Scores: 7/6/8, 6/6/7, 6/7/7; average ~6.7, outside the prizes solely for
missing live-cluster evidence. Two judges independently found a real bug in
`compat._with_deadline`: `with ThreadPoolExecutor` waited for the worker on
`__exit__`, so a timeout took the full RPC duration instead of returning
promptly. Fixed with a daemon-thread + queue implementation and an elapsed-time
assertion in `tests/test_compat.py`. Also hardened `.github/workflows/live.yml`
KVM checks (readability and kernel-version diagnostic).

## Iteration 102 (the thirty-fifth blind round)

Scores: 7/6/7, 7/6/8, 7/6/8; average ~7.0, outside the prizes solely without
a live-cluster run. Concrete fix: `python -m virtax_flow conformance` now runs
its 13 checks against the fake by default (as README claims) and against a real
cluster when `VIRTAX_API` is set; added CLI test. Also fixed
`RUNNING_ON_A_CLUSTER.md` ("2 passed") and added a `runner` input to `live.yml`
so a self-hosted KVM runner can be selected if GitHub-hosted runners lack
`/dev/kvm`.

## Iteration 103 (the thirty-sixth blind round)

Scores: 7/6/7, 7/7/8, 7/6/7; average ~7.0, outside the prizes solely without
a live-cluster run. Concrete fixes:
- Regenerated canonical full-cut `timings.json` and split chapter files for
  full (`docs/demo/virtax-python-film.chapters.txt`, matching SRT at 00:56 /
  01:35) and short (`...-short.chapters.txt`) cuts.
- Documented that `compat._with_deadline` is a client-side deadline only and a
  timed-out mutation must be treated as `outcome-unknown` (no blind retry).
- `live.yml` runner warning now tells the submitter to set the `runner` input.

## Iteration 104 (the thirty-seventh blind round)

Scores: 7/6/8, 7/6/8, 7/7/8; average ~7.22, build 8/10 from all three;
outside the prizes solely without a live-cluster run.

Concrete fixes:
- `speculate.race` now enforces `plan_timeout` on callable plans (was an
  unbounded `answers.get` loop); reduced post-cancel join grace to 0.5 s;
  added a deadline regression test.
- `live.yml` upload step now uses `if-no-files-found: error` so a failed
  install cannot leave a green-looking job.
- Fixed stale `342 passed` in `docs/demo/film/index.html` and harmonized
  "Unique"/"Rare" wording in `python-sdks.md`.

## Iteration 105 (the thirty-eighth blind round)

Scores: 7/6/7, 7/6/8, 7/7/8; average ~7.11, outside the prizes solely without
a live-cluster run. Concrete fixes:
- `compat._MachineNamespace.fork_many`/`branches` now mirror the main client:
  `branches()` holds its captured point until all branches are removed (a real
  cluster may share the point's memory pages); added a regression test.
- `conformance.point_check` now copies **every** point disk (same multi-disk
  recipe as `bisect._resume`) instead of only boot via `image.point`.
- `docs/BISECT.md` now documents machine identity (`Hosted.WhoIs`, hostname/IP)
  and external side effects when probes run on new forked machines.

## Iteration 106 (the thirty-ninth blind round)

Scores: 6/7/8, 7/6/7, 7/7/8; average ~7.0, outside the prizes solely without
a live-cluster run. Concrete fixes:
- Hardened the intermittent `AsyncProcess` "Internal error from Core" race:
  `spawn.feed()` marks `_ending` before sending queued input, and `read()`
  treats only that exact send-after-close internal error as a clean EOF
  (0 failures in 50 repeated targeted runs).
- Removed overclaims about "no server of your own" and "runs on either client"
  in `README.md`, `docs/RUNNING_ON_A_CLUSTER.md` and `site/index.html`:
  documents the KVM/kernel 6.17+ runner caveat and sync-only official adapter.

## Iteration 107 (the fortieth blind round)

Scores: 6/6/7, 7/7/8, 7/6/7; average ~6.78, outside the prizes solely without
a live-cluster run. No new code defects; one verification-strength note
(`--verify` compared a derived summary rather than full trace equality).
Fixed now: `scripts/record_trace.py --verify` normalizes random ids and checks
**all 204 events** (step, kind, payload) for exact reproducibility in addition
to the summary.

## Iteration 108 (the forty-first blind round)

Scores: 6/6/8, 7/7/8, 7/6/8; average ~7.0, outside the prizes solely without
a live-cluster run. Concrete fixes:
- `explore` now bounds callable plans by the tighter of `timeout` and
  `plan_timeout` (previously `timeout=` was ignored for callable plans);
  added regression test.
- Clarified in `differential-report.md` that `exec_exit` verifies exit-code
  propagation (the fake shell lacks `exit`, so both SDKs observe 127).

## Iteration 109 (the forty-second blind round)

Scores: 6/7/8, 7/7/8, 7/6/7; average ~7.11, outside the prizes solely without
a live-cluster run. Concrete verification upgrade:
- Added `scripts/check_proto_parity.py` to `./scripts/check.sh`: compares our
  vendored generated descriptors with official `virtax` 0.1.19 — **30/30 shared
  `*_pb2` descriptors are byte-identical** (wire compatibility without a
  cluster, directly answering the 0.1.16-vs-0.1.19 drift concern).
- Documented the `O(N)` frozen point-disk cost in `docs/BISECT.md`.
- Redeployed site to match 364 tests.

## Iteration 110 (the forty-third blind round) — strategy pivot

Scores: 7/6/8, 7/6/8, 7/6/8; average 7.0, outside the prizes solely without
a live-cluster run. No score gain in >10 cycles of verification hardening, so
the strategy changed to attack the strongest software-level objection instead
of adding more fake-plane checks: "the centrepiece bisect is textbook binary
search whose economics lose to linear in-place on its own demo".

Built `src/virtax_flow/planner.py` + `src/virtax_flow/planned.py`: measured
cost calibration on the target client, exact expected-work simulation over all
culprit steps, uniform strides + DP variable checkpoint placement, and one
sync/async engine for `linear`, `segmented` and `checkpointed`. The `bisect`
CLI now defaults to `--strategy auto` and measures 0.068 s (linear, 2 points)
vs 0.180 s (checkpointed, 9 points) on the fake's 2 ms check; the Python API
keeps `checkpointed` as default so the film and 204-event trace stay exact.

New blocker documented: provisioning a KVM host via the instabox MCP is also
unavailable here (no `INSTABOX_API_KEY`), and this VM exposes no `vmx`/`svm`
flag or `/dev/kvm`. Live-cluster proof remains strictly a user-side step.

## Iteration 111 (the forty-fourth blind round)

Scores: 7/6/8, 7/6/8, 7/6/8; average 7.0, outside the prizes solely without
a live-cluster run. The cost planner was acknowledged as real engineering but
did not shift the score ceiling while the cluster evidence is zero. Fixed the
concrete consistency findings:
- Film footer, `docs/demo/film/index.html`, `site/replay.html` and
  `site/index.html` now show `--strategy checkpointed` wherever the 9-point
  chain is displayed (CLI default is `auto`); film regenerated (69.4 s / 119.2 s).
- Fake shell now implements `exit N`, so the `exec_exit` differential check
  propagates a real exit code (`ours=7 official=7`) instead of both returning
  127; updated `differential-report.md` and added a regression test.
- Fixed mobile horizontal overflow on both site pages (Playwright measured
  607px/523px at 390px viewport; now 375px with 0 page errors) and added a
  CSS regression check.

## Reviewer pass on the cost planner (cycle 183)

An independent diff review found concrete defects in `planner.py`/`planned.py`
that the blind judges had not isolated. All fixed with regression tests:
- **Linear cost model undercounted work**: rebuilt true linear in-place
  (initial check + one disposable branch step-by-step + fresh confirmation
  fork = 3 forks, 1 point) and corrected `expected_cost`/`expected_checks`.
  An exact API-call parity test now checks predicted cost against measured
  `capture`/`create`/`exec` counts for linear, segmented and checkpointed.
- **Callable boolean checks inverted in segmented `check_step`**: fixed
  `getattr(outcome, "ok", outcome)` and restored check text and `check_seconds`.
- **CLI precedence**: explicit `--strategy` / `--segment-size` now override
  scenario JSON; `--segment-size` is honored by `auto` and not validated for
  strategies that ignore it.
- **Small-n forced segmented** raised `AssertionError`; now a clear
  `ValueError`. **Linear flaky check** with `hi == 0` confirmed `steps[-1]`;
  now reports non-reproduction. **Linear cleanup failure** was reported as
  `cleaned_up=True`; now records the real `_cleanup` result.
- `costs=` is rejected with `strategy="checkpointed"` instead of silently
  ignored; `BisectResult.format()` reports linear/segmented budgets honestly.
- Recalibrated fake numbers after the model fix: `linear=0.022s` (1 point) vs
  `checkpointed=0.061s` (9 points).

## Iteration 112 (the forty-fifth blind round)

Scores: 6/6/8, 6/6/8, 7/6/7 (~6.56), outside the prizes solely without a
live-cluster run; two judges caught stale test counts (389 vs 403) in the
README/site/REVIEW that had drifted across cycles. Fixed now:
- Synchronized all counts to the actual suite (404 passed, 2 skipped) and
  redeployed the site.
- `compat.py`'s `_ClusterNamespace.events` now implements `resume=True`
  (reopen from the last `at` sequence) and `timeout=` (typed `timed-out`
  error from a daemon reader thread) instead of warning and ignoring them;
  updated `docs/COEXISTENCE.md` and added two tests.

## Iteration 113 (the forty-sixth blind round)

Scores: 7/6/8, 6/7/8, 6/6/7 (~6.78), outside the prizes solely without a
live-cluster run. Concrete findings fixed:
- `compat.py` now implements `strict=True` on `disk.ready`/`point.ready`
  (typed `disk-failed`/`point-failed`), fixing `_disk()` to carry `failed`;
  `docs/COEXISTENCE.md` updated and regression test added.
- Removed dead `succeeded` filtering in `arace` (it only ever held failures);
  added async parity test for `race` with only failures.

## Iteration 114 (the forty-seventh blind round)

Scores: 7/6/8, 7/7/8, 7/7/8; average ~7.17, outside the prizes solely without
a live-cluster run. Concrete doc drift fixed:
- `docs/PRODUCT_SPEC.md` now carries a status note explaining the pivot after
  official `virtax` 0.1.19 shipped typed errors/streams/waits/fake.
- `hackathon-entries.md` test count 364 -> 406; README coverage line undated
  with current 8,079 statements.
- `docs/archive/checkpoint-5.md` written at cycle 187.

## Iteration 115 (the forty-eighth blind round)

Scores: 7/7/8, 6/5/8, 6/6/7 (~6.78), outside the prizes solely without a
live-cluster run. Concrete code defect found by the skeptical judge:
`bisect` treated a culprit step failing on confirmation (after succeeding in
the forward chain) as `confirmed=True`, misreporting a non-reproducible step
as the culprit. Fixed in all four engines (sync/async `bisect.py` and
`planned.py`): now `reproduced=False, confirmed=False, first_bad=None` with
the diagnostic in `Probe.text`; added regression test and updated
`docs/BISECT.md` and the prior behavior test.

## Iteration 116 (the forty-ninth blind round)

Scores: 7/8/8, 6/7/8, 7/6/7; average ~7.17 (best recent round), outside the
prizes solely without a live-cluster run. Documentation improvements:
- `README.md` now states the `mode=remote` path next to the KVM caveat and
  calls `scripts/differential.py` a cross-SDK wire check on the fake (not
  cluster fidelity).
- `docs/BISECT.md` records that calibration measures step 1, so a bad or
  unusually slow first step skews `check`/step estimates unless an explicit
  `CostModel` is supplied.

## Iteration 117 (the fiftieth blind round + reviewer pass)

Scores: 7/7/8, 6/7/7, 6/5/7 (~6.78), outside the prizes solely without a
live-cluster run. Two independent code-review passes surfaced concrete fixes:
- **Point lifetime while a kept winner runs**: `branches(keep=...)` now keeps
  the source point alive when any branch is kept (sync, async, compat), and
  exposes point ids on the yielded `models.Branches` list; `Promotion.commit` /
  `rollback` (sync + async) release those points, so `canary` promotion no
  longer hits `disk-held-by-point`. Regression tests in `test_machine.py` and
  `test_compat.py`.
- **Compat event-stream leak**: `compat.cluster.events` now cancels its pump
  thread and closes the official `Stream` in `finally` on timeout/error/early
  break, reopens on `unavailable` with `resume=True, follow=True` plus a
  0.1 s backoff, and drains already-queued events at the deadline. Added a
  thread/stream leak regression test.
- **Doc drift**: `docs/COEXISTENCE.md` now matches implemented `strict=` and
  `resume=`; README official-client interop paragraph updated; `.gitignore`
  stub path updated to `src/virtax_flow/_pb/`; coverage statement count
  8,079 statements.

## Iteration 118 (the fifty-first blind round)

Scores: 7/6/7, 7/6/7, 7/7/8; average ~6.89, outside the prizes solely
without a live-cluster run. No new code defects; fixed one stale test count in
`docs/research/competition/python-sdks.md` (364 -> 410).

## Iteration 119 (the fifty-second blind round)

Scores: 7/7/6, 7/8/8, 6/7/8; average ~7.0, outside the prizes solely
without a live-cluster run. One real CI flake found under full-suite load:
`test_cli_flag_overrides_scenario_strategy` asserted a specific `--strategy
auto` choice from millisecond calibration (linear vs segmented), which flipped
under load. Fixed to assert that the explicit CLI flag overrides the scenario's
`checkpointed` by producing any calibrated `plan`; `./scripts/check.sh
--coverage` now passes end-to-end (410 passed, 2 skipped, 89% over 8,129
statements). README statement count updated to match.

## Iteration 120 (the fifty-third blind round)

Scores: 6/7/6, 6/7/7, 6/6/8; average ~6.56, outside the prizes solely
without a live-cluster run. No new code defects in this round; all three
reproduced the gate (410 passed, 2 skipped, 30/30 parity, 27/27 differential,
204 exact trace events) and named the same single blocker.

## Iteration 121 (the fifty-fourth blind round)

Scores: 8/7/8, 7/7/7, 7/7/7; average ~7.22, outside the prizes solely
without a live-cluster run. Concrete findings fixed:
- `Outcome.points` now exposes retained source point ids when
  `race(..., keep_winner=True)` / `arace(..., keep_winner=True)`, so the caller
  owns and can remove both the winner and its point (regression test).
- `scripts/record_trace.py` explore step made deterministic under CPU load:
  plan `a` is now the sole success (`c` was a 50 ms sleeping success that could
  beat `a` under load and flip `explore_winner`). Re-recorded 204-event trace;
  four parallel `--verify` runs all passed.
- `site/index.html` cross-SDK section no longer claims "Not self-certifying";
  it explicitly states the 27/27 check validates wire agreement on the fake,
  not cluster fidelity.

## Iteration 122 (the fifty-fifth blind round)

Scores: 5/6/8, 7/7/8, 7/6/7; average ~6.78, outside the prizes solely
without a live-cluster run. Concrete cluster-readiness finding fixed in
`conformance.py` (the suite that `live.yml` will run on a real cluster):
- No longer asserts `hostname == machine.name` (OCI images may set their own
  hostname); now requires a non-empty hostname answer.
- Discovers the cluster's public range via `client.range.list()` instead of
  hard-coding the fake's `"public"` name.
- Added a regression test with a custom hostname and renamed range.

## Iteration 123 (the fifty-sixth blind round)

Scores: 7/8/8, 7/6/7, 6/8/8; average ~7.22, outside the prizes solely
without a live-cluster run. Concrete scaling defect fixed: `planner.plan()`
took ~40 s for 128 steps due to O(N^3) DP + all N-1 stride candidates. Now
exhaustive for N <= 32 and a geometric stride ladder with the same exact
per-culprit simulation above that; measured 0.083 s at 128 steps and 0.129 s
at 256 steps. Regression test and `docs/BISECT.md` updated.

## Iteration 124 (the fifty-seventh blind round)

Scores: 7/8/8, 8/7/7, 7/7/8; average ~7.33, outside the prizes solely
without a live-cluster run. Concrete fidelity/cleanup findings fixed:
- Fake `Cluster/Totals` and `Cluster/Pool` now report real state (workers,
  machines, cpus, memory, pool bytes, frozen-volume reserve) instead of empty
  protos; new test in `tests/test_control_groups.py`.
- Removed 22 generated TTS `.mp3` cache variants from git tracking and added
  `docs/demo/film/voice/` to `.gitignore`.

## Iteration 125 (the fifty-eighth blind round)

Scores: 6/7/7, 6/6/8, 7/8/8; average ~7.0, outside the prizes solely
without a live-cluster run. Concrete findings fixed:
- `tests/test_cluster.py` no longer asserts `hostname == machine.name`
  (matching `conformance.py` — OCI images may choose their own hostname).
- `README.md` and `SUBMISSION.md` now consistently cite 30/30 descriptor
  parity against official `virtax` 0.1.19 instead of stale 0.1.18 wording;
  README claim-map label changed from "Independent oracle" to "Cross-SDK
  wire check".

## Iteration 126 (the fifty-ninth blind round)

Scores: 6/7/8, 6/5/8, 7/7/8; average ~6.67, outside the prizes solely
without a live-cluster run. No new code defects; all three
reproduced the 414-test gate, 30/30 proto parity, 27/27 differential and
204-event trace. At the user's request, additional blind judges using the
free `iceman` and `beam` models were launched for the next round alongside
the standard trio.

## Extra free-model blind judges (user request, cycle 201)

- `opencode/iceman-free`: blocked by "Free usage limit reached" on the first
  attempt; switched to `opencode-go/iceman-contributor-free` (documented limit,
  took another path per the blocker rule).
- `opencode-go/iceman-contributor-free`: **8/7/8 (7.67)**, outside the prizes
  solely without a live-cluster run; noted untracked cache dirs as a hygiene
  concern (`git ls-files` confirms 0 committed cache/bytecode files).
- `opencode-go/beam-contributor` ($0): **7/8/8 (7.67)**, outside the prizes
  solely without a live-cluster run; credited event-stream resilience and
  cost-based bisect planning.

## Iteration 127 (the sixtieth blind round)

Scores: 6/7/7, 6/6/7, 7/7/8; average ~6.78, outside the prizes solely
without a live-cluster run. No new code defects; README statement count synced
to current coverage output (8,151).

## Iteration 128 (the sixty-first blind round)

Scores: 8/7/8, 6/7/8, 7/6/8; average ~7.22, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced 414
tests, 30/30 proto parity, 27/27 differential, 204 exact trace events and
89% coverage over 8,151 statements.

## Iteration 129 (the sixty-second blind round)

Scores: 7/6/8, 7/6/8, 6/7/8; average ~7.0, outside the prizes solely
without a live-cluster run. Fixed a small wasted-capture defect noted by a
judge: sync and async `bisect.py` no longer capture a checkpoint in `finally`
after a failed step (cleanup still runs; `tests/test_bisect.py` verifies).

## Iteration 130 (the sixty-third blind round)

Scores: 7/6/8, 8/7/8, 7/6/8; average ~7.11, outside the prizes solely
without a live-cluster run. No new code defects; README coverage statement
count changed to "~8,100" so it does not drift with every commit.

## Iteration 131 (the sixty-fourth blind round)

Scores: 7/7/8, 7/6/8, 7/6/7; average ~7.0, outside the prizes solely
without a live-cluster run. Two minor fixes:
- `_calibrate` / `_acalibrate` now include branch cleanup time in
  `CostModel.fork` (previously excluded).
- `planner.plan` docstring aligned with the `n <= 32` exhaustive DP cap.

## Iteration 132 (the sixty-fifth blind round)

Scores: 6/6/8, 7/7/8, 6/7/8; average ~7.0, outside the prizes solely
without a live-cluster run. Concrete framing/robustness fixes:
- Film narration, chapter labels, `docs/demo/film/index.html` and
  `SUBMISSION.md` no longer call the 27/27 check "Independent proof/oracle";
  they now say "cross-SDK wire check" and state it does not prove cluster
  fidelity. Films regenerated (71.9 s short / 125.4 s full) and all duration
  references synced.
- `benchmark.py` now detects the fake by exact build string `virtax-fake`
  instead of a substring `"fake"` match that could misclassify a real build.

## Iteration 133 (the sixty-sixth blind round)

Scores: 6/7/8, 6/6/8, 6/7/7; average ~6.89, outside the prizes solely
without a live-cluster run. One reported `keep_points=True` disk leak was
investigated and shown to be a false positive: the retained copies *are* the
frozen disks held by the kept points, so deleting them before the points fails
with `disk-held-by-point`. Added an exact invariant assertion to
`test_bisect_keeps_points_when_asked` and documented the lifetime in
`docs/BISECT.md`. Also fixed remaining spelled-out film durations in
`site/index.html` (72 s / 125 s).

## Iteration 134 (the sixty-seventh blind round)

Scores: 6/7/8, 7/6/8, 7/6/8; average ~7.0, outside the prizes solely
without a live-cluster run. No new code defects; all three verified the gate
(414 passed, 2 skipped, 30/30 parity, 27/27 differential, 204 exact events).

## Iteration 135 (the sixty-eighth blind round)

Scores: 6/7/8, 6/6/7, 6/6/8; average ~6.67, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
414-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 136 (the sixty-ninth blind round)

Scores: 7/6/8, 6/6/8, 6/6/8; average ~6.67, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
414-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 137 (the seventieth blind round)

Scores: 7/7/6, 6/6/8, 6/6/7; average ~6.56, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
414-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 138 (the seventy-first blind round)

Scores: 7/6/7, 7/6/7, 6/7/7; average ~6.67, outside the prizes solely
without a live-cluster run. One design point was queried (`Promotion.commit`
marks `committed=True` in `finally` on partial failure): this is deliberate
and tested (`test_commit_never_rolls_back_on_a_partial_failure`) — traffic is
already on the canary, so rolling back to a stopped/partial production
machine would be worse; docstring now states the operator recovery path.

## Iteration 139 (the seventy-second blind round)

Scores: 7/7/7, 6/7/8, 6/7/7; average ~7.0, outside the prizes solely
without a live-cluster run. No new code defects (one judge noted
`naive_replay_steps` is strategy-independent — intentional, it is the
cold-prefix-replay baseline for every strategy).

## Iteration 140 (the seventy-third blind round)

Scores: 8/7/7, 8/6/6, 7/6/7; average ~6.89, outside the prizes solely
without a live-cluster run. Two doc accuracy fixes:
- `docs/REVIEW.md` now states `live.yml` needs a KVM-capable `runner` or
  `mode=remote` secrets and has 0 runs, instead of claiming a GitHub-hosted
  KVM runner works by default.
- `docs/BISECT.md` notes that fake calibration timings vary with host load
  (0.022 s idle vs ~0.18 s under concurrent load).

## Iteration 141 (the seventy-fourth blind round)

Scores: 6/6/8, 8/7/8, 7/7/8; average ~7.22, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
414-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 142 (the seventy-fifth blind round)

Scores: 7/6/8, 7/7/8, 6/6/7; average ~7.0, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
414-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 143 (the seventy-sixth blind round)

Scores: 6/6/8, 7/7/8, 7/6/8; average ~7.0, outside the prizes solely
without a live-cluster run. One concrete point-lifetime consistency fix:
`fork()` (sync, async, compat) now accepts `keep_point` / `point_out` like
`fork_many()`, so callers can retain the source point while a real-cluster
fork may share its memory pages, matching `branches()`'s conservative policy;
added a regression test.

## Iteration 144 (the seventy-seventh blind round)

Scores: 7/6/7, 7/8/8, 7/8/8; average ~7.33, outside the prizes solely
without a live-cluster run. No new code defects; fixed stale 0.1.18 note in
`docs/API_COVERAGE.md` to 0.1.19 descriptor parity.

## Iteration 145 (the seventy-eighth blind round)

Scores: 7/7/8, 7/6/8, 6/7/8; average ~7.22, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
415-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 146 (the seventy-ninth blind round)

Scores: 7/6/8, 7/7/7, 7/7/8; average ~7.0, outside the prizes solely
without a live-cluster run. Two small accuracy fixes:
- `planner.py` linear docstring and `docs/BISECT.md` baseline table now agree
  on the linear engine's actual cost (1 point, 3 forks, conceptual baseline 0).
- Silenced an intermittent `PytestUnhandledThreadExceptionWarning` from the
  `threading.Timer` in `test_logs_follows_new_lines` (timer could fire after
  fixture teardown under CPU load); now suppresses `VirtaxError` and joins.

## Iteration 147 (the eightieth blind round)

Scores: 7/7/7, 7/6/7, 6/6/8; average ~6.89, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
415-test gate, 30/30 parity, 27/27 differential and 204 exact events.

## Iteration 148 (the eighty-first blind round)

Scores: 7/7/8, 7/7/7, 7/6/8; average ~7.22, outside the prizes solely
without a live-cluster run. No code defects; clarified `avirtax_client`'s
docstring to state its function scope (matching `asyncio_default_fixture_loop_scope`).

## Iteration 149 (the eighty-second blind round + Colab validation)

Scores: 7/8/8, 7/7/8, 6/6/8; average ~7.22, outside the prizes solely
without a live-cluster run. No new code defects.

Independent clean-environment validation on Google Colab (user-enabled CPU
runtime, Python 3.13.18, fresh clone of `main`):
- `pip install -e ".[dev]" virtax==0.1.19` succeeded;
- `pytest -q` -> **415 passed, 2 skipped** (55 s);
- `scripts/check_proto_parity.py` -> **30/30**;
- `scripts/record_trace.py --verify` -> **204 exact events**;
- `python -m virtax_flow conformance` -> **13 passed, 0 failed**;
- `python -m virtax_flow bisect examples/bisect-scenario.json` -> culprit 6,
  auto planner picked linear.
- Colab host has kernel 6.6.159+, no `/dev/kvm`, no `vmx`/`svm` flags, so
  virtax cannot boot there either (third independent host path confirmed
  blocked; live proof remains a submitter-side KVM/remote-cluster step).

## Iteration 150 (the eighty-third blind round + novel differentiators)

Scores: 7/7/8, 6/7/7, 7/6/7; average ~6.89, outside the prizes solely
without a live-cluster run. One timing flake fixed (`test_race_keeps_the_fastest_success`
now has a single successful plan under load).

Novel differentiators built to attack the two strongest software critiques:
- **Storage-bounded checkpoint planning** (`--max-points B`, `plan(max_points=B)`,
  `Plan.max_points` in JSON): guarantees peak frozen memory points and copied
  disks stay <= B while choosing the cheapest exact-simulated strategy that
  fits (`B=1` linear; `B>=2` stride `ceil((N-1)/(B-1))` or better DP/strided
  boundaries). `live.yml` runs `--max-points 4`. Documented in `docs/BISECT.md`
  and `docs/research/competition/differentiators.md`.
- **Live dual-SDK wire conformance** (`scripts/differential.py --api`):
  read-only comparison of `virtax_flow` and official `virtax` on the same live
  cluster (build, nodes, ranges, event kinds), emitted as `differential.json`
  in `live.yml`, replacing circular fake-only differential evidence once a
  user runs the workflow.

QEMU/KVM path checked and blocked: no `qemu-system-x86_64`, no `/dev/kvm`, no
`vmx`/`svm` flags on this host or on Colab (kernel 6.6.159+).

## Iteration 151 (the eighty-fourth blind round)

Scores: 7/6/7, 6/7/7, 7/7/6; average ~6.78, outside the prizes solely
without a live-cluster run. No new code defects; fixed secret-mask ordering
in `live.yml` (`::add-mask::` before writing `VIRTAX_API_KEY` to
`$GITHUB_ENV`) and softened coverage wording to "~88%" to match recent
measurements.

## Reviewer pass on novel differentiators (cycle 228)

Six concrete defects found and fixed with regression tests
(`tests/test_differentiators.py`):
- `max_points` was silently ignored on the classic `checkpointed` bisect path;
  a budget below `N+1` now forces budgeted strategy selection in sync/async.
- Calibration held 2 frozen points, violating `max_points=1`; point 0 is
  released before capturing point 1 (sync/async).
- Live dual-SDK event normalization mapped `PointFailedEvent` to
  `point_failed_event` vs our proto's `point_failed`, causing a false DIFF in
  `live.yml`; official names now strip the `_event` suffix.
- `--api` now falls back to `VIRTAX_API` as documented; module docstring updated.
- Tight-stride formula corrected to `ceil(N/(B-1))` in planner and docs;
  confirmation replay bound documented as at most `k` steps.
- `_infer_strategy` now classifies `(0, 1)` as linear so a 1-step scenario
  respects `max_points=1`.
Also fixed an intermittent signal/exit race in `test_async_spawn_and_branches`.

## Iteration 152 (the eighty-fifth blind round)

Scores: 7/7/7, 7/7/7, 7/8/8; average ~7.33, outside the prizes solely
without a live-cluster run. No new code defects; deepened the live dual-SDK
conformance from 4 read-only facts to 13 (build, nodes, ranges, networks,
machines/phases, disks/sizes, points, ports, totals, pool reserve, event
kinds) so `differential.json` on a real cluster is a substantive wire oracle.

## Iteration 153 (the eighty-sixth blind round)

Scores: 6/6/7, 6/7/8, 7/7/7; average ~6.89, outside the prizes solely
without a live-cluster run. No new code defects; all three reproduced the
425-test gate, 30/30 parity, 27/27 fake differential and 204 exact events.

## Iteration 154 (the eighty-seventh blind round + guest-state differentiator)

Scores: 7/7/7, 8/7/8, 7/6/7; average ~7.22, outside the prizes solely
without a live-cluster run. Hypothesis property tests now use `deadline=None`
so slow CI hosts do not produce spurious failures.

Novel differentiator built to directly address "no real guest-state evidence":
- `guest/state_agent.py` + `guest/state_agent.Dockerfile`: deployable
  stdlib-only in-guest observer reading real `/proc` processes, listening
  sockets, memory and sha256 file hashes (also a JSON line server for
  `Inside/Call`).
- `src/virtax_flow/state.py`: `inspect_state`, `compare_states`,
  `state_fidelity` (capture → fork → inspect → diff) and `bisect_state`
  (checkpointed binary search with an **in-guest state predicate** on warm
  forks). Fake models the command against its dict state for hermetic tests;
  real measurements are explicitly not claimed until `live.yml` runs.
- `python -m virtax_flow state-fidelity --json state-fidelity.json` wired into
  `live.yml`, plus `docs/GUEST_STATE.md` and differentiator audit entry
  (marked unique among surveyed entries, evidence pending user-side run).

## Iteration 155 (the eighty-eighth blind round + guest-state reviewer fixes)

Scores: 6/7/7, 7/7/7, 6/7/8; average ~7.0, outside the prizes solely
without a live-cluster run. Reviewer of `41adaef` found six concrete defects,
all fixed with regression tests:
- Packaged `_agent/state_agent.py` inside the wheel/sdist via `package-data`
  (byte-identical to `guest/state_agent.py`, asserted by test); verified wheel
  contains the agent. SPDX license string replaces deprecated TOML table.
- `state_fidelity` resumes from the single point it captured (four-step copy
  recipe) instead of calling `fork()` and capturing a second point; test asserts
  exactly one capture.
- CLI waits for `stopped` before removing the base machine and cleans the boot
  disk; `state_fidelity` releases points/copies only after fork cleanup succeeds.
- Fake recognizes uploaded agent paths via `Fs/Write` marker (supports custom
  `agent_path`), and a new test executes the real `guest/state_agent.py` against
  real `/proc` plus `--serve` protocol.
- Real agent performs a single `/proc` scan so `memory.rss_kb` matches its
  process list.
- `docs/GUEST_STATE.md` corrected on `boot_id` vs `Hosted.WhoIs`, Docker build
  context, and JSON snippet.

## Iteration 156 (the eighty-ninth blind round)

Scores: 8/6/8, 7/6/8, 6/7/8; average ~7.22, outside the prizes solely
without a live-cluster run. All three judges recognized the deployable
in-guest `/proc` observer as genuinely virtax-specific, but noted its real
`state-fidelity.json` has not been produced (pending user-run `live.yml`).
Clarified the differentiators-audit summary to point to the unique
guest-state observer section.

## Iteration 157 (the ninetieth blind round)

Scores: 7/7/8, 8/7/8, 8/7/7; average ~7.44, outside the prizes solely
without a live-cluster run. Judges confirmed the workflow layer is genuinely
point-native and the engineering hygiene is strong, but all three flagged
`live.yml` defaulting to `install` on `ubuntu-24.04` (which fails its own
`/dev/kvm` gate) and the exact `memory_delta_kb == 0` check in `StateDiff`
(real `/proc` jitter would make `identical` always false on a cluster).
Also: Google Colab QEMU/KVM attempt documented in `docs/COLAB_KVM.md` — QEMU
8.2.2 installs, but kernel 6.6.159+ has no KVM module, no `/dev/kvm` and no
vmx/svm CPU flags.

## Iteration 158 (the ninety-first blind round + reviewer of `d6579ba`)

Scores: 7/7/8, 6/6/7, 8/7/7; average ~7.11 (one judge saw an uncommitted
draft with ruff errors, now fixed). All three still rank outside the prizes
solely without a real-cluster run. Reviewer of `d6579ba` found 9 concrete
defects; 7 remaining after the already-committed tolerance and `live.yml`
fixes were fixed with regression tests:
- `pyproject.toml` build-system requires `setuptools>=77` (the SPDX license
  string fails on 68/76, both previously allowed).
- `state_fidelity` uses `bisect._resume` (guards missing boot disk, no
  `UnboundLocalError`), removes the fork with `disks="none"`, then always
  removes the point and tracked copies (one retry per copy), and fails loudly
  with `cleanup-failed` if the fork cannot be removed.
- `state_fidelity_cmd` gates boot-disk removal on `machine_gone` and fails
  loudly with `cleanup-failed` instead of reporting success on leaked machines.
- Fake recognises state agents per machine and per uploaded content;
  overwriting or another machine invalidates the modelled response.
- Real agent reports TCP listening sockets only (UDP `07` is not LISTEN).
- `tests/test_state.py` no longer skips without optional `virtax`.

## Iteration 159 (the ninety-second blind round)

Scores: 7/8/7, 6/6/8, 6/6/7; average ~7.11, outside the prizes solely
without a live-cluster run. All three praised the protocol-level fidelity,
441-test gate, documentation honesty and the `prove-live.sh` script (added
mid-round), and repeated that only an actual `live.yml` artifact or
`prove-live.sh` output can move the entry into prize contention.

## Iteration 160 (the ninety-third blind round + live.yml first-run audit)

Scores: 7/8/8, 7/6/7, 7/6/7; average ~7.0, outside the prizes solely
without a live-cluster run. A reviewer audited `live.yml` against the official
one-server install guide and found 9 concrete first-run failures in
`mode=install`; all fixed with regression tests:
official arch-aware `install-virtax-install.sh`, idempotent ssh key setup,
`ssh` vs `sshd`, `jq`-free route parsing, ufw/firewalld rules, preserved 64GiB
pool size, `vx cluster version`, mask-before-`GITHUB_ENV` with heredoc-safe
env write, upload `if-no-files-found: warn`, 90-minute timeout. Every `run: |`
block is now syntax-checked with `bash -n` in the test suite.

## Iteration 161 (the ninety-fourth blind round)

Scores: 6/6/7, 6/6/7, 7/7/8; average ~6.67, outside the prizes solely
without a live-cluster run. Two judges independently hit pytest's 120 s
per-test timeout under heavy concurrent load (both passed in isolation),
and all three noticed `docs/RUNNING_ON_A_CLUSTER.md` still claiming
`if-no-files-found: error` after `live.yml` switched to `warn`, plus stale
89% coverage vs the checked-in `.coverage` (85%). Fixed: per-test timeout
240 s, doc corrected, coverage re-measured at 90% and README updated.

## Iteration 162 (the ninety-fifth blind round)

Scores: 7/7/8, 7/6/8, 7/8/8; average ~7.33, outside the prizes solely
without a live-cluster run. No code defects found; all three confirmed the
444-test gate, 30/30 proto parity, 27/27 differential, 204-event replay,
90% coverage and the hardened `live.yml` / `prove-live.sh` path. Checkpoint 7
written early across the environment restart.

## Iteration 163 (the ninety-sixth blind round)

Scores: 7/8/7, 7/6/8, 7/7/8; average ~7.22, outside the prizes solely
without a live-cluster run. No code defects; all three verified 444 passed /
2 skipped, 30/30 proto parity, 27/27 differential, 204-event replay, 90%
coverage. Added `docs/FINAL_HANDOFF.md` with exact user-side steps to produce
the six real-cluster JSONs, attach them to SUBMISSION.md and record the
<=3-minute real-cluster video; removed internal cycle jargon from user docs.

## Iteration 164 (the ninety-seventh blind round)

Scores: 6/7/8, 6/6/7, 7/6/8; average ~6.78, outside the prizes solely
without a live-cluster run. No code defects. Two judges flagged the
"Submission draft" title in SUBMISSION.md; retitled to "Submission" and
linked `docs/FINAL_HANDOFF.md`. Round 97 confirms the plateau: further
software work cannot move rank without a user-run real-cluster artifact.

## Iteration 165 (the ninety-seventh blind round + Colab QEMU TCG evidence)

Scores: 6/7/8, 6/6/7, 7/6/8; average ~6.78, outside the prizes solely
without a live-cluster run. No code defects. `SUBMISSION.md` retitled from
"Submission draft" to "Submission". Per the user's request, QEMU+KVM was
probed on every eligible Colab runtime (CPU, T4 GPU; V5E1 TPU unavailable):
all lack KVM, so a real Debian guest was booted under QEMU TCG and the real
`guest/state_agent.py` was validated across `savevm`/`loadvm` snapshots. The
experiment revealed kernel `kworker/*` churn, leading to a kernel-thread-aware
observer fix (`kernel` flag + `kernel_threads_changed`). Explicitly QEMU TCG,
not KVM and not virtax (`docs/QEMU_TCG_EVIDENCE.md`).

## Iteration 166 (production-readiness wave before round 98)

No new blind scores yet (rounds 98+ will judge the new features). This wave
added four novel capabilities and fixed every blocker found by the prod audit,
deep-dive research, and three hostile reviewers: Schedule Explorer, Rollback
Horizon, real guest-service lifecycle proofs, and the N-1 warm-fleet capacity
gate. Public test suite grew 474 -> 843 (2 real-cluster skipped), packaging
wheel/sdist verified, repo-wide ruff clean, and the CI live proof now produces
and validates nine real-cluster JSON artifacts. Real-cluster execution remains
user-only (no /dev/kvm here).

## Iteration 167 (round 98: Astra 7/8/7, Iceman 7/7/7, Beam 7/7/8)

All three verified the suite (843 then; 868 now) and ranked outside the prizes
solely for zero real-cluster runs. Two reproduced defects were fixed with
tests: default `auto` no longer selects linear in-place for destructive checks
(`allow_in_place` opt-in, CLI `--allow-in-place`), and `bisect` CLI + live
proofs now enforce and independently verify `expected_first_bad`. Added a
memory-only live-state demo (worker killed, socket still listening, disk hashes
unchanged) to show a failure disk snapshots cannot diagnose. Live site/replay
text synced.

## Iteration 168 (round 99: Astra 7/8/8, Iceman 8/8/7 [2nd behind Branchbox], Beam 7/8/7)

Best round yet (~23/30). All ranked outside prizes / 2nd solely because zero
real-cluster runs. Astra reproduced a canary rollback defect (restored port to
candidate inside port 9090 and tore down candidate even when restore failed) —
fixed with exact-original-target restore, verified restoration before teardown,
`canary-rollback-incomplete`/`canary-commit-incomplete` states and regression
tests. Beam noticed differential printed 26 ok keys vs claimed 27/27 — added a
real 27th shared observation (`rules`), now 27/27. Tests 868 -> 872.

## Iteration 169 (round 100: Astra 7/8/8, Iceman 8/8/7, Beam 7/6/8)

~22.3/30; outside prizes solely for zero real-cluster evidence. Astra reproduced
an all-failed `race(keep_winner=True)` retaining a failed machine and point
(fixed sync/async, no failed resources retained; winner None) and a live smoke
test point leak (fixed with ExitStack cleanup). Site/docs stale "eight reports"
corrected to nine including guest-hooks.json; differentiator audit updated.
Tests 872 -> 878.

## Iteration 170 (round 101: Astra 7/8/7, Iceman 8/8/7 [2nd], Beam 7/8/7)

~22.3/30; outside prizes solely for zero real-cluster evidence. Fixed async
`aexplore` timeout mislabeling (successful sibling preserved; sync late
verification race), fixed `_wait_for_config` evidence-loss flake (proven 20/20
loaded + 36/36 concurrent), renamed churn-named tests, and repositioned the
public narrative around checkpoint-native correctness (guest-service hooks,
Schedule Explorer, Rollback Horizon, capacity gate, live-state demo) with
bisect/speculation as supporting features. Tests 878 -> 885.

## Iteration 171 (round 102: Astra 7/7/7, Iceman 7/8/7 [2nd], Beam 7/7/7)

~21.3/30; outside prizes solely for zero live-cluster evidence. Astra
reproduced a Rollback Horizon false-safe (downgrade clearing /ack/ids hid lost
acknowledged records); fixed by snapshotting expectations before undo/downgrade
at every boundary, nested all/any support, unavailable ledger → inconclusive.
Tests 885 -> 892.

## Iteration 172 (round 103: Astra 7/8/8, Iceman 7/7/8 [2nd], Beam 7/7/8)

~22.3/30; outside prizes solely for zero live-cluster evidence. Astra found
state-fidelity false confidence (ignored PIDs/boot_id, CLI exit 0 on DIFF,
live proof did not assert equality): fixed PID/boot_id equality, CLI DIFF exit
1, backend+cleanup JSON, proof assertions, guest-hooks verified required when
image configured. Tests 892 -> 899.

## Iteration 173 (round 104: Astra 8/8/7, Iceman 7/6/7, Beam 8/8/8 [24/30 best])

Outside prizes solely for zero live-cluster evidence. Astra reproduced a missing
ledger false-safe (`/ack/typo` → safe); fixed with `EvidenceMissing` →
inconclusive exit 3, schedule/replay invalid, explicit expected IDs intact.
Tests 899 -> 903.

## Iteration 174 (round 105: Astra 8/9/6, Iceman 6/7/7, Beam 6/6/7)

Outside prizes solely for zero live-cluster evidence. Astra reproduced a
Horizon false recovery when a forward step clears the ack ledger; fixed with
monotonic cumulative expected IDs; repro now rollback-window with no recovery.
Tests 903 -> 907.

## Iteration 175 (cycle 259: Fleet Cut, 0.1.21, tenth proof artifact, rebuilt film)

- Upgraded to official virtax 0.1.21: 30/30 shared proto descriptors identical, 27/27 dual-SDK differential on the fake.
- Added Fleet Cut (guest-service Quiesce/Resume barrier + coordinator + CLI + demo), interactive `site/fleet.html`, rebuilt 54 s/76 s launch film leading with Fleet Cut/Schedule/Horizon/Capacity, and `fleet-cut.json` as the tenth real-cluster proof artifact (honest `unavailable` when service absent).
- 940 passed, 2 clustered skipped; full gate green. Judges for round 107 to be run against the new commit and site.

## Iteration 176 (round 107: Astra 9/8/8, Iceman 8/7/8, Beam 6/7/6)

Round 107 evaluated Fleet Cut, 0.1.21 alignment, rebuilt film and site/fleet.html.
Astra 25/30 praised Fleet Cut as a distinctive flagship and fleet.html as the
better pitch; no code defect was reproduced. Fixed the film's unsupported
"web remembers an order" story to the tested epoch skew (1,2,3), re-rendered
81.4s/54.2s cuts at 940 tests, and added Capture failure mode to fleet.html.
All judges still rank outside prizes solely for zero real-cluster runs.

## Iteration 177 (cycle 261: Fleet Cut crash recovery + real writing workload)

Addressed round-107 engineering gaps: durable journal + `--recover` (matching-cut
resume, conflict preservation, idempotent point retention/cleanup) and a real
continuous guest writer fenced by SIGSTOP/CONT in the live proof (restored epoch
must equal fence epoch), plus a local real-Linux-process fence demo. 959 tests
pass; full gate green. Next: round 108 blind judges on the new commit.

## Iteration 178 (round 108: Astra 9/9/7, Iceman 8/8/7, Beam 7/6/7)

Round 108 evaluated crash recovery + real workload proof at ac7f722. Astra
25/30 (podium-caliber ambition; still no real-cluster evidence); Beam reported
journal validation polish and the lock-file unlink race. Fixed clean ValueError
for bad point ids, persistent lock file, recovery-incomplete/aborted journals
no longer replaceable, and configured live runs now require consistent Fleet
Cut. 959 tests, gate green. Next: communicating-service acknowledged-order
transaction demo.

## Iteration 179 (cycle 263: real communicating-service acknowledged-order demo)

Addressed Astra round-108 critique #2: real TCP web/db/cache services with
acknowledged orders; independent restores lose orders 4-7, Fleet Cut restores
exactly [1..7] and resumes to 8 through the real guest-service SIGSTOP/CONT
barrier. Fake point bookkeeping explicitly labelled. 962 passed, 2 skipped;
gate green. Next: round 109 blind judges.

## Iteration 180 (round 109: Astra 8/8/8, Iceman 7/7/7, Beam 7/7/8)

Iceman ranked the entry 1st among Python-SDK/tooling entries/top tier pending
live proof; Astra's contention critique of the transaction demo was fixed with
continuous background traffic + a real admission fence (busy refusals, drain,
consistent restored prefix) while unfenced captures tear. Added a real SIGKILL
coordinator-crash recovery test. 964 tests, gate green.

## Iteration 181 (round 110: Astra 8/9/9, Iceman 8/7/7, Beam 8/8/7)

Astra scored 26/30 with 9/10 build quality; main remaining critique was no
restored application accepting the next transaction. Demo now restarts fresh
servers from restored ledger bytes: torn stack rejects next order, Fleet Cut
stack accepts it durably on all three tiers. Beam reproduced async spawn
exit-code race (10/1500 under stress); fixed via direct bidi send, 0/3000 after,
regression tests added. 967 tests, gate green.

## Iteration 182 (round 111: Astra 8/8/9, Iceman 8/8/7, Beam 7/7/8)

Iceman ranked the entry 1st provisionally among listed entries; all three
reported no concrete code defects and full gate passing. Remaining critiques
are live-cluster evidence and documented operational limits. Added packaged
live-writer fallback for non-editable installs. 967 tests, gate green.

## Iteration 183 (round 112: post-real-cluster blind judges)

Two fresh blind judges reviewed the submission after the real-cluster proof
(third free judge model hit provider free quotas; no paid fallback used):

- **Sponsor engineer (Astra)**: 9/8/8 = **25/30**. Praised the genuinely
  distributed Fleet Cut protocol, recovery journal and real evidence; estimated
  likely top three / central estimate 2nd. Critical flaws: delayed-Quiesce
  recovery race; restored writers were not released/advanced; rules-10
  capacity unsupported. Also flagged stale public site/working tree.
- **Skeptical senior platform engineer (Beam)**: 8/7/8 = **23/30**. Top
  quartile; flaws: rules-10 capacity, empty hook command lists, transaction
  demo still fake-plane; working tree uncommitted.

Fixes in cycle 268: recovery now reserves idle guests via idempotent Resume so
delayed/in-progress Quiesce cannot fence after recovery (two regression tests);
Fleet Cut proof restores each point, verifies retained cut ownership, calls
Resume and requires the restored writer to advance (real: 168/88/9 →
169/89/10); capacity gate reviews rules 10 and returns a real `deficit` (exit
1, 4 slots vs 6 forks); guest-hooks defaults execute real `true` commands;
evidence/site/docs/working tree updated; public site pending deploy. Full
local gate re-run after commit. Final blind re-score: Astra sponsor engineer **9/9/8 = 26/30** (engineering best yet); flagged the embedded gh-pages film still showing the stale "No real-cluster run claimed" cut. Fixed by embedding the new 58 s film and cover at cache-busted asset paths on gh-pages. Next: user submit.
