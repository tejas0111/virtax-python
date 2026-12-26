# Checkpoint 3 (cycle 150)

The third 50-cycle checkpoint of `virtax-python`, written at the cycle-150 mark.
Work continues after it.

## Where the project stands

- **Public repository:** <https://github.com/tejas0111/virtax-python>
- **Live site:** <https://tejas0111.github.io/virtax-python/>
- **Latest gate:** `./scripts/check.sh` -> `ALL CHECKS PASSED`; 320 passed,
  2 real-cluster tests skipped; ruff and mypy clean over 101 source files.
- **Independent oracle:** `scripts/differential.py` runs this SDK and boxd's
  official `virtax` 0.1.19 SDK against the same fake control plane: **17/17
  semantic checks agree** (`docs/research/competition/differential-report.md`).
- **Latest blind scores:** round 15 ~6.9/10 (6/6/7, 7/7/8, 7/7/7), with the
  first second-place rank against Branchbox; earlier rounds peaked at 9/9/9
  from a sponsor engineer. The recurring verdict: this is among the best-built
  fake-only entries, but ~14 of 24 surveyed entries have live-cluster proof,
  and 300+ builders are signed up in the Python-SDK lane.

## What changed since checkpoint 2

- Repositioned away from "Python had no SDK" - the official `virtax` PyPI SDK
  now exists - toward the workflow layer: speculative execution over forks,
  warm-VM pytest fixtures, and a fake control plane that makes it all testable.
- Added a third differentiator, `virtax_flow.compare` / `acompare`, plus
  `virtax_flow.canary` (probe + rollback + commit), `keep_winner`, `plan_timeout`,
  branch `verify(branch)` in sync and async forms, and `--virtax-keep-failed`
  for a warm restart of a failed sandbox.
- Added `virtax_flow.conformance` (13 named checks with `--json`) and
  `virtax_flow.benchmark` (measures only on a real cluster, refuses fake timings),
  plus `.github/workflows/cluster.yml` to produce both reports on demand.
- Fixed the fake's bidi initial-metadata bug (caught by the official SDK),
  interactive `stream_handler`, capture phase rules, `sh -c`, and dozens of
  audit findings: multi-disk forks, bounded `compare`, safe `Promotion.commit`,
  async verification, bounded joins, stream error/deadline conflation and
  sync/async parity guard.
- Added four competition researchers' sourced records under
  `docs/research/competition/`.

## Why no score gain in ten cycles, and the strategy change

Every blind judge names the same decisive gap: **no run against virtax**,
because this sandbox has no `/dev/kvm` and no instabox API key to reach another
box. More local polish raises hygiene but not that criterion. So the strategy
changed from more client features to **independent verification**: run boxd's
official Python SDK against our fake (17/17 agreement; caught a real wire
defect) and hand the user a one-command cluster workflow that produces
`conformance.json` and `benchmark.json`.

## Remaining weaknesses and next target

1. **Next target (user-only):** run `.github/workflows/cluster.yml` on a
   KVM/virtax server with `VIRTAX_API` and `VIRTAX_API_KEY` secrets, attach the
   JSON reports, and record a short real-cluster video. Nothing locally can
   substitute for this.
2. **Structural:** two hand-maintained clients (~11k lines) guarded by a
   method-name parity test; the fake is still simpler than a real guest OS.
3. **Final step (user-only):** submit `SUBMISSION.md` with the video before
   2 Jan 2027 23:59 CET. Never click final submit from this environment.
