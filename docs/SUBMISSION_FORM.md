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
| **Video** | Paste the public link to the 1:49 live-run film (actual screen recording of a live 29 Dec 0.1.25/rules-13 Fleet Cut run) after pushing `site/` and verifying anonymous playback: `https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4` (fallback GitHub blob: `https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-fleet-0125/live-fleet-0125.mp4`). | One URL. Actual screen recording (`docs/demo/live-fleet-0125/live-fleet-0125.mp4`, site copy `site/assets/live-fleet-0125.mp4`), 1:49, 1080p H.264+AAC, narrated and captioned; boot wait skipped (labelled), 1.5×/2.5× speed, output unedited. The 87 s motion-reconstruction summary film (`site/assets/winning-proof-0125.mp4`) is the companion, not primary. `site/` is published and the URL verified (29 Dec 2026). |
| **Demo optional** | `https://tejas0111.github.io/virtax-python/` | live site; interactive Fleet Cut step-through at `.../fleet.html`, 204-event replay at `.../replay.html` |
| **What you built** | see below (5 sentences, what it does + how it uses virtax under the hood) | paste-ready |

**What you built (paste-ready):**

> virtax-flow coordinates checkpoints across networked virtax guests so a
> restored application can safely accept its next write. On 30 Dec, eight
> concurrent TCP clients wrote three real SQLite WAL databases on a real
> virtax 0.1.25/rules-13 cluster (0.1.27-synced source): spaced independent
> checkpoints restored 135 web/cache rows vs 276 db rows, and all five
> immediate back-to-back trials also diverged; replaying the restored db order
> log over the restored network repaired the fork to 276/276/276 equal
> payload-digested rows (141 repaired per derived tier, 0 conflicts) but could
> not recover 4 of 154 capture-window IDs absent from db itself. Fail-closed
> Fleet Cut quiesced every guest, drained active requests with 27 client-visible
> busy refusals and restored 42,112 equal rows per tier including all 41,984
> pre-cut acknowledgments; fresh servers on those restored files accepted a
> 64-order concurrent batch over the restored network path (42,176 equal rows,
> 0 errors). Under the hood it drives `Machine/Capture`, `Point/Ready`,
> `Disk/Copy`, `Machine/Create` from a point, `Inside/Call`, streaming
> `Inside/Exec`, `Fs/Read`/`Fs/Write`, `Cluster/Events`, and guest-service
> `Configure`/`Hook` over Unix-socket gRPC through a Python SDK adapter whose
> vendored protos are synced to virtax 0.1.27 (30/30 descriptors byte-identical
> to official 0.1.27; 27/27 differential checks). It adds an N−1 capacity gate
> with min-cut advice, checkpointed bisect, rollback horizon, warm-VM pytest
> fixtures, and offline verifiers for 24 JSON reports, the film, and the
> concurrent SQLite artifact (`python3 -B scripts/verify_evidence.py --concurrent --explain`
> → `PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0`).

The primary film is the [1:49 live-run film](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4): an actual screen recording of one live Fleet Cut run on 29 Dec 2026 against the real 0.1.25/rules-13 cluster (separate run JSON in `docs/demo/live-fleet-0125/`; 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). The [87 s motion reconstruction](https://tejas0111.github.io/virtax-python/assets/winning-proof-0125.mp4) depicts the checked **28 Dec 2026 virtax 0.1.25/rules-13** bundle (build `14b855de77d891b0`, numbers in `evidence/cluster-2026-12-28-0125/`) and is the companion summary. The earlier [26 Dec 2026 0.1.21/rules-10 film](https://tejas0111.github.io/virtax-python/assets/winning-proof-87s.mp4) is kept for comparison as the 26 Dec run. `site/` is published; GitHub blob pages remain available as a fallback. Do not submit the failed recovery archive. Existing video links are direct-playable `video/mp4` on the GitHub Pages host, so
“a file link we can open” works without a GitHub login or download step.

## Assets and links

- **Title:** virtax-flow — checkpoint-native correctness and operations for virtax
- **Repository:** https://github.com/tejas0111/virtax-python
- **Live site:** https://tejas0111.github.io/virtax-python/
- **Interactive Fleet Cut demo:** https://tejas0111.github.io/virtax-python/fleet.html
- **Interactive replay (204 events):** https://tejas0111.github.io/virtax-python/replay.html
- **Current judge path:** [Review guide](REVIEW.md) · [30 Dec concurrent SQLite report](demo/concurrent-2026-12-30/REPORT.md)
- **Prior real-cluster bundle (24 JSON files, 28 Dec 2026, virtax 0.1.25 / rules 13):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-28-0125
- **Earlier pinned real-cluster evidence (24 JSON files + transcript, 26 Dec 2026, virtax 0.1.21 / rules 10):** https://github.com/tejas0111/virtax-python/tree/main/evidence/cluster-2026-12-26
- **[Watch the live-run film](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/live-fleet-0125/live-fleet-0125.mp4)** — 1:49 **actual screen recording** of one live Fleet Cut run on 29 Dec 2026 against the real virtax 0.1.25 (rules 13) cluster (separate run JSON: 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited). 1080p H.264 + AAC neural narration, burned captions. [Transcript](demo/live-fleet-0125/transcript.txt) · [Captions SRT](demo/live-fleet-0125/captions.srt) / [VTT](demo/live-fleet-0125/captions.vtt) · [Run JSON](demo/live-fleet-0125/live-transaction-fleet.json) · [Notes and provenance](demo/live-fleet-0125/REPORT.md) · public site copy `site/assets/live-fleet-0125.mp4` (published and verified, HTTP 200 video/mp4)
- **[Companion 87 s summary film](https://github.com/tejas0111/virtax-python/blob/main/docs/demo/winning-proof-0125.mp4)** — motion reconstruction of the checked 28 Dec 2026 virtax 0.1.25 (rules 13) evidence bundle (build `14b855de77d891b0`; numbers in `evidence/cluster-2026-12-28-0125/`). 1080p H.264 + AAC neural narration. [Transcript](demo/winning-proof-0125/transcript.txt) · [Captions SRT](demo/winning-proof-0125/captions.srt) / [VTT](demo/winning-proof-0125/captions.vtt) · [Production notes and sources](demo/winning-proof-0125/REPORT.md) · public site copy `site/assets/winning-proof-0125.mp4` (published and verified, HTTP 200 video/mp4)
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

Fleet Cut preserved every pre-cut acknowledgment across three networked guests
on one physical worker. In a real web/db/cache workload, a fourth guest
submitted orders outside the cut. Back-to-back independent points (1.044 s
span) restored web/db/cache at 6/34/42 and lost 43 of 43 capture-window
acknowledgments from the earliest tier; a separate staggered-capture run missed
1,337 acknowledged orders (2,672 / 3,347 / 4,011, range 2,673–4,009). A fresh
stack rejected order 7 without writing. **Fleet Cut** closed admission, drained
writes and held all three guests through capture and point readiness. All three
ledgers ended at 5,404, preserving all 5,396 pre-snapshot acknowledgments, and a
fresh stack persisted order 5,405 on every tier. In the matched 1.914 s cut
window the client saw 10 further acknowledgments and 1 busy refusal: 8 are in
the restored ledgers and 2 arrive after Resume among the 7,258 post-Resume
orders; per-ack client timestamps match that sequence (a consistency pattern,
not independent clock proof — full accounting in `README.md` and
[`TRANSACTION.md`](TRANSACTION.md)). **Guarantee boundary:** Fleet Cut preserves
orders acknowledged before admission closes at Quiesce; writes accepted after
Resume are post-cut writes rolled back by a restore. In the checked run the
restored ledgers retain all 5,396 pre-snapshot acknowledgments and 8 of the 10
cut-window acknowledgments; the 2 excluded acknowledgments are timestamped
after Resume (a client-timestamp consistency pattern, not independent clock
proof; there is no separate server-side admission log). The horizon experiment
is a separate SQLite schema-migration compatibility check, not evidence about
post-Resume writes. Separately, real forks of all three cut
points resumed their stopped processes through the guest service and durably
accepted order 209 equally on all three tiers. In a separate one-guest session
test, one restored fork continued the same established TCP connection (local
port 41222) from ack 171 to 183 while the original kept serving to 251.

Eight real memory points yielded eight warm forks with inherited SQLite TEMP
session markers. The new reader always passed; the old reader missed
acknowledged `order-42` at boundary 2 and recovered at 3; dual-write made both
pass throughout.

**Coordinator recovery:** after SIGKILL at the first Quiesce acknowledgment,
first journaled point or first Resume acknowledgment, the three full drills
took 0.55 s (0 points), 0.75 s (1 point) and 1.13 s (2 points) (first recovery
calls 0.084 s, 0.245 s, 0.211 s); all
replays succeeded. **Paired benchmark:** ten trials alternated arm order; at
first read after restore, independent epochs diverged in 4/10 pairs and Fleet
Cut matched in 10/10 (0/10 divergence). Median total time was 1.423 s (p95
1.663 s) for independent and 2.220 s (p95 2.378 s) for Fleet Cut — a small
observational sample, not a capture-time consistency rate.

**Concurrent SQLite (30 Dec 2026):** eight TCP clients kept several requests
in flight across three real SQLite WAL databases (`web`/`cache` on one guest,
`db` on a second). Spaced independent captures restored 135 web/cache rows vs
276 db rows, missing 145 of 154 capture-window acknowledgments from web; a fair
immediate back-to-back control (no forced wait) also diverged 5/5
(921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774). Replaying the restored db durable order log
into the restored web/cache files over the restored network repaired the fork
to 276/276/276 equal payload-digested rows (141 per derived tier, 0 conflicts;
idempotent, conflicts reported). Replay restores only the db checkpoint's
state: 4 of the 154 window IDs were missing from db too and remain
unrecovered. Fail-closed Fleet Cut (quiesce commands
executed on every guest) saw 27 client-visible busy refusals, drained, and
restored 42,112/42,112/42,112 equal rows covering all 41,984 pre-cut and 128 window
acknowledgments; fresh web/db servers on the restored SQLite files then served
a 64-order concurrent batch over the restored network path (`acked=64,
errors=0`), leaving 42,176/42,176/42,176 equal rows. Run JSON embeds raw rows and
ack ids; the offline verifier recomputes digests, counts, coverage, equality
and retained payloads. The v11 manifest covers the JSON, report and operator-
captured `raw-run.log`, not external attestation. The verifier checks the order and metrics of all 13 events in `raw-run.log` against `concurrent-orders.json`. ISO-8601 timestamps must include a time zone and never move backwards. It also compares the trailing stdout JSON summary with the run JSON for status, duration, cleanup, independent checkpoints, Fleet Cut and fresh writes. `--explain` prints the checked results for the spaced split, five immediate trials, recovery, Fleet Cut and fresh writes. These five pairs came from
one stream, not independent experiments. See `docs/demo/concurrent-2026-12-30/REPORT.md`.

Verify offline: `python3 -B scripts/verify_evidence.py --concurrent --explain` for the 30 Dec run and `python3 -B scripts/verify_evidence.py --film` for the separate 29 Dec recording. Prior bundle: `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain`
→ `PASS: 24 JSON files passed, build 14b855de77d891b0`; the pinned 0.1.21
bundle via `python3 -B scripts/verify_evidence.py`
→ `PASS: 24 JSON files passed, build 8c7846ee18fee6db`. See
`tests/test_verify_evidence.py` for tamper tests.

The repo also provides Schedule Explorer, Rollback Horizon, an N−1 max-flow
capacity gate, cost-bounded checkpointed bisect, speculative execution/canary,
warm-VM pytest fixtures, a typed sync+async client, vendored official protos
(30/30 descriptors byte-identical to official 0.1.27) and a 204-event
verified replay.

**Current upstream status:** source, vendored protos and the SDK adapter are
synced to official virtax **0.1.27** (rules 15; descriptors byte-identical to
official 0.1.27, 30/30, 27/27 dual-SDK checks on the fake against official
0.1.27), while the latest live evidence was captured on virtax **0.1.25**
(build `14b855de77d891b0`, rules 13; 13/13 conformance, 0 differential
differences against official 0.1.25). The capacity gate accepts rules 1–13
(rules 14–15 inventory fail closed as `unsupported_version` until a live run
validates them): it blocks a
point over a `lost` disk (`disk_lost`), and for rules 13 computes physical
slots minus the number of distinct demanded points, then caps at demand
(`layer_accounting="conservative_shared_layers"`) as a conservative
shared-layer bound, not exact cluster fit. The earlier 24-report bundle remains
pinned on **virtax 0.1.21 / rules 10** (build `8c7846ee18fee6db`) — see
[UPGRADE_NOTES.md](UPGRADE_NOTES.md).

**Prior real-cluster bundle (28 Dec 2026, `evidence/cluster-2026-12-28-0125/`):**
24 reports on a fresh single-node virtax 0.1.25 cluster (KVM host 8 vCPU / 32 GiB,
build `14b855de77d891b0`, rules 13, 2 members `worker-0` + `ingress-0`, one
worker): conformance 13/13; medians cold boot 1.848 s, capture 0.0946 s, disk
copy 0.00205 s, start 0.0231 s; live dual-SDK differential 0 differences; bisect
step 6; state-fidelity identical; schedules 2 pass / 4 fail; horizon 2 → 3;
guest hooks verified; Fleet Cut and fleet-cut-fenced consistent (88.23 s fenced);
Fleet Cut 5,404 equal / order 5,405 persisted; fork order 209 (208 → 209);
session 171 → 183 on port 41222 (original to 251); full recovery drills 0.55 / 0.75 / 1.13 s (first calls 0.084 / 0.245 / 0.211 s);
paired benchmark 4/10 divergence vs 0/10; rules-13 capacity gate `deficit`
(`worker-0` `slots_exact=42`, `slots_known=12`, `slots_possible=12`; advice: 1
additional 12-slot worker, conservative bound); cleanup ok.

**Earlier pinned evidence (26 Dec 2026, `evidence/cluster-2026-12-26/`):**
24 reports on a real single-node virtax 0.1.21/rules-10 cluster (build
`8c7846ee18fee6db`); kept pinned for reproducibility, with its own
`README`/verifier output. Its 26 Dec numbers are intentionally not mixed into
the primary 28 Dec claims above.

**Honest scope:** each single-node cluster had one worker, so multi-worker
failure injection was not possible. Fresh-stack next-order checks restart fresh
services from restored ledger bytes; separate real-fork and session tests
resume stopped processes and the established TCP connection. The local TCP demo
uses fake point bookkeeping; the 204-event replay and 58 s / 89 s films are
fake-plane overviews; the 158 s terminal replay typesets captured real output
with waits omitted and labelled. See `evidence/` and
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
- **How it is built:** 1,317 passed, 2 skipped, 1 xfailed;
  30/30 proto parity with official 0.1.27; 27/27 dual-SDK differential on the fake (0.1.27); 204 exact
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

- [x] Latest real-cluster run: [30 Dec concurrent SQLite](demo/concurrent-2026-12-30/REPORT.md), verified offline with `python3 -B scripts/verify_evidence.py --concurrent --explain`.
- [x] Prior bundle completed (28 Dec 2026, virtax 0.1.25 / rules 13):
      24 JSON reports + `cluster-info.txt` + `MANIFEST.json` committed in
      `evidence/cluster-2026-12-28-0125/`; earlier 26 Dec 0.1.21 / rules-10
      24-report bundle remains in `evidence/cluster-2026-12-26/`;
      README/SUBMISSION/site state which numbers are real and which are
      fake-plane.
- [x] `pytest -q` → `1317 passed, 2 skipped, 1 xfailed` (2 real-cluster tests skipped) without cluster credentials.
- [x] Full gate `scripts/check.sh`: ALL CHECKS PASSED in 339.97 s. Secret scan clean.
- [x] Primary film: `docs/demo/live-fleet-0125/live-fleet-0125.mp4` (site copy `site/assets/live-fleet-0125.mp4`), 1:49 **actual screen recording** of a live 29 Dec 2026 virtax 0.1.25/rules-13 Fleet Cut run with run JSON, 1080p H.264 + AAC neural narration, captions SRT/VTT and transcript. Companion 87 s summary film: `docs/demo/winning-proof-0125.mp4` (`site/assets/winning-proof-0125.mp4`), motion reconstruction of the checked 28 Dec bundle (build `14b855de77d891b0`). Earlier 26 Dec 2026 0.1.21/rules-10 film: `docs/demo/winning-proof.mp4` (`site/assets/winning-proof-87s.mp4`).
- [x] Pushed `main` and `gh-pages` on 29 Dec 2026 and verified public URLs: site, docs, fleet, replay, both MP4s (`200 video/mp4`), poster, captions VTT, and GitHub repository; Pages build completed (`status=built`).
- [x] Earlier 158 s real-cluster terminal replay (typeset replay of captured output,
      labelled, one fresh doctor call) at `docs/demo/real-cluster-proof.mp4`
      with transcript/notes; the 58 s / 89 s films remain fake-plane overviews.
- [x] Checked form links and deployed site on 29 Dec 2026 (direct video links HTTP 200 `video/mp4`). Recheck after any deployment.
- [ ] Submit manually before **2 Jan 2027 23:59 CET**. This repository never
      submits or publishes on your behalf.

## Demo reset / no hidden state

Every local demo creates its own temporary directory, fake `Control` cluster,
and (for real-process demos) child processes, and cleans up in `finally`
including on injected failures. No services, daemons, database state or
background jobs are required between runs. Run from a fresh clone with
`python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"`; `python3 examples/transaction_fleet.py`,
`python3 examples/fleet_cut.py`, and `python3 scripts/fence_workload_demo.py`
are self-contained. Linux `/proc` and `/bin/sh` are required for the
real-process demos only.
