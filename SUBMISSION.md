# virtax-flow

**Restore cooperating services to one consistent cut.**

Built by Tejas ([@tejas0111](https://github.com/tejas0111)).

- **Repository:** https://github.com/tejas0111/virtax-python
- **Try the recorded Proof Lab:** https://tejas0111.github.io/virtax-python/proof-lab.html
- **Execution video — actual 1:49 screen recording:** https://tejas0111.github.io/virtax-python/assets/live-fleet-0125.mp4
- **Introduction — 68-second walkthrough:** https://tejas0111.github.io/virtax-python/assets/launch-film.mp4
- **Website:** https://tejas0111.github.io/virtax-python/

## Judge route · separate proof legs, not one continuous execution

1. **Saved evidence:** [trace `run-00000278`](https://tejas0111.github.io/virtax-python/proof-lab.html#trace): acknowledged in the spaced control's `independent.window_ack_ids`, absent from every `independent.recovered.rows` tier after repair to 276 each.
2. **Saved evidence:** [run the concurrent verifier](#reproduce): all 41,984 pre-cut acknowledgments retained; 64 fresh writes accepted. Protection ends at admission closing, not cut return. [Offline rehashed negative control](docs/VERIFICATION.md#why-hashes-are-not-enough).
3. **Separate saved evidence:** [28 Dec recovery card](docs/FLEET_CUT.md#recover-after-a-coordinator-crash): three kill stages, explicit operator invocation, repeat recovery and owned cleanup.
4. **Actual recording:** use the **1:49 execution video** above (separate 29 Dec run); the 68-second reconstruction is supplementary. Local demos are simulations.

[Canonical run/version/media and claim provenance](docs/VERIFICATION.md#run-version-and-claim-provenance).

## The problem

An operator restores web, cache and database from separate checkpoints. Each VM
can start successfully while its ledger disagrees with the others. Restoring
bytes is not enough: the services need to agree on which orders happened.

## What was built

Fleet Cut closes application admission, drains active writes and captures every
participating virtax machine behind one barrier. A durable journal records cut
ownership and point IDs so an interrupted coordinator can recover without
releasing someone else's cut or deleting unrelated points.

The repository includes a typed sync/async Python client, guest service,
`AdmissionFence` reference adapter, CLI, fake gRPC control plane, warm-fork pytest
fixtures and offline evidence verifier. The [integration recipe](docs/INTEGRATION.md)
walks through registration, application fencing, cut/recovery, restore and cleanup.

## Why virtax is essential

Fleet Cut uses guest Quiesce/Resume calls and virtax memory points:
`Machine/Capture` → `Point/Ready` → `Disk/Copy` → `Machine/Create`.
Waits follow `Cluster/Events`. Unlike rebuilding from ledger files, a memory fork
can continue stopped processes and sockets. In separate 28 Dec checks, restored
forks accepted order **208 → 209** over TCP with equal ledgers, and one restored
fork continued the **same established TCP connection, 171 → 183**, while the
original served through 251. [Fork proof](evidence/cluster-2026-12-28-0125/fork-continue-live.json)
· [Session proof](evidence/cluster-2026-12-28-0125/session-continue-live.json).

## Engineering proof

**30 Dec concurrent SQLite workload:** eight clients, three WAL databases on two
data guests and a separate client guest. Fleet Cut restored **42,112 equal rows
per tier**, retaining all **41,984 pre-cut acknowledgments** plus 128 window
acknowledgments. Fresh servers on the restored files accepted **64 more orders,
zero errors**, leaving **42,176 equal rows per tier**. This is one single-worker
virtax **0.1.25 / rules 13** experiment with 0.1.27-synced client source.
[Report](docs/demo/concurrent-2026-12-30/REPORT.md) · [Workload/methodology](docs/CONCURRENT_SQLITE.md).

**31 Dec latest-tested release check:** virtax **0.1.27 / rules 15**, build
`c4473dc9b62ba4b2`; conformance **13/13**, Fleet Cut consistent and three recovery
drills recovered. The separate loopback transaction took **55.052 s**:
64 pre-orders → **66 restored rows** per tier → fresh-stack order 67 accepted.
The eight-client workload was **not rerun** on this release.
[Four-report bundle](evidence/cluster-2026-12-31-0127/README).

**Crash recovery:** three 28 Dec live SIGKILL drills interrupted the coordinator
after first Quiesce, first journaled point and first Resume; each recovered and
replayed successfully. [Protocol and results](docs/FLEET_CUT.md#recover-after-a-coordinator-crash).

**Compatibility and tests:** 30/30 descriptors agree with official virtax 0.1.27;
27/27 fake-plane dual-SDK semantic checks agree. Recorded
[CI run 53183457792](https://github.com/tejas0111/virtax-python/actions/runs/53183457792)
collected 1,714 tests and passed all jobs, including packaging. Version-specific
skips and full counts are in the [README](README.md#tests).

Latest tested server: virtax 0.1.27 / rules 15. Newer upstream releases through
0.1.30 / rules 16 include security, restore and SDK changes and are unvalidated here;
capacity rules 16 fails closed. Historical evidence is not deployment advice.
See [upgrade notes](docs/UPGRADE_NOTES.md).

## Reproduce

From the repository root, Python 3.10+; the evidence commands need no install or cluster:

```sh
python3 -B scripts/verify_evidence.py --concurrent --explain
# PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-31-0127
# PASS: 4 JSON files passed, build c4473dc9b62ba4b2
```

To rehearse locally, with a **fake control plane**:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 examples/fleet_cut.py
python3 examples/transaction_fence.py
python3 examples/transaction_fleet.py
```

[Full reproduction guide](docs/REPRODUCE_ALL.md) · [Verification index](docs/VERIFICATION.md)
· [Architecture](docs/ARCHITECTURE.md) · [Evidence coverage](evidence/README.md).

## Video scope

The **1:49 actual recording** shows a separate **29 Dec 0.1.25 / rules 13** live
Fleet Cut run: 5,446 pre-cut acknowledgments, 5,456 equal restored rows and fresh
order 5,457. It skips a labeled boot wait and speeds up terminal footage; it is
not the 30 Dec concurrent run. [Recording provenance](docs/demo/live-fleet-0125/REPORT.md)
· [Transcript](docs/demo/live-fleet-0125/transcript.txt).

The **68-second walkthrough** is a motion reconstruction of recorded evidence,
**not live telemetry**. [Sources and disclosure](docs/demo/launch-film/REPORT.md)
· [Captions](site/assets/launch-film.vtt). Use the actual recording to see cluster
execution; use the walkthrough to understand the result.

## Honest boundaries

- The application must enforce admission and drain every writer. Hook execution
  alone is not proof of transaction consistency. Orders acknowledged before
  admission closes are the protected prefix; **post-Resume writes are outside
  the captured cut** and can roll back.
- All live results use one real worker. Multi-worker placement/failover is tested
  in-process, not on real hardware. The capacity model reserves nothing.
- Independent restored guests can run before inspection while Fleet Cut forks
  inherit a fence. Observed divergence, including the
  [paired benchmark](docs/FLEET_CUT.md#paired-live-benchmark), does not isolate
  capture-time corruption or establish superiority. Symmetric read-only
  inspection before application execution remains a follow-up.
- Replaying the restored db log repaired derived tiers in the SQLite experiment,
  but four acknowledged window orders absent from db remained unrecovered.
- The verifier checks operator-captured files and semantic agreement, not external
  attestation. Local examples use fake point bookkeeping; the TCP example runs
  real host services but restores ledger bytes, not VM memory or sockets.

## Credits and license

All virtax-flow-specific code, tests, docs, site, films and evidence in this repository were created by Tejas during the hackathon. The upstream virtax platform, official SDK and proto definitions are prior work used as dependencies; individual fork/rollback workflows have prior art.

Built by Tejas ([@tejas0111](https://github.com/tejas0111)). Built on
[boxd-sh/virtax](https://github.com/boxd-sh/virtax); upstream protos and official
SDK are credited in [proto/README.md](proto/README.md). Apache-2.0; see [LICENSE](LICENSE).
This public summary is submission material, not confirmation of registration,
eligibility or a completed hand-in.
