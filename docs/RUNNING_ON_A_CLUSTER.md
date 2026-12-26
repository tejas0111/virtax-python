# Running it on a real cluster

## Fastest path: one GitHub Action (`mode=remote`, no KVM needed)

`.github/workflows/live.yml` defaults to `mode=remote`: add `VIRTAX_API` and
`VIRTAX_API_KEY` as repository secrets and click **Actions → live cluster proof
→ Run workflow** on any runner. Alternatively `mode=install` provisions a
**single-node virtax 0.1.21 cluster** on a KVM-capable runner using the
official `one-server` recipe. Install mode needs no cluster secrets.

Both modes run `doctor`, the ten report commands and `pytest -q -m cluster`.
With both environment variables set locally, `./scripts/prove-live.sh` runs
the same checks. A successful proof produces ten JSON reports:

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
  [pullable OCI image with the launcher](FINAL_HANDOFF.md). The machine must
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

Actions bundles the reports as `real-cluster-evidence` with `cluster-info.txt`.
Both modes use the Python SDK to record the build, rules and member count.
Check the job result: a failed run can upload partial evidence. No real-cluster
proof has run in this sandbox.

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
starting from a point on a real cluster and saves `benchmark.json`. It refuses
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
client.machine.remove(machine.id, disks="boot")
client.network.remove(network.id)
client.close()
EOF
```

## Notes

- Use `timeout=` on image and machine waits: a first image pull is slow.
- If the cluster's certificate comes from its own CA, set `VIRTAX_CA` to
  `.virtax-state/ca.pem`.
- The fake (`virtax_flow.testing.control`) is for tests only. By default it
  checks no key; `Control(api_key=...)` makes it check one. Never expose it to
  a network.
