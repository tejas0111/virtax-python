# Checkpoint 4 — cycle 163 (2026-12-24)

## State

- Public repo: https://github.com/tejas0111/virtax-python (`main` at this checkpoint)
- Live site: https://tejas0111.github.io/virtax-python/ (`gh-pages`)
- Interactive replay: `/replay.html` (204 recorded control-plane events,
  `python scripts/record_trace.py --verify`)
- Film: `docs/demo/virtax-python-film-short.mp4` (69.4 s) and
  `docs/demo/virtax-python-film.mp4` (119.2 s), 1080p/24 fps H.264+AAC,
  neural Edge TTS, procedural score, SRT/VTT, chapters, cover
- Submission draft: `SUBMISSION.md`
- Gate: `./scripts/check.sh` -> `ALL CHECKS PASSED`, **355 passed, 2 real-cluster
  skipped**, 27/27 differential vs official `virtax` 0.1.19, trace verifier,
  film codec/length checks, 0 broken links, no secrets, ruff + mypy clean over
  105 source files. Fresh clone installs `virtax` 0.1.19 and `virtax_flow`
  side by side and passes the same gate.

## What changed since checkpoint 3

1. **Package coexistence pivot**: renamed installed import package to
   `virtax_flow` (`virtax-flow` distribution) so it installs alongside boxd's
   official `virtax` SDK. Added `virtax_flow.compat.adapt(official_client)` +
   `OfficialProcess`; `tests/test_compat.py` proves `bisect`, `explore`, `race`,
   `compare`, `canary` and `Lineage` run on the official client.
2. **New workflow capabilities**: `virtax.bisect` (checkpointed binary search,
   confirmation, multi-disk resume, honest three-baseline accounting and cost
   model) and `virtax.lineage` (provenance DAG/Mermaid from `Cluster/Events`,
   powering `replay.html` and `site/assets/provenance.mmd`).
3. **Fake fidelity**: all block disks captured in points and returned in
   `Machine.Remove.left`; `branches()` holds its point until branches are
   removed; modelled processes and listening sockets captured/resumed with
   points (`StatefulGuest` spawn/kill/live, listen/close/listening,
   healthy-live); busybox-compatible shell redirection and `test`; `race`
   streaming/EOF bug fixed (`AsyncProcess`); multi-disk and process/socket
   bisect tests added without monkeypatching client internals.
4. **Product & presentation**: 204-event interactive replay, Mermaid provenance
   export, neural-voice motion-designed launch film with self-hosted fonts,
   logo, OG metadata, mobile fixes, embedded player, honest bisect framing.
5. **Turnkey live proof**: `.github/workflows/live.yml` provisions virtax 0.1.19
   on a GitHub-hosted KVM runner and uploads `conformance.json`,
   `benchmark.json`, `bisect.json`, `lineage.json` (currently **0 runs** —
   needs a user/token-triggered Actions run).

## Blind judge trend

Round 16 ~6.6 → round 17 ~7.0 → rounds 18–20 ~7.2–7.3 → rounds 21–25 ~7.2–7.3,
with **build quality 7–8/10** from all three judges in most rounds. Every judge
ranks outside the prizes and names the same decisive objection: **no execution
on a real virtax cluster** (no `/dev/kvm` in this sandbox, no `GITHUB_TOKEN`
to dispatch `live.yml`). The import-name collision objection was eliminated by
the `virtax_flow` rename; bisect's economics are now framed honestly with the
linear in-place baseline and a cost model; internal judging-strategy notes
were removed from public docs.

## Remaining weaknesses

1. No real-cluster artifact yet (`conformance.json`, `benchmark.json`,
   `bisect.json`, `lineage.json`) and no real-cluster video.
2. The fake still models points as Python state (files, processes, sockets),
   not real VM memory; 27/27 differential proves interop with the fake, not
   fidelity to virtax.
3. ~5,500 lines of parallel client overlap official `virtax` 0.1.19;
   `adapt()` does not enforce every per-call workflow timeout (documented).
4. Workflow concepts (speculation, warm fixtures, bisection) have prior art in
   the field (`Branchbox`, `later`, `Ramify`, `Rewind`).

## Next target

Trigger `.github/workflows/live.yml` (Actions -> "live cluster proof" -> Run
workflow), attach its JSON evidence to `SUBMISSION.md`, record a real-cluster
video (<=3 min), and submit before 2 Jan 2027 23:59 CET. Local work continues
on blind rounds and concrete defect fixes until STOP or deadline.
