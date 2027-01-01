# Integrate a service with Fleet Cut

Fleet Cut is not a transparent backup agent. Your application must stop
admitting writes, drain in-flight work and flush durable state before Quiesce
succeeds. This guide uses existing examples; it does not imply your app is
already wired to a fence.

## Adoption boundary at each step

This is an API/manual integration path, not a one-command isolated-stack manager.
The [Fence adapter](FENCE_ADAPTER.md) is a reference protocol, not automatic
writer interception. The runnable local rehearsal below establishes only its
labelled fake/local behavior.

| Step | Responsibility / evidence level | Existing source or fixture |
| --- | --- | --- |
| Register guest | **Manual live setup:** build/register image, attach hooks to every VM. Local example only simulates registration. | [Guest registration](GUEST_SERVICE.md#install-on-a-cluster), [fake demo](../examples/fleet_cut.py) |
| Wire every writer | **Application API integration:** share the running gate, durably drain before replying; bypassing writers are not controlled. | [AdmissionFence reference](FENCE_ADAPTER.md), [local fence demo](../examples/transaction_fence.py) |
| Journaled cut | **Live API after setup:** `fleet_cut(..., journal=...)`; protocol success still needs application invariants. | [Cut source](../src/virtax_flow/fleet.py), [lost-reply fixture](../tests/test_fleet_cut.py) `test_prepare_lost_reply_resumes_attempted_only` |
| Recover interrupted cut | **Explicit operator/API invocation**, not automatic failover. Keep unresolved journals; wrong owners remain unresolved. | [Recovery fixtures](../tests/test_fleet_recovery.py) `test_partial_prepare`, `test_guest_failure`, `test_failed_cleanup_retry` |
| Construct restore topology | **Manual isolation:** choose fork networks/routes and external-side-effect restrictions before starting/routing restored workloads. | [Inspected live-fork driver](../scripts/live_fork_continue.py); no fork-only/deny-egress default established |
| Reconcile inherited fence | **Manual/API:** inspect Hooks on restored IDs; Resume only the matching owner, not another cut. | [Restoring fenced points](FLEET_CUT.md#restoring-fenced-points), [fork driver](../scripts/live_fork_continue.py) |
| Prove next durable write | **Application-specific validation:** preserved acknowledged IDs/payloads, then a new durable order across tiers. Local TCP demo restarts from bytes, not VM memory. | [Local TCP demo](../examples/transaction_fleet.py), [saved process-fork evidence](../evidence/cluster-2026-12-28-0125/fork-continue-live.json) |
| Remove only owned resources | **Caller cleanup:** preserve source/unrelated points; inspect cleanup errors and retry unresolved removals. | [Owned rollback fixture](../tests/test_fleet_cut.py) `test_strict_failure_only_rolls_back_owned_points`; [recovery fixtures](../tests/test_fleet_recovery.py) `test_failed_cleanup_retry`, `test_recovery_certifies_removed_point_on_second_pass` |

## 1. Register the guest service and application gate

Build and push `guest/virtax-flow-guest.Dockerfile` to your registry. Register
the image under `[[cluster.guest_services]]`, named `virtax-flow`, with hooks
`before-capture`, `after-start-from-point` and `after-wake`. Exact launcher,
image ABI requirements and registration TOML: [Guest service](GUEST_SERVICE.md#install-on-a-cluster).
Attach it through `services=[("virtax-flow", config)]` when creating each
machine. Registration alone does not attach it.

Put **every writer** behind an application-owned `AdmissionFence`. The
[runnable reference](../examples/transaction_fence.py) uses these APIs:

<!-- test: fence -->
```python
from virtax_flow.fence import AdmissionFence

fence = AdmissionFence(participants=["web", "db", "cache"])
with fence.operation():
    pass  # Replace with the transaction and durable commit, before replying.
```

The guest-service `quiesce` command must reach this **same running gate** through
your application's admin transport, close admission, drain and flush before
reporting success. `fence.quiesce(cut=..., drained_seq=..., timeout=...)` performs
the reference transition; resume requires participant token/sequence agreement.
See [Fence adapter](FENCE_ADAPTER.md) for durable state, flush callbacks and
protocol. Return `busy` for refused work; collect real peer state before Resume.

**A separate fence CLI does not change a server's in-memory gate.** The existing
TCP workload instead uses an application-checked file gate and shell drain
commands; it does not use `AdmissionFence`. These are two integration choices,
not interchangeable pieces of an already-wired application.

## 2. Rehearse cut, failed dependency, recovery, restore and cleanup

This copyable recipe needs no cluster. Registration, points and ledger restore
use the **fake plane**; TCP services and drain commands are real host processes.
It exercises the reference fence separately, then the integrated file-gated
order service. Run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
# Register guest/hooks, run Fleet Cut, restore points, clean up (fake plane).
python3 examples/fleet_cut.py
# AdmissionFence: drain, busy refusal, failed agreement, reopen.
python3 examples/transaction_fence.py
# Lost reply: release attempted guests, no points, retry succeeds.
# Interrupted prepare: reconcile owners, release, repeat recovery idempotently.
pytest -q -p no:cacheprovider \
  tests/test_fleet_cut.py::test_prepare_lost_reply_resumes_attempted_only \
  tests/test_fleet_recovery.py::test_partial_prepare
# Integrated TCP workload: fence, cut, restore ledgers, restart, next write.
python3 examples/transaction_fleet.py
# Each demo cleans its owned resources before returning.
```

Observed local output (TCP order counts can vary with scheduling):

```text
independent captures: web=1,db=2,cache=3 (inconsistent)
fleet cut protocol: web=3,db=3,cache=3 (points ready), resumed -> web=4,db=4,cache=4
admission while fenced: allowed=False response=busy
mismatched resume: ok=False error=participant token/sequence mismatch
resume: ok=True agreed=3
transaction fence demo: OK
2 passed
fleet restored stack: next order 10 accepted on all three tiers
```

The TCP demo also reported `equal=True pre_cut_preserved=True`. Restore starts
fresh processes from copied ledger bytes, not resumed VM memory.

## 3. Apply the lifecycle on a real cluster

After registration, set `VIRTAX_API` and `VIRTAX_API_KEY` in your shell, never
source control. These existing drivers create their own workloads and clean up.
They are **live-cluster commands**, not simulations, and take several minutes:

```sh
python3 -m virtax_flow doctor
python3 scripts/live_transaction_fleet.py --api "$VIRTAX_API" --json transaction-fleet.json
python3 scripts/live_fleet_recovery.py --json fleet-recovery-live.json
python3 scripts/live_fork_continue.py --api "$VIRTAX_API" --json fork-continue-live.json
```

Inspect JSON, not just process exit: require `status=consistent` for transaction
and fork checks, successful recovery drills, `cleanup_ok=true` and no cleanup
errors. An unavailable guest service is not a successful integration. The fork
driver checks inherited ownership/stopped processes, resumes through the guest
service and submits the next order. Keep restored forks isolated from production.

For your configured machine IDs, use `fleet_cut(client, machines,
journal="cut.json")` and, after interruption, `recover_fleet_cut(client,
"cut.json")` from `virtax_flow.fleet`. Check `report.status`,
`report.points_ready` and application invariants before using `report.points`.
`client.machine.create(point_id, wait=True)` restores a fork; the
[fork driver](../scripts/live_fork_continue.py) shows ownership checks, network
setup and the `/virtax.flow.State/Resume` payload.

**Isolation is not supplied by that example.** The inspected
`scripts/live_fork_continue.py` creates a workload network shared by its source
workload and uses the restore path; it does not establish fork-only network or
deny-egress defaults. Build and validate your own isolated restore topology,
credentials, routing and external-side-effect policy before using production
state. A recommendation to isolate is not a packet-level isolation test.

Clean owned forks with `machine.stop`, `machine.until(..., "stopped")`, then
`machine.remove(..., disks="all")`; remove owned points with `point.remove`
and owned networks with `network.remove`. Preserve unresolved journals until
recovery succeeds. [Recovery semantics](FLEET_CUT.md#recover-after-a-coordinator-crash).

**Boundary:** orders acknowledged before admission closes are the protected
prefix. Post-Resume writes are outside the captured cut. A completed RPC
protocol does not certify a new application's transactional behavior.
