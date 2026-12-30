# Coexistence with the official `virtax` SDK

`virtax-flow` installs the import name **`virtax_flow`**, so it installs
alongside boxd's official `virtax` Python SDK in the same virtualenv:

```bash
pip install virtax==0.1.27 -e ".[dev]"
python -c "import virtax, virtax_flow; print(virtax.__file__, virtax_flow.__file__)"
```

The vendored source is synced to virtax 0.1.27; the vendored protobuf
descriptors are byte-identical to the official 0.1.27 release (30/30), and
the fake differential against official 0.1.27 shows 0 differences. The live
differential recorded in the 28 Dec evidence bundle was against official
0.1.25 and shows 0 differences as well. An official 0.1.27 SDK can be used
alongside it; do not load two different official proto versions in one
process because their descriptor file names collide in the protobuf pool.

`scripts/differential.py` still runs both SDKs in isolated subprocesses to
keep its comparison strictly independent, and `tests/test_compat.py` installs
both in one process to prove interoperability.

## Running the workflow layer on the official client

`virtax_flow.adapt(official_client)` wraps an official `virtax.Client` in the
small interface the workflows need, so you can keep boxd's client and still
use the point-native workflows:

```python
import virtax                       # official PyPI SDK
from virtax_flow import adapt, bisect, explore, compare, canary, Lineage

with virtax.Client(API, proof=KEY) as official:
    client = adapt(official)

    # Checkpointed binary search for the first bad step of a migration
    result = bisect(client, steps, ["health"], from_=machine_id)

    # Many futures from one running machine, keep the winner
    with explore(client, machine_id, plans) as run:
        winner = run.best()

    # Provenance from Cluster/Events (PointCaptured.of, PointReady.of)
    graph = Lineage.from_client(client)
    print(graph.to_mermaid())
```

`tests/test_compat.py` runs all five workflow families (`bisect`, `explore`,
`race`, `compare`, `canary`) plus `Lineage` on the official `virtax.Client`
against the same fake control plane, with both packages installed side by
side. `OfficialProcess` translates the official SDK's `inside.exec` stream so
`race` can cancel losing branches. Where official SDK methods lack a per-call deadline, `adapt()` enforces
`timeout=` via a daemon worker and raises a typed `unavailable/timed-out`
error; `strict=True` on `disk.ready` / `point.ready` raises the typed
`disk-failed` / `point-failed` error. `cluster.events` supports `resume=True`
(reopen from the last `at` sequence, including on `unavailable`) and `timeout=`
(total wait bounded by a typed `timed-out` error) via a daemon reader thread
on the read-only event stream that closes its `Stream` on exit. Those deadlines are
**client-side only**: the abandoned RPC may still complete on the server, so
treat a timed-out mutation as `outcome-unknown` and do not blindly retry it
(the same rule `virtax_flow.Retry` enforces on the main client).

## Which client should you use?

- **`virtax.Client` (official)** for control-API calls, cluster connection
  management, and official support.
- **`virtax_flow`** for the workflow layer on points, the hermetic fake
  control plane, warm-VM pytest fixtures, conformance/bisect/lineage CLIs,
  and the adapter above.

`virtax_flow.connect()` remains available for standalone use (including the
fake control plane in CI), but it is no longer a replacement you must install
instead of the official SDK.
