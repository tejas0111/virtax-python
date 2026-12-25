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
import logging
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
_LOG = logging.getLogger("virtax_flow.state")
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

    @property
    def identical(self) -> bool:
        return (
            not self.processes_added
            and not self.processes_lost
            and not self.sockets_added
            and not self.sockets_lost
            and not self.files_changed
            and abs(self.memory_delta_kb) <= self.memory_tolerance_kb
        )  # hostname/boot_id changes are reported, expected on a new fork

    def to_dict(self) -> dict[str, Any]:
        return {
            "processes_added": list(self.processes_added),
            "processes_lost": list(self.processes_lost),
            "sockets_added": list(self.sockets_added),
            "sockets_lost": list(self.sockets_lost),
            "memory_delta_kb": self.memory_delta_kb,
            "memory_tolerance_kb": self.memory_tolerance_kb,
            "kernel_threads_changed": self.kernel_threads_changed,
            "files_changed": list(self.files_changed),
            "hostnames_differ": self.hostnames_differ,
            "boot_ids_differ": self.boot_ids_differ,
            "identical": self.identical,
        }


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
    bp, ap = _process_names(before, kernel=False), _process_names(after, kernel=False)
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
        sockets_added=tuple(sorted((as_ - bs).elements())),
        sockets_lost=tuple(sorted((bs - as_).elements())),
        memory_delta_kb=int(after.memory.get("rss_kb", 0)) - int(before.memory.get("rss_kb", 0)),
        files_changed=tuple(changed),
        hostnames_differ=before.hostname != after.hostname,
        boot_ids_differ=before.boot_id != after.boot_id,
        memory_tolerance_kb=memory_tolerance_kb,
        kernel_threads_changed=kernel_changed,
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
        raw = client.machine.call(machine, service, INSPECT_METHOD, request)
        data = json.loads(raw.decode("utf-8"))
        if int(data.get("schema", 0)) != _SCHEMA:
            raise RuntimeError(f"unsupported state agent schema: {data.get('schema')}")
        return StateSnapshot.from_dict(data)
    source = agent_source()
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
    if int(data.get("schema", 0)) != _SCHEMA:
        raise RuntimeError(f"unsupported state agent schema: {data.get('schema')}")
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
    from contextlib import suppress

    from .bisect import _cleanup, _remove_disk_quietly, _resume
    from .errors import Failure, VirtaxError

    before = inspect_state(client, machine, paths, timeout=timeout)
    point = client.machine.capture(machine, wait=True, timeout=timeout)
    fork = None
    copies: list[str] = []
    try:
        # Resume from the point we just captured (no second capture), copying
        # every point disk as in the documented four-step fork recipe.
        fork = _resume(client, point, f"{point.name}-fork", timeout, copies)
        after = inspect_state(client, fork.id, paths, timeout=timeout)
        return {
            "before": before.to_dict(),
            "after": after.to_dict(),
            "diff": compare_states(before, after).to_dict(),
        }
    finally:
        # The fork owns no copied disks (disks="none"), so removing it tells
        # us unambiguously whether it is safe to release the shared point and
        # every tracked disk copy.
        fork_gone = _cleanup(client, fork.id, disks="none") if fork is not None else True
        if not fork_gone:
            raise VirtaxError(
                Failure(
                    "conflict",
                    "cleanup-failed",
                    "fork is still present; point and disk copies retained",
                    {"machine": fork.id} if fork is not None else {},
                )
            )
        with suppress(VirtaxError):
            client.point.remove(point.id)
        for copy_id in reversed(copies):
            # Best effort per copy with one retry: a transient disk-in-use
            # right after machine removal must not leak the copy or block others.
            for attempt in range(2):
                try:
                    _remove_disk_quietly(client, copy_id)
                    break
                except VirtaxError as error:
                    if attempt == 1:
                        _LOG.warning("could not remove copied disk %s: %s", copy_id, error)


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
