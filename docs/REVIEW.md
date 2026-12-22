# For the judges: a short path through this entry

Judging is on the technology: what an entry does with virtax, how hard the
problem is, and how well it is built. This page says where those three are,
in the order I would look.

## 1. What it is, in one paragraph

`virtax-python` is a Python client for the virtax control API - every service
group, sync and async - plus the two things that make it more than a port: a
**protocol-faithful fake control plane** you can run in CI with no KVM, and a
**speculative execution engine** that forks one running machine into many
futures and keeps the winner. On top of that, a warm-VM pytest kit: one golden
machine per session, a fork per test.

## 2. Run it (one minute, no cluster)

```bash
pip install -e ".[dev]"
python examples/demo.py        # the SDK tour
python examples/speculate.py   # three futures, one winner
./scripts/check.sh             # every gate
```

## 3. The three things worth reading

| What | Where | Why it is the hard part |
| - | - | - |
| Waits that follow events | `src/virtax/client.py` (`until`, `watch`), `src/virtax/_events.py` | The stream must open before the call, must resume from the last event when it ends, and a gRPC iterator cannot be abandoned on a deadline (a follower thread does it; the async client starts the read early and rechecks after a silent spell) |
| Typed failures | `src/virtax/errors.py` | A gRPC code is only a class; the `Any` in `grpc-status-details-bin` is the exact failure, with fields |
| The fake | `src/virtax/testing/fake.py` | It runs the real generated servicers on a real socket, with an event log, scheduled phases, called-off operations, permanent failures, files, and the API's own error messages |

Then `src/virtax/speculate.py` (the engine) and `docs/API_COVERAGE.md` (what
each namespace covers, and what is honestly not covered).

## 4. How the claims are checked

Every sentence in the README that a judge might doubt points at a test:
[the claim-to-test map](../README.md#every-claim-has-a-test). The suite is
hermetic: it never needs a server, root or KVM.

## 5. What is not claimed

- No run on a real virtax cluster is claimed: this build environment has no
  `/dev/kvm`. `docs/RUNNING_ON_A_CLUSTER.md` is the ten-minute path to do it.
- The site is published at <https://tejas0111.github.io/virtax-python/>; it is
  static, so the local copy in `site/` is the same.
- The fake models the API's behaviour, not a cluster's performance.

## 6. What is new

Everything in the repository was written during the hackathon; the virtax
protos are vendored third-party files (with three documented name fixes).
