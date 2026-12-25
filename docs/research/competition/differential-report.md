# Differential conformance against the official Python SDK

The strongest local check on our fake's protocol fidelity is an independent
implementation of the same API: `virtax` 0.1.19 from PyPI, published by boxd.

`scripts/differential.py` starts our fake control plane, then runs the same 17
semantic checks twice in isolated processes - once through this checkout's
`virtax`, once through the official SDK's `virtax` - against the *same* fake.

Run it:

```bash
python scripts/differential.py                # downloads virtax==0.1.19 if needed
python scripts/differential.py --official /path/to/extracted/official/virtax
```

Observed on 2026-12-24 with official `virtax` 0.1.19 (both SDKs on Python 3.13):

| Check | Ours | Official |
| - | - | - |
| `cluster.version().build` | `virtax-fake` | `virtax-fake` |
| `cluster.nodes` members / leader | 3 / `ctl-0` | 3 / `ctl-0` |
| `machine.exec(["hostname"])` | `diff` | `diff` |
| `fs.write` / `fs.read` | `hello\n` | `hello\n` |
| `machine.capture` -> `point.ready` | ready, boot disk present | ready, boot disk present |
| `image.point` -> `machine.create` from point | running, file carried over | running, file carried over |
| `machine.until("running")` | `running` | `running` |
| events emitted by the scenario | 11 | 11 |
| missing machine / disk failures | `NoSuchMachine` / `NoSuchDisk` | `NoSuchMachine` / `NoSuchDisk` |
| `network.get` | `diff-extra` | `diff-extra` |
| `disk.grow` | 2147483648 | 2147483648 |
| `port.point` to a new inner port | 8081 | 8081 |
| `secret.get` | `K` | `K` |

27/27 agree (build, nodes, leader, events, disk create/grow/ready,
machine create/get/phase, exec hostname/exit code, file write/read,
point capture/ready/of/labels, fork file/phase, until, hibernate/wake,
port allocate/point targets, secret store, typed failure code and fields).
Finding this required fixing a real interop defect in the fake:
the official SDK waits for **initial metadata on a bidi stream before sending
more input**, so streaming handlers now call `context.send_initial_metadata(())`
when they start, not only when they emit their first response. That property is
protected by `tests/test_fake_fidelity.py::test_streaming_handlers_announce_their_start`.

## What this does and does not prove

- It is an independent-oracle check of our **fake's** wire and semantic
  behaviour against the sponsor's own Python SDK. It is much stronger than
  self-consistency between our client and our fake.
- It does **not** prove that the fake matches a real virtax cluster, and it is
  not a real-cluster run. The real proof still comes from `python -m virtax_flow
  conformance` and `python -m virtax_flow benchmark` on a KVM/virtax server.
