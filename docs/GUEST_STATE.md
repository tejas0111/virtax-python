# Guest state fidelity: measuring what a virtax memory point actually preserves

## The claim and why it is different

Most entries that use memory-included points assume capture/resume preserves
live process, socket and memory state, then demonstrate an exit-code predicate
on a shell command. This entry adds a **deployable in-guest observer** that
measures that claim directly on a real cluster:

- `guest/state_agent.py` — a stdlib-only Python agent that reads real
  `/proc/<pid>/stat` and `/proc/<pid>/status` (processes, RSS),
  `/proc/net/{tcp,tcp6}` (listening TCP sockets; UDP has no LISTEN state), `/proc/meminfo`
  (memory) and sha256 hashes of requested files. It also runs as a
  standalone line-delimited JSON server (`--serve`). `guest/state_agent.Dockerfile`
  packages this observer; it does not implement the gRPC guest protocol.
- `src/virtax_flow/state.py` — SDK facade: `inspect_state(client, machine,
  paths)` prefers the real `virtax-flow` guest service over `Inside/Call`
  (`docs/GUEST_SERVICE.md`) and falls back to uploading the agent via
  `Fs/Write` + `Inside/Exec` when the cluster does not offer that service;
  `compare_states(before, after)` produces a deterministic `StateDiff`;
  `state_fidelity(client, machine, paths)` captures a point, forks from it,
  inspects both machines and reports the exact diff; `bisect_state(...)` runs
  checkpointed binary search where the failure predicate is evaluated against
  **inspected live guest state** on each warm fork.

This is a workflow that needs both virtax's memory-included points and an
in-guest observer: no exit code or file-only check can tell you that a daemon
or a listening socket survived a capture/resume. A memory point resumes the
guest kernel and PID namespace. `StateDiff.identical` therefore requires the
same `boot_id` and the same user-space processes, including each `(comm, pid)`
pair and its multiplicity. A restarted worker with the same name but a new PID
appears in `pid_changes`. Missing PIDs count as zero. The exec observer excludes
its own short-lived PID and RSS. A fork may receive a new hostname, so
`hostnames_differ` is informational. Host-level `Hosted.WhoIs` identity is
documented separately in `docs/BISECT.md`.

Listening socket and requested file hash differences must also be empty.
Total `rss_kb` is allowed a configurable
`memory_tolerance_kb` (default 4096 kB, reported in the JSON) so ordinary
`/proc` accounting jitter on a real kernel does not produce a false negative.
Pass `compare_states(..., memory_tolerance_kb=0)` for exact equality. Kernel
worker threads (marked `kernel: true` by the agent from an empty
`/proc/<pid>/cmdline`) are counted in `kernel_threads_changed` and excluded
from the user-space process diff: a real QEMU `savevm`/`loadvm` experiment
(`docs/QEMU_TCG_EVIDENCE.md`) showed user daemons, TCP sockets and file hashes
restored exactly while `kworker/*` names churned on resume.

## Usage

```bash
# On a real cluster (VIRTAX_API / VIRTAX_API_KEY from `vx`):
python -m virtax_flow state-fidelity --json state-fidelity.json
python -m virtax_flow state-fidelity --paths /etc/app.conf --json state-fidelity.json
python -m virtax_flow state-fidelity --workload server --json state-fidelity.json
```

The command boots a `python:3.13-slim` machine, runs `state_fidelity`, removes
the fork, point and base machine, and prints a one-line diff summary.
`IDENTICAL` exits 0 and `DIFF` exits 1. Cleanup failure takes precedence and
exits 4. The CLI writes `before`, `after`, `diff`, `backend` (`build` and
`simulated`), `cleanup_ok` and `cleanup_errors` to `state-fidelity.json`.
The live proof requires an identical result, a non-simulated build other than
`virtax-fake`, and successful cleanup. **Verified on a real virtax 0.1.21 cluster**
(`evidence/cluster-2026-12-26/state-fidelity.json`: `identical=true`, cleanup ok).
`--workload server` uploads and starts a small Python TCP listener on port
18123 plus a seeded `/var/lib/virtax-flow-fidelity/state` file before capture;
the live proof uses it and requires the LISTEN socket and state file in the
fork snapshot. Follow-up real result in `state-fidelity-server.json`:
`identical=true`, 2 user processes with unchanged PIDs, 1 LISTEN socket,
unchanged file hash, 0 KiB RSS delta, cleanup ok. A later proof run will carry
the server workload in the canonical `state-fidelity.json`.
`.github/workflows/live.yml` runs it and uploads `state-fidelity.json` alongside
`conformance.json`, `benchmark.json`, `differential.json`, `bisect.json` and
`lineage.json`.

From Python:

```python
from virtax_flow.state import inspect_state, state_fidelity, bisect_state

snap = inspect_state(client, machine.id, paths=["/etc/app.conf"])
report = state_fidelity(client, machine.id, paths=["/etc/app.conf"])
result = bisect_state(
    client, steps, lambda s: "worker" in s.process_names,
    from_=machine.id, paths=["/etc/app.conf"],
)
```

For gRPC deployment, build `guest/virtax-flow-guest.Dockerfile`, register
`virtax-flow` in `cluster.toml` and enable it on the machine as described in
the [guest service guide](GUEST_SERVICE.md). To require this transport:

```python
snap = inspect_state(client, machine.id, paths=["/etc/app.conf"], transport="guest")
```

## Fake vs real

`src/virtax_flow/testing/fake.py` models the agent command against the fake's
file/process/socket dictionaries so the full SDK → `Fs/Write` → `Inside/Exec`
→ JSON → diff → bisect path is exercised hermetically. **Those fake numbers are
not measurements of virtax's memory fidelity.** The recorded [idle run](../evidence/cluster-2026-12-26/state-fidelity.json)
and [server run](../evidence/cluster-2026-12-26/state-fidelity-server.json)
measure the listed observations on real forks. A listening socket does not
establish session continuity. The [SQLite migration](HORIZON.md) separately
checked a connection-local TEMP marker inherited by each warm fork.

In that experiment eight points yielded eight forks; dual-writing kept `order-42` visible to both readers at all four boundaries. The [Fleet Cut benchmark](FLEET_CUT.md#paired-live-benchmark) separately checked progress after Resume for all 30 restored writers. In [three SIGKILL drills](FLEET_CUT.md#recover-after-a-coordinator-crash), both original writers advanced after recovery and replay.

From the repository root, `python scripts/verify_evidence.py` checks the saved bundle (22 JSON files). See [verification scope](../evidence/README.md#verify-offline).
