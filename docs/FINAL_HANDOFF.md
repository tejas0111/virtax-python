# Final hand-in: live proof and submission

**Done on 26 Dec 2026:** `scripts/prove-live.sh` passed on a real single-node
virtax 0.1.21 cluster (KVM box, build `8c7846ee18fee6db`, rules 10, 2 members,
guest service `virtax-flow` registered). All ten core JSON reports plus the
transaction, state-server, capacity and replay extras, `cluster-info.txt`
and the full `proof3.log` transcript are in
[`../evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/), summarized in
[`../evidence/README.md`](../evidence/README.md). `pytest -q -m cluster` passed
2 tests on the same cluster. The steps below reproduce the proof on another
cluster or through GitHub Actions; they remain the operator guide for a re-run.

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

All three paths produce ten core JSON reports on success: `conformance.json`,
`benchmark.json`, `differential.json`, `bisect.json`, `state-fidelity.json`,
`lineage.json`, `schedules.json`, `horizon.json`, `guest-hooks.json` and
`fleet-cut.json`, plus `transaction-live.json` (real single-guest three-tier
order proof; `unavailable` when the guest service is not registered).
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
the real cluster with two equal-1 GiB points and returned `deficit` (exit 1;
pool 4/6, warm 0/6; `evidence/cluster-2026-12-26/capacity-gate.json`). Replace both
placeholder point IDs in `examples/capacity-fleet.json` with distinct points
on the target cluster that have the same positive `shape.memory`, then run:

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"
```

Read the JSON `decision`: **0** `fit`, **1** `deficit`, **2** `invalid`,
**3** `unknown`. The [capacity gate](CAPACITY.md) checks placement now and
after each single candidate worker loss without reserving capacity.

## 2. Evidence already attached

The ten real JSON reports and `cluster-info.txt` are committed under
[`evidence/cluster-2026-12-26/`](../evidence/cluster-2026-12-26/), and
`SUBMISSION.md` plus the README quote only numbers present in those files.
Cluster build `8c7846ee18fee6db`, rules 10, 2 members; job finished 2026-12-26
12:41 UTC (commit `9f60e37`). The fake-plane films and replay stay labelled as fake-plane.

## 3. Real-cluster video

Follow the [shot-by-shot terminal plan](REAL_CLUSTER_RECORDING.md) for a fresh
≤3-minute terminal recording if you want one in addition to the artifacts.
Keep the 58 s / 89 s fake-plane films as overviews. Never display
`VIRTAX_API_KEY`.

## 4. Final submit

Click the hackathon's final submit button **yourself** before
2 Jan 2027 23:59 CET. This repository never submits or publishes on your behalf.
