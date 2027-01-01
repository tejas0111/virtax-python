"""In-guest state inspection, diffing and state-predicate bisection.

virtax's memory-included points are meant to preserve running processes,
sockets and memory across capture/resume. This module makes that claim *testable*
on a real cluster:

* :func:`inspect_state` uploads the stdlib-only agent in ``guest/state_agent.py``
  and runs it inside a machine to read real ``/proc`` processes, listening
  sockets, memory and sha256 hashes of requested files.
* :func:`compare_states` computes a deterministic diff between two snapshots.
* :func:`state_fidelity` captures a point, forks from it, and reports the diff
  between the original and resumed live state (real evidence, not a simulator).
* :func:`bisect_state` runs checkpointed binary search where the failure
  predicate is evaluated against **inspected guest state** on each warm fork —
  a workflow that needs both memory points and an in-guest observer.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

from .bisect import Action, BisectResult, bisect

AGENT_PATH = "/tmp/virtax_flow_state.py"
GUEST_SERVICE = "virtax-flow"
INSPECT_METHOD = "/virtax.flow.State/Inspect"
_SCHEMA = 1
# Real /proc RSS accounting varies by a few MiB between snapshots of the same
# preserved guest (kernel background threads, page-cache accounting, agent
# startup).  Large deltas still fail; the exact tolerance is reported in JSON.
DEFAULT_MEMORY_TOLERANCE_KB = 4096


def agent_source() -> str:
    """The deployable stdlib agent, packaged as data in the wheel/sdist."""
    return (
        resources.files("virtax_flow")
        .joinpath("_agent/state_agent.py")
        .read_text(encoding="utf-8")
    )


@dataclass(frozen=True)
class StateSnapshot:
    """A deterministic view of live guest state (timestamps deliberately omitted)."""

    schema: int
    hostname: str
    boot_id: str
    processes: tuple[dict[str, Any], ...] = ()
    sockets: tuple[dict[str, Any], ...] = ()
    memory: dict[str, int] = field(default_factory=dict)
    files: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StateSnapshot:
        _validate_observation(data)
        return cls(
            schema=int(data.get("schema", _SCHEMA)),
            hostname=str(data.get("hostname", "")),
            boot_id=str(data.get("boot_id", "")),
            processes=tuple(data.get("processes", ())),
            sockets=tuple(data.get("sockets", ())),
            memory=dict(data.get("memory", {})),
            files=dict(data.get("files", {})),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "hostname": self.hostname,
            "boot_id": self.boot_id,
            "processes": list(self.processes),
            "sockets": list(self.sockets),
            "memory": self.memory,
            "files": self.files,
        }

    @property
    def process_names(self) -> tuple[str, ...]:
        return tuple(sorted(str(p.get("comm", "")) for p in self.processes))

    @property
    def listening_ports(self) -> tuple[int, ...]:
        return tuple(sorted(
            int(s["port"]) for s in self.sockets if str(s.get("state", "LISTEN")) == "LISTEN"
        ))


@dataclass(frozen=True)
class StateDiff:
    """Deterministic differences between two live-state snapshots."""

    processes_added: tuple[str, ...]
    processes_lost: tuple[str, ...]
    sockets_added: tuple[str, ...]
    sockets_lost: tuple[str, ...]
    memory_delta_kb: int
    files_changed: tuple[str, ...]
    hostnames_differ: bool
    boot_ids_differ: bool
    memory_tolerance_kb: int = DEFAULT_MEMORY_TOLERANCE_KB
    kernel_threads_changed: int = 0
    pid_changes: tuple[str, ...] = ()
    evidence_errors: tuple[str, ...] = ()

    @property
    def identical(self) -> bool:
        return (
            not self.evidence_errors
            and not self.processes_added
            and not self.processes_lost
            and not self.pid_changes
            and not self.boot_ids_differ
            and not self.sockets_added
            and not self.sockets_lost
            and not self.files_changed
            and abs(self.memory_delta_kb) <= self.memory_tolerance_kb
        )  # A fork may be assigned a different hostname.

    def to_dict(self) -> dict[str, Any]:
        return {
            "processes_added": list(self.processes_added),
            "processes_lost": list(self.processes_lost),
            "pid_changes": list(self.pid_changes),
            "sockets_added": list(self.sockets_added),
            "sockets_lost": list(self.sockets_lost),
            "memory_delta_kb": self.memory_delta_kb,
            "memory_tolerance_kb": self.memory_tolerance_kb,
            "kernel_threads_changed": self.kernel_threads_changed,
            "files_changed": list(self.files_changed),
            "hostnames_differ": self.hostnames_differ,
            "boot_ids_differ": self.boot_ids_differ,
            "identical": self.identical,
            "evidence_errors": list(self.evidence_errors),
        }


def _validate_observation(data: dict[str, Any], paths: Sequence[str] = ()) -> None:
    """Reject absent observations instead of filling them with equal defaults."""
    if not isinstance(data, dict) or type(data.get("schema")) is not int:
        raise RuntimeError("invalid state evidence: schema")
    if data["schema"] != _SCHEMA:
        raise RuntimeError(f"unsupported state agent schema: {data['schema']}")
    for key in ("hostname", "boot_id"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise RuntimeError(f"invalid state evidence: {key}")
    for key in ("processes", "sockets"):
        entries = data.get(key)
        if not isinstance(entries, (list, tuple)) or not all(
            isinstance(entry, dict) for entry in entries
        ):
            raise RuntimeError(f"invalid state evidence: {key}")
    for process in data["processes"]:
        if not isinstance(process.get("comm"), str) or not process["comm"].strip():
            raise RuntimeError("invalid state evidence: process name")
    memory = data.get("memory")
    if not isinstance(memory, dict) or type(memory.get("rss_kb")) is not int or memory["rss_kb"] < 0:
        raise RuntimeError("invalid state evidence: memory.rss_kb")
    files = data.get("files")
    if not isinstance(files, dict) or not all(
        isinstance(path, str) and isinstance(value, str) and value.strip()
        for path, value in files.items()
    ):
        raise RuntimeError("invalid state evidence: files")
    if any(str(path) not in files for path in paths):
        raise RuntimeError("invalid state evidence: requested file evidence missing")
    for path in paths:
        value = files[str(path)]
        # MISSING is the agent's explicit observation of an absent/unreadable
        # file, not a default for an omitted result. Other errors are not hashes.
        if value != "MISSING" and (
            len(value) != 64 or any(char not in "0123456789abcdef" for char in value)
        ):
            raise RuntimeError("invalid state evidence: requested file hash")


def _socket_key(entry: dict[str, Any]) -> str:
    return f"{entry.get('proto', 'tcp')}:{entry.get('port')}"


def _process_names(snapshot: StateSnapshot, *, kernel: bool) -> Counter[str]:
    """Multiset of comm names for kernel threads or user-space processes.

    Kernel worker threads (``kernel: true``, empty ``/proc/<pid>/cmdline``)
    churn on their own across a snapshot/resume, so they are reported
    separately instead of being mistaken for lost workload daemons.
    """
    return Counter(
        str(p.get("comm", ""))
        for p in snapshot.processes
        if bool(p.get("kernel", False)) == kernel
    )


def _user_pids(snapshot: StateSnapshot) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for process in snapshot.processes:
        if not process.get("kernel"):
            name = str(process.get("comm", ""))
            groups.setdefault(name, []).append(int(process.get("pid") or 0))
    return {name: sorted(pids) for name, pids in groups.items()}


def compare_states(
    before: StateSnapshot,
    after: StateSnapshot,
    *,
    memory_tolerance_kb: int = DEFAULT_MEMORY_TOLERANCE_KB,
) -> StateDiff:
    """Compare process/socket multisets, memory totals and file hashes.

    ``memory_tolerance_kb`` absorbs ordinary ``/proc`` RSS jitter on a real
    kernel (default 4 MiB); set it to 0 for exact equality. Kernel thread
    churn is counted in ``kernel_threads_changed`` and does not fail
    ``identical``.
    """
    evidence_errors: list[str] = []
    for label, snapshot in (("before", before), ("after", after)):
        try:
            _validate_observation(snapshot.to_dict())
            if not snapshot.processes:
                raise RuntimeError("invalid state evidence: empty processes")
        except RuntimeError as error:
            evidence_errors.append(f"{label}: {error}")
    bp, ap = _process_names(before, kernel=False), _process_names(after, kernel=False)
    old, new = _user_pids(before), _user_pids(after)
    kb, ka = _process_names(before, kernel=True), _process_names(after, kernel=True)
    kernel_changed = sum((ka - kb).values()) + sum((kb - ka).values())
    bs, as_ = Counter(_socket_key(s) for s in before.sockets), Counter(
        _socket_key(s) for s in after.sockets
    )
    changed = sorted(
        path for path in set(before.files) | set(after.files)
        if before.files.get(path) != after.files.get(path)
    )
    return StateDiff(
        processes_added=tuple(sorted((ap - bp).elements())),
        processes_lost=tuple(sorted((bp - ap).elements())),
        pid_changes=tuple(
            f"{name}: pid {old[name]} -> {new[name]}"
            for name in sorted(old.keys() & new.keys()) if old[name] != new[name]
        ),
        sockets_added=tuple(sorted((as_ - bs).elements())),
        sockets_lost=tuple(sorted((bs - as_).elements())),
        memory_delta_kb=int(after.memory.get("rss_kb", 0)) - int(before.memory.get("rss_kb", 0)),
        files_changed=tuple(changed),
        hostnames_differ=before.hostname != after.hostname,
        boot_ids_differ=before.boot_id != after.boot_id,
        memory_tolerance_kb=memory_tolerance_kb,
        kernel_threads_changed=kernel_changed,
        evidence_errors=tuple(evidence_errors),
    )


def _guest_service_available(client, machine: str, service: str) -> bool:
    try:
        services = client.guest_service.list()
    except Exception:
        return False
    if not any(item.name == service for item in services):
        return False
    return any(use.service == service for use in client.machine.get(machine).raw.inside.services)


def inspect_state(
    client,
    machine: str,
    paths: Sequence[str] = (),
    *,
    agent_path: str = AGENT_PATH,
    timeout: float | None = None,
    service: str = GUEST_SERVICE,
    transport: str = "auto",
) -> StateSnapshot:
    """Inspect live guest state, preferring the real ``virtax-flow`` guest service.

    With ``transport="auto"`` (the default), if the cluster offers the
    service and the machine has it attached, inspection uses ``Inside/Call``
    (``/virtax.flow.State/Inspect``); otherwise the observer is uploaded with
    ``Fs/Write`` and run with ``Inside/Exec``. ``transport="guest"`` forces the
    guest service, ``transport="exec"`` forces the upload path.
    """
    if transport not in ("auto", "guest", "exec"):
        raise ValueError(f"unknown transport: {transport}")
    if transport == "guest" or (
        transport == "auto" and _guest_service_available(client, machine, service)
    ):
        request = json.dumps({"paths": [str(path) for path in paths]} if paths else {}).encode("utf-8")
        raw = client.machine.call(machine, service, INSPECT_METHOD, request, timeout=timeout)
        data = json.loads(raw.decode("utf-8"))
        _validate_observation(data, paths)
        return StateSnapshot.from_dict(data)
    # Each exec launches a fresh observer. Identify only that PID, never all
    # processes called python3. The persistent guest service needs no exclusion.
    source = f'import os\nprint("observer-pid:", os.getpid())\nexec({agent_source()!r})\n'
    client.machine.fs.write(machine, agent_path, source)
    command = ["python3", agent_path, "inspect"]
    if paths:
        command += ["--paths", *[str(path) for path in paths]]
    answer = client.machine.exec(machine, command, timeout=timeout)
    if not answer.ok:
        raise RuntimeError(f"state inspection failed: {answer.error_text.strip()[:300]}")
    lines = [line.strip() for line in answer.text.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError("state inspection returned no output")
    data = json.loads(lines[-1])
    _validate_observation(data, paths)
    if len(lines) >= 2 and lines[-2].startswith("observer-pid:"):
        observer = int(lines[-2].split(":", 1)[1])
        data["processes"] = [p for p in data["processes"] if p.get("pid") != observer]
        data["memory"]["rss_kb"] = sum(p["rss_kb"] for p in data["processes"])
    return StateSnapshot.from_dict(data)


def state_fidelity(
    client,
    machine: str,
    paths: Sequence[str] = (),
    *,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Measure what a captured point and warm fork preserve of live guest state.

    The fork is stopped and removed, and the point is released, in ``finally``.
    On a real cluster the returned ``diff`` is empirical evidence about virtax's
    memory-included points; on the fake it validates SDK/fake choreography.
    """
    from .bisect import _cleanup, _remove_disk_quietly, _resume
    from .errors import Failure, VirtaxError

    before = inspect_state(client, machine, paths, timeout=timeout)
    point = client.machine.capture(machine, wait=True, timeout=timeout)
    fork = None
    copies: list[str] = []
    machines: list[str] = []
    cleanup_errors: list[str] = []
    report: dict[str, Any] = {}
    try:
        # Resume from the point we just captured (no second capture), copying
        # every point disk as in the documented four-step fork recipe.
        fork = _resume(client, point, f"{point.name}-fork", timeout, copies, machines=machines)
        after = inspect_state(client, fork.id, paths, timeout=timeout)
        report = {
            "before": before.to_dict(),
            "after": after.to_dict(),
            "diff": compare_states(before, after).to_dict(),
        }
    finally:
        # The fork owns no copied disks (disks="none"), so removing it tells
        # us unambiguously whether it is safe to release the shared point and
        # every tracked disk copy.
        fork_id = fork.id if fork is not None else next(iter(machines), None)
        try:
            fork_gone = _cleanup(
                client, fork_id, disks="none", errors=cleanup_errors,
            ) if fork_id is not None else True
        except OSError as error:
            fork_gone = False
            cleanup_errors.append(f"machine {fork_id}: {error}")
        if not fork_gone:
            raise VirtaxError(
                Failure(
                    "conflict",
                    "cleanup-failed",
                    "fork is still present; point and disk copies retained",
                    {"machine": fork_id, "point": point.id, "copies": list(copies),
                     "cleanup_errors": cleanup_errors, "report": report},
                )
            )
        try:
            client.point.remove(point.id)
        except (VirtaxError, OSError) as error:
            if not isinstance(error, VirtaxError) or error.code != "no-such-point":
                cleanup_errors.append(f"point {point.id}: {error}")
        for copy_id in reversed(copies):
            # Best effort per copy with one retry: a transient disk-in-use
            # right after machine removal must not leak the copy or block others.
            for attempt in range(2):
                try:
                    _remove_disk_quietly(client, copy_id)
                    break
                except (VirtaxError, OSError) as error:
                    if attempt == 1:
                        cleanup_errors.append(f"copied disk {copy_id}: {error}")
    report.update(cleanup_errors=cleanup_errors, cleanup_ok=not cleanup_errors)
    return report


def bisect_state(
    client,
    steps: Sequence[Action],
    predicate: Callable[[StateSnapshot], bool],
    *,
    from_: str | Any,
    paths: Sequence[str] = (),
    **kwargs: Any,
) -> BisectResult:
    """Find the first step whose resulting **in-guest state** fails ``predicate``.

    Each probe resumes a checkpointed point and calls :func:`inspect_state` on
    that warm fork, so the predicate sees real processes, sockets, memory and
    file hashes at that point in the workflow rather than an exit code.
    """
    return bisect(
        client,
        steps,
        lambda branch: predicate(inspect_state(client, branch.id, paths)),
        from_=from_,
        **kwargs,
    )
