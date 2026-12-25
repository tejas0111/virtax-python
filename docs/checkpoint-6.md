# Checkpoint 6 — cycle 211 (2026-12-25)

## State

- Public repo: https://github.com/tejas0111/virtax-python (`main` at `979417a`)
- Live site: https://tejas0111.github.io/virtax-python/ (`gh-pages` `b9d20ec`)
- Interactive replay: `/replay.html` — 204 exact events, `python
  scripts/record_trace.py --verify` (deterministic under parallel load)
- Film: `docs/demo/virtax-python-film-short.mp4` (71.9 s) and
  `docs/demo/virtax-python-film.mp4` (125.4 s), 1080p/24 fps H.264+AAC,
  neural Edge TTS, procedural score, SRT/VTT, matching chapters, cover
- Submission draft: `SUBMISSION.md` (never finally submitted by the assistant)
- Gate: `./scripts/check.sh` -> `ALL CHECKS PASSED`, **414 passed, 2 real-cluster
  skipped**, 30/30 shared protobuf descriptors byte-identical to official
  `virtax` 0.1.19, 27/27 cross-SDK wire checks (`exec_exit` propagates real
  code 7), exact 204-event trace verifier, ffprobe media checks, 0 broken
  links, no secrets, ruff + mypy clean over 108 files, 89% coverage.
- Fresh clone installs `virtax==0.1.19` and `virtax_flow` side by side and
  passes the same gate; both site pages have no horizontal overflow or JS
  errors at 390 px / 360 px viewports.

## What changed since checkpoint 5 (cycle 187)

1. **Reviewer-driven correctness hardening** (multiple independent diff
   reviews): bisect confirmation treats a culprit step failing only on re-run
   as non-reproduction; `branches(keep=...)` retains the source point while a
   kept winner runs, exposes ids on `models.Branches.points`, and
   `Promotion.commit`/`rollback` (sync + async) release them; `Outcome.points`
   exposes retained points for `keep_winner=True`; `compat.cluster.events`
   cancels its pump thread and closes the official `Stream` in `finally`,
   resumes on `unavailable` with backoff, drains queued events at the deadline;
   `compat` implements `strict=True` readiness (typed `disk-failed` /
   `point-failed`) and `_disk()` carries `failed`/`waiting`/`architecture`;
   `arace` dead `succeeded` filter removed; calibration includes branch cleanup
   in `CostModel.fork`; `bisect` avoids a wasted checkpoint capture after a
   failed step; `benchmark.py` detects the fake by exact `virtax-fake` build.
2. **Real-cluster readiness fixes**: `conformance.py` and `tests/test_cluster.py`
   no longer assume `hostname == machine.name`; `conformance.py` discovers the
   public range via `range.list()`; `live.yml` gained `mode=remote` for
   `VIRTAX_API`/`VIRTAX_API_KEY` secrets on any runner plus `cluster.toml`
   override diagnostics; fake `Cluster/Totals` and `Cluster/Pool` now report
   live state instead of empty protos.
3. **Determinism and scalability**: `record_trace.py` explore step has a
   single successful plan so `--verify` is deterministic under CPU load;
   planner switches from exhaustive DP/strides for `N <= 32` to a geometric
   stride ladder with the same exact per-culprit simulation above that
   (40.4 s -> 0.083 s at N=128, 0.129 s at N=256); fixed a calibration-jitter
   test flake.
4. **Honest framing and doc sync**: film narration/chapters, `SUBMISSION.md`,
   `README.md` and site now say "cross-SDK wire check" instead of "independent
   proof/oracle" and explicitly disclaim cluster fidelity; films regenerated
   (71.9 s / 125.4 s) with durations and chapters synced across all docs;
   proto version notes aligned to 0.1.19 parity; doc counts synced to 414
   tests; `keep_points=True` frozen-disk lifetime documented and asserted;
   untracked 22 generated TTS cache `.mp3` variants.
5. **User-requested free-model judges**: `opencode/iceman-free` hit a free
   usage limit; switched to `opencode-go/iceman-contributor-free` (**8/7/8**)
   and `opencode-go/beam-contributor` (**7/8/8**), both outside the prizes
   solely for zero live-cluster evidence.

## Blind judge trend

Rounds 57–69 stayed at ~6.5–7.44 (build quality 7–8/10), with individual
top scores of 8/7/8 and 7/8/8. **Every judge in every round ranked outside
the prizes for the same single reason: zero execution on a real virtax
cluster.** The software ceiling is now high (~7.0–7.7/10) with concrete
defects fixed each round; no further fake-plane work can close the decisive
gap.

Two independent self-service paths to a real cluster were tried and are
documented as blocked: (a) no `/dev/kvm`, no `vmx`/`svm` CPU flag, no
`INSTABOX_API_KEY` for the instabox MCP; (b) no `GITHUB_TOKEN` to dispatch
`live.yml` (0 runs on GitHub Actions). The live proof is strictly a
submitter-side step.

## Remaining weaknesses

- No `conformance.json`, `benchmark.json`, `bisect.json`, `lineage.json` or
  real-cluster video exists; `live.yml` / `cluster.yml` have 0 runs.
- ~5.5k lines of sync/async client duplicate official `virtax` 0.1.19;
  workflow ideas overlap Branchbox, `later`, `Ramify`, Rewind, XØRATH.
- `bisect` assumes monotonic failures, unchanged `Hosted.WhoIs` identity and
  no external side effects; `auto` calibration executes step 1 and assumes
  equal step costs; checkpointed bisect needs ≳0.9 s checks at N=8 to beat
  linear in-place on sponsor medians, so `auto` picks linear on fake timings.
- `compat._with_deadline` is client-side only (abandoned RPCs may mutate the
  server) and wraps the sync official client only.

## Next action (submitter-only)

Open https://github.com/tejas0111/virtax-python → **Actions → "live cluster
proof" → Run workflow** (set `runner` to a KVM host with `/dev/kvm` and
6.17+ kernel for `mode=install`, or use `mode=remote` with `VIRTAX_API` /
`VIRTAX_API_KEY` secrets), download `real-cluster-evidence`, attach the four
JSON reports to `SUBMISSION.md`, record a ≤3-minute real-cluster video, and
submit before 2 Jan 2027 23:59 CET.
