# Restore Certification Gate

Fork a captured memory point and check application invariants, health and a
fresh file write before promotion. Failed checks produce explicit reasons.

## Why this matters

Before promoting a restored guest, operators need to check that it:

1. **Passes application invariants** (the right state, not corrupted)
2. **Passes a health probe** (the writer is alive and serving)
3. **Accepts a fresh file write** (test data reads back on the restored fork)

The gate fails closed when an invariant or probe is missing or fails. The
fresh-write check is enabled by default and can be disabled explicitly. A
passing verdict covers the supplied checks, not untested application behavior
or durability across another capture.

## API

```python
from virtax_flow import certify_point, certify_points

# Certify a single point
verdict = certify_point(
    client,
    point_id="pnt_example1",
    service="virtax-flow",
    invariant=lambda client, fork_mid, service, timeout: True,
    probe=lambda client, fork_mid, service, timeout: True,
    fresh_write=True,
)

# Certify many points at once
result = certify_points(
    client,
    point_ids=["pnt_example1", "pnt_example2"],
    service="virtax-flow",
    invariant=my_invariant,
    probe=my_probe,
    fresh_write=True,
)
```

### `certify_point(client, *, point_id, service, timeout, invariant, probe,
fresh_write) → CertifyVerdict`

Certify one restore point. Returns a `CertifyVerdict` with:

- `pass_` — `True` only if **all** checked steps pass
- `reasons` — tuple of strings explaining any failure (fails closed)
- `digests` — machine-readable digests/evidence from passed checks
- `evidence` — human-readable summary of what was checked

### `certify_points(client, *, point_ids, service, timeout, invariant,
probe, fresh_write) → CertifyResult`

Certify many points in one run.  Returns a `CertifyResult` with:

- `cut_id` — overall cut identifier
- `verdicts` — tuple of `CertifyVerdict`, one per point
- `seconds` — elapsed wall-clock time
- `cleanup_ok` — `True` only if all fork/disk cleanup succeeded without affecting caller source points

## Check steps (in order, fails closed)

| Step | Description | On failure |
|---|---|---|
| **Fork** | Fork the captured point to create a restored machine | Point not certified |
| **Invariant** | Run `invariant(client, fork_mid, service, timeout)` | `reasons += ("invariant_failed", ...)` |
| **Probe** | Run `probe(client, fork_mid, service, timeout)` | `reasons += ("probe_failed", ...)` |
| **Fresh write** | Write test data, read it back, compute digest | `reasons += ("fresh_write_failed", ...)` |

Cleanup runs in a `finally` block once a fork has been created. It removes the
temporary fork and its disks, not the caller's source point. Check
`CertifyResult.cleanup_ok` separately from the per-point verdicts.

## CLI

```bash
python -m virtax_flow certify pnt_example1 pnt_example2 --service virtax-flow \
    --timeout 30
```

- `--service` — guest service name (default: `virtax-flow`)
- `--timeout` — RPC timeout in seconds (default: `30.0`)
- `--no-fresh-write` — skip the fresh-write verification step

Replace these illustrative `pnt_...` IDs with actual captured point IDs from
your cluster. The command above uses the default fresh-write check.

Outputs per-point `PASS/FAIL` status, reasons, and digests. The Python API accepts
application-specific invariant and probe callbacks; see the
[CLI reference](CLI_REFERENCE.md) for command options.

The current CLI does not supply those callbacks, so its checks fail closed
with `invariant_failed`, including in simulation. Use the Python API for
application-specific certification.

## Hermetic testing

Tests use the in-process fake control plane (`virtax_flow.testing.Control`),
so no KVM, no root, no external cluster is needed.  Every verdict is derived
from exercised RPC calls against the fake; no external proof is claimed.

## Failure mode (fail closed)

- No invariant provided → `invariant_failed` (invariant not provided)
- Invariant returns `False` → `invariant_failed`
- Invariant returns `None` or `0` → `invariant_failed` (fails closed; only `True` passes)
- Probe returns `False` → `probe_failed`
- Probe returns `None` or `0` → `probe_failed` (fails closed; only `True` passes)
- Fresh-write read-back mismatch → `fresh_write_failed` (digests may include `"error"` key)
- Any exception during checks → recorded as a reason, verdict = `FAIL`

## Example

```python
def my_invariant(client, fork_mid, service, timeout):
    # The restored guest must have epoch >= 1
    epoch = int(client.machine.fs.read_text(fork_mid, "/epoch"))
    return epoch >= 1

def my_probe(client, fork_mid, service, timeout):
    # The writer process must be alive
    pid = int(client.machine.fs.read_text(fork_mid, "/run/fleet.pid"))
    return pid > 0

verdict = certify_point(
    client,
    point_id="pnt_example1",
    service="virtax-flow",
    invariant=my_invariant,
    probe=my_probe,
    fresh_write=True,
)
if verdict.pass_:
    print("Point passed the supplied checks.")
else:
    print(f"Point not certified: {', '.join(verdict.reasons)}")
```
