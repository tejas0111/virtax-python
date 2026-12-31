# Integration Guide: Fleet Cut for SQLite / Python Services

**When to use Fleet Cut vs independent checkpoints**

| Situation | Use | Risk |
|---|---|---|
| Stateful restore where every pre-cut order must survive | **Fleet Cut** (barrier + fence + drain) | Requires every write path to obey the application fence and drain before capture |
| Disposable/dev snapshots where losing in-flight orders is acceptable | Independent points | In the 28 Dec run, 43/43 capture-window acks were missing from the earliest tier ([details](FLEET_CUT.md)) |
| Diagnostic baseline to expose torn restarts | Independent, staggered | In a separate run, 1,337 orders were missing ([details](FLEET_CUT.md)) |
| Ledger check without resuming live sockets | Fresh stack from ledger bytes | The torn stack rejected the next order ([details](FLEET_CUT.md)) |
| Continue stopped live processes / established TCP sessions after a cut | Restored forks + guest-service Resume | Separate checks accepted order 209 on all three forks and continued an established TCP session ([details](FLEET_CUT.md)) |

---

## Minimal pattern: admission gate + active-request drain + fence hooks

**Key interfaces:**

- `AdmissionFence.quiesce(cut, drained_seq, participants=..., deadline=..., flush=...)` — `src/virtax_flow/fence.py:533`
- `AdmissionFence.resume(cut, participants=..., tokens=..., seqs=..., state_dirs=...)` — `src/virtax_flow/fence.py:829`
- `TierState.enter()` — returns `False` if `FENCE.exists()`; refuses with `busy` — `guest/concurrent_orders.py:115`
- `TierState.leave()` — decrements active; writes `DRAINED` when `active==0` and `FENCE.exists()` — `guest/concurrent_orders.py:127`
- `fleet_cut(client, machines, require_quiesce_commands=True)` — `src/virtax_flow/fleet.py:295`
- `VIRTAX_CUT` env var — passed to quiesce/resume commands as `VIRTAX_CUT` — `FENCE_ADAPTER.md:93`

### Step‑by‑step pattern

1. **Admission gate** — every order flow calls `admit()` / `TierState.enter()`. If `FENCE.exists()`, `admit()` returns `allowed=False, response="busy"` (concurrent_orders.py:120‑122).
2. **Active‑request drain** — on each request finish, call `leave()`. A monitor thread watches `active==0 && FENCE.exists()` and writes `DRAINED` marker — `guest/concurrent_orders.py:131‑133`.
3. **Quiesce hook** — configure the guest service's `quiesce` commands to close admission and drain active requests, using the `fence.py quiesce` CLI or an in-process `AdmissionFence`. The concurrent SQLite workload also waits for a busy refusal before stopping its request loop; a quiet application needs a drain condition suited to its traffic.
4. **`fleet_cut(...)` call** — SDK coordinates quiesce on all participants, then `capture(wait=False)`, then `point.ready(strict=True)`. Default `require_quiesce_commands=True` aborts if any guest has zero command counts.
5. **Resume** — `fleet_cut(...)` resumes the original guests after point readiness. Hooks using `AdmissionFence.resume()` must supply agreed tokens and sequences. Calling `fleet_cut(...)` again starts another cut; it does not resume a previous one.

**Illustrative coordinator call:** configure the application admission gate,
drain and guest-service quiesce/resume hooks first. This snippet does not
implement those hooks or verify the restored data.

```python
from virtax_flow import connect
from virtax_flow.fleet import fleet_cut

# Replace these machine IDs with your configured participants.
with connect() as client:
    report = fleet_cut(
        client,
        ["mch_web", "mch_db", "mch_cache"],
        timeout=60,
        journal="/var/lib/orders/cut.json",      # persistent journal
        require_quiesce_commands=True,          # fail-closed default
    )
    print(report.format())   # consistent / prepare-failed / capture-failed
    if report.status == "consistent":
        # Each participant has its own point under the same cut ID.
        for mid in report.machines:
            point = report.points.get(mid, "-")
            print(f"  {mid} captured point: {point}")
```

---

## Crash recovery journal usage and fail-closed defaults

- **`require_quiesce_commands=True`** (default): `fleet_cut` aborts before capture if any guest reports zero quiesce command counts. Use `--checkpoint-only` or `require_quiesce_commands=False` for protocol‑only cuts that skip the drain check.
- **Coordinator journal**: `--journal PATH` records participants, acknowledgments and returned point IDs in a locked version-1 JSON file with atomic writes. It supports `fleet-cut --recover`; see [coordinator recovery](FLEET_CUT.md#recover-after-a-coordinator-crash).
- **Fence state**: the separate `FenceStore` persists fenced/open status, token, sequence and participants with atomic writes and `fsync`. Malformed or unreadable state **fails closed** and refuses admission — `fence.py:322–331`.
- **`recover_fleet_cut(client, journal_path, cleanup_points=False)`** — reconciles original guests and checks only point IDs in the trusted journal. The CLI maps results to exit 0 = `recovered`; 1 = `recovery-incomplete`; 2 = invalid input; 4 = point-cleanup errors — `fleet.py:541`.
- **`--cleanup-points`**: discards recorded points; reruns recovery even if a guest is unreachable. Already‑removed IDs are safe to retry — `fleet.py:531‑538`.
- **Coordinator crash (SIGKILL)** drills recovered in < 1.5 s; journal records participants, acknowledgements, returned point IDs and removals — `FLEET_CUT.md:239‑259`.

---

## Guarantee boundaries

| Boundary | Limit |
|---|---|
| Protocol vs application correctness | `consistent` alone does not establish application invariants |
| External durability | The fence cannot prove that all external state is durable |
| Single-worker evidence | Multi-worker placement and failover remain untested on real hardware |
| Command execution vs drain | `quiesce_commands_executed=true` does not prove the drain completed |
| Participant agreement | Resume requires matching membership, tokens and sequences |

---

## References and commands

| Artifact | Path |
|---|---|
| Fleet Cut design | `docs/FLEET_CUT.md` |
| Fence adapter + invariants | `docs/FENCE_ADAPTER.md` |
| Concurrent SQLite workload | `docs/CONCURRENT_SQLITE.md` |
| Guest service hooks + Quiesce/Resume | `src/virtax_flow/guest_service.py` |
| `TierState.enter / leave` fence check | `guest/concurrent_orders.py:115‑133` |
| `fleet_cut()` API | `src/virtax_flow/fleet.py:295` |
| `AdmissionFence.quiesce / resume` | `src/virtax_flow/fence.py:533,829` |
| Live fleet benchmark script | `scripts/live_fleet_benchmark.py` |
| Paired live benchmark | `scripts/live_fleet_benchmark.py --trials 10 --json fleet-paired-benchmark.json` |
| Fence workload demo | `scripts/fence_workload_demo.py` |
| Try it locally | `python examples/fleet_cut.py` |
| CLI checkpoint‑only | `python -m virtax_flow fleet-cut --simulate --json /tmp/fc.json` |
| Verify evidence (concurrent) | `python3 -B scripts/verify_evidence.py --concurrent --explain` |
| Recovery drill | `python scripts/live_fleet_recovery.py --json fleet-recovery-live.json` |
| Verify bundle | `python scripts/verify_evidence.py` (from repo root) |

---

See the [fence adapter](FENCE_ADAPTER.md), [architecture](ARCHITECTURE.md),
[certification gate](CERTIFY.md) and [CLI reference](CLI_REFERENCE.md).
