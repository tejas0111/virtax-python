# Submission form packet (paste-ready)

> The submitter files the official form and clicks submit. This file keeps the
> copy, links, assets and disclosures in one place so every surface describes
> the same tested version (`main` at `2a2c62c` or later (site gh-pages `fe7f9a2`); verify the commit before filing).

## Core fields

- **Title:** virtax-flow — checkpoint-native correctness and operations for virtax
- **Repository:** https://github.com/tejas0111/virtax-python
- **Live site:** https://tejas0111.github.io/virtax-python/
- **Interactive Fleet Cut demo:** https://tejas0111.github.io/virtax-python/fleet.html
- **Interactive replay (204 events):** https://tejas0111.github.io/virtax-python/replay.html
- **Real-cluster evidence (ten core JSON reports, transaction/state/capacity/replay extras + transcript):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-26
- **Real-cluster terminal film (158 s, typeset replay of captured output, labelled):** `docs/demo/real-cluster-proof.mp4`
- **Film (58 s short cut):** `docs/demo/virtax-python-film-short.mp4`
- **Film (89 s full cut):** `docs/demo/virtax-python-film.mp4`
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

**Real-cluster evidence (26 Dec 2026):** the ten-report proof passed on a real
single-node virtax 0.1.21 cluster (KVM-hosted Linux 6.18, build
`8c7846ee18fee6db`, rules 10, 2 members) and is committed under
`evidence/cluster-2026-12-26/`: conformance 13/13; benchmark medians cold boot
1.815 s, capture 0.168 s, disk copy 0.005 s, start from point 0.044 s; live
dual-SDK differential identical on all 14 compared fields; bisect culprit step
6; state-fidelity identical; schedules 2 pass / 4 fail; horizon break at 2,
recovery at 3; guest hooks verified; Fleet Cut consistent with three real
writers restored at fence epochs 168/88/9 whose restored forks kept cut
ownership and advanced to 169/89/10 after Resume (original writers advanced to
176/93/11), cleanup ok; real rules-10 capacity gate returned `deficit` (exit 1,
pool 4/6 and warm 0/6, min-cut explanation); a real single-guest three-tier
order run restored identical 1..69 ledgers preserving all 68 pre-cut acks and a
fresh stack durably accepted order 70; `pytest -m cluster` 2/2.

**Honest scope:** the single-node cluster had one worker, so multi-worker
failure injection was not possible (the capacity deficit is dominated by the
baseline shortage); the TCP three-tier acknowledged-order demo and the 204-event
replay use the protocol-faithful fake plane (transactions restore ledger bytes,
not process memory); `state-fidelity.json` uses an idle `sleep` guest. The
58 s / 89 s films are fake-plane overviews; real-cluster numbers live only in
`evidence/` and the 158 s terminal replay (captured outputs, waits omitted and
labelled). See `docs/FINAL_HANDOFF.md` to reproduce on another cluster.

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
- **How it is built:** 974 passed, 2 real-cluster skipped; ruff/mypy clean;
  30/30 proto parity; 27/27 dual-SDK differential on the fake; 204 exact
  replay events; packaging wheel/sdist test; 0 broken links; secret scan.

## Three toughest questions (short answers)

1. **"Why not just use the official SDK?"** The official SDK is the protocol
   client; `virtax-flow` provides the layer above it — guest service lifecycle
   and barrier RPCs, Fleet Cut coordination/recovery, schedule and rollback
   exploration, capacity planning, checkpointed bisect — and can run on the
   official client through `adapt()`.
2. **"Does this actually work on virtax?"** Yes — a full `prove-live.sh` run
   on a real virtax 0.1.21 cluster (build `8c7846ee18fee6db`, rules 10) passed
   and produced all ten core reports plus `cluster-info.txt`, `proof3.log` and
   the real transaction/capacity/state extras in
   `evidence/cluster-2026-12-26/`: conformance 13/13, live dual-SDK differential
   14/14, hooks verified, three-machine Fleet Cut consistent with real writers
   restored and advanced after Resume (168/88/9 → 169/89/10), cleanup ok, and
   `pytest -m cluster` 2/2. Remaining scope limits are listed above.
3. **"Isn't Fleet Cut just application fencing, like stack-point?"** Both need
   application cooperation. Fleet Cut is generic over any cluster with the
   `virtax-flow` guest service: idempotent cut ownership, conflict detection,
   deadline-bounded commands, owned-point rollback, durable journal and
   idempotent recovery, exposed as SDK + CLI. stack-point is app-specific
   fencing with live timing evidence. Our real-cluster Fleet Cut proof now
   verifies restored writers advance after Resume, alongside recovery/protocol/
   failure handling and a local contention demo. The fair next test is the
   same three-tier acknowledged-order workload on real points: torn captures,
   held-window time, partial-failure recovery, concurrent-cut refusal.

## Before filing: verify and disclose

- [x] Real-cluster run completed (26 Dec 2026) and ten core JSON reports + extras +
      `cluster-info.txt` + `proof3.log` committed in
      `evidence/cluster-2026-12-26/`; README/SUBMISSION/site state which
      numbers are real and which are fake-plane.
- [x] `TMPDIR=/data/tmp/pytest ./scripts/check.sh` -> `ALL CHECKS PASSED`
      (`974 passed, 2 skipped` at commit `2a2c62c` or later).
- [x] 158 s real-cluster terminal replay (typeset replay of captured output,
      labelled, one fresh doctor call) at `docs/demo/real-cluster-proof.mp4`
      with transcript/notes; the 58 s / 89 s films remain fake-plane overviews.
- [x] All links in the form open; site updated at gh-pages `fe7f9a2` for
      `main` `2a2c62c`.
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
