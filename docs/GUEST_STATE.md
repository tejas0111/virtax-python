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
  line-delimited JSON server (`--serve`) for `Inside/Call` guest-service
  transport. `guest/state_agent.Dockerfile` packages it as an OCI image.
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
in-guest service: no exit code or file-only check can tell you that a daemon
or a listening socket survived a capture/resume. Hostname and `boot_id`
differences are reported transparently, but excluded from `StateDiff.identical`
because they are host/kernel identity signals that may legitimately change
when a point is resumed, and are not part of the live process/socket/file state
being measured. (The host-level `Hosted.WhoIs` identity is a separate concern
documented in `docs/BISECT.md`.) Process, socket and file differences must be
empty for `identical`; total `rss_kb` is allowed a configurable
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
```

The command boots a `python:3.13-slim` machine, runs `state_fidelity`, removes
the fork, point and base machine, and prints a one-line diff summary.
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

To deploy the agent as a registered virtax guest service instead of uploading
it per machine, build with `guest/` as the Docker context
(`docker build -f guest/state_agent.Dockerfile guest`), push the image to a
registry reachable by the cluster, register it under a guest service name and
call it with `client.machine.call`:

```python
import json
client.machine.call(
    machine, "flow-state", "/inspect",
    json.dumps({"op": "inspect", "paths": ["/etc/app.conf"]}).encode(),
)
```

## Fake vs real

`src/virtax_flow/testing/fake.py` models the agent command against the fake's
file/process/socket dictionaries so the full SDK → `Fs/Write` → `Inside/Exec`
→ JSON → diff → bisect path is exercised hermetically. **Those fake numbers are
not measurements of virtax's memory fidelity.** `state-fidelity.json` produced
by `live.yml` on a real cluster is the empirical measurement; until that
workflow has run, this repository claims the mechanism and its hermetic tests,
not a measured real-cluster fidelity result.
