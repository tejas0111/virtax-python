# Rollback Horizon: is the old reader still correct after each forward step?

> **Run scope:** this page describes the earlier **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). The latest **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`) has updated numbers (see [README](../README.md)).

A green migration plus a working code rollback can still lose data: the new
binary writes a format the old one silently ignores. `python -m virtax_flow horizon`
scans every forward boundary on warm forks and reports exactly where rollback
compatibility breaks — and where (or whether) it returns.

## SQLite rollback horizon: which acknowledged order disappears?

On real virtax build `8c7846ee18fee6db`, eight memory points produced eight warm forks in 112.9 seconds. Each fork answered through the original Python service's Unix socket and returned the same connection-local SQLite TEMP marker as its parent. The runner compares both readers against receipts captured before the fork. The guest models customer acknowledgments with a separate fsynced log written after SQLite commits.

| Boundary | Acknowledged | Forward | Old reader | Old reader with dual-write |
|---|---|---|---|---|
| 0 · init | order-41 | pass | pass | pass |
| 1 · expand | order-41 | pass | pass | pass |
| 2 · write-v2 | order-41, order-42 | pass | **missing order-42** | pass |
| 3 · backfill-v1 | order-41, order-42 | pass | pass | pass |

Checking only the final state would miss the unsafe downgrade. Installing an `AFTER INSERT` trigger at expansion mirrors new orders into v1 in the same transaction. Both readers then pass at every boundary. `consistent` means the proof reproduced the expected failure and verified its repair. Cleanup reported no errors.

With `VIRTAX_API` and `VIRTAX_API_KEY` set, run from the repository root:

```sh
python scripts/live_rollback_orders.py --scenario examples/horizon-sqlite.json --json horizon-sqlite.json
```

[Recorded SQLite evidence](../evidence/cluster-2026-12-26/horizon-sqlite.json) · [Runner tests](../tests/test_rollback_orders.py).

The historical 87 s proof film was a product-release motion reconstruction of real cluster evidence from the 26 Dec 2026 virtax 0.1.21/rules-10 run; its numbers are 26 Dec data, not the later 28 Dec 0.1.25/rules-13 results. The old export is no longer shipped. Its [transcript](demo/winning-proof/transcript.txt), [captions SRT](demo/winning-proof/captions.srt) / [VTT](demo/winning-proof/captions.vtt) and [production notes](demo/winning-proof/REPORT.md) remain. The historical 158 s terminal replay is also no longer shipped; its [transcript](demo/real-cluster-proof-transcript.txt) retains the labelled failed-downgrade and repair sequence. For current playable media, see the [live-run recording](demo/live-fleet-0125/REPORT.md). For the separate three-guest order test and crash drills, see [Fleet Cut](FLEET_CUT.md).

From the repository root, `python scripts/verify_evidence.py` checks the saved bundle (24 JSON files). See [verification scope](../evidence/README.md).

## Demo on the fake control plane

```text
$ python -m virtax_flow horizon examples/horizon-rollback.json --simulate
virtax horizon (rollback compatibility)
  result   rollback-window
    0  baseline       new=pass    old=pass     all 0 acknowledged ids visible; /db/v1/order-41 exists
    1  expand         new=pass    old=pass     all 0 acknowledged ids visible; /db/v1/order-41 exists
    2  write-v2       new=pass    old=fail     missing 1/1: order-42; /db/v1/order-41 exists
    3  backfill-v1    new=pass    old=pass     all 1 acknowledged ids visible; /db/v1/order-41 exists
  window   guaranteed through boundary 1; rollback breaks at 2
  islands  compatibility returns at [3]
```

The scenario (exit code 1 because a rollback failure is found) uses only
SDK-native Fs actions and checks: forward steps write a v2 record and append
its id to `/ack/ids`; the old reader only looks in `/db/v1`, so it loses the
acknowledged id until the `backfill-v1` step copies it back. The new-reader
control passes at every boundary, so the mismatch is real and not a broken
probe.

Against a real cluster omit `--simulate` and pass `--api` or set
`VIRTAX_API` / `VIRTAX_API_KEY`.

## Python API

```python
from virtax_flow.horizon import rollback_horizon

client.machine.fs.write(machine.id, "/db/v1/order-41", "ok")
client.machine.fs.write(machine.id, "/ack/ids", "")
report = rollback_horizon(
    client,
    steps=[
        {"id": "expand", "do": [{"write": ["/schema", "v2"]}]},
        {"id": "write-v2", "do": [
            {"write": ["/db/v2/order-42", "ok"]},
            {"append": ["/ack/ids", "order-42\n"]},
        ]},
        {"id": "backfill-v1", "do": [
            {"copy": ["/db/v2/order-42", "/db/v1/order-42"]},
        ]},
    ],
    new_reader={"all": [
        {"lines_present": {"list": "/ack/ids", "in": ["/db/v1", "/db/v2"]}},
        {"fs_exists": "/db/v1/order-41"},
    ]},
    old_reader={"all": [
        {"lines_present": {"list": "/ack/ids", "in": "/db/v1"}},
        {"fs_exists": "/db/v1/order-41"},
    ]},
    from_=machine.id,
    downgrade=[{"write": ["/schema", "v1"]}],
)
print(report.status)                     # rollback-window
print(report.guaranteed_prefix)          # 1
print(report.first_rollback_failure)     # 2
print(report.recovery_boundary)          # 3
```

At each boundary (0 = baseline, then after every completed step) the engine
forks two disposable children from a boundary point:

- **control**: run `new_reader`; if this fails, attribution is inconclusive;
- **rollback**: apply each applied step's `undo` actions in reverse, then the
  global `downgrade` actions, then run `old_reader`.

Horizon reads each `old_reader` `lines_present` ledger at baseline and before
and after each forward step. Acknowledged IDs accumulate monotonically per
ledger. At each boundary, Horizon combines all IDs seen so far with that check’s
explicit `expected` IDs and checks them after `undo` and `downgrade`. Clearing,
rewriting, or removing a ledger cannot erase earlier evidence. If a ledger has
never been observed and the check has no explicit `expected` list, the result
is `inconclusive` (exit `3`). Seed an empty ledger when there are no acknowledged
IDs yet. The new reader still checks the current boundary’s state.

Forward steps are `{"id", "do": [action...], "undo": [action...]}` where
actions are shared with [Schedule Explorer](SCHEDULES.md): `cmd`, `copy`, `append`, `write`,
`increment`, `seq`. Invariants: `cmd`, `equals`, `fs_exists`, `contains`,
`all`, `any`, `lines_present`.

## Report and exit codes

- `status`: `safe` (all boundaries pass both), `rollback-window` (an old
  reader failure with possibly a later passing island), `rollback-failure`
  (a downgrade/undo action failed), `forward-failure` (a forward step failed),
  or `inconclusive` (the control failed or reader evidence was unavailable).
- `guaranteed_prefix`: highest boundary index with every boundary 0..k passing
  both checks.
- `first_rollback_failure`, `recovery_boundary`, `passing_islands`: rollback
  can break and return, so every boundary is scanned — never binary searched.
- CLI exit codes: `0` safe, `1` rollback failure found, `2` invalid input or
  target, `3` forward failure/inconclusive, `4` cleanup failure.

The scan leaves the seed machine unchanged. It attempts to release the runner,
both children per boundary, every copied disk, every boundary point and the
owned root point. Cleanup failures are reported with CLI exit 4.

## Live proof

Both `.github/workflows/live.yml` and `scripts/prove-live.sh` run the rollback
scenario against the cluster and require exit 1. They validate `horizon.json`:
`status="rollback-window"`, `first_rollback_failure=2`, `recovery_boundary=3`,
`cleanup_ok=true` and `backend.simulated=false`. The [recorded file-based run](../evidence/cluster-2026-12-26/horizon.json) met these criteria. The SQLite experiment above runs separately.

## Limits

- The file-based demo does not verify [guest service](GUEST_SERVICE.md) hooks.
- Readers and invariants are only as strong as the checks you supply; the tool
  tests declared acknowledged records, not arbitrary application semantics.
- Large step counts multiply forks (two children per boundary); each boundary
  is checked before advancing, so at most one boundary point is live at once.
