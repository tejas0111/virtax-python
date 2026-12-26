# Submission form packet (paste-ready)

> The submitter files the official form and clicks submit. This file keeps the
> copy, links, assets and disclosures in one place so every surface describes
> the same tested version (`main` at `894da42` or later; verify the commit
> before filing).

## Core fields

- **Title:** virtax-flow — checkpoint-native correctness and operations for virtax
- **Repository:** https://github.com/tejas0111/virtax-python
- **Live site:** https://tejas0111.github.io/virtax-python/
- **Interactive Fleet Cut demo:** https://tejas0111.github.io/virtax-python/fleet.html
- **Interactive replay (204 events):** https://tejas0111.github.io/virtax-python/replay.html
- **Film (54 s short cut):** `docs/demo/virtax-python-film-short.mp4`
- **Film (81 s full cut):** `docs/demo/virtax-python-film.mp4`
- **Captions:** `docs/demo/virtax-python-film.srt`, `.vtt`, `docs/demo/virtax-python-film.chapters.txt`
- **Thumbnail:** `docs/demo/cover.jpg`
- **Screenshot gallery:** `docs/demo/screens/` (`index.png`, `fleet.png`, `replay.png`,
  `docs.png`, `index-mobile.png`, `fleet-mobile.png`)
- **License:** Apache-2.0 (`LICENSE`)

## One-line description

`virtax-flow` rides on virtax memory points and guest services to coordinate
multi-machine checkpoints, catch lost updates and rollback failures, audit
quiet captures, check N−1 warm-fleet capacity, and recover a crashed Fleet Cut
coordinator.

## Longer description (ready to paste)

virtax-flow is a workflow layer beside the official `virtax` 0.1.21 Python SDK.
Its flagship, **Fleet Cut**, fences application writers across machines through
a real guest service implementing `virtax.init.Guest` plus
`/virtax.flow.State/Quiesce` and `/Resume`, captures all points only after
every barrier acknowledgement and strict readiness, then resumes; partial
failures roll back only owned points. It has an atomic fsynced journal and a
`--recover` command that reconciles a crashed coordinator, resumes only the
matching cut owner, and preserves conflicts. Local real-process demos exercise
a continuous TCP web/db/cache order workload with an admission fence (busy
refusals, drained in-flight work, consistent restored prefix, and fresh
restarted processes rejecting the next order only on torn state). The repo
also provides Schedule Explorer, Rollback Horizon, an N−1 max-flow capacity
gate, cost-bounded checkpointed bisect, speculative execution/canary, warm-VM
pytest fixtures, a typed sync+async client, vendored official protos (30/30
descriptor parity with 0.1.21), a 204-event verified replay, and ten
real-cluster proof artifacts scripted in `live.yml` / `prove-live.sh`.

**Honest scope:** all evidence in this build sandbox is against the
protocol-faithful fake control plane, real local Unix-socket gRPC, and real
host processes. No real virtax cluster was available (no `/dev/kvm`), so no
real-cluster numbers or restore semantics are claimed. Run
`docs/FINAL_HANDOFF.md` on a KVM host or a cluster you own to produce the ten
JSON artifacts before final hand-in.

## What was built with virtax (criteria notes)

- **What it does with virtax:** uses `Machine/Capture`, `Point/Ready`,
  `Disk/Copy`, `Machine/Create` from a point, `Inside/Call`, streaming
  `Inside/Exec`, `Fs/Read`/`Fs/Write`, `Cluster/Events`, guest service
  `Configure`/`Hook`, and `virtax.init.Guest` over Unix-socket gRPC. Adapts
  the official SDK (`virtax_flow.adapt`).
- **Hard problems:** distributed fence ownership with lost replies and
  uncertain captures; durable crash recovery with lock/fsync and conflict
  preservation; bounded schedule/rollback exploration; N−1 placement with
  min-cut explanation; async bidi send-after-close reliability.
- **How it is built:** 967 passed, 2 real-cluster skipped; ruff/mypy clean;
  30/30 proto parity; 27/27 dual-SDK differential on the fake; 204 exact
  replay events; packaging wheel/sdist test; 0 broken links; secret scan.

## Three toughest questions (short answers)

1. **"Why not just use the official SDK?"** The official SDK is the protocol
   client; `virtax-flow` provides the layer above it — guest service lifecycle
   and barrier RPCs, Fleet Cut coordination/recovery, schedule and rollback
   exploration, capacity planning, checkpointed bisect — and can run on the
   official client through `adapt()`.
2. **"Does this actually work on virtax?"** Not yet demonstrated on a real
   cluster in this sandbox (no `/dev/kvm`, no credentials). What is verified
   locally is extensive; what is prepared for the cluster is the ten-artifact
   live proof with strict invariants, including a real writer fenced by
   SIGSTOP/CONT and restored-epoch equality. Do not claim cluster results
   until `fleet-cut.json`/the other artifacts are produced; see
   `docs/FINAL_HANDOFF.md`.
3. **"Isn't Fleet Cut just application fencing, like stack-point?"** Both need
   application cooperation. Fleet Cut is generic over any cluster with the
   `virtax-flow` guest service: idempotent cut ownership, conflict detection,
   deadline-bounded commands, owned-point rollback, durable journal and
   idempotent recovery, exposed as SDK + CLI. stack-point is app-specific
   fencing with live timing evidence; its numbers are stronger live proof,
   while our recovery/protocol/failure handling and local contention demo are
   deeper. The fair test on a real cluster is the same three-tier workload:
   torn captures, held-window time, partial-failure recovery, concurrent-cut
   refusal.

## Before filing: verify and disclose

- [ ] Real-cluster run completed (if available) and ten JSON artifacts +
      `cluster-info.txt` attached or linked; state which numbers are real.
- [ ] `TMPDIR=/data/tmp/pytest ./scripts/check.sh` -> `ALL CHECKS PASSED`
      (`967 passed, 2 skipped` expected at this commit).
- [ ] Record and verify the ≤3-minute real-cluster terminal video
      per `docs/REAL_CLUSTER_RECORDING.md` if a cluster was available; the
      54 s / 81 s films remain fake-plane overviews.
- [ ] All links in the form open; site matches the repo commit.
- [ ] Submit manually before **2 Jan 2027 23:59 CET**. This repository never
      submits or publishes on your behalf.

## Demo reset / no hidden state

Every local demo creates its own temporary directory, fake `Control` cluster,
and (for real-process demos) child processes, and cleans up in `finally`
including on injected failures. No services, daemons, database state or
background jobs are required between runs. Run from a fresh clone with
`pip install -e ".[dev]"`; `python examples/transaction_fleet.py`,
`python examples/fleet_cut.py`, and `python scripts/fence_workload_demo.py`
are self-contained. Linux `/proc` and `/bin/sh` are required for the
real-process demos only.
