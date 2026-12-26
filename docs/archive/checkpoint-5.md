# Checkpoint 5 — cycle 187 (2026-12-25)

## State

- Public repo: https://github.com/tejas0111/virtax-python (`main` at `86dda87`)
- Live site: https://tejas0111.github.io/virtax-python/ (`gh-pages` `35b7466`)
- Interactive replay: `/replay.html` — 204 exact events, verified by
  `python scripts/record_trace.py --verify` (normalizes random ids and compares
  every event's step, kind and payload).
- Film: `docs/demo/virtax-python-film-short.mp4` (69.4 s) and
  `docs/demo/virtax-python-film.mp4` (119.2 s), 1080p/24 fps H.264+AAC,
  neural Edge TTS, procedural score, SRT/VTT, chapters, cover.
- Submission draft: `SUBMISSION.md`
- Gate: `./scripts/check.sh` -> `ALL CHECKS PASSED`, **406 passed, 2 real-cluster
  skipped**, 30/30 shared protobuf descriptors byte-identical to official
  `virtax` 0.1.19, 27/27 differential conformance (with real `exec_exit=7`
  propagation), exact 204-event trace verifier, media/link/secret checks,
  ruff + mypy clean over 108 files, 89% coverage. Fresh clone installs
  `virtax` 0.1.19 and `virtax_flow` side by side and passes the same gate.
- Mobile check: both pages at 390 px and 360 px viewports have no horizontal
  overflow and no page errors (Playwright/Chromium); CSS regression test added.

## What changed since checkpoint 4 (cycle 163)

1. **Strategy pivot — cost-based bisect planner** (`planner.py`, `planned.py`).
   The strongest recurring software criticism was that the flagship checkpoint
   chain loses to linear in-place on the demo's ~2 ms check. The CLI now
   calibrates capture/fork/step/check costs on the target client, simulates the
   exact deterministic search for every culprit under a uniform prior, and
   chooses linear in-place, strided checkpoints or the full chain (with DP over
   variable checkpoint boundaries). On the fake's 2 ms check it measures
   `linear=0.022s (1 point)` vs `checkpointed=0.061s (9 points)`. Sync + async
   engines share one design; an exact API-call parity test verifies predicted
   cost against measured `capture`/`create`/`exec` counts for all three
   strategies. A reviewer pass found and fixed 10 defects in this new code.
2. **Protocol and verification hardening**: `scripts/check_proto_parity.py`
   proves 30/30 descriptor parity with official `virtax` 0.1.19 inside
   `check.sh` (answering the 0.1.16-vs-0.1.19 drift concern without a cluster);
   fake shell implements `exit N` so the `exec_exit` differential check
   propagates a real code; `record_trace.py --verify` compares all 204
   normalized events; `O(N)` point-disk cost documented in `docs/BISECT.md`.
3. **Official-SDK adapter parity**: `compat.py` now implements
   `cluster.events(resume=, timeout=)` with typed deadline errors via a daemon
   reader thread and `strict=True` on disk/point readiness with typed
   `disk-failed`/`point-failed`; `_disk()` carries `failed`/`waiting`/
   `architecture`. `arace` dead `succeeded` filtering removed with async
   failure-parity test.
4. **Reliability and UX fixes**: `explore`/`race` callable deadlines,
   `compat` point lifetime, `ddmin` minimize, process/socket fake state,
   conformance CLI fake default and multi-disk fork, exact-event trace,
   film/SRT/chapter/CLI consistency (`--strategy checkpointed` wherever the
   9-point chain is shown), synchronized test counts, mobile CSS overflow fix.
5. **Turnkey live proof (still 0 runs)**: `.github/workflows/live.yml` now has
   `mode=install` (KVM host, configurable `runner`) and `mode=remote`
   (`VIRTAX_API` / `VIRTAX_API_KEY` secrets on any runner), plus `cluster.toml`
   override diagnostics; both upload the four JSON artifacts with
   `if-no-files-found: error`.

## Blind judge trend

Rounds 37–46 held at ~6.6–7.44 (build quality 7–8/10) with **every judge
ranking outside the prizes**, naming the same decisive gap: **zero execution on
a real virtax cluster**. The cost planner (cycle 181) raised engineering depth
and honesty but did not lift the score ceiling, because no amount of fake-plane
work can substitute for live-cluster measurements in a hypervisor hackathon.

Two independent paths to produce that proof locally were tried and documented
as blocked: (a) no `/dev/kvm`, no `vmx`/`svm` CPU flag, no
`INSTABOX_API_KEY` to provision a KVM box via the instabox MCP; (b) no
`GITHUB_TOKEN` to dispatch `live.yml`. Per the "same blocker fails twice" rule,
this is documented and the live proof is explicitly handed to the submitter.

## Remaining weaknesses

- No `conformance.json`, `benchmark.json`, `bisect.json`, `lineage.json` or
  real-cluster video exists; `live.yml` has 0 runs.
- ~5.5k lines of sync/async client duplicate official `virtax` 0.1.19; the
  genuinely differentiated layer is the point-native workflow + planner +
  fake + compat adapter, which overlaps Branchbox, `later`, `Ramify`, Rewind.
- `bisect` assumes monotonic failures, unchanged machine identity
  (`Hosted.WhoIs`) and no external side effects; confirmation re-runs the
  culprit step, so "each step once" is not absolute.
- `compat._with_deadline` is client-side only (abandoned RPCs may mutate the
  server) and wraps the sync official client only.

## Next action (submitter-only)

Open https://github.com/tejas0111/virtax-python → **Actions → "live cluster
proof" → Run workflow** (use `mode=install` on a KVM-capable runner, or
`mode=remote` with `VIRTAX_API` / `VIRTAX_API_KEY` secrets), download the
`real-cluster-evidence` artifact, attach the JSON reports to `SUBMISSION.md`,
record a ≤3-minute real-cluster video, and submit before 2 Jan 2027 23:59 CET.
