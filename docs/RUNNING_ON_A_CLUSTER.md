# Running it on a real cluster

> **Run scope:** this page describes the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`) has updated numbers (see [README](../README.md) for the separate latest-tested 0.1.27 check and newer-upstream limits).

## Fastest path: one GitHub Action (`mode=remote`, no KVM needed)

`.github/workflows/live.yml` defaults to `mode=remote`: add `VIRTAX_API` and
`VIRTAX_API_KEY` as repository secrets and click **Actions → live cluster proof
→ Run workflow** on any runner. Alternatively `mode=install` provisions a
**single-node virtax 0.1.21 cluster** on a KVM-capable runner using the
official `one-server` recipe. Install mode needs no cluster secrets.

Both modes run `doctor`, the twelve report commands and `pytest -q -m cluster`.
With both environment variables set locally, `./scripts/prove-live.sh` runs
the same checks. A successful proof produces twelve JSON reports:

- `conformance.json`, `benchmark.json` and `differential.json` cover API
  behavior, fork timings and read-only comparisons between the two SDKs.
- `bisect.json`, `state-fidelity.json` and `lineage.json` cover bounded bisect
  (`--max-points 4`), guest state across capture and fork, and event provenance.
- `schedules.json` and `horizon.json` record the deliberate lost update and
  rollback failure. Both commands must exit 1. Both proof paths validate the
  [schedule witness and swap](SCHEDULES.md#live-proof), the [rollback failure
  and recovery boundaries](HORIZON.md#live-proof), cleanup and a non-simulated backend.
- `guest-hooks.json` records `guest-hooks --optional`. Both paths require
  successful cleanup and a non-simulated backend. `verified` requires all three
  lifecycle moments; `unavailable` requires empty hook and configuration logs
  and does not verify hooks. For install mode, set `guest_service_image` to a
  [pullable OCI image with the launcher](GUEST_SERVICE.md#install-on-a-cluster). The machine must
  provide Python 3.13 and matching glibc (`python:3.13-slim` by default).
  EFI machines cannot take guest services. For remote mode, register the
  [guest service](GUEST_SERVICE.md#install-on-a-cluster) on the cluster first.
- `fleet-cut.json` creates three disposable `python:3.13-slim` machines when the
  `virtax-flow` guest service is registered, starts a continuous writer on each,
  fences it with SIGSTOP/CONT via the guest service, runs a three-machine Fleet
  Cut and checks quiesce/resume audit entries, point labels, readiness, restored
  epoch equality and resumed advancement, plus cleanup. When the service is
  absent it records `unavailable` without creating anything; with
  `guest_service_image` configured the proof requires `consistent`.
  `--no-workload` uses the protocol-only `sync` path. The workload proves a
  real process was fenced; application transaction invariants still require
  real fence commands. For remote mode the service must already be registered
  on the cluster.
- `transaction-live.json` tests three TCP tiers in one guest. `transaction-fleet.json`
  tests [three networked tier guests](TRANSACTION.md) and a separate client.
  Both verify recovery from restored ledger files. An absent guest service
  produces `unavailable`; configuring `guest_service_image` requires `consistent`.

Actions bundles the reports as `real-cluster-evidence` with `cluster-info.txt`.
Both modes use the Python SDK to record the build, rules and member count.
Check the job result: a failed run can upload partial evidence. See the [completed single-node run](../evidence/README.md) and the separate
[SQLite proof](HORIZON.md), [paired benchmark](FLEET_CUT.md#paired-live-benchmark) and [SIGKILL drills](FLEET_CUT.md#recover-after-a-coordinator-crash). Verify the published bundle offline with
`python scripts/verify_evidence.py`.

**Runner caveat:** the default `runner` input is `ubuntu-24.04`, whose
standard GitHub-hosted image has neither a writable `/dev/kvm` nor virtax's
required 6.17+ kernel (and cannot reboot into a new kernel inside a job).
For `mode=install`, the workflow checks `/dev/kvm` writability and kernel
version and fails with an actionable message; use `mode=remote` (no `/dev/kvm`
or kernel requirement on the runner) or point `runner` at a self-hosted KVM
host with kernel 6.17+ (e.g. `self-hosted, kvm`). If it succeeds, the evidence
artifact is the real-cluster proof this repository cannot generate inside a
`/dev/kvm`-less build sandbox (see `docs/COLAB_KVM.md` for the measured
QEMU/KVM attempt on Google Colab). `mode=install` follows the official
`one-server` installer and firewall guidance verbatim (arch-aware installer,
ufw/firewalld port rules, starter 64GiB pool size), so allow about 64GiB of
free disk on that host.

## By hand on your own server

The SDK is built against the official protos and tested against a
protocol-faithful fake, because this build environment has no `/dev/kvm`. To
see it drive virtax itself, you need one Linux server with KVM and kernel 6.17+
(as the hackathon FAQ says), and about ten minutes.

## 1. Install virtax on one server

From your computer, following <https://docs.virtax.dev/setup/one-server>:

```bash
mkdir -p ~/virtax && cd ~/virtax
# get virtax-install as the install page shows
./virtax-install init            # answer 1: a single node
$EDITOR cluster.toml             # ssh, at, ranges, ingress address, worker outside card
./virtax-install up cluster.toml  # writes .virtax-state/ with the API key
```

## 2. Point the SDK at it

```bash
curl -fsSL https://storage.googleapis.com/virtax-releases/install-vx.sh | sh
export VIRTAX_API=<the server's address>       # bare address = control nodes on 7400
export VIRTAX_API_KEY=$(cat ~/virtax/.virtax-state/api-key)
vx node list                                  # the cluster answers
```

### Optional: check warm capacity (read-only)

For an existing fleet, replace the [example IDs](../examples/capacity-fleet.json)
with equal-RAM points on your cluster. Run this operator command separately
from the live workflow:

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API"
# or let the gate discover ready same-memory points (no manifest editing):
python -m virtax_flow capacity-gate --api "$VIRTAX_API" --forks 4 --write-manifest capacity-manifest.json
```

The [N-1 gate](CAPACITY.md) checks the full batch after each candidate worker
loss. A single worker cannot cover its own loss. The command makes no writes;
real-cluster pin and memory accounting semantics still need confirmation.

## 3. Run the smoke test

From this repository:

```bash
pip install -e ".[dev]"
pytest tests/test_cluster.py -v
```

It makes a network, a boot disk from busybox, a machine, runs `hostname`,
writes and reads a file, captures a point, and removes everything it made.
Expected: `2 passed`.

`python -m virtax_flow conformance` runs the same 13 semantic checks against
whichever endpoint `VIRTAX_API` names (the fake or a real cluster) and prints
a pass/fail table with timings; `--json report.json` saves a machine-readable
report. The checks cover version, leader, nodes, events, networks, OCI images,
disks, machines, `until`, points and forks, ports, typed failures and secrets.
Each check cleans up after itself and reports its own failure.

`python -m virtax_flow benchmark` measures cold boot, capture, disk copy and
starting from a point on a real cluster and with `--json benchmark.json` saves `benchmark.json`. It refuses
to report timings from the fake, since a fake has no hypervisor.

## Run it from GitHub Actions

The shorter `.github/workflows/cluster.yml` smoke workflow checks that both
`VIRTAX_API` and `VIRTAX_API_KEY` secrets are present before running
`tests/test_cluster.py`, generating reports or uploading them. It produces
only `conformance.json` and `benchmark.json`. For a private cluster, use
`live.yml` with a self-hosted runner inside its network.

For hermetic checks, `./scripts/check.sh` unsets `VIRTAX_API`,
`VIRTAX_API_KEY` and `VIRTAX_CA` even when your shell targets a live cluster.

## 4. Run the quickstart by hand

```bash
python - <<'EOF'
import virtax_flow
client = virtax_flow.connect()
network = client.network.create(name="web")
boot = client.image.oci("docker.io/library/busybox:1.37", timeout=600)
machine = client.machine.create(boot.id, args=["httpd", "-f", "-p", "8080"],
    devices=[client.machine.device.net("eth0", network.id)], wait=True)
print(machine.id, machine.phase, machine.on)
print(client.machine.exec(machine.id, ["hostname"]).text)
client.machine.stop(machine.id)
client.machine.until(machine.id, "stopped", timeout=60)
client.machine.remove(machine.id, disks="boot")
client.network.remove(network.id)
client.close()
EOF
```

## Reproduce all 24 evidence files

`scripts/prove-live.sh` produces the 12 core reports. The remaining extras
(including the two capacity artifacts, which need two equal-RAM points and are
manual) are documented here:

```bash
export VIRTAX_API=<address>
export VIRTAX_API_KEY=<key>
./scripts/prove-live.sh
./scripts/prove-extras.sh
```

`scripts/prove-extras.sh` runs the transaction-fleet, SQLite, recovery,
paired-benchmark, guest-hooks-with-commands, state-fidelity-server and
fenced Fleet Cut proofs plus the two uncached schedule replays (expected exit
codes 1 then 0). It refuses to run without `VIRTAX_API` and `VIRTAX_API_KEY`.
Rough runtimes: transaction-fleet ~156 s, horizon-sqlite ~113 s,
fleet-recovery-live ~36 s, fleet-paired-benchmark ~384 s for the default 10
trials, fleet-cut-fenced ~96 s, and about 10 s for each schedule replay.

Capacity artifacts are manual because they need two distinct real points with
equal positive `shape.memory`:

```bash
# Replace the placeholder point IDs in examples/capacity-fleet.json first.
python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API" > capacity-gate.json
```

Record the two points as `capacity-manifest.json` (version 1,
`safety_margin_bytes=536870912`, two points with fork demands 3 and 3).

Final verification:

```bash
python scripts/verify_evidence.py --dir .
# PASS: 24 JSON files passed, build <build>
```

For the **28 Dec 2026** run (virtax 0.1.25, rules 13), see the
[28 Dec full-bundle procedure](REPRODUCE_ALL.md#full-24-report-run--28-december-2026-virtax-0125-rules-13),
which also documents `python3 scripts/make_manifest.py` (operator-run integrity
hashes, not an external attestation).


## Notes

- Use `timeout=` on image and machine waits: a first image pull is slow.
- If the cluster's certificate comes from its own CA, set `VIRTAX_CA` to
  `.virtax-state/ca.pem`.
- The fake (`virtax_flow.testing.control`) is for tests only. By default it
  checks no key; `Control(api_key=...)` makes it check one. Never expose it to
  a network.
