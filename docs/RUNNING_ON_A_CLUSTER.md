# Running it on a real cluster

## Fastest path: one GitHub Action (`mode=remote`, no KVM needed)

`.github/workflows/live.yml` defaults to `mode=remote`: add `VIRTAX_API` and
`VIRTAX_API_KEY` as repository secrets and click **Actions → live cluster proof
→ Run workflow** on any runner. Alternatively `mode=install` provisions a
**real single-node virtax 0.1.19 cluster** on a KVM-capable runner. Either way
it runs `doctor`, `conformance`, `benchmark`, the read-only
live dual-SDK wire check (`scripts/differential.py --api`, 13 read-only
  observations: build, nodes, ranges, networks, machines/phases, disks/sizes,
  points, ports, totals, pool reserve, event kinds), storage-bounded
`bisect --max-points 4`, `lineage`, and `pytest -m cluster`, uploading
`conformance.json`, `benchmark.json`, `differential.json`, `bisect.json`,
`state-fidelity.json` (empirical guest state diff across a real memory point
and fork) and `lineage.json` as the `real-cluster-evidence` artifact (with `if-no-files-found: warn` so a failed early step reports its real
error instead of a second "no files" failure; the job itself still fails). Open **Actions → live cluster proof → Run
workflow**. `mode=install` needs no secrets and follows the official
`one-server` install recipe used by several other hackathon entries.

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

There is also `.github/workflows/cluster.yml` for a shorter remote smoke test
with those two secrets.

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

`.github/workflows/cluster.yml` runs `tests/test_cluster.py` - including the
conformance suite - on demand with `VIRTAX_API` and `VIRTAX_API_KEY` repository
secrets, then runs `conformance` and `benchmark` and uploads both JSON reports
as artifacts. It refuses to run when either secret is missing, so a skipped
test cannot look like a pass. If the cluster is not reachable from GitHub's
runners, use a self-hosted runner inside its network.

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
