# Checkpoint 9 — cycle 316 (27 Dec 2026, 08:30 UTC)

Checkpoint 8 was at cycle 266 (`main 4800be4`, 26 Dec 2026). This checkpoint
covers cycles 267–316 (50 cycles, 64 commits). Deadline: **2 Jan 2027 23:59
CET**.

## State

- Public repo: https://github.com/tejas0111/virtax-python — `main` at `b84e651`
  (version-status table + site scope update; rules-12 model tests). CI run 242
  on `b84e651`: **SUCCESS**. Working tree clean.
- Live site: https://tejas0111.github.io/virtax-python/ — gh-pages `3b34bec`,
  verified live: 1,170 tests, official SDK 0.1.23 parity, all three permanent
  video badges (MOTION RECONSTRUCTION / ACTUAL LIVE CAPTURE · REAL CLUSTER /
  SIMULATION · FAKE PLANE), scope banner with version split and UPGRADE_NOTES
  link, 24 JSON, video links HTTP 200 `video/mp4`.
- Evidence: `evidence/cluster-2026-12-26/` — 24 JSON + `MANIFEST.json` (26
  files), build `8c7846ee18fee6db`, virtax 0.1.21, rules 10, single-node
  one-worker KVM host. `scripts/verify_evidence.py` → `PASS: 24 JSON files
  passed, build 8c7846ee18fee6db`.
- Films: `docs/demo/live-run.mp4` (139.87 s actual screen recording, real
  cluster) and `docs/demo/winning-proof.mp4` (87 s motion reconstruction of
  saved real-cluster evidence); site copies `site/assets/live-run.mp4` and
  `site/assets/winning-proof-82s.mp4`.
- Submission packet: `docs/SUBMISSION_FORM.md` now maps every field of the
  live form (`https://virtax.dev/hackathon/submit`: Team name, Your email,
  Code, Video, Demo optional, What you built) to a verified value, including
  direct-playable MP4 URLs and a paste-ready "What you built" paragraph.
  `docs/FINAL_HANDOFF.md`, `SUBMISSION.md` are the longer handoff docs.
- Screenshots: `docs/demo/screens/`; checklist: private
  `/data/tmp/opencode/RELEASE_CHECKLIST.md`.

## Product (virtax-flow)

- **Fleet Cut** (`fleet.py`, `guest_service.py`, `fence.py`): guest-service
  barrier across networked guests; durable journal recovery with certified
  `point_set`; `AdmissionFence` reference adapter with busy/refused drain.
- **Real-cluster transaction evidence** (`transaction-fleet.json`,
  `fork-continue-live.json`, `session-continue-live.json`):
  - independent back-to-back points (~4.1 s apart) restored web/db/cache at
    5/25/45 and lost 110 of 111 capture-window acks; spaced arm missed 1,146
    acks; fresh stack rejected order 6;
  - Fleet Cut restored all three tiers equally at 4,663, kept all 4,649 pre-cut
    acks, persisted order 4,664 on every tier;
  - real restored forks resumed stopped processes and accepted order 210 over
    TCP on all tiers; established TCP session survived a restored fork (same
    local port 53518, acks 183 → 203) while the original kept serving.
- **Recovery**: three SIGKILL drills recovered in 86/315/884 ms, each with a
  certified `point_set` (0/0, 1/1, 2/2, `issues: []`).
- **N−1 capacity gate**: real one-command discovery + pinned/copied points
  (two 640 MiB points, 3+3 forks; worker-0 6 slots; baseline pool+warm 6/6 fit;
  worker-0 loss leaves 6 missing; advice `additional_workers: 1`,
  `warm_copies_for_added_workers` both IDs; `apply_warm_copies` /
  `--apply-warm-copies` automation). Multi-worker fits/losses/remediation are
  covered by oracle/property/unit tests and documented in `BENCHMARKS.md` as
  model checks, not hardware.
- **Upstream sync (cycle 314)**: vendored protos, generated stubs and the
  `dev` SDK pin moved to **virtax 0.1.23** (rules 12); `check_proto_parity.py`
  30/30 shared descriptors byte-identical to official 0.1.23; `differential.py`
  27/27 checks agree with official 0.1.23 on the fake; capacity gate accepts
  rules 1–12 and blocks a point over a `lost` disk with `disk_lost`
  (`DiskLost`); `models.Disk.lost` and `models.Point.doubtful` added; new
  `docs/UPGRADE_NOTES.md` records what changed upstream and what is not
  re-verified on 0.1.23.
- **Other workflows**: Schedule Explorer, Rollback Horizon, checkpointed
  bisect, speculation/compare/canary, warm-VM pytest fixtures, 204-event
  verified replay, sync+async typed client + fake control plane, official SDK
  adapter.

## Verified state

- `TMPDIR=/data/tmp/pytest ./scripts/check.sh` → **ALL CHECKS PASSED**:
  **1,170 passed, 2 skipped, 1 xfailed** (96 s); ruff and mypy clean;
  `scripts/differential.py` official 0.1.23; proto parity **30/30**;
  `record_trace.py --verify` 204 events; packaging tests; media checks;
  **0 broken local links**; secret scan clean.
- `python3 scripts/verify_evidence.py` → `PASS: 24 JSON files passed, build
  8c7846ee18fee6db`. Tamper tests in `tests/test_verify_evidence.py`.
- Live site verified from gh-pages `3b34bec` (homepage + docs page + video
  files); CI 242 on `b84e651` SUCCESS (fresh install of `.[dev]` with
  `virtax==0.1.23`).
- Backward-compatibility check on the real cluster (cycle 316): the
  `b84e651` 0.1.23-synced client ran against the live 0.1.21/rules-10 cluster:
  `doctor` ok (build `8c7846ee18fee6db`, rules 10, leader `ctl-0`),
  `conformance` **13/13**, empty-cluster `capacity-gate` → clean
  `no_ready_points`, and cluster left at 0 machines / 0 points / 0 networks.
  Recorded in `docs/UPGRADE_NOTES.md`.
- Environment: shared `/tmp` can fill; run pytest/check.sh with
  `TMPDIR=/data/tmp/pytest`. venv `.venv` has `virtax==0.1.23`,
  grpcio-tools 1.86.1, protobuf 7.37.1. Box helper `/data/tmp/opencode/boxssh`
  (backup `/data/home/.virtax-box`, never print tokens).

## Judges since checkpoint 8 (blind, free models)

Free judges are noisy (same submission scored 8–26/30 across rounds). Rounds
29–37 on `966d43f`…`f9fa14a`: typical 19–26/30 with repeated requests that are
external or already addressed:

- multi-worker real-hardware failover/capacity validation (single `virtax-worker`
  on `dry-hill.boxd.sh`; no second host);
- independent-capture order loss without Fleet Cut (inherent; capture policy
  documented and fair arms recorded);
- simulated vs real boundary (scope banner, section tags, burned-in film labels,
  permanent HTML badges; version-status table added cycle 315);
- admission fence / capacity remediation (implemented: `fence.py`,
  `apply_warm_copies`, `additional_workers` advice);
- rules-10 evidence next to 0.1.23 code (documented split: code/protos 0.1.23,
  pinned evidence 0.1.21/rules 10 for reproducibility; re-capture not done
  because rules raises are one-way and 0.1.22 swaps the host module).
Round 38 (this checkpoint) on `b84e651`: sponsor **8/9/7 = 24/30** (rank 1/3),
veteran **7/7/5 = 19/30**, skeptic **4/5/7 = 16/30** — again the pinned
rules-10 evidence and single-worker hardware; the veteran's "no sim badges"
claim was checked against the 58 s film frame (burned-in `FAKE CONTROL PLANE`
label + narration) and the site banner/tags. Some judge reports were factually
wrong (e.g. "no real-cluster run", "torn_count is None", "23 JSON") and were
checked against artifacts before dismissal.

## Blockers / not done

- **Multi-worker real hardware**: one worker only; multi-worker placement and
  failover remain model/oracle/unit tested, not physical-hardware validated.
- **Official submission**: manual user action at
  https://virtax.dev/hackathon/submit; never auto-submitted. Paste values and
  direct MP4 links are in `docs/SUBMISSION_FORM.md`.
- **Rules-12 real-cluster evidence**: not re-captured; the committed bundle
  stays pinned to 0.1.21/build `8c7846ee18fee6db` and `live.yml` keeps its
  default `0.1.21` so the saved reports reproduce. `UPGRADE_NOTES.md` explains
  how to re-baseline after an upgrade.

## Next

Continue the judge/fix loop until a STOP file appears or the deadline passes;
prefer concrete verified improvements (as cycles 313–315) over cosmetic churn.
Final handoff must surface: repo, live site, videos, submission packet, scores
and the two external blockers above.
