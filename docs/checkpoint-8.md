# Checkpoint 8 — cycle 266 (26 Dec 2026)

Checkpoint 7 was at cycle 242 (early, for a restart). This is the next
cadence checkpoint, at cycle 266.

## State

- Public repo: https://github.com/tejas0111/virtax-python — `main` at `4800be4`
  (packaged live-writer fallback); prior feature commits `c5d53ff`, `55a1ca5`,
  `8e26afc`, `fe7a136`, `ac7f722`, `97b9c1a`, `4167ead`, `22a6549`, `04d93a5`.
- Live site: https://tejas0111.github.io/virtax-python/ (`gh-pages` `4656f1f`)
  with interactive `replay.html` (204 exact events), `fleet.html` (four recorded
  Fleet Cut scenarios: independent, Fleet Cut, prepare failure, capture failure),
  and `docs.html`. Docs CDN may lag a few minutes after a gh-pages push; raw
  branch content is the source of truth.
- Films: `docs/demo/virtax-python-film-short.mp4` (**54.2 s**) and
  `docs/demo/virtax-python-film.mp4` (**81.4 s**), 1920x1080 / 24 fps
  H.264+AAC, neural voiceover, burned-in captions, SRT/VTT/chapters, proof
  scene at 967 passed.
- Submission handoff: `SUBMISSION.md`, `docs/FINAL_HANDOFF.md`,
  `docs/REAL_CLUSTER_RECORDING.md`.

## Product

`virtax-flow` — checkpoint-native correctness and operations for virtax
(installs as `virtax_flow` beside official `virtax` 0.1.21):

- **Fleet Cut** (`fleet.py`, `guest_service.py`): `/virtax.flow.State/Quiesce`
  and `/Resume` guest-service barrier across machines, strict point readiness,
  owned-point rollback on prepare/capture failure, durable version-1 journal
  with POSIX lock/fsync and `fleet-cut --recover` crash reconciliation
  (conflict-preserving, idempotent point retention/cleanup).
- **Guest service** (`guest_service.py`, `guest/guest_launcher.py`): real
  `virtax.init.Guest` Configure/Hook plus Inspect/Hooks/quiesce barrier byte
  RPCs over Unix-socket gRPC.
- **Transaction demos**: `examples/transaction_fleet.py` runs real TCP
  web/db/cache processes under continuous order traffic with a real admission
  fence (`fence`/`inflight`, busy refusals, drain, SIGSTOP/CONT); unfenced
  captures tear, Fleet Cut restores one equal acknowledged prefix; fresh
  processes restarted from restored ledgers reject the next order on the torn
  stack and accept/fsync it on all three Fleet Cut tiers (fake point bookkeeping
  stores ledger bytes only; no VM memory/socket restore).
  `scripts/fence_workload_demo.py` runs the same shell fence on real host Linux
  processes; `examples/fleet_cut.py` shows the epoch model.
- **Other workflows**: Schedule Explorer, Rollback Horizon, N-1 warm-fleet
  capacity gate (max-flow/min-cut + exhaustive oracle), cost-based bisect
  planner, speculation/canary, warm-VM pytest fixtures, memory-only live-state
  demo, 204-event lineage/replay.
- **SDK**: typed sync + async clients covering the control API, vendored
  protos byte-identical to official `virtax` 0.1.21 (30/30), 27/27 dual-SDK
  differential on the fake, direct Cython bidi send fix for async spawn
  exit-code race (0/3000 stress failures).

## Verified state

- `TMPDIR=/data/tmp/pytest ./scripts/check.sh` -> `ALL CHECKS PASSED`:
  **967 passed, 2 real-cluster skipped** (969 collected); ruff over
  `src tests examples scripts`; mypy clean; 30/30 proto parity with 0.1.21;
  27/27 differential; 204 exact replay events; packaging wheel/sdist test
  including `_agent/fleet_writer.py` and `_agent/state_agent.py`; film
  durations; 0 broken local links; secret scan.
- Fresh-clone targeted runs pass (transaction/recovery/workload/fleet/docs,
  57+ tests) including the real TCP demo.
- **Environment note**: shared `/tmp` tmpfs can be filled by other processes; run
  pytest/check.sh with `TMPDIR=/data/tmp/pytest` (plenty of space on /data).
  The first gate failure in cycle 259 was `/tmp` full, not a test failure.
- No real-cluster proof has run in this sandbox (no `/dev/kvm` or credentials).
  Ten proof artifacts are implemented and asserted in `live.yml` and
  `prove-live.sh`: conformance, benchmark, differential, bisect, state-fidelity,
  lineage, schedules, horizon, guest-hooks, fleet-cut (workload with real
  guest writer, SIGSTOP/CONT fence, restored epoch equality, live advance).
  When `guest_service_image` is configured, fleet-cut must be `consistent`.

## Judges (blind, free models; latest rounds)

- Round 110 on `55a1ca5`: Astra **8/9/9 = 26/30** (best), Iceman **8/7/7 = 22**,
  Beam **8/8/7 = 23**.
- Round 111 on `c5d53ff`: Astra **8/8/9 = 25/30**, Iceman **8/8/7 = 23/30**
  (ranked 1st provisionally among listed entries/tooling lane), Beam
  **7/7/8 = 22/30** (2nd Python SDK behind Branchbox's live CI evidence).
- No concrete defect reproduced in round 111; `./scripts/check.sh` passes.
  Consistent blocker across all judges: zero real-cluster evidence.

## Next priority

1. **When the user supplies a KVM/virtax box or cluster credentials**:
   run `Actions -> live cluster proof -> Run workflow` (`mode=remote` with
   `VIRTAX_API`/`VIRTAX_API_KEY` secrets, or `mode=install` on a 6.17+ KVM
   host; set `guest_service_image` so `fleet-cut.json` must be `consistent`),
   or `./scripts/prove-live.sh` locally. Fix anything the real run surfaces.
2. Attach the ten JSON artifacts + `cluster-info.txt` to `SUBMISSION.md` and
   record the <=3-minute terminal video per `docs/REAL_CLUSTER_RECORDING.md`.
3. User submits before **2 Jan 2027 23:59 CET**; never submit automatically.
4. Continue local hardening only if a reproduced defect or new evidence appears;
   avoid test churn that requires film re-renders without score benefit.
