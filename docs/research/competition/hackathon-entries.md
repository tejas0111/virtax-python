# Hackathon entries: the virtax holiday hackathon field

What other people have publicly built for the virtax holiday hackathon
(21 Dec 2026 - 2 Jan 2027), as seen on 23 December 2026.

This is a field survey, not a winners' list: the deadline is 2 January, many
entries are still being pushed, and private repositories cannot be seen. Every
row below links a public repository (or, for Understudy, a public video plus its
repository). Numbers come from each project's own README or from the GitHub API
on 2026-12-23, and are attributed as such; nothing here was run or verified by
me except where I say so.

The entry in this repository is `tejas0111/virtax-python`
(<https://github.com/tejas0111/virtax-python>). It is not listed as a competitor
below; the last section compares it with the field.

## How entries were found

GitHub repository search (name, description and README), the virtax topic, the
hackathon pages, and YouTube. The exact searches are in [Sources](#sources).
A repo counts as a public entry when either (a) its README names the hackathon,
or (b) it was created inside the event window and publicly describes virtax
work. Which one applies is noted where it matters. Repos that only touch the
word "virtax" by accident (an unrelated `boxd` Firecracker project, an old
hypervisor of the same name, an e-learning company) are excluded.

**Result: 24 public entries besides this one**, plus a handful of supporting
repos that are not entries.

## The field at a glance

- **Most entries build on points and forks.** Almost all of them use memory
  snapshots, forks or restores as the central primitive; the exceptions are a
  couple of WIP app repos where the virtax part is not visible yet.
- **PostgreSQL branching is the most crowded idea:** four entries
  (`vxpg`, `WarmBranch`, `pgvx`, `BranchDB`) put branchable Postgres on virtax.
- **Only three entries are Python SDKs:** `branchbox` (SDK + sandbox app),
  `revan997/virtax-python-sdk` (thin), and ours. SDK work is a much less
  crowded lane than "an app on top".
- **Live-cluster evidence separates the field.** About 14 entries show real
  machines, real measurements or both; the rest are tests against the fake
  control plane, skeletons, or WIP.
- **My depth buckets** (from public evidence only): 14 deep, 5 medium, 5 thin
  or WIP. That is an assessment of published evidence, not of the final
  submissions.

Legend for the depth column: **●●●** live cluster plus tests or measurements;
**●●** tests or a live demo, but not both; **●** one-off demo, skeleton or
unverified claim.

## SDKs and clients

| Entry | URL | What it does | Depth evidence |
|---|---|---|---|
| **Branchbox + `virtax` Python SDK** (stellarlumens29) | <https://github.com/stellarlumens29/branchbox> | Python SDK for virtax (sync and async, TypeScript-SDK namespaces and six failure classes) plus Branchbox: checkpoint an AI sandbox on a point, fork N branches with per-branch egress, run attempts, diff, keep the winner, roll back; includes a prompt-injection containment harness. | **●●● Deep.** 34 commits. Claims 177/177 TS-SDK methods, 155/155 control RPCs with fake handlers, 129 unit tests. Verified on a real single-node virtax cluster in GitHub Actions: checkpoint 0.189 s, 2-branch fork 0.180 s mean (n=8); 8/8 real injected-prompt runs contained, 32/32 channels blocked; 16/16 on the in-memory fake. Honest gaps: not on PyPI; guest/host service runtimes unproven in real slots; no positive egress control (CI cluster has no outside NAT). |
| **virtax-py** (revan997) | <https://github.com/revan997/virtax-python-sdk> | Thin Python SDK: TypeScript-style namespaces, `vx` endpoint rules, error classes, `FakeTransport`, one convenience (`image_oci`, `machine.until`). | **● Thin.** 2 commits. 8 unittest tests against the fake transport. README states it has never run against a live cluster, has no streaming exec or typed ids, and no async. |

## Databases and stateful services on points

| Entry | URL | What it does | Depth evidence |
|---|---|---|---|
| **vxpg** (gifarz) | <https://github.com/gifarz/vxpg> | Branchable, scale-to-zero PostgreSQL 17 on virtax: native guest service (CHECKPOINT before capture, post-fork `WhoIs` identity refresh), host service with metrics, pinned warm points, wake-on-connect psql proxy, reversible rollback, lineage UI. | **●●● Deep.** 10 commits. 25/25 CI tests (16 TS, 9 Go + vet). Live benchmarks on virtax 0.1.17 (L3 nested KVM): cold Postgres boot 12.3 s, warm template 1.889 s (6.5x), point capture 620 ms median, fork-to-ready 1.877 s, wake-on-connect 1.795 s. Committed raw JSON, docs site, published GHCR service images. |
| **WarmBranch** (itsolaph) | <https://github.com/itsolaph/warmbranch> | Fork a running PostgreSQL 17 on virtax so each branch starts with the source's populated `shared_buffers`; unmodified Postgres; coordinator with SQLite WAL journal, wake-on-SQL proxy, crash recovery. | **●●● Deep.** 6 commits. 30 paired runs: fork wins every first query, median 4.34x faster than a disk copy; disk copy wins every repeat (reported honestly). 32 forks add 92.4-92.9% less worker memory than 32 independent databases. Offline evidence verifiers, 89 s captioned demo, correctness/failure-mode doc. |
| **pgvx** (BhigC) | <https://github.com/BhigC/pgvx> | Serverless PostgreSQL branching control plane on virtax microVMs: PG-wire proxy with wake coalescing, SQLite metadata, point fork/rollback, hibernate/wake, live resize, parallel migration lab, Axum API, Prometheus metrics. | **●● Medium.** 15 commits. Rust with unit tests and a mock backend; live adapter uses virtax 0.1.18; live tests gated behind `VIRTAX_LIVE_TEST=1`. README says it was developed on macOS without KVM and that live benchmark numbers are not yet recorded. |
| **BranchDB** (sajadxdp0) | <https://github.com/sajadxdp0/branchdb> | Private PostgreSQL branches from running virtax points: copies every disk, starts the branch on its own network, rotates credentials, `restore-as` a point, labelled/resumable lifecycle, refuses unsafe repeats. | **●● Medium.** 1 commit (18 KB). Live demo on virtax 0.1.16, Ubuntu 26.04 nested KVM: fork, isolated writes, checkpoint restore to a third machine, cross-branch TCP blocked, password rotation, clean removal. Automated tests use the SDK fake. |

## Host, kernel and worker-level systems

| Entry | URL | What it does | Depth evidence |
|---|---|---|---|
| **shade** (whp-wessel) | <https://github.com/whp-wessel/shade> | Abuse classifier and sub-second shadow-fork quarantine for virtax microVMs: passive eBPF/KVM/PMU features, pure-Rust two-head ML, live-memory fork into a sinkholed quarantine, reversible egress containment. | **●●● Deep.** 27 commits. Trained on 96 real-binary virtax VM runs (2,130 windows) plus 3 public datasets. Frozen holdout: 0/186 benign false positives, 5/5 abuse VMs caught, 97.2% stealth recall, ECE 0.0114. Live 6-VM bare-metal demo (Ryzen 7 7700, Linux 7.3.4) with real XMRig, Nmap and llama.cpp; 3-minute demo video; agent 18.4 MB RSS. Caveat: README does not name the hackathon, though the repo was created inside the window. |
| **Holdfast** (GGGODLIN) | <https://github.com/GGGODLIN/holdfast> | An add-on for a virtax worker: labelled machines hibernate when idle while an eBPF program answers TCP keepalives; the first real packet wakes the machine and the same connection continues. | **●●● Deep.** 20 commits. 28 tests on real machines, all passed; 60,000 randomized conversations checked against a reference; about 180,000 reachable states explored; 16 mutants to check the tests can fail. Browser replay and a sub-3-minute video. Tested on virtax 0.1.18 under WSL 2; never on bare metal. |
| **Understudy** (VladimirRadev) | <https://github.com/VladimirRadev/understudy> | A virtax machine that outlives its server: an agent on every worker takes over machines after a power cut with the same memory, processes and open TCP connections. | **●●● Deep.** 67 commits. 52 power cuts in the campaign, 0 confirmed writes lost, 52/52 connections continued, median 4.3 s pause. Correctness argument plus a model; demo video "We cut the power. The machine went on.". It is honest about the cost: every answer waits for a point, and points fill the storage pool. |
| **later** (duongnq2798) | <https://github.com/duongnq2798/later> | Skips time inside forks of a serving machine to find faults that appear after days: forks a machine, fast-forwards it to a day, asks a check, bisects to the second a check begins to fail. Ships patches to `virtax-vmm`. | **●●● Deep.** 101 commits. Finds Node 10.8.0's 2^31 ms timer bug in under five minutes, bisects to 0.8 s, and leaves a point from just before. Six VMM patches for virtax 0.1.17-0.1.19; proof harness with planted faults and bars; every recorded round kept, failures included. Only on GitHub runners so far, not a server of its own. |
| **vx-branch** (mevlanayalcin) | <https://github.com/mevlanayalcin/vx-branch> | Fork-safe capability broker: grants are bound to the current machine via `Hosted.WhoIs`, a release destination re-checks the writer, point shard recovery. | **●●● Deep.** 21 commits. 28 Python proof tests plus trace/timing verifiers, Rust test suite, 100 local fault trials. Live: real jq 1.8.1 C build sharded 16 ways across one point (480 shard guests, 180 compilations), crash recovery 2.15 s vs 14.67 s rebuild; two-worker failover with a hard-killed backup worker; 50-clone scale run. |
| **Rewind** (khsbory) | <https://github.com/khsbory/rewind-virtax> | Captures a running workload on virtax, runs competing repairs from the same memory point in parallel, keeps the one that passes a verifier; SQLite recovery journal and loopback API. | **●●● Deep.** 27 commits. On a live AWS virtax 0.1.18 host: 37/37 unit tests with and without the API env, 100/100 immediate removals on each transport, 65/65 crash injections at 13 points, PostgreSQL transaction recovery demos. Explicit about being a trusted-operator tool, not a security boundary. |

## Cluster branching and fault exploration

| Entry | URL | What it does | Depth evidence |
|---|---|---|---|
| **Ramify** (JahanzaibMohsin9) | <https://github.com/JahanzaibMohsin9/ramify> | Forks a whole running cluster at one instant with TCP connections intact, then explores futures with faults, walks back to when a failure became certain, and blames the fault. | **●●● Deep.** 10 commits. Group points checked packet by packet: 48/48 forks kept every connection, 0.7-0.8 s median standstill vs 2.0-2.3 s for the safest alternative. Found a real virtax control-node bug (boxd-sh/virtax#1903), reproduced known etcd 3.5.1/3.5.5 bugs and a PostgreSQL 14.18 replica issue. Full result logs, two-server tests, 16-core GCP host. |
| **Multiverse** (rhedwan/Virtax) | <https://github.com/rhedwan/Virtax> | Isolated copies of a running virtax cluster, each branch keeping its TCP connections open through eBPF address translation; TUI dashboard for fork/isolate/loss/kill/rewind. | **●●● Deep.** 24 commits. 68 Rust tests, 11 Python tests, TCX namespace tests, Clippy, ShellCheck. 25/25 five KV scenarios with a 6 s lease; Postgres 16 + Valkey 8 demo 5/5; recovery 32/32. Full timing table (fork to ready 2.07 s median, checkpoint 1.88 s). |
| **stackfork** (abstradeapi) | <https://github.com/abstradeapi/Stackfork> | Treats a multi-machine application stack as one unit: ordered pause/capture/resume, fork onto a new isolated network with fresh machine ids, crash journal and recover, save/restore. | **●● Medium.** 1 commit. 10 tests against the SDK fake control plane plus typecheck; covers pause order, isolation, identity, rollback, recover, save/restore. No live-cluster results yet; README lists the limits (no single cluster-wide instant, in-flight connections break by design). |
| **XØRATH v8 PARADOX** (zalana28) | <https://github.com/zalana28/xorath> | `vmfork(8)`: one Python call resumes an in-flight transaction in eight virtax VMs from one point; each branch returns a different index, only one gets the original TCP port. | **●●● Deep.** 20 commits. Live runs on private Boxd machines; eight-branch evidence JSON, signed provenance, offline judge/replay and a 2:17 demo. Also 100 restored writers with zero stale debits. Explicitly reuses earlier XØRATH editions for the lifecycle helper and assets; v8 work is the continuation API, port handoff, journal and fault drills. |

## Agent sandboxes, applications and installers

| Entry | URL | What it does | Depth evidence |
|---|---|---|---|
| **vxdock** (lutimize) | <https://github.com/lutimize/vxdock> | The Docker Engine API on virtax: every container is a microVM, `docker commit` of a running container keeps its memory, and `docker run` of that image continues instead of starting. Works with the ordinary docker CLI, Compose and Testcontainers. | **●●● Deep.** 3 commits. 15 unit tests and 23 end-to-end tests through the real clients on a real single-node virtax 0.1.18 (nested QEMU); the same suite passed on a GitHub runner with 0.1.19. Demo recordings, detailed limits section, MIT. |
| **Forkpool** (80058-JASON) | <https://github.com/80058-JASON/runner-kvm-probe> | Warm-template agent sandboxes on virtax: boot and warm one template, capture a point, fork N machines from it, run tasks, hibernate idle forks, meter wall time/execs/bytes. | **●● Medium.** 39 commits. End-to-end smoke test against the `virtax/testing` fake (passing locally). A GitHub Actions benchmark workflow installs a real single-node virtax on a KVM runner and runs cold-vs-10-forks plus hibernate/wake, uploading evidence; the README gives no numbers. |
| **Undo for AI agents** (nikolas-sapa) | <https://github.com/nikolas-sapa/virtax-hackathon> | An agent's VM can only reach a gateway that holds every outbound effect (payments, messages) until a person approves or undoes it; after an undo the machine returns to its point and unapproved effects never leave. Includes fork-three-fixes and guess-and-rewind. | **●●● Deep.** 121 commits. 100,000 random histories and 518,163 crashes with 0 broken promises; 12/12 planted faults noticed; the demo was right in 10/10 runs with a killed gateway; benchmarks for save/fork/undo. A GitHub workflow installs virtax and runs the kill tests on every PR. |
| **ArcBoot** (aniketgrimdall-cell) | <https://github.com/aniketgrimdall-cell/arcboot> | Provisions Ubuntu in Hyper-V on Windows, installs virtax 0.1.16 and verifies a live microVM fork: same UUID and counter continue, disk writes in the child do not touch the parent. | **●● Medium.** 1 commit. A 61-second recorded demo and a release with output; all five observations asserted. No cloud account needed. Tested on one Ryzen laptop; the README states it is not a general security-isolation claim. |
| **Vesper** (Viswesh934) | <https://github.com/Viswesh934/vesper> | Interactive storytelling PWA whose pacing adapts to pulse/breathing estimates from a phone camera, with an OpenAI-backed Node server. | **● Thin on virtax.** 8 commits. The GitHub description says each session runs in an isolated virtax microVM, but the repository contains zero mentions of virtax (I searched the whole tree) and the README documents only the app. The app itself has build/test/lint scripts; no virtax evidence is public. |
| **Forkyard** (0x65dead) | <https://github.com/0x65dead/forkyard> | Preview environments by forking a running app with its database copied; orchestrator handles multi-disk copies, rollback, reaping and fork-time statistics. | **● Thin/WIP.** 4 commits. Four tests of the orchestrator against an injected fake. No server has been touched yet ("nothing bought, nothing published"); seven documented virtax traps are handled in code; a live spike and demo are planned. |
| **As You Were** (StephenSook) | <https://github.com/StephenSook/as-you-were> | When a virtax server crashes, its machines should carry on with the same memory, open connections and confirmed writes. | **● Thin/WIP.** 48 commits, but the README is explicit: "Nothing here runs yet." It imports virtax and documents limits as parts arrive. |
| **virtax-hackathon** (agadape) | <https://github.com/agadape/virtax-hackathon> | A WIP Go entry; the visible workflow checks whether virtax installs and boots a microVM on a GitHub-hosted runner. | **● Thin/WIP.** 27 commits. README is five lines and names no product yet; no results are stated. |

## Nearby repos that are not entries

These are useful context, but they are not (or not established as) hackathon
entries, so they are not counted above.

| Repo | URL | What it is |
|---|---|---|
| virtax smoke test | <https://github.com/StephenSook/virtax-smoke-test> | 11 shell scripts that install virtax on one empty server and check machines, ports, points, forks, egress, hibernate, networks, killed components, two workers, Python/TypeScript SDKs, speed and a source build. Runs on GitHub runners. A test harness, not a product. |
| virtax-ci-test | <https://github.com/raj921/virtax-ci-test> | Checks that virtax installs and runs one busybox machine on a GitHub-hosted runner. Tiny (1 commit). |
| terraform-provider-virtaxinstall | <https://github.com/boxd-sh/terraform-provider-virtaxinstall> | Official-org Terraform provider for the virtax installer, created 22 Dec. Possibly an employee hackathon build (employees may build but cannot win), possibly official tooling; the rules do not let me tell which. |
| boxd-pi-roam | <https://github.com/boxd-sh/boxd-pi-roam> | Official-org "boxd machines for Pi Roam", created 21 Dec. Product integration in the official org, not described as a hackathon entry. |
| boxd SDK mirror | <https://github.com/boxd-sh/sdk> | Official Python and TypeScript SDKs for the older boxd product (read-only mirror). Background for the platform, not an entry. |
| medivhc/boxd | <https://github.com/medivhc/boxd> | An unrelated Firecracker-based sandbox platform that happens to share the `boxd` name. No virtax references. Excluded as a false positive. |

## Sources

All read on 2026-12-23.

**Hackathon pages**

- <https://virtax.dev/hackathon/> - dates, prizes, ideas, judging, rules.
- <https://virtax.dev/hackathon/submit> - the hand-in form; no entry gallery.
- <https://virtax.dev/blog/> - checked for hackathon posts; none as of this date.
- <https://hackathonhub.eu/events/virtax-holiday-hackathon-2026> - third-party listing of the same event.
- <https://discord.gg/ka46ermEUB> - the boxd Discord. Not readable without a person's login, so no Discord entries or announcements are recorded.
- <https://x.com/boxd_sh/status/2135047058231009575> - the announcement post. Replies were not readable, so entries posted only on X may be missing.

**GitHub search queries** (API, sorted by updated)

```text
virtax
virtax in:readme
"virtax holiday" in:readme
boxd in:readme created:2026-12-15..2027-01-31
topic:virtax
topic:virtax-hackathon
microvm hackathon created:2026-12-15..2027-01-31
hackathon fork snapshot created:2026-12-20..2027-01-03
virtax point created:2026-12-20..2027-01-03
understudy virtax
vmfork
```

**Entry repositories**

- <https://github.com/stellarlumens29/branchbox>
- <https://github.com/revan997/virtax-python-sdk>
- <https://github.com/gifarz/vxpg>
- <https://github.com/itsolaph/warmbranch>
- <https://github.com/BhigC/pgvx>
- <https://github.com/sajadxdp0/branchdb>
- <https://github.com/whp-wessel/shade>
- <https://github.com/GGGODLIN/holdfast>
- <https://github.com/VladimirRadev/understudy>
- <https://github.com/duongnq2798/later>
- <https://github.com/mevlanayalcin/vx-branch>
- <https://github.com/khsbory/rewind-virtax>
- <https://github.com/JahanzaibMohsin9/ramify>
- <https://github.com/rhedwan/Virtax>
- <https://github.com/abstradeapi/Stackfork>
- <https://github.com/zalana28/xorath>
- <https://github.com/lutimize/vxdock>
- <https://github.com/80058-JASON/runner-kvm-probe>
- <https://github.com/nikolas-sapa/virtax-hackathon>
- <https://github.com/aniketgrimdall-cell/arcboot>
- <https://github.com/Viswesh934/vesper>
- <https://github.com/0x65dead/forkyard>
- <https://github.com/StephenSook/as-you-were>
- <https://github.com/agadape/virtax-hackathon>
- Supporting: <https://github.com/StephenSook/virtax-smoke-test>, <https://github.com/raj921/virtax-ci-test>, <https://github.com/boxd-sh/terraform-provider-virtaxinstall>, <https://github.com/boxd-sh/boxd-pi-roam>, <https://github.com/boxd-sh/sdk>, <https://github.com/medivhc/boxd>

**Videos**

- Understudy: <https://www.youtube.com/watch?v=pQ1I9snWSuQ>
- XØRATH: <https://www.youtube.com/watch?v=DoZdYeE6cJ8>
- Branchbox: <https://www.youtube.com/watch?v=AwTPrfw3wek>
- virtax-py: <https://www.youtube.com/watch?v=J7fmCF-78ao>
- Holdfast: <https://youtu.be/Qy0Q6eUzqm4> · replay <https://holdfast-replay.vercel.app>
- shade: <https://youtu.be/_FWkg4CvTEs>

Also checked: Devpost (no virtax event found), LinkedIn and X search results
(only the boxd announcement), and the virtax documentation site for the
platform's own SDK surface.

## How we compare

**Same lane.** Of the 24 public entries, only two are Python SDKs besides ours:
Branchbox and `virtax-py`. `virtax-py` is thin (8 tests, fake transport, never
on a cluster), so the real comparison is Branchbox. It is strong: full
TypeScript-SDK surface parity, 129 tests, a real-cluster CI run with timings,
and an application on top (forkable AI sandboxes with egress isolation and a
prompt-injection harness). If a judge compares the three Python entries,
Branchbox currently has the best *public evidence* of working against a real
cluster, and we should not claim to be the only Python SDK.

**Where our depth is different.** Our edge is not "Python client" alone; it is
what the client makes testable:

- every service group of the control API, sync and async, with typed errors,
  streaming `exec`/logs/fs, event-driven waits and leader fallback;
- a fake control plane that serves the real protobuf services over a real gRPC
  socket, not a transport double or in-memory handlers, so the tests exercise
  the wire format;
- speculative execution (`explore`, `race`, keep the winner) and warm-VM pytest
  fixtures built directly on points and forks;
- 940 tests against the fake, 2 cluster tests skipped, per the README.

That combination is the virtax-native story: points and forks are not just a
feature we wrap, they are how the SDK is tested and how a user's tests get fast.

## Update: 25 December 2026 (evening)

The field moved quickly. A GitHub search on 25 December returned 48 public
repositories for the hackathon (up from 24 on 23 December). Newly seen entries
relevant to this submission's flagship workflows:

| Entry | What it does | Closest to | Notes |
| - | - | - | - |
| [`Thirumurugan-12/stack-point`](https://github.com/Thirumurugan-12/stack-point) | One command fences an app, Postgres and Redis, captures three VMs, forks the whole stack on its own network | **Fleet Cut** | Live cluster numbers (fence 248 ms, capture 520 ms, held 768 ms; 15.6 ms independent-capture spread measured; torn forks lose 7–10 rows). App-level fencing, not a guest-service RPC, and no rollback of a partial capture described in the README. |
| [`swiftbotlabs/blackout`](https://github.com/swiftbotlabs/blackout) | Freezes a database cluster once, then power-cuts every combination of servers and checks acknowledged writes | Rollback Horizon / fleet state | Found and reported seven virtax faults on 0.1.19, six fixed on 0.1.21. Real cluster, extensive evidence. |
| [`satanrayshe/splitbrain`](https://github.com/satanrayshe/splitbrain) | Captures every machine of a cluster at one instant, resumes with TCP alive, runs fault schedules on each copy | Schedule Explorer / group fork | 170 real trials on GitHub Actions; 166 unit tests; real clock-step finding. |
| [`JahanzaibMohsin9/ramify`](https://github.com/JahanzaibMohsin9/ramify) | Cluster fork + future tree, walkback and blame; guest agents freeze apps and close networks | Fleet Cut / bisect | Real cluster; three upstream bugs reported and fixed. |
| [`lucab85/labfork`](https://github.com/lucab85/labfork) | Captures a multi-node Kubernetes lab, forks and resets it per learner | Fleet Cut / capacity | Real cluster, explicit "coordinated capture of a quiet cluster, not an atomic snapshot" limit. |
| [`shiran-yu/virtax-sentry`](https://github.com/shiran-yu/virtax-sentry) | eBPF egress control by name and byte budget for a machine and its forks | Host/guest services | Host-services lane. |

**What this means for the bet.** Fleet Cut now has a direct, live-proven rival
in stack-point. Its app-specific fence is easier to deploy for one stack; ours
is a generic guest-service Quiesce/Resume barrier with idempotent cut IDs,
conflict detection, deadline-bounded commands, capture cleanup and resume on
partial failure, exposed as SDK + CLI. The fair test is the same three-tier
stack under a write load: compare torn captures, held-window time, partial
failure recovery, and whether a second concurrent cut is refused. We can run
that test only on a real cluster; the fake-plane demo establishes the protocol
and failure semantics, not the timings. `docs/FLEET_CUT.md` records the demo
and limits.
