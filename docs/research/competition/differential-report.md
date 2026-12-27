# Differential conformance against the official Python SDK

The strongest local check on our fake's protocol fidelity is an independent
implementation of the same API: `virtax` 0.1.23 from PyPI, published by boxd
(re-run on 27 Dec 2026; 0.1.21 and 0.1.19 had also passed 27/27).

`scripts/differential.py` starts our fake control plane, then runs the same **27
semantic checks** twice in isolated processes - once through this checkout's
`virtax_flow`, once through the official `virtax` - against the *same* fake.

Run it:

```bash
python scripts/differential.py                # downloads virtax==0.1.23 if needed
python scripts/differential.py --official /path/to/extracted/official/virtax
```

Observed with official `virtax` 0.1.23 (both SDKs on Python 3.13): **27/27 agree**.

| Check | Ours | Official |
| - | - | - |
| `cluster.version().build` | `virtax-fake` | `virtax-fake` |
| `cluster.nodes` members / leader | 3 / `ctl-0` | 3 / `ctl-0` |
| `cluster.events` count | 14 | 14 |
| `machine.exec(["hostname"])` | `diff` | `diff` |
| `machine.exec(["sh", "-c", "exit 7"])` | 7 | 7 |
| `machine.get` phase | `running` | `running` |
| `fs.write` / `fs.read` | `hello\n` | `hello\n` |
| `machine.capture` -> `point.ready` | True | True |
| `point.disks` boot / `point.of` / `point.labels` | True / True / `v` | True / True / `v` |
| `image.point` -> `machine.create` from point | `running`, file carried over | `running`, file carried over |
| `machine.until("running")` | `running` | `running` |
| `machine.hibernate` -> `until` -> `wake` | `hibernated` / `running` | `hibernated` / `running` |
| `network.get` | `diff-extra` | `diff-extra` |
| `disk.create.ready` / `disk.grow` | True / 2147483648 | True / 2147483648 |
| `port.allocate.to` / `port.point` inner port | True / 8081 | True / 8081 |
| `secret.get` | `K` | `K` |
| missing machine / disk codes and failure fields | `NoSuchMachine` / `NoSuchDisk` / `mch_…` | `NoSuchMachine` / `NoSuchDisk` / `mch_…` |

Note: `exec_exit` checks **exit-code propagation** across both SDKs: the fake's
shell implements `exit N`, so both SDKs must carry `Exited.code = 7` through the
bidi `Inside/Exec` stream and return `ExecResult.code == 7`.

Finding this required fixing a real interop defect in the fake: the official SDK
waits for **initial metadata on a bidi stream before sending** its first `Exec`
request (`tests/test_fake_fidelity.py::test_streaming_handlers_announce_their_initial_metadata`).
Our fake now calls `context.send_initial_metadata(())` in every streaming
handler, and both SDKs agree.

## What this does and does not prove

- It **does** prove wire/semantic self-consistency between this checkout's
  client and boxd's official client on 27 observations, and it caught a real
  interoperability bug.
- It does **not** prove that the fake matches a real virtax cluster, and it is
  not a real-cluster run. The real proof still comes from `python -m virtax_flow
  conformance` and `python -m virtax_flow benchmark` on a KVM/virtax server or
  `.github/workflows/live.yml`.
