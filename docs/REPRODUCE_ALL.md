# Reproduce and verify the evidence

## Start here: verify real saved evidence without a cluster

Python 3.10+ and the standard library are sufficient:

```bash
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -B scripts/verify_evidence.py --concurrent --explain
# Expected: PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-31-0127
# Expected: PASS: 4 JSON files passed, build c4473dc9b62ba4b2
```

These check recorded operator-captured evidence, not a fresh live run. The 31 Dec 0.1.27/rules-15 bundle is a separate transaction/Fleet Cut/recovery check, not a rerun of the eight-client 30 Dec SQLite experiment. For an install-and-run **simulation** of Fleet Cut, see the [README quickstart](../README.md#quick-start-60-seconds).

## Which run do you want?

| Evidence | Server / rules | Scope |
| --- | --- | --- |
| Latest tested release check, 31 Dec 2026 | 0.1.27 / 15 | Four reports: conformance, loopback transaction, Fleet Cut and recovery; not a concurrent rerun |
| Concurrent SQLite, 30 Dec 2026 | 0.1.25 / 13 | Eight clients; [workload reproduction](CONCURRENT_SQLITE.md#reproduce-on-a-connected-cluster) |
| Full 24-report bundle, 28 Dec 2026 | 0.1.25 / 13 | Procedure below, pinned to its original version |
| Earlier 24-report bundle, 26 Dec 2026 | 0.1.21 / 10 | Historical procedure further below |

All real runs used one worker. Latest tested client/protos are synced to 0.1.27;
that does not change the server version recorded in older measurements.

### Adoption and isolation are separate from reproduction

The [step-by-step adoption boundary](INTEGRATION.md#adoption-boundary-at-each-step)
distinguishes **manual/API work** (register guest, wire every writer to the shared
gate, journaled cut, explicit recovery, construct restore topology, reconcile
the inherited fence, prove a next durable write, remove only owned resources)
from **runnable fake/local demos**. The [Fence adapter](FENCE_ADAPTER.md) does not
intercept bypassing writers or isolate restored networks.

The live drivers below require your own disposable cluster, credentials and
registered hooks. They reproduce their synthetic workloads, not integration of
your service. In particular, the inspected
[`scripts/live_fork_continue.py`](../scripts/live_fork_continue.py) does **not**
establish fork-only/deny-egress defaults; choose and verify isolation, routes,
credentials and external-side-effect controls manually before restoring
production state. No egress test is claimed here.

Existing **local fixtures**, not live hardware evidence:
[`tests/test_fleet_cut.py`](../tests/test_fleet_cut.py)
`test_prepare_lost_reply_resumes_attempted_only` and
`test_strict_failure_only_rolls_back_owned_points`;
[`tests/test_fleet_recovery.py`](../tests/test_fleet_recovery.py)
`test_partial_prepare`, `test_guest_failure` (wrong owner),
`test_failed_cleanup_retry` and `test_recovery_certifies_removed_point_on_second_pass`.
Preserve source/unrelated points and unresolved journals; inspect `cleanup_ok`
and `cleanup_errors`, and resolve/retry only owned cleanup. Recovery is explicit,
not automatic failover. [Saved recovery card](FLEET_CUT.md#recover-after-a-coordinator-crash)
· [Canonical run/version/media map](VERIFICATION.md#run-version-and-claim-provenance).

## Full 24-report run — 28 December 2026 (virtax 0.1.25, rules 13)

This is the procedure that produced `evidence/cluster-2026-12-28-0125/`
(build `14b855de77d891b0`, rules 13) on a single-node KVM host (Ubuntu 24.04,
8 vCPU / 32 GiB, kernel `6.18.0-boxd6`). The scoped 26 Dec 0.1.21 procedure
below is kept unchanged.

### 1. Install virtax 0.1.25 (single node)

```bash
virtax-install init --example single-node single.toml
# set version 0.1.25, host ssh/at/blocks/ingress addresses, and the worker
# outside card; this provider also needs boxd host kernel headers for the
# virtax host module
./virtax-install up single.toml
```

### 2. Build and register the guest service

Build from this repository and push the image to any registry (the run used a
temporary `ttl.sh` tag; the digest is recorded in `evidence/README.md`):

```bash
docker build -f guest/virtax-flow-guest.Dockerfile \
  -t <registry>/virtax-flow-guest:<tag> .
```

Register it in `cluster.toml` and apply:

```toml
[[cluster.guest_services]]
name = "virtax-flow"
image = "<registry>/virtax-flow-guest:<tag>"
command = ["/usr/local/bin/python3", "/virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py"]
hooks = ["before-capture", "after-start-from-point", "after-wake"]
```

```bash
./virtax-install up single.toml
```

### 3. Environment

```bash
export VIRTAX_API=<address>
export VIRTAX_API_KEY=<key>
export VIRTAX_FLOW_GUEST_SERVICE_IMAGE=<image>
python -m virtax_flow doctor   # should show build/rules 13
```

### 4. Core proofs (~6 min)

```bash
./scripts/prove-live.sh
```

This produces 12 JSON reports: `conformance`, `benchmark`, `differential`,
`bisect`, `state-fidelity`, `lineage`, `schedules`, `horizon`, `guest-hooks`,
`fleet-cut`, `transaction-live` and `transaction-fleet`.

### 5. Extras

The same commands as `scripts/prove-extras.sh`:

```bash
# Rerun: this bundle's transaction-fleet.json comes from a later rerun with
# per-ack timestamps
# Optional: add --progress to print timestamped stage lines to stderr (stdout stays pure JSON)
python scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json
python scripts/live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json
python scripts/live_session_continue.py --api "$VIRTAX_API" --json session-continue-live.json
python scripts/live_rollback_orders.py --scenario examples/horizon-sqlite.json --json horizon-sqlite.json
python scripts/live_fleet_recovery.py --api "$VIRTAX_API" --json fleet-recovery-live.json
python scripts/live_fleet_benchmark.py --trials 10 --json fleet-paired-benchmark.json
python -m virtax_flow guest-hooks --api "$VIRTAX_API" --optional --json guest-hooks-commands.json
python -m virtax_flow state-fidelity --workload server --json state-fidelity-server.json
python scripts/live_fleet_cut.py --api "$VIRTAX_API" --json fleet-cut-fenced.json
```

The paired benchmark's first attempt may stop on a transient guest quiesce
timeout; retry it from scratch. Then run the two schedule replays:

```bash
# Expected exit 1
python -m virtax_flow schedules examples/schedules-lost-update.json --replay "A.read,B.read,A.commit,B.commit" --json schedules-replay-fail.json
# Expected exit 0
python -m virtax_flow schedules examples/schedules-lost-update.json --replay "A.read,A.commit,B.read,B.commit" --json schedules-replay-pass.json
```

### 6. Capacity artifacts

Create two machines with memory `671088640` bytes (640 MiB), wait until they
are running, and capture one ready point from each. Then:

```bash
python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 6 \
  --safety-margin-bytes 536870912 --write-manifest capacity-manifest.json \
  > capacity-gate.json
# Exit 1 with a deficit is expected on one worker.
```

Remove the machines and points afterwards.

### 7. Cluster metadata and manifest

Write `cluster-info.txt` containing `CLUSTER BUILD: <build>`, `RULES: 13`, and
`MEMBERS: 2`, then generate the manifest:

```bash
python3 scripts/make_manifest.py evidence/cluster-2026-12-28-0125 \
  --build 14b855de77d891b0 --rules 13 --guest-image <tag>
```

`make_manifest.py` writes `MANIFEST.json` with the SHA-256 of every file in the
bundle (excluding `MANIFEST*`), the Dockerfile digest and bundle metadata; it
reproduces the committed MANIFEST file map. The retained terminal logs (`proof-live.log`, `proof-remaining.log`, `proof-tx-fleet-rerun.log`, `proof-extras-partial.log`) are required by the rules-13 verifier: copy the generated reports and those raw logs into `evidence/cluster-2026-12-28-0125/` (overwriting the committed copies) before generating `MANIFEST.json`; `verify_evidence.py --dir .` verifies the staged checkout. **Note:** `make_manifest.py` generates integrity
hashes only; it is operator-run and is not an external attestation. The SHA-256 digests reflect the local file state at generation time and should not be construed as cluster-verified proofs.

### 8. Verify

```bash
python3 scripts/verify_evidence.py --dir . --explain
# PASS: 24 JSON files passed, build 14b855de77d891b0
python3 scripts/verify_evidence.py --film
# PASS: film artifacts, 8 hashed files, build 14b855de77d891b0
```

`--film` checks the primary 29 Dec live-run film's `MANIFEST.json` (SHA-256 of
the run JSON, edited film, committed raw x11grab capture, transcript, captions
and report) and validates `live-transaction-fleet.json` with the same
`transaction-fleet` checker as the bundles.

> **Run scope:** the procedure below describes the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The **28 Dec full bundle** uses **0.1.25 / rules 13**. The **31 Dec latest-tested release check** uses **0.1.27 / rules 15** with a narrower scope; see the table above and [newer upstream compatibility boundaries](UPGRADE_NOTES.md).

This procedure produces 24 JSON evidence reports, `MANIFEST.json`,
`cluster-info.txt`, `proof3.log`, and a raw proof transcript. Run it from the
repository root against a real cluster; these reports are not generated by the
fake backend. The cluster must have the `virtax-flow` guest service registered
for the guest-hook, state-fidelity, Fleet Cut, and networked transaction proofs.

## 1. Run the automated proofs

Install the project and set the cluster credentials:

```bash
pip install -e ".[dev]"
export VIRTAX_API=<address>
export VIRTAX_API_KEY=<key>
```

Capture the full transcript and run both proof scripts:

```bash
set -o pipefail
{ ./scripts/prove-live.sh && ./scripts/prove-extras.sh; } 2>&1 | tee proof3.log
```

The scripts require both credentials and write JSON files in the repository
root. `prove-extras.sh` runs verification automatically when a manifest is
already present; on the first run it prints the final verifier command because
the two manual capacity reports and manifest have not been made yet.

The core `prove-live.sh` produces 12 JSON artifacts:

| Artifact | Producer | Approximate time |
|---|---|---:|
| `conformance.json` | `scripts/prove-live.sh` → `virtax_flow conformance` | ~5 s |
| `benchmark.json` | `scripts/prove-live.sh` → `virtax_flow benchmark` | ~30 s |
| `differential.json` | `scripts/prove-live.sh` → `scripts/differential.py` | ~15 s |
| `bisect.json` | `scripts/prove-live.sh` → `virtax_flow bisect` | ~10 s |
| `state-fidelity.json` | `scripts/prove-live.sh` → `virtax_flow state-fidelity --workload server` | ~20 s |
| `lineage.json` | `scripts/prove-live.sh` → `virtax_flow lineage` | ~10 s |
| `schedules.json` | `scripts/prove-live.sh` → lost-update schedule (expected exit 1) | ~5 s |
| `horizon.json` | `scripts/prove-live.sh` → rollback failure (expected exit 1) | ~15 s |
| `guest-hooks.json` | `scripts/prove-live.sh` → `virtax_flow guest-hooks --optional` | ~15 s |
| `fleet-cut.json` | `scripts/prove-live.sh` → `scripts/live_fleet_cut.py` | ~30 s |
| `transaction-live.json` | `scripts/prove-live.sh` → `scripts/live_transaction.py` | ~20 s |
| `transaction-fleet.json` | `scripts/prove-live.sh` → `scripts/live_transaction_fleet.py` | ~233 s |

The `prove-extras.sh` re-runs `transaction-fleet.json` and produces 10 additional JSON artifacts (11 total):

| Artifact | Producer | Approximate time |
|---|---|---:|
| `fork-continue-live.json` | `scripts/live_fork_continue.py` | 97 s |
| `session-continue-live.json` | `scripts/live_session_continue.py` | varies |
| `horizon-sqlite.json` | `scripts/live_rollback_orders.py` | 113 s |
| `fleet-recovery-live.json` | `scripts/live_fleet_recovery.py` | 36 s |
| `fleet-paired-benchmark.json` | `scripts/live_fleet_benchmark.py` | 384 s (10 trials) |
| `guest-hooks-commands.json` | `virtax_flow guest-hooks --optional` | varies |
| `state-fidelity-server.json` | `virtax_flow state-fidelity --workload server` | varies |
| `fleet-cut-fenced.json` | `scripts/live_fleet_cut.py` | 96 s |
| `schedules-replay-fail.json` | uncached failing schedule replay (expected exit 1) | 10 s |
| `schedules-replay-pass.json` | uncached passing schedule replay (expected exit 0) | 10 s |

Set `PROOF_BENCHMARK_TRIALS` to change the paired benchmark trial count; the
published verifier currently requires the 10-trial evidence shape. The other
automated proofs take about ten minutes in total, depending on image availability
and cluster load.

## 2. Produce the manual capacity artifacts

The capacity evidence requires **two distinct real point IDs with equal,
positive `shape.memory`**. Create or select those points on the cluster and
replace the placeholder point IDs in `examples/capacity-fleet.json`. Do not
invent IDs or memory values. Then run:

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json \
  --api "$VIRTAX_API" > capacity-gate.json
```

Write `capacity-manifest.json` using those same two IDs. Its required shape is
version 1, `safety_margin_bytes` 536870912, and two points whose `forks` values
are 3 and 3. Example (replace both IDs with the actual points):

```json
{
  "version": 1,
  "safety_margin_bytes": 536870912,
  "points": [
    {"point": "<real-point-a>", "forks": 3},
    {"point": "<real-point-b>", "forks": 3}
  ]
}
```

Capacity artifacts are intentionally not generated by the automated scripts:
they need two distinct real points with equal positive `shape.memory` replaced
in the example, then manual manifest creation. See [Capacity gate](CAPACITY.md) for
details on the capacity gate rules and gate semantics.

## 3. Record cluster metadata and regenerate provenance hashes

Write `cluster-info.txt` using the connected SDK. Keep the build string exactly
as reported by the cluster:

```bash
python - <<'PY' > cluster-info.txt
import virtax_flow

with virtax_flow.connect() as client:
    version = client.cluster.version()
    nodes = client.cluster.nodes()
    print(f"CLUSTER BUILD: {version.build}")
    print(f"RULES: {version.rules}")
    print(f"MEMBERS: {len(nodes.members)}")
PY
```

After all reports, capacity files, `cluster-info.txt`, and `proof3.log` are
final, regenerate the manifest hashes (excluding any existing manifest files):

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path

directory = Path(".")
excluded = {"MANIFEST.json", "MANIFEST.sha256", "MANIFEST"}
files = {
    path.name: hashlib.sha256(path.read_bytes()).hexdigest()
    for path in sorted(directory.iterdir())
    if path.is_file() and path.name not in excluded
}
info = (directory / "cluster-info.txt").read_text().splitlines()
build = next(line.removeprefix("CLUSTER BUILD: ") for line in info if line.startswith("CLUSTER BUILD: "))
rules = int(next(line.removeprefix("RULES: ") for line in info if line.startswith("RULES: ")))
manifest = {
    "schema": "virtax-flow-evidence-manifest-v1",
    "directory": ".",
    "build": build,
    "rules": rules,
    "files": files,
}
(directory / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
PY
```

The manifest covers all 24 JSON reports plus `cluster-info.txt` and
`proof3.log`. Re-run the generation snippet whenever any included file changes.

## 4. Verify all evidence offline

```bash
python scripts/verify_evidence.py --dir .
```

Expected final line:

```text
PASS: 24 JSON files passed, build <cluster-build>
```

Verification checks the report contents locally; when `MANIFEST.json` is
present it also checks the manifest schema (`virtax-flow-evidence-manifest-v1`),
that its build and rules match `cluster-info.txt`, and the SHA-256 digest of
every listed file (an absent manifest is allowed). It does not contact the
cluster and does not provide an external signature or attestation. For a saved evidence directory, point `--dir` at that directory.

## Honest limitations

- **Single worker**: This procedure is designed for a single operator running
  on one workstation. It does not parallelize across multiple machines or
  workers; capacity points must be discovered and recorded manually on the
  cluster.
- **Session continuity**: The new `session-continue-live.json` artifact adds a
  session-established-TCP-connection test alongside the fresh-stack and restored-fork
  tests: a restored fork can resume the same established TCP connection while the
  original machine keeps serving (the checked 28 Dec bundle used local port 41222,
  restored ack 171 → 183, original to 251; the earlier pinned 26 Dec run used
  local port 53518, 183 → 203). The client port is OS-assigned per run. The verifier's `session_continue`
  validator checks this (`session_continued=True`, `acks_contiguous=True`,
  `client_errors=[]`, consistent SHA-256 progression across restored/final/original).
- **Fresh stack from restored ledger bytes**: The verifier validates JSON
  report structure and manifest sha256 hashes, but it does not re-run the
  full cluster capture cycle. If the underlying ledger state is restored from
  bytes rather than re-captured, some temporal ordering invariants (e.g.
  ledger monotonicity) may not hold de novo — the manifest assumes the JSON
  files already reflect a consistent cluster run.
- All automated proofs require `VIRTAX_API` and `VIRTAX_API_KEY`; without
  credentials the scripts refuse to run. No fake or simulated reports are
  ever produced.
- The paired benchmark (`fleet-paired-benchmark`) takes ~384 s for the
  default 10 trials and is the longest single artifact production step.
- Capacity artifacts require two distinct real points with equal positive
  `shape.memory` on the cluster; these cannot be fabricated or guessed.

## Links

- [Running on a real cluster](RUNNING_ON_A_CLUSTER.md) — see the step-by-step
  full 24-artifact reproduction guide, including provenance manifest and
  offline verification.
- [Capacity gate semantics](CAPACITY.md) — the N-1 gate rules and worker
  slot semantics.
- [Offline verifier](../scripts/verify_evidence.py) — local-only validation
  of all 24 JSON artifacts and manifest digests.
