# virtax-flow — Restore services to the same point.

**Built by Tejas ([@tejas0111](https://github.com/tejas0111)).** A Python toolkit for coordinated [virtax](https://virtax.dev) VM checkpoints, restore checks and coordinator recovery.

Separate checkpoints can leave web, cache and database disagreeing. **Fleet Cut stops new writes, finishes active ones, checkpoints the participating VMs, then resumes.** Keep orders acknowledged before admission closes: your application must enforce the fence. Writes accepted after Resume are outside the captured cut and can roll back on restore.

**[Explore Proof Lab](https://tejas0111.github.io/virtax-python/proof-lab.html)** · **[Actual 1:49 live recording](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4)** · **[68-second walkthrough](https://tejas0111.github.io/virtax-python/assets/launch-film.mp4)** · [Integration recipe](#integrate-your-service) · [Verification guide](docs/VERIFICATION.md)

The walkthrough reconstructs recorded evidence; it is **not live telemetry**. The 1:49 video is an actual screen recording of a separate 29 Dec 2026 cluster run ([provenance](docs/demo/live-fleet-0125/REPORT.md)).

### Judge route: one order, then the boundary

1. **Saved evidence:** [trace `run-00000278`](https://tejas0111.github.io/virtax-python/proof-lab.html#trace). It is in the spaced control's `independent.window_ack_ids` but absent from all `independent.recovered.rows` tiers—even after repair makes them 276 / 276 / 276.
2. **Saved evidence:** run the concurrent verifier below; inspect the **41,984 pre-cut acknowledgments** retained and **64 fresh writes** accepted. The protected prefix ends when admission closes, not when the cut call returns. [Try a rehashed semantic rejection](docs/VERIFICATION.md#why-hashes-are-not-enough) offline too.
3. **Separate saved recovery evidence:** [three coordinator kill stages](docs/FLEET_CUT.md#recover-after-a-coordinator-crash), with explicit operator recovery, repeat recovery and owned cleanup (28 Dec; not the concurrent run).
4. **Actual recording:** [watch the 1:49 execution](https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4) from a separate 29 Dec run. The 68-second reconstructed walkthrough is supplementary.

[Canonical run/version/media map](docs/VERIFICATION.md#run-version-and-claim-provenance): these are separate proof legs, not one continuous execution. Local protocol demos below are simulations.

## First success: verify the recorded run

Python 3.10+; no install, account or cluster required:

```sh
git clone https://github.com/tejas0111/virtax-python && cd virtax-python
python3 -B scripts/verify_evidence.py --concurrent --explain
```

Expect `PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0`.
Proof Lab and browser playback inspect saved evidence; they do not execute a fresh cut.
To run the coordination protocol locally, jump to the [60-second quick start](#quick-start-60-seconds).

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![CI](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml/badge.svg)](https://github.com/tejas0111/virtax-python/actions/workflows/ci.yml)

## The recorded result

**42,112 equal rows on each tier, including all 41,984 pre-cut acknowledgments.** In the [30 Dec concurrent SQLite run](docs/demo/concurrent-2026-12-30/REPORT.md), eight clients wrote to three WAL databases on two data guests, with a third guest driving traffic. Fleet Cut retained another 128 window acknowledgments. Fresh servers on the restored files accepted 64 more orders with zero errors, leaving **42,176 matching rows per tier**. This is one operator-captured, single-worker **0.1.25 / rules 13** experiment, not a general reliability rate. [Workload and inspection limits](docs/CONCURRENT_SQLITE.md).

**Latest tested release check, separate workload:** [31 Dec 0.1.27 / rules 15](evidence/cluster-2026-12-31-0127/README) passed conformance **13/13**, Fleet Cut and three recovery drills. Its loopback transaction run took **55.052 s**: 64 pre-orders → **66 restored rows** per tier → fresh-stack order 67 accepted. The eight-client SQLite experiment was **not rerun** on this release.

**Compatibility boundary:** tested with **virtax 0.1.27 / rules 15**, not the
newest upstream release. Upstream releases through **0.1.30 / rules 16** now
exist and include relevant security/restore/SDK fixes; they are **not validated
here**. Capacity rules 16 fails closed. Review [upgrade notes](docs/UPGRADE_NOTES.md)
before deployment; historical evidence is not a recommendation to deploy 0.1.27.

[![Restore services to the same point: full-page Python toolkit homepage with the judge proof route, reconstruction disclosure and application-fence boundary](docs/demo/screens/index.png)](https://tejas0111.github.io/virtax-python/)

## Verify evidence offline

The first-success command checks the [manifest](docs/demo/concurrent-2026-12-30/MANIFEST.json), compressed [run JSON](docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz) and [raw driver log](docs/demo/concurrent-2026-12-30/raw-run.log.gz), including all 13 progress events and the final summary. Hashes establish artifact integrity, **not external attestation**. Proof Lab inspects this saved experiment; it is not a running cluster.

```sh
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-31-0127
python3 -B scripts/verify_evidence.py --film
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
python3 -B scripts/verify_evidence.py
```

These verify, respectively: the latest tested four-report bundle; the actual recording's eight hashed artifacts; the 28 Dec 24-report bundle; and the earlier pinned 26 Dec 24-report bundle. [Evidence coverage](evidence/README.md) · [Tamper tests](tests/test_verify_evidence.py) · [Reproduce all](docs/REPRODUCE_ALL.md).

## Quick start (60 seconds)

Explore the protocol locally. **This example uses the fake control plane, not VMs.** From a fresh checkout:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 examples/fleet_cut.py
```

The final lines are:

```text
independent captures: web=1,db=2,cache=3 (inconsistent)
fleet cut protocol: web=3,db=3,cache=3 (points ready), resumed -> web=4,db=4,cache=4
```

Generated point IDs precede these lines. `consistent` means the coordination protocol completed; application invariants still need their own checks.

## Integrate your service

### Application readiness checklist

Before a real integration, follow the [integration guide](docs/INTEGRATION.md):

- [ ] **Fence hookup:** every writer uses the same running admission gate; hooks close it, drain durable writes and resume only after participant agreement.
- [ ] **Guest registration:** register the guest image and hooks, and attach the service to every participating VM.
- [ ] **Failure/recovery test:** interrupt preparation, capture and resume; verify journal ownership and recovery before trusting the cut.
- [ ] **Restore and fresh writes:** isolate restored forks from production/external side effects; check an acknowledged order survives and a fresh order succeeds.
- [ ] **Cleanup:** remove temporary forks, disks and points you own; check cleanup results without deleting source points or another cut’s resources.

The integration is **guest registration → application fence → journaled cut → failure/recovery check → restore → cleanup**. Start with this local rehearsal of the existing components; it does not register a real service or certify your application:

```sh
# After the quickstart install, from the repository root:
# 1. Rehearse service registration/hooks and a three-machine cut (fake plane).
python3 examples/fleet_cut.py
# 2. Exercise AdmissionFence: refuse new work, drain, reject disagreement, reopen.
python3 examples/transaction_fence.py
# 3. Check a lost dependency reply and recovery of a partly prepared cut.
pytest -q -p no:cacheprovider \
  tests/test_fleet_cut.py::test_prepare_lost_reply_resumes_attempted_only \
  tests/test_fleet_recovery.py::test_partial_prepare
# 4. Restore ledgers, start fresh TCP services and submit the next order.
python3 examples/transaction_fleet.py
# Each demo owns its temporary resources and cleans them up before returning.
```

Expect `admission while fenced: allowed=False response=busy`, `mismatched resume: ok=False`, then `resume: ok=True agreed=3`; the failure/recovery checks should both pass. The TCP demo reports `equal=True pre_cut_preserved=True` and a next order accepted on all three tiers. Its host processes and sockets are real, but point bookkeeping is fake and restore copies ledger bytes only.

**For deployment, use the [single adoption checklist](docs/INTEGRATION.md#adoption-boundary-at-each-step):** it distinguishes manual/API integration from these local rehearsals. In particular, hooks must reach the **same running application gate**; a separate fence CLI cannot update that gate. Exact cut/recovery/restore APIs, isolation responsibilities and owned cleanup live in that guide.

## How it works — and why virtax

A point includes a machine's memory and disks. Fleet Cut coordinates **Quiesce → capture every participant → wait for every point → Resume**, recording ownership and progress in a durable journal. Recovery reconciles matching cut owners after a coordinator crash, without releasing a different cut or deleting unrelated points.

Virtax supplies `Machine/Capture`, `Point/Ready`, `Disk/Copy` and `Machine/Create`; waits follow `Cluster/Events`. Guest hooks close admission and drain the application. Memory forks can continue stopped processes rather than rebuilding a service from files.

In separate **28 Dec** real-cluster checks, three restored forks resumed their stopped processes and accepted order **208 → 209** over TCP with equal ledgers ([report](evidence/cluster-2026-12-28-0125/fork-continue-live.json)). Another check continued the **same established socket** from acknowledgment **171 → 183**, while the original served through 251 ([report](evidence/cluster-2026-12-28-0125/session-continue-live.json)). These are not the 30 Dec SQLite workload.

[![Fleet Cut coordinates two data guests while a separate client records acknowledgments](docs/architecture.svg)](docs/ARCHITECTURE.md)

[Architecture and failure handling](docs/ARCHITECTURE.md) · [Fleet Cut protocol and recovery](docs/FLEET_CUT.md) · [Guest service](docs/GUEST_SERVICE.md) · [Fence adapter](docs/FENCE_ADAPTER.md)

## Evidence and limitations

- **Application cooperation is required.** Every writer must honor the admission gate and durable drain. Hook execution alone does not prove transaction consistency. **Guarantee boundary:** preserve orders acknowledged before admission closes; post-Resume acknowledgments are **post-cut writes**, outside the captured point.
- **One real worker.** Live evidence comes from one KVM host (8 vCPU / 32 GiB). Multi-worker placement/failover is tested in-process but **untested on real hardware**. The capacity gate reserves nothing.
- **Observe after restore, not at capture.** Independent restored guests may execute before inspection, while Fleet Cut forks inherit a fence. Their observed divergence does not isolate capture-time corruption. Symmetric read-only inspection before application execution remains a follow-up. This does not negate measured Fleet Cut equality and acknowledgment coverage.
- **Recovery has a boundary.** Replaying the restored db log repaired the 30 Dec independent restore to 276 / 276 / 276 equal rows, but four capture-window orders absent from db remained unrecovered. It is not a substitute for coordinating the cut.
- **Simulation is not cluster performance.** Local examples, replay and Fleet Cut step-through use the fake plane. The walkthrough is a reconstruction; the actual screen recording is labeled separately. Client/fake tests run on Linux x86-64; macOS and Windows are untested.

### Paired benchmark: read the method with the result

The [28 Dec paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark) observed independent epochs diverging at first read in **4/10** pairs; Fleet Cut matched **10/10** (**0/10** divergence). **First-read caveat:** independent restored forks could advance before inspection while Fleet Cut forks waited fenced. These numbers describe those procedures, not a capture-time consistency rate or superiority. Median total time was **1.423 s** independent vs **2.220 s** Fleet Cut (**+0.797 s**); n=10, alternating arm order. [Raw trials](evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json).

<details>
<summary>Historical evidence: transaction accounting, versions and archives</summary>

**28 Dec transaction check** ([full experiment](docs/TRANSACTION.md)): independent back-to-back restores showed **6 / 34 / 42**, with **43 of 43** capture-window acknowledgments missing from the earliest tier; all six pre-capture acknowledgments survived. Staggered captures showed **2,672 / 3,347 / 4,011**, missing **1,337** acknowledged orders (range **2,673–4,009**). These are observed restored states, not isolated capture-time measurements.

Fleet Cut restored **5,404** equal rows, retaining all **5,396** pre-snapshot acknowledgments; fresh services persisted order **5,405**. In the **1.914 s** call window, 10 more acknowledgments and one `busy` refusal were recorded: eight acknowledgments were in the restored prefix; two were timestamped after Resume and excluded. The original served **7,258** post-Resume orders. These are client timestamps, not an independent Resume clock or server admission log.

Three **28 Dec coordinator SIGKILL drills** recovered after first Quiesce, first journaled point and first Resume. Full drills took 0.55 / 0.75 / 1.13 s; first recovery calls took 0.084 / 0.245 / 0.211 s (not RTO). Replays succeeded; point-set certification checks recorded ownership/inventory, not application correctness. [Recovery card and limits](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).

| Scope | Version and evidence |
| --- | --- |
| Current source/protos | **0.1.27 / rules 15**, 30/30 descriptors byte-identical to official 0.1.27, 27/27 fake-plane dual-SDK checks ([upgrade notes](docs/UPGRADE_NOTES.md)) |
| Latest tested release proof, 31 Dec | **0.1.27 / rules 15**, build `c4473dc9b62ba4b2`; four reports, not a concurrent rerun |
| Concurrent SQLite, 30 Dec | **0.1.25 / rules 13**, build `14b855de77d891b0`, client source synced to 0.1.27 |
| Full 24-report bundle, 28 Dec | **0.1.25 / rules 13**, same build; includes transaction, forks, session, recovery and capacity |
| Earlier pinned bundle, 26 Dec | **0.1.21 / rules 10**, build `8c7846ee18fee6db`; 24 reports |

The 28 Dec rules-13 capacity run returned `deficit`: two 640 MiB points, 12 requested forks, worker `slots_exact=42`, `slots_known=12`; losing the sole worker leaves 12 missing. This is not a multi-worker survival demonstration. [Capacity methodology](docs/CAPACITY.md).

[Measured numbers](docs/BENCHMARKS.md) · [Reproduce the 28 Dec bundle](docs/REPRODUCE_ALL.md#full-24-report-run--28-december-2026-virtax-0125-rules-13) · [Earlier pinned evidence](evidence/cluster-2026-12-26/) · [Recording transcript](docs/demo/live-fleet-0125/transcript.txt) · [Walkthrough sources and disclosure](docs/demo/launch-film/REPORT.md)

</details>

## More SDK workflows

`virtax_flow` 0.1.0 installs alongside the official **virtax 0.1.27** SDK; do not load different official proto versions in one process. Use `adapt(official_client)` for [supported workflows on the official client](docs/COEXISTENCE.md), or the bundled sync/async clients with typed errors, streaming exec/files and event-driven waits.

| Task | Guide |
| --- | --- |
| Find the first broken step on warm forks | [Checkpointed bisect](docs/BISECT.md) |
| Find a failing interleaving or rollback boundary | [Schedule Explorer](docs/SCHEDULES.md) · [Rollback Horizon](docs/HORIZON.md) |
| Check N−1 placement and warm-copy advice | [Capacity gate](docs/CAPACITY.md) |
| Understand the control API and run examples | [Tutorial](docs/TUTORIAL.md) · [API coverage](docs/API_COVERAGE.md) |

### Warm VMs for tests

The installed pytest plugin prepares one golden machine per session, then gives each test a disposable warm fork. **Fixtures use the fake control plane by default, not real VMs.** For real VMs, override the session-scoped `virtax_client` fixture with `connect()` ([recipe below](#real-cluster-pytest-fixtures)); configure your cluster first.

<!-- test: warm -->
```python
def test_checkout(virtax_client, virtax_sandbox):
    answer = virtax_client.machine.exec(virtax_sandbox.id, ["hostname"])
    assert answer.ok and answer.text.strip() == virtax_sandbox.name
```

Or try two branches locally, using the fake control plane:

<!-- test: branches -->
```python
from virtax_flow import connect
from virtax_flow.testing import control

with control() as cluster:
    client = connect(cluster.endpoint, api_key="test")
    golden = client.machine.create(client.image.oci("busybox").id, wait=True)
    with client.machine.branches(golden.id, count=2) as (a, b):
        assert a.id != b.id
```

## Tests

### Real-cluster pytest fixtures

In your own `conftest.py`, after [cluster setup](docs/RUNNING_ON_A_CLUSTER.md),
override the fake client. This opts tests into creating/removing real VMs and
points using `VIRTAX_API` and `VIRTAX_API_KEY`; use an isolated test cluster.

```python
import pytest
from virtax_flow import connect

@pytest.fixture(scope="session")
def virtax_client():
    with connect() as client:
        yield client
```

The plugin's `virtax_golden` and `virtax_sandbox` fixtures then use this real
client. Async tests must also override `avirtax_client` to the same endpoint;
see the [plugin's fixture contract](src/virtax_flow/testing/pytest_plugin.py).

### Repository checks

```sh
ruff check src tests examples scripts guest
mypy src/virtax_flow
pytest -q
python3 -B scripts/check_submission.py
# Full gate, including replay/evidence/media/site checks:
./scripts/check.sh
```

### Rebuild the walkthrough

`make video` runs the promoted 68-second launch film’s render, finish and audit pipeline.
It requires Node, Chromium, FFmpeg and the dependencies documented in the
[launch-film rebuild guide](docs/demo/launch-film/REPORT.md#rebuild), including
`FILM_DEPS` pointing at an installation of `puppeteer-core@24.37.2`.
It uses the pinned captures and supplied score; it does not rerun the cluster.
`make video-legacy` is only for the historical Pillow films, not the promoted walkthrough.

[Recorded CI run 53183457792](https://github.com/tejas0111/virtax-python/actions/runs/53183457792), commit `f379d89`: **1,714 collected**; Python 3.10–3.11: **1,707 passed, 7 skipped**; Python 3.12–3.13: **1,706 passed, 8 skipped**. All jobs succeeded, including packaging; ruff and mypy were clean. The additional 3.12–3.13 skip was a headless Chromium timeout, not a passing browser check. These are historical CI results, not a claim about every subsequent checkout. [Verification details](docs/VERIFICATION.md).

## Authors and credits

All virtax-flow-specific code, tests, docs, site, films and evidence in this repository were created by Tejas during the hackathon. The upstream virtax platform, official SDK and proto definitions are prior work used as dependencies.

**Built by Tejas ([@tejas0111](https://github.com/tejas0111)).** Thanks to [boxd-sh/virtax](https://github.com/boxd-sh/virtax) for the platform, official SDK and upstream protos. This project adds Python workflows, a typed sync/async client, a fake control plane, tests, docs and evidence tooling; no virtax source was changed. Individual fork and rollback workflows have prior art; no world-first or head-to-head superiority claim is made.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Public submission summary](SUBMISSION.md)

## License

Apache-2.0. Vendored protos retain upstream attribution; see [proto/README.md](proto/README.md) for source and the documented `protoc` name fix.
