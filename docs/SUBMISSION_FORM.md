# Submission form packet (paste-ready)

> The submitter files the official form and clicks submit. This file keeps the
> copy, links, assets and disclosures in one place so every surface describes
> the same tested version. Verify the published revision before filing.

## Official form fields (https://virtax.dev/hackathon/submit) — paste values

The live form (checked 27 Dec 2026) has six fields. Values verified against the
current revision:

| Form field | Paste value | Notes |
| --- | --- | --- |
| **Team name** | as registered | submitter fills at filing time |
| **Your email** | email of any team member | submitter fills at filing time |
| **Code** | `https://github.com/tejas0111/virtax-python` | public repo, README first screen has outcome, screenshot, quickstart |
| **Video** | `https://tejas0111.github.io/virtax-python/assets/live-run.mp4` (139.87 s, actual screen recording) and `https://tejas0111.github.io/virtax-python/assets/winning-proof-87s.mp4` (87 s, Fleet Cut proof film, motion reconstruction) | both are direct `video/mp4` links (verified 200, Content-Type `video/mp4`), under the 3-minute limit. If the field accepts one link only, use `live-run.mp4` — the form says “showing it run. A screen recording is fine.” The 87 s proof film is linked from the README, live site and repo. |
| **Demo optional** | `https://tejas0111.github.io/virtax-python/` | live site; interactive Fleet Cut step-through at `.../fleet.html`, 204-event replay at `.../replay.html` |
| **What you built** | see below (4 sentences, what it does + how it uses virtax under the hood) | paste-ready |

**What you built (paste-ready):**

> virtax-flow is a release-safety lab for stateful apps on virtax: it captures a
> fleet of networked guests at one consistent boundary (Fleet Cut), restores
> forks that keep running and serving, and verifies offline that no acknowledged
> order was lost. On a real single-node virtax 0.1.21 cluster, fair back-to-back
> independent checkpoints ~4.1 s apart restored three guests at 5/25/45 and lost
> 110 of 111 capture-window acknowledgments, while Fleet Cut preserved all 4,649
> pre-cut acknowledgments, persisted order 4,664 on every tier, and restored
> forks resumed their stopped processes and accepted order 210 over TCP. Under
> the hood it drives `Machine/Capture`, `Point/Ready`, `Disk/Copy`,
> `Machine/Create` from a point, `Inside/Call`, streaming `Inside/Exec`,
> `Fs/Read`/`Fs/Write`, `Cluster/Events`, and the guest-service
> `Configure`/`Hook` over Unix-socket gRPC through a vendored official Python SDK
> adapter synced to virtax 0.1.23 (30/30 proto descriptor parity; 13/13
> conformance against the live 0.1.21 cluster). It adds an N−1 capacity gate with
> min-cut advice, checkpointed bisect, rollback horizon, warm-VM pytest
> fixtures, and a 24-report offline verifier (`python scripts/verify_evidence.py`
> → `PASS: 24 JSON files passed, build 8c7846ee18fee6db`).

Submission links are direct-playable `video/mp4` on the GitHub Pages host, so
“a file link we can open” works without a GitHub login or download step. The
GitHub blob pages remain available as a fallback.

## Assets and links

- **Title:** virtax-flow — checkpoint-native correctness and operations for virtax
- **Repository:** https://github.com/tejas0111/virtax-python
- **Live site:** https://tejas0111.github.io/virtax-python/
- **Interactive Fleet Cut demo:** https://tejas0111.github.io/virtax-python/fleet.html
- **Interactive replay (204 events):** https://tejas0111.github.io/virtax-python/replay.html
- **Real-cluster evidence (24 JSON files + transcript):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-26
- **[Watch the Fleet Cut proof film](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/winning-proof.mp4)** — 87 s (1:27) product-release motion reconstruction of real cluster evidence (1080p H.264 + AAC neural narration). [Transcript](demo/winning-proof/transcript.txt) · [Captions SRT](demo/winning-proof/captions.srt) / [VTT](demo/winning-proof/captions.vtt) · [Production notes and sources](demo/winning-proof/REPORT.md)

- **[Live terminal run](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-run.mp4)** — 139 s real terminal execution on a real cluster (1920×1080 H.264 + AAC, LIVE TERMINAL RUN · REAL CLUSTER · 26 DEC 2026)

- **Earlier real-cluster terminal film (158 s, typeset replay of captured output, labelled):** `docs/demo/real-cluster-proof.mp4`
- **Fake-plane overview (58 s short cut):** `docs/demo/virtax-python-film-short.mp4`
- **Fake-plane overview (89 s full cut):** `docs/demo/virtax-python-film.mp4`
- **Captions:** `docs/demo/virtax-python-film.srt`, `.vtt`, `docs/demo/virtax-python-film.chapters.txt`
- **Thumbnail:** `docs/demo/cover.jpg`
- **Screenshot gallery:** `docs/demo/screens/` (`index.png`, `fleet.png`, `replay.png`,
  `docs.png`, `index-mobile.png`, `fleet-mobile.png`)
- **License:** Apache-2.0 (`LICENSE`)

## One-line description

Fleet Cut preserves acknowledged orders across three virtax guests; warm
forks expose a rollback that hides a SQLite order and verify its repair.

## Longer description (ready to paste)

Fleet Cut preserved every pre-cut acknowledgment across three networked guests on one physical worker.
In a real web/db/cache workload, a fourth guest submitted orders outside the
cut. Fair back-to-back independent points (~4.1 s apart) restored web/db/cache
at 5/25/45 and lost 110 of 111 capture-window acknowledgments from the earliest
tier; a separate spaced-capture run missed 1,146 acknowledged orders (2,314 /
2,885 / 3,464). A fresh stack rejected order 6 without writing. **Fleet Cut**
closed admission, drained writes and held all three guests through capture and
point readiness. All three ledgers ended at 4,663, preserving all 4,649 pre-cut
acknowledgments, and a fresh stack persisted order 4,664 on every tier. The
fresh services ran together on one guest using restored ledger bytes.
Separately, real forks of all three cut points resumed their stopped
processes through the guest service and durably accepted order 210 equally on
all three tiers (fork-continue-live.json).

Eight real memory points yielded eight warm forks with inherited SQLite TEMP session markers.
The new reader always passed. The old reader missed acknowledged `order-42`
at boundary 2 and recovered at 3. Dual-write made both readers pass throughout.

**Session continuity: the established TCP connection persisted.** A real restored
fork resumed the same established TCP connection (local port 53518, contiguous
acks 183 → 203, no errors) with all three ledgers equal, while the original
machine kept serving (183 → 383). The restored process memory and its established TCP socket survived the fork alongside all three ledgers.

**[Coordinator recovery](FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, recovery took 86, 315 and 884 ms respectively. All three replays succeeded.

**[Paired benchmark](FLEET_CUT.md#paired-live-benchmark).** Both strategies submitted captures back-to-back. At first read after restore, independent epochs diverged in 5/10 pairs; Fleet Cut epochs matched in 10/10. The median combined time rose from 3.200 to 4.784 s in this small, fixed-order sample.

Verify offline: `python scripts/verify_evidence.py` → `PASS: 24 JSON files passed, build 8c7846ee18fee6db`.
See `tests/test_verify_evidence.py` for tamper tests.

The repo also provides Schedule Explorer, Rollback Horizon, an N−1 max-flow capacity
gate, cost-bounded checkpointed bisect, speculative execution/canary, warm-VM
pytest fixtures, a typed sync+async client, vendored official protos (30/30
descriptor parity with 0.1.23) and a 204-event verified replay.

**Current upstream status:** source, vendored protos and the SDK adapter are
synced to official virtax **0.1.23** (rules 12; 30/30 descriptors, 27/27
dual-SDK checks on the fake, 13/13 conformance against the live 0.1.21
cluster); the capacity gate accepts rules 1–12 and blocks a point over a `lost`
disk (`disk_lost`). The 24-report real-cluster bundle below remains the
**virtax 0.1.21 / rules 10** capture from 26 Dec 2026 and is pinned to build
`8c7846ee18fee6db` for reproducibility — see
[UPGRADE_NOTES.md](UPGRADE_NOTES.md).

**Real-cluster evidence (26 Dec 2026):** the 24-report evidence bundle passed on a real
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
baseline pool and warm both 6/6 fit after pinning/copying both points to `worker-0`, loss scenario 6 missing, advice: 1 additional worker, min-cut explanation); a real single-guest three-tier
order run restored identical 1..69 ledgers preserving all 68 pre-cut acks and a
fresh stack durably accepted order 70; a real restored-fork test resumed stopped
tier processes via the guest service and accepted order 210 over TCP equally on
all three tiers (209 → 210); `pytest -m cluster` 2/2.

**Honest scope:** the single-node cluster had one worker, so multi-worker
failure injection was not possible (the capacity deficit is dominated by the
baseline shortage). The fresh-stack next-order checks restart fresh services from restored ledger
bytes; a separate real-fork test resumes the stopped processes and accepts
order 210 over TCP on all three restored tiers. The local TCP demo uses fake
point bookkeeping. The original idle state check was followed by a real TCP
listener and seeded file test (`state-fidelity-server.json`). The 204-event replay and
58 s / 89 s films are fake-plane overviews. The 158 s terminal replay typesets
captured real output with waits omitted and labelled. See `evidence/` for raw
results and `docs/FINAL_HANDOFF.md` to reproduce on another cluster.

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
- **How it is built:** 1213 passed, 2 real-cluster skipped; ruff/mypy clean;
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
   and produced the twelve core reports. The transcript and follow-up transaction,
   SQLite, recovery, benchmark, capacity and state artifacts are also in
   `evidence/cluster-2026-12-26/`: conformance 13/13, live dual-SDK differential
   14/14, hooks verified, three-machine Fleet Cut consistent with real writers
   restored and advanced after Resume (168/88/9 → 169/89/10), cleanup ok, and
   `pytest -m cluster` 2/2. Remaining scope limits are listed above.
3. **"Isn't Fleet Cut just application fencing, like stack-point?"** Both need
   application cooperation. Fleet Cut is generic over any cluster with the
   `virtax-flow` guest service: idempotent cut ownership, conflict detection,
   deadline-bounded commands, owned-point rollback, durable journal and
   idempotent recovery, exposed as SDK + CLI. stack-point is app-specific
   fencing with live timing evidence. Our networked workload checks the client’s
   acknowledgment history and reads back every ledger after a fresh write.

## Before filing: verify and disclose

- [x] Real-cluster run completed (26 Dec 2026) and twelve core JSON reports + extras +
      `cluster-info.txt` + `proof3.log` committed in
      `evidence/cluster-2026-12-26/`; README/SUBMISSION/site state which
      numbers are real and which are fake-plane.
- [x] `pytest -q` → `1213 passed, 2 skipped, 1 xfailed` without cluster credentials.
- [x] Run `./scripts/check.sh` on the final revision (re-run 27 Dec 2026; see `docs/PROGRESS.md` cycle 313).
- [x] Flagship film: `docs/demo/winning-proof.mp4`, 87 s product-release motion reconstruction (1080p H.264 + AAC neural narration), with captions SRT/VTT and transcript.
- [x] Live screen recording: `docs/demo/live-run.mp4`, 139.87 s raw terminal execution on the real cluster (served as direct `video/mp4` at `https://tejas0111.github.io/virtax-python/assets/live-run.mp4`).
- [x] Earlier 158 s real-cluster terminal replay (typeset replay of captured output,
      labelled, one fresh doctor call) at `docs/demo/real-cluster-proof.mp4`
      with transcript/notes; the 58 s / 89 s films remain fake-plane overviews.
- [x] Check form links and deployed site against the final revision (direct video links HTTP 200 `video/mp4`; live site shows 1,213 tests, 24 JSON, all three video badges; checked 27 Dec 2026).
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
