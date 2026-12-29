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
| **Video** | Paste the public link to the 1:49 live-run film (actual screen recording of a live 29 Dec 0.1.25/rules-13 Fleet Cut run) after pushing `site/` and verifying anonymous playback: `https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4` (fallback GitHub blob: `https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-fleet-0125/live-fleet-0125.mp4`). | One URL. Actual screen recording (`docs/demo/live-fleet-0125/live-fleet-0125.mp4`, site copy `site/assets/live-fleet-0125.mp4`), 1:49, 1080p H.264+AAC, narrated and captioned; boot wait skipped (labelled), 1.5×/2.5× speed, output unedited. The 87 s motion-reconstruction summary film (`site/assets/winning-proof-0125.mp4`) is the companion, not primary. `site/` must be pushed before the public URL works. |
| **Demo optional** | `https://tejas0111.github.io/virtax-python/` | live site; interactive Fleet Cut step-through at `.../fleet.html`, 204-event replay at `.../replay.html` |
| **What you built** | see below (4 sentences, what it does + how it uses virtax under the hood) | paste-ready |

**What you built (paste-ready):**

> virtax-flow coordinates checkpoints across networked virtax guests and checks
> whether the restored application can safely accept its next write. On one
> virtax 0.1.25 worker (build `14b855de77d891b0`, rules 13) both strategies kept
> every pre-capture acknowledgment, but independent points restored ledgers at
> 6/34/42 and rejected order 7, while Fleet Cut restored three equal ledgers at
> 5,404 and fresh services persisted order 5,405 on all three; separately,
> restored forks resumed stopped processes and accepted order 209 over TCP. Under
> the hood it drives `Machine/Capture`, `Point/Ready`, `Disk/Copy`,
> `Machine/Create` from a point, `Inside/Call`, streaming `Inside/Exec`,
> `Fs/Read`/`Fs/Write`, `Cluster/Events`, and the guest-service
> `Configure`/`Hook` over Unix-socket gRPC through a vendored official Python SDK
> adapter synced to virtax 0.1.23 (descriptors byte-identical to official 0.1.23 through 0.1.25, 30/30 each; 0 live 0.1.25 differential differences; 13/13
> conformance against the live 0.1.25 cluster). It adds an N−1 capacity gate
> with min-cut advice, checkpointed bisect, rollback horizon, warm-VM pytest
> fixtures, and a 24-file offline verifier for the latest bundle
> (`python scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125`
> → `PASS: 24 JSON files passed, build 14b855de77d891b0`; the earlier pinned
> 24-file bundle verifies by default as `PASS: 24 JSON files passed, build
> 8c7846ee18fee6db`).

The primary film is the [1:49 live-run film](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4): an actual screen recording of one live Fleet Cut run on 29 Dec 2026 against the real 0.1.25/rules-13 cluster (separate run JSON in `docs/demo/live-fleet-0125/`; 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). The [87 s motion reconstruction](https://tejas0111.github.io/virtax-python/assets/winning-proof-0125.mp4) depicts the checked **28 Dec 2026 virtax 0.1.25/rules-13** bundle (build `14b855de77d891b0`, numbers in `evidence/cluster-2026-12-28-0125/`) and is the companion summary. The earlier [26 Dec 2026 0.1.21/rules-10 film](https://tejas0111.github.io/virtax-python/assets/winning-proof-87s.mp4) is kept for comparison as the 26 Dec run. `site/` needs pushing before the public URL works; GitHub blob pages remain available as a fallback. Do not submit the failed recovery archive. Existing video links are direct-playable `video/mp4` on the GitHub Pages host, so
“a file link we can open” works without a GitHub login or download step.

## Assets and links

- **Title:** virtax-flow — checkpoint-native correctness and operations for virtax
- **Repository:** https://github.com/tejas0111/virtax-python
- **Live site:** https://tejas0111.github.io/virtax-python/
- **Interactive Fleet Cut demo:** https://tejas0111.github.io/virtax-python/fleet.html
- **Interactive replay (204 events):** https://tejas0111.github.io/virtax-python/replay.html
- **Latest real-cluster evidence (24 JSON files, 28 Dec 2026, virtax 0.1.25 / rules 13):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-28-0125
- **Earlier pinned real-cluster evidence (24 JSON files + transcript, 26 Dec 2026, virtax 0.1.21 / rules 10):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-26
- **[Watch the live-run film](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-fleet-0125/live-fleet-0125.mp4)** — 1:49 **actual screen recording** of one live Fleet Cut run on 29 Dec 2026 against the real virtax 0.1.25 (rules 13) cluster (separate run JSON: 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). 1080p H.264 + AAC neural narration, burned captions. [Transcript](demo/live-fleet-0125/transcript.txt) · [Captions SRT](demo/live-fleet-0125/captions.srt) / [VTT](demo/live-fleet-0125/captions.vtt) · [Run JSON](demo/live-fleet-0125/live-transaction-fleet.json) · [Notes and provenance](demo/live-fleet-0125/REPORT.md) · public site copy `site/assets/live-fleet-0125.mp4` (push `site/` before the public URL works)
- **[Companion 87 s summary film](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/winning-proof-0125.mp4)** — motion reconstruction of the checked 28 Dec 2026 virtax 0.1.25 (rules 13) evidence bundle (build `14b855de77d891b0`; numbers in `evidence/cluster-2026-12-28-0125/`). 1080p H.264 + AAC neural narration. [Transcript](demo/winning-proof-0125/transcript.txt) · [Captions SRT](demo/winning-proof-0125/captions.srt) / [VTT](demo/winning-proof-0125/captions.vtt) · [Production notes and sources](demo/winning-proof-0125/REPORT.md) · public site copy `site/assets/winning-proof-0125.mp4` (push `site/` before the public URL works)
- **Earlier 26 Dec 2026 film:** [87 s motion reconstruction](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/winning-proof.mp4) of the virtax 0.1.21 (rules 10) run (numbers are 26 Dec data; site copy `site/assets/winning-proof-87s.mp4`)

- **[Live terminal run](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-run.mp4)** — archive only: single-guest transaction passed, recovery failed (`wrong-phase` at 01:43). The successful SIGKILL drills are a separate run.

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
cut. Fair back-to-back independent points (1.044 s span) restored web/db/cache
at 6/34/42 and lost 43 of 43 capture-window acknowledgments from the earliest
tier; a separate staggered-capture run missed 1,337 acknowledged orders
(2,672 / 3,347 / 4,011, range 2,673–4,009). A fresh stack rejected order 7
without writing. **Fleet Cut** closed admission, drained writes and held all
three guests through capture and point readiness. All three ledgers ended at
5,404, preserving all 5,396 pre-snapshot acknowledgments, and a fresh stack
persisted order 5,405 on every tier. In a matched cut-window measurement
between the pre-snapshot and the Fleet Cut call's return (1.914 s), the client
received 10 further acknowledgments and 1 busy refusal; the restored ledgers
include 8 of those 10 acknowledgments (5,404 = 5,396 + 8) and every
pre-snapshot acknowledgment. The other 2 are not in the restored ledgers and
their order numbers (5,405–5,406) follow the restored prefix; admission is closed
until Resume, so they are acknowledged after Resume and appear among the 7,258
post-Resume orders (client acknowledgments at cut return: 5,396 + 10 = 5,406 >
restored 5,404). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; the fenced
window observed 1 busy refusal. The fresh services ran together on one
guest using restored ledger bytes. Separately, real forks of all three cut
points resumed their stopped processes through the guest service and durably
accepted order 209 equally on all three tiers (fork-continue-live.json).

Eight real memory points yielded eight warm forks with inherited SQLite TEMP session markers.
The new reader always passed. The old reader missed acknowledged `order-42`
at boundary 2 and recovered at 3. Dual-write made both readers pass throughout.

**Session continuity: the established TCP connection persisted.** A real restored
fork continued the same established TCP connection (local port 41222, from ack
171 to 183, contiguous 172–183, total 183, no errors) with the restored ledgers
equal (171 → 183); the original machine kept serving to 251. The restored
process memory and its established TCP socket survived the fork alongside all
three ledgers.

**[Coordinator recovery](FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, the three drills recovered in 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points) respectively. All three replays succeeded and certified their journaled point sets.

**[Paired benchmark](FLEET_CUT.md#paired-live-benchmark).** Ten trials alternated arm order by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent). At first read after restore, independent epochs diverged in 4/10 pairs; Fleet Cut epochs matched in 10/10 (0/10 divergence). Median total time was 1.423 s (p95 1.663 s) for independent and 2.220 s (p95 2.378 s) for Fleet Cut in this small sample.

Verify offline: latest rules-13 bundle (24 JSON, including the rules-13 capacity artifacts):
`python scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain` → `PASS: 24 JSON files passed, build 14b855de77d891b0`.
Earlier pinned rules-10 bundle (24 JSON): `python scripts/verify_evidence.py` → `PASS: 24 JSON files passed, build 8c7846ee18fee6db`.
See `tests/test_verify_evidence.py` for tamper tests.

The repo also provides Schedule Explorer, Rollback Horizon, an N−1 max-flow capacity
gate, cost-bounded checkpointed bisect, speculative execution/canary, warm-VM
pytest fixtures, a typed sync+async client, vendored official protos (30/30
descriptors byte-identical to 0.1.23 through 0.1.25, 30/30 each) and a 204-event verified replay.

**Current upstream status:** source, vendored protos and the SDK adapter are
synced to official virtax **0.1.23** (rules 12; descriptors byte-identical across official 0.1.23–0.1.25, 30/30 each, 27/27
dual-SDK checks on the fake), while the latest live evidence was captured on
virtax **0.1.25** (build `14b855de77d891b0`, rules 13; 13/13 conformance, 0
differential differences against official 0.1.25). The capacity gate accepts
rules 1–13: it blocks a point over a `lost` disk (`disk_lost`), and for
rules 13 computes physical slots minus the number of distinct demanded points,
then caps at demand (`layer_accounting="conservative_shared_layers"`) as a
conservative shared-layer bound, not exact cluster fit. The earlier 24-report bundle remains pinned
on **virtax 0.1.21 / rules 10** (build `8c7846ee18fee6db`) for reproducibility —
see [UPGRADE_NOTES.md](UPGRADE_NOTES.md).

**Latest real-cluster evidence (28 Dec 2026):** the 24-report evidence bundle
passed on a fresh single-node virtax 0.1.25 cluster (KVM host 8 vCPU / 32 GiB,
build `14b855de77d891b0`, rules 13, 2 members `worker-0` + `ingress-0`, one
worker) and is committed under `evidence/cluster-2026-12-28-0125/`:
conformance 13/13; benchmark medians cold boot 1.848 s, capture 0.0946 s, disk
copy 0.00205 s, start from point 0.0231 s; live dual-SDK differential against
official 0.1.25 with 0 differences; bisect culprit step 6; state-fidelity
(including server workload) identical; schedules 2 pass / 4 fail; horizon break
at 2, recovery at 3; SQLite horizon consistent; guest hooks verified (plus
command-executing follow-up); Fleet Cut and fleet-cut-fenced consistent (3
points, fenced run 88.23 s); transaction-fleet back-to-back 6/34/42 vs Fleet
Cut 5,404 equal with order 5,405 persisted on all tiers; restored forks
accepted order 209 (208 → 209); established TCP session survived on port 41222
(restored fork continued acks 171 → 183, contiguous 172–183; original served to 251); three SIGKILL drills recovered in 0.55 / 0.75 /
1.13 s; paired benchmark 4/10 independent divergence vs 0/10 Fleet Cut;
cleanup ok. The rules-13 capacity gate returned `deficit` on two 640 MiB
points (6 forks each, demand 12, 512 MiB margin, `issues=[]`); `worker-0`
had `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool
fit (flow 12, missing 0), warm flow 0 (missing 12), losing `worker-0` leaves
12 missing (warm and pool deficit 12); advice recommends 1 additional
12-slot worker with both points copied to `worker-0`. Rules-13 accounting is a conservative bound, not exact
cluster fit.

**Earlier pinned real-cluster evidence (26 Dec 2026):** the 24-report evidence
bundle passed on a real single-node virtax 0.1.21 cluster (KVM-hosted Linux
6.18, build `8c7846ee18fee6db`, rules 10, 2 members) and remains committed
under `evidence/cluster-2026-12-26/`: conformance 13/13; benchmark medians
1.815 / 0.168 / 0.005 / 0.044 s; differential identical on 14 compared fields;
bisect step 6; schedules 2/4; horizon break 2 / recovery 3; guest hooks
verified; Fleet Cut fence epochs 168/88/9 → 169/89/10; real rules-10 capacity
gate returned `deficit` (baseline pool and warm both 6/6 fit on `worker-0`,
one-worker loss leaves 6 missing, advice: 1 additional worker); restored order
210; `pytest -m cluster` 2/2.

**Honest scope:** each single-node cluster had one worker, so multi-worker
failure injection was not possible. The fresh-stack next-order checks restart
fresh services from restored ledger bytes; separate real-fork and session tests
resume the stopped processes and established TCP connection on all restored
tiers. The local TCP demo uses fake point bookkeeping. The original idle state
check was followed by a real TCP listener and seeded file test
(`state-fidelity-server.json`). The 204-event replay and 58 s / 89 s films are
fake-plane overviews. The 158 s terminal replay typesets captured real output
with waits omitted and labelled. See `evidence/` for raw results and
`docs/FINAL_HANDOFF.md` to reproduce on another cluster.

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
- **How it is built:** 1281 passed, 2 real-cluster skipped, 1 xfailed; ruff/mypy clean;
  30/30 proto parity; 27/27 dual-SDK differential on the fake; 204 exact
  replay events; packaging wheel/sdist test; 0 broken links; secret scan.

## Three toughest questions (short answers)

1. **"Why not just use the official SDK?"** The official SDK is the protocol
   client; `virtax-flow` provides the layer above it — guest service lifecycle
   and barrier RPCs, Fleet Cut coordination/recovery, schedule and rollback
   exploration, capacity planning, checkpointed bisect — and can run on the
   official client through `adapt()`.
2. **"Does this actually work on virtax?"** Yes — a full run on a fresh real
   virtax 0.1.25 cluster (build `14b855de77d891b0`, rules 13) produced the
   latest 24-report bundle in `evidence/cluster-2026-12-28-0125/`: conformance
   13/13, live dual-SDK differential against official 0.1.25 with 0
   differences, hooks verified, state-fidelity identical, schedules/horizon
   expected failures, Fleet Cut consistent, restored forks and established TCP
   session continuing, three SIGKILL recoveries, paired benchmark and cleanup.
   The earlier pinned 0.1.21 / rules-10 bundle in `evidence/cluster-2026-12-26/`
   adds 24 reports including the real capacity gate. Remaining scope limits are
   listed above.
3. **"Isn't Fleet Cut just application fencing, like stack-point?"** Both need
   application cooperation. Fleet Cut is generic over any cluster with the
   `virtax-flow` guest service: idempotent cut ownership, conflict detection,
   deadline-bounded commands, owned-point rollback, durable journal and
   idempotent recovery, exposed as SDK + CLI. stack-point is app-specific
   fencing with live timing evidence. Our networked workload checks the client’s
   acknowledgment history and reads back every ledger after a fresh write.

## Before filing: verify and disclose

- [x] Latest real-cluster run completed (28 Dec 2026, virtax 0.1.25 / rules 13):
      24 JSON reports + `cluster-info.txt` + `MANIFEST.json` committed in
      `evidence/cluster-2026-12-28-0125/`; earlier 26 Dec 0.1.21 / rules-10
      24-report bundle remains in `evidence/cluster-2026-12-26/`;
      README/SUBMISSION/site state which numbers are real and which are
      fake-plane.
- [x] `pytest -q` → `1281 passed, 2 skipped, 1 xfailed` without cluster credentials.
- [x] Run `./scripts/check.sh` on the final revision (re-run 27 Dec 2026; see `docs/PROGRESS.md` cycle 313).
- [x] Primary film: `docs/demo/live-fleet-0125/live-fleet-0125.mp4` (site copy `site/assets/live-fleet-0125.mp4`), 1:49 **actual screen recording** of a live 29 Dec 2026 virtax 0.1.25/rules-13 Fleet Cut run with run JSON, 1080p H.264 + AAC neural narration, captions SRT/VTT and transcript. Companion 87 s summary film: `docs/demo/winning-proof-0125.mp4` (`site/assets/winning-proof-0125.mp4`), motion reconstruction of the checked 28 Dec bundle (build `14b855de77d891b0`). Earlier 26 Dec 2026 0.1.21/rules-10 film: `docs/demo/winning-proof.mp4` (`site/assets/winning-proof-87s.mp4`).
- [ ] Push `site/` and host the live-run film (`site/assets/live-fleet-0125.mp4`) and summary film (`site/assets/winning-proof-0125.mp4`), then verify anonymous playback before filing (public URL needs `site/` pushed).
- [x] Earlier 158 s real-cluster terminal replay (typeset replay of captured output,
      labelled, one fresh doctor call) at `docs/demo/real-cluster-proof.mp4`
      with transcript/notes; the 58 s / 89 s films remain fake-plane overviews.
- [ ] Check form links and deployed site against the final revision (direct video links HTTP 200 `video/mp4`; live site shows 1,281 tests, 24 latest JSON / 24 pinned JSON, all three video badges; checked 28 Dec 2026).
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
