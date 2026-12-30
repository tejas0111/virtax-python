# Final hand-in: live proof and submission

> **Run scope:** this page is the operator guide for the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The current judge path and primary live evidence are in [REVIEW.md](REVIEW.md) and the **30 Dec 2026** concurrent-SQLite v11 run ([report](demo/concurrent-2026-12-30/REPORT.md)); the **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`) has a 24-JSON bundle including rules-13 capacity artifacts (see [README](../README.md)).

**Verify the published evidence offline (from the repo root, standard library only), current first:**

```sh
python3 -B scripts/verify_evidence.py --concurrent --explain   # PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0
python3 -B scripts/verify_evidence.py --film                   # PASS: film artifacts, 8 hashed files, build 14b855de77d891b0
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain   # PASS: 24 JSON files passed, build 14b855de77d891b0
python3 -B scripts/verify_evidence.py                          # PASS: 24 JSON files passed, build 8c7846ee18fee6db (26 Dec pinned bundle)
```

The verifier checks the order and metrics of all 13 events in `raw-run.log` against `concurrent-orders.json`. ISO-8601 timestamps must include a time zone and never move backwards. It also compares the trailing stdout JSON summary with the run JSON for status, duration, cleanup, independent checkpoints, Fleet Cut and fresh writes. `--explain` reports the checked split, five immediate trials, recovery, Fleet Cut and fresh writes. The operator captured the log; this is not external attestation. See [tamper tests](../tests/test_verify_evidence.py).

- [Fleet Cut](TRANSACTION.md): three networked tiers plus an external client on
  one worker. Back-to-back independent points (~4.1 s apart) restored 5 / 25 / 45
  and lost 110 of 111 capture-window acknowledgments from the earliest tier; a
  separate spaced run missed 1,146 (2,314 / 2,885 / 3,464). The cut preserved
  all 4,649 pre-cut acknowledgments; fresh services persisted order 4,664 on
  every tier from restored ledger bytes. Real restored forks resumed their
  stopped processes and accepted order 210 over TCP equally
  (`fork-continue-live.json`).

**Session continuity: the established TCP connection persisted.** A real restored
fork resumed the same established TCP connection (local port 53518, contiguous
acks 183 → 203, no errors) with all three ledgers equal, while the original
machine kept serving (183 → 383). The restored process memory and its established TCP socket survived the fork alongside all three ledgers.
- [SQLite rollback](HORIZON.md): the old reader missed `order-42` at boundary 2
  and recovered at 3. Eight forks inherited SQLite session markers from eight real points. Dual-write repaired all four boundaries. Run separately:
  `python3 scripts/live_rollback_orders.py --scenario examples/horizon-sqlite.json --json horizon-sqlite.json`.

- **[Coordinator recovery](FLEET_CUT.md#recover-after-a-coordinator-crash).** After SIGKILL at the first Quiesce acknowledgment, first journaled point or first Resume acknowledgment, recovery took 86, 315 and 884 ms respectively. All three replays succeeded.
- **[Paired benchmark](FLEET_CUT.md#paired-live-benchmark).** Both strategies submitted captures back-to-back. At first read after restore, independent epochs diverged in 5/10 pairs; Fleet Cut epochs matched in 10/10. The median combined time rose from 3.200 to 4.784 s in this small, fixed-order sample.

Run the benchmark and recovery scripts separately from the core proof. v11 gate: ALL CHECKS PASSED in 339.97 s. `pytest -q`: 1,317 passed, 2 skipped, 1 xfailed.

**Done on 26 Dec 2026:** `scripts/prove-live.sh` passed on a real single-node
virtax 0.1.21 cluster (KVM box, build `8c7846ee18fee6db`, rules 10, 2 members,
guest service `virtax-flow` registered). All twelve core JSON reports plus the
transaction, SQLite, paired benchmark, recovery, state-server, capacity and replay extras, `cluster-info.txt`
and the full `proof3.log` transcript are in
[`../evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/), summarized in
[`../evidence/README.md`](../evidence/README.md). `pytest -q -m cluster` passed
2 tests on the same cluster. The steps below reproduce the proof on another
cluster or through GitHub Actions; they remain the operator guide for a re-run.

## Published (29 Dec 2026)

`main` and `gh-pages` were pushed on 29 Dec 2026 (cycle 651); GitHub Pages
completed its build and the public site, docs, replay, fleet page, both MP4s
(`200 video/mp4`), poster and captions VTT were verified. Re-run after any
further commit:

```sh
git push origin main gh-pages
```

## Reproduce all 24 evidence files

Run the core proof and the extras, then the manual capacity check, then verify:

```bash
export VIRTAX_API=<address>
export VIRTAX_API_KEY=<key>
./scripts/prove-live.sh
./scripts/prove-extras.sh
```

`scripts/prove-live.sh` writes 12 core reports. `scripts/prove-extras.sh` writes
`transaction-fleet.json`, `horizon-sqlite.json`, `fleet-recovery-live.json`,
`fleet-paired-benchmark.json` (`PROOF_BENCHMARK_TRIALS`, default 10),
`guest-hooks-commands.json`, `state-fidelity-server.json`,
`fleet-cut-fenced.json`, and `schedules-replay-fail.json` /
`schedules-replay-pass.json` (expected exit codes 1 and 0). Both scripts refuse
to run without `VIRTAX_API` and `VIRTAX_API_KEY`.

Capacity artifacts are manual: they require two distinct real points with equal
positive `shape.memory`. Replace the placeholder point IDs in
`examples/capacity-fleet.json`, then run

```bash
python3 -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API" > capacity-gate.json
```

and record the two points as `capacity-manifest.json` (version 1,
`safety_margin_bytes=536870912`, fork demands 3 and 3), or generate it with
`capacity-gate --api … --forks 3 --write-manifest capacity-manifest.json`.
Do not fabricate point IDs or RAM values.

For the current evidence checks, use the [judge guide](REVIEW.md). The default
`python3 -B scripts/verify_evidence.py` checks only the pinned 26 Dec bundle.

Rough runtimes: transaction-fleet ~156 s, horizon-sqlite ~113 s,
fleet-recovery-live ~36 s, fleet-paired-benchmark ~384 s for 10 trials,
fleet-cut-fenced ~96 s, each schedule replay ~10 s.


## 1. Produce real-cluster evidence (pick one)

**A. GitHub Actions (recommended, ~10 min, no local KVM needed):**
1. In `https://github.com/tejas0111/virtax-python` → **Settings → Secrets and
   variables → Actions → New repository secret**, add `VIRTAX_API` (bare host
   or `https://...`) and `VIRTAX_API_KEY` from `vx` / `.virtax-state/api-key`.
2. **Actions → live cluster proof → Run workflow**, keep defaults
   (`mode=remote`, `version=0.1.21`), click **Run workflow**.
3. Check the job result and download `real-cluster-evidence`. A failed job
   can upload partial evidence. For hook verification in remote mode, the
   operator must first [register `virtax-flow`](GUEST_SERVICE.md#install-on-a-cluster).

**B. GitHub Actions with a fresh self-hosted virtax:**
Use `mode=install` and set `runner` to a self-hosted KVM host with kernel
6.17+ (standard `ubuntu-24.04` GitHub-hosted runners lack both). No secrets
needed; the workflow follows the official `one-server` recipe.

For hook verification, set the install-only `guest_service_image` input to
a pullable OCI image containing `/opt/virtax-flow/guest_launcher.py` and the
installed package. The machine runs the launcher with its own `python3`;
use Python 3.13 and matching glibc (`guest-hooks` defaults to `python:3.13-slim`).
EFI machines cannot take guest services. Build and push from the repository root (replace the registry
and tag with yours):

```bash
IMAGE=registry.example.com/virtax-flow-guest:0.1.0
docker build -f guest/virtax-flow-guest.Dockerfile -t "$IMAGE" .
docker push "$IMAGE"
```

Enter the full image reference as the input. The workflow adds `virtax-flow`
and all three hooks to `cluster.toml` before installation. Leaving the input
blank skips this registration.

**C. Local shell against a cluster you already have:**
```bash
export VIRTAX_API='https://api.example.com'  # replace with your endpoint
export VIRTAX_API_KEY="$(cat ~/.virtax-state/api-key)"  # adjust the path
./scripts/prove-live.sh
```
The script refuses to run without both variables and writes only real output.

All three paths produce twelve core JSON reports on success: `conformance.json`,
`benchmark.json`, `differential.json`, `bisect.json`, `state-fidelity.json`,
`lineage.json`, `schedules.json`, `horizon.json`, `guest-hooks.json` and
`fleet-cut.json`, plus `transaction-live.json` (single guest) and
`transaction-fleet.json` (three networked tiers plus an external client).
Both record `unavailable` when the guest service is not registered.
In both remote and install
modes, Actions also writes `cluster-info.txt` using the Python SDK to record
the cluster build, rules and member count. Remote mode does not need `vx`.

`state-fidelity.json` records the process, socket and file diff across a captured memory
point. Unless the [guest service](GUEST_SERVICE.md) is registered and enabled
on the machine, inspection uses upload and exec.

Both proof paths run `guest-hooks --optional`. They require `cleanup_ok=true`
and `backend.simulated=false` in `guest-hooks.json` and accept two outcomes:

- `verified`: the service applied the config change, ran `before-capture` for
  explicit capture and hibernation, reported `after-start-from-point` on the
  fork and `after-wake`, and recorded the inherited fork config. The fork
  inherited the config and seeded file hash.
- `unavailable`: the service was absent; `moments`, `audit` and `configures`
  must all be empty. This is a valid report, **not evidence that hooks ran**.
  An actual verification failure still fails the proof.

`fleet-cut.json` is produced by `scripts/live_fleet_cut.py`. With the
`virtax-flow` service registered it boots three disposable `python:3.13-slim`
machines, starts a continuously writing guest process on each, fences it with
SIGSTOP/CONT through the guest service, runs a real three-machine `fleet_cut`,
verifies each guest's quiesce/resume audit, restores every point and checks its
epoch equals the fence epoch, verifies live writers advance after resume, and
removes every resource it created. Without the service it records
`status="unavailable"` and creates nothing; when `guest_service_image` is
configured, the proof requires `status="consistent"`, so a green run exercises
the flagship flow. `--no-workload` retains the protocol-only `sync` path. The workload proves a real process was fenced and
restored at the same epoch; application transaction invariants still depend on
the configured quiesce commands.

`live.yml` and `scripts/prove-live.sh` require **exit 1** from each of the
two deliberate failure scenarios. They also validate the fresh reports:

- [Schedule Explorer](SCHEDULES.md): `status="violation"`, `total_legal=6`,
  `pass_count=2`, `fail_count=4`, and non-null `witness` and `swap`.
- [Rollback Horizon](HORIZON.md): `status="rollback-window"`,
  `first_rollback_failure=2` and `recovery_boundary=3`.
- Both reports must have `cleanup_ok=true` and `backend.simulated=false`.

### Separate operator check: read-only capacity gate

Neither `live.yml` nor `scripts/prove-live.sh` runs this check. It was run on
the real cluster with two equal-640 MiB points discovered from the cluster and
returned `deficit` (exit 1; baseline pool and warm both 6/6 fit with both points
pinned/copied to `worker-0`, loss scenario 6 missing; advice: 1 additional
worker, no remaining warm copies;
`evidence/cluster-2026-12-26/capacity-gate.json`). The 28 Dec rules-13
run on two equal-640 MiB points (6 forks each, demand 12, 512 MiB margin)
also returned `deficit` (`issues=[]`, `layer_accounting=conservative_shared_layers`;
`worker-0` `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline
pool fit (flow 12, missing 0), warm flow 0 missing 12, worker loss 12 missing
(warm and pool deficit 12); advice: 1 additional 12-slot worker, both points
copied to `worker-0`;
`evidence/cluster-2026-12-28-0125/capacity-gate.json`). Rules-13 accounting
computes physical slots minus distinct demanded points per worker, then caps at
demand, as a conservative bound because node inventory exposes no layer graph. On a target cluster run the
one-command discovery flow (`capacity-gate --api … --forks 3
--write-manifest capacity-manifest.json`) or replace both placeholder point IDs
in `examples/capacity-fleet.json` with distinct points that have the same
positive `shape.memory`, then run:

```bash
python3 -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"
```

Read the JSON `decision`: **0** `fit`, **1** `deficit`, **2** `invalid`,
**3** `unknown`. The [capacity gate](CAPACITY.md) checks placement now and
after each single candidate worker loss without reserving capacity.

## 2. Evidence already attached

The twelve core JSON reports, additional runs and `cluster-info.txt` are under
[`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/). These files
support the 26 Dec figures only; see [REVIEW.md](REVIEW.md) for later runs.
Cluster build `8c7846ee18fee6db`, rules 10, 2 members; job finished 2026-12-26
12:41 UTC (commit `9f60e37`). The 58 s / 89 s films and 204-event replay use the fake plane.

## 3. Real-cluster video

**[Watch the live-run film](demo/live-fleet-0125/live-fleet-0125.mp4)** — 1:49 **actual screen recording** of one live Fleet Cut run on the real 29 Dec 2026 virtax 0.1.25 (rules 13, build `14b855de77d891b0`) cluster: four microVMs, independent checkpoints, then Fleet Cut (run JSON: 5,446 pre-cut → 5,456 restored equal → next 5,457 accepted). 1080p H.264 + AAC neural narration, burned captions; boot wait skipped and labelled, 1.5×/2.5× speed, output unedited. [Transcript](demo/live-fleet-0125/transcript.txt) · [Captions SRT](demo/live-fleet-0125/captions.srt) / [VTT](demo/live-fleet-0125/captions.vtt) · [Run JSON](demo/live-fleet-0125/live-transaction-fleet.json) · [Notes and provenance](demo/live-fleet-0125/REPORT.md). Site copy `site/assets/live-fleet-0125.mp4` is published and verified (`200 video/mp4`). Companion [87 s summary film](demo/winning-proof-0125.mp4) ([notes](demo/winning-proof-0125/REPORT.md)) is a motion reconstruction of the checked 28 Dec bundle. Earlier [26 Dec 2026 0.1.21 (rules 10) film](demo/winning-proof.mp4) ([notes](demo/winning-proof/REPORT.md)) kept for comparison.

**[Live terminal run](demo/live-run.mp4)** — archive only: single-guest transaction passed, recovery failed (`wrong-phase` at 01:43). The successful SIGKILL drills are a separate run.

Use the flagship export for the three-minute slot.

The earlier [158 s terminal replay](demo/real-cluster-proof.mp4) typesets captured real output.
Follow the [shot-by-shot terminal plan](REAL_CLUSTER_RECORDING.md) for a fresh
≤3-minute terminal recording if you want one in addition to the artifacts.
Keep the 58 s / 89 s fake-plane films as overviews. Never display
`VIRTAX_API_KEY`.

## 4. Final submit

Click the hackathon's final submit button **yourself** before
2 Jan 2027 23:59 CET. This repository never submits or publishes on your behalf.
