"""Exercise virtax-flow's guest lifecycle and verify state on a warm fork."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

from ._pb.virtax.cluster import services_pb2 as services
from .bisect import _remove_disk_quietly
from .client import Client
from .errors import VirtaxError
from .models import Disk
from .state import GUEST_SERVICE, INSPECT_METHOD, StateSnapshot

DEFAULT_IMAGE = "python:3.13-slim"
_HOOKS = [services.HOOK_BEFORE_CAPTURE, services.HOOK_AFTER_START_FROM_POINT, services.HOOK_AFTER_WAKE]
_SEED = b"virtax-flow guest-hooks\n"


@dataclass
class GuestHookReport:
    status: str = "failed"
    source: str = ""
    fork: str = ""
    audit: list[dict[str, Any]] = field(default_factory=list)
    configures: list[dict[str, Any]] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    cleanup_errors: list[str] = field(default_factory=list)

    @property
    def moments(self) -> list[str]:
        return [entry["moment"] for entry in self.audit]

    @property
    def cleanup_ok(self) -> bool:
        return not self.cleanup_errors

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "moments": self.moments, "cleanup_ok": self.cleanup_ok}

    def format(self) -> str:
        summary = f"guest-hooks  {self.status}  {', '.join(self.moments)}".rstrip()
        return "\n".join([summary, *self.errors, *(f"cleanup: {e}" for e in self.cleanup_errors)])


def _rpc_timeout(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("guest verification deadline exceeded")
    return min(5.0, remaining)


def _read_hooks(client: Client, machine: str, deadline: float) -> dict[str, Any]:
    while True:
        try:
            raw = client.machine.call(
                machine, GUEST_SERVICE, "/virtax.flow.State/Hooks",
                timeout=_rpc_timeout(deadline),
            )
        except VirtaxError as error:
            if error.code == "timed-out" and time.monotonic() < deadline:
                time.sleep(0.05)
                continue
            raise
        data = json.loads(raw)
        if (
            isinstance(data, dict)
            and data.get("service") == GUEST_SERVICE
            and isinstance(data.get("machine"), str)
            and data["machine"]
        ):
            # A machine started from a point inherits the guest service's memory
            # and its original machine id; the API target is the authoritative id.
            return data
        if time.monotonic() >= deadline:
            raise ValueError(f"{machine}: wrong guest service in Hooks response")
        time.sleep(0.05)


def _wait_for_config(
    client: Client, report: GuestHookReport, config: dict[str, Any], why: str, deadline: float,
    *, history_length: int = 0,
) -> dict[str, Any]:
    deadline = min(deadline, time.monotonic() + (2.0 if deadline == float("inf") else 15.0))
    data = None
    while True:
        try:
            data = _read_hooks(client, report.source, deadline)
        except TimeoutError:
            if data is None:
                raise
            break
        except VirtaxError as error:
            # A final poll can exhaust the deadline. Keep the last observed
            # configuration rather than losing the missing Configure evidence.
            if error.code == "timed-out" and data is not None and time.monotonic() >= deadline:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError(f"{report.source}: guest service {why} call failed: {error}") from error
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
            continue
        delivered = any(c["why"] == why for c in data["configures"][history_length:])
        matches = all(data["config"].get(k) == v for k, v in config.items())
        if delivered and matches:
            break
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        if time.monotonic() >= deadline:
            break
    report.configures = data["configures"]
    if not delivered:
        report.errors.append(f"{report.source}: missing {why} Configure")
    if not matches:
        report.errors.append(f"{report.source}: stale guest config")
    return data


def _check_delta(
    client: Client, report: GuestHookReport, machine: str, expected: list[tuple[str, str]],
    config: dict[str, Any], previous: list[dict[str, Any]], deadline: float,
    *, inherited_previous: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    data = _read_hooks(client, machine, deadline)
    if (
        inherited_previous is not None
        and data["audit"][: len(inherited_previous)] == inherited_previous
    ):
        # A fork inherits the captured point's audit. 0.1.21 also kept the source's
        # machine id; 0.1.25 reports the fork's own id after Configure.
        previous = inherited_previous
    operation = "/".join(op for op, _ in expected)
    if machine == report.fork:
        report.configures.extend(data["configures"])
    if data["config"] != config:
        report.errors.append(f"{machine}: {operation} guest config mismatch")
    current = data["audit"]
    if current[:len(previous)] != previous:
        report.errors.append(f"{machine}: {operation} audit history changed")
    delta = current[len(previous):]
    moments = [entry["moment"] for entry in delta]
    if moments != [moment for _, moment in expected]:
        for op, required in expected:
            if required not in moments:
                report.errors.append(f"{machine}: missing {op} {required}")
        report.errors.append(f"{machine}: unexpected {operation} hooks: {moments}")
    for entry in delta:
        moment = entry["moment"]
        if not isinstance(moment, str):
            raise ValueError(f"{machine}: invalid hook moment")
        report.audit.append(entry)
        if entry.get("ok") is not True:
            report.errors.append(f"{machine}: {moment} failed (returncode={entry.get('returncode')})")
    return current


def _boot_disk(client: Client, image: str, timeout: float | None, *, owned: list[str]) -> Disk:
    disk = client.disk.from_image(image)
    owned.append(disk.id)
    return client.disk.ready(disk.id, timeout=timeout, strict=True)


def verify_guest_hooks(
    client: Client, *, image: str = DEFAULT_IMAGE, paths: Sequence[str] = ("/etc/app.conf",),
    before_capture: Sequence[str] = ("true",), after_start: Sequence[str] = ("true",),
    after_wake: Sequence[str] = ("true",), timeout: float | None = None,
) -> GuestHookReport:
    """Return evidence from Inside/Call and release all owned resources."""
    paths = paths or ("/etc/app.conf",)
    if not image.strip() or any(not p.startswith("/") or "\0" in p for p in paths):
        raise ValueError("provide an image and absolute guest paths")
    report = GuestHookReport()
    deadline = time.monotonic() + timeout if timeout is not None else float("inf")
    point = None
    disks: list[str] = []
    machines = client.machine
    try:
        registration = next((s for s in client.guest_service.list() if s.name == GUEST_SERVICE), None)
        if registration is None:
            report.status = "unavailable"
            return report
        if not set(_HOOKS).issubset(registration.hooks):
            report.errors.append("incomplete virtax-flow hook registration")
            return report
        config: dict[str, Any] = {
            "paths": list(paths), "before_capture": list(before_capture),
            "after_start_from_point": list(after_start), "after_wake": list(after_wake),
        }
        boot = _boot_disk(client, image, timeout, owned=disks)
        source = machines.create(
            boot.id, args=["sleep", "3600"], services=[(GUEST_SERVICE, config)], wait=False,
        )
        report.source = source.id
        try:
            machines.until(source.id, "running", timeout=timeout)
        except VirtaxError as error:
            if error.code == "timed-out" and (waiting := machines.get(source.id).waiting):
                report.errors.append(f"{source.id}: waiting for {waiting}")
                return report
            raise
        # Do not race initial Configure: init could otherwise start directly with the update.
        initial = _wait_for_config(client, report, config, "started", deadline)
        if report.errors:
            return report
        machines.fs.write(source.id, paths[0], _SEED)
        # Make the update distinct even when the user already specified /etc/hostname.
        updated = {**config, "paths": [*paths, "/etc/hostname"]}
        machines.services(source.id, [(GUEST_SERVICE, updated)])
        baseline = _wait_for_config(
            client, report, updated, "config-changed", deadline,
            history_length=len(initial["configures"]),
        )
        if report.errors:
            return report
        effective = baseline["config"]
        point = machines.capture(source.id, wait=True, timeout=timeout)
        audit = _check_delta(
            client, report, source.id, [("explicit capture", "before-capture")], effective, baseline["audit"],
            deadline,
        )
        if "boot" not in point.disks:
            raise ValueError(f"{point.id}: point has no boot disk")
        copies: dict[str, str] = {}
        for name, disk_id in point.disks.items():
            copy = client.disk.copy(disk_id, name=f"{source.name}-{name}")
            disks.append(copy.id)
            client.disk.ready(copy.id, timeout=timeout, strict=True)
            copies[name] = copy.id
        boot_copy = copies.pop("boot")
        fork = machines.create(
            point=point.id, point_disk=boot_copy, point_disks=copies or None,
            name=f"{source.name}-fork", wait=False, timeout=timeout,
        )
        report.fork = fork.id
        machines.until(fork.id, "running", timeout=timeout)
        _check_delta(
            client, report, fork.id, [("fork", "after-start-from-point")], effective, [],
            deadline, inherited_previous=audit,
        )
        snapshot = json.loads(machines.call(
            fork.id, GUEST_SERVICE, INSPECT_METHOD, json.dumps({"paths": list(paths)}).encode(),
            timeout=_rpc_timeout(deadline),
        ))
        if int(snapshot.get("schema", 0)) != 1:
            raise RuntimeError(f"unsupported state agent schema: {snapshot.get('schema')}")
        report.files = StateSnapshot.from_dict(snapshot).files
        if report.files.get(paths[0]) != hashlib.sha256(_SEED).hexdigest():
            report.errors.append(f"{fork.id}: seeded file hash mismatch for {paths[0]}")
        machines.hibernate(source.id)
        machines.until(source.id, "hibernated", timeout=timeout)
        machines.wake(source.id)
        machines.until(source.id, "running", timeout=timeout)
        # A sleeping guest cannot answer Inside/Call. Check the ordered pair on wake.
        _check_delta(
            client, report, source.id, [("hibernation", "before-capture"), ("wake", "after-wake")],
            effective, audit, deadline,
        )
        if not report.errors:
            report.status = "verified"
    except Exception as error:
        report.errors.append(f"{type(error).__name__}: {error}")
    finally:
        for mid in (report.fork, report.source):
            if not mid:
                continue
            try:
                machines.stop(mid)
                machines.until(mid, "stopped", timeout=timeout)
            except Exception as error:
                report.cleanup_errors.append(f"stop {mid}: {error}")
            # Retry fork removal once; it also releases the copied disks.
            is_fork = mid == report.fork
            for _ in range(2 if is_fork else 1):
                try:
                    machines.remove(mid, disks="all" if is_fork else "none")
                    break
                except Exception as error:
                    report.cleanup_errors.append(f"remove {mid}: {error}")
        if point is not None:
            try:
                client.point.remove(point.id)
            except Exception as error:
                report.cleanup_errors.append(f"remove point {point.id}: {error}")
        for disk_id in disks:
            try:
                # Releasing the last point may already have removed its frozen disk.
                _remove_disk_quietly(client, disk_id)
            except Exception as error:
                report.cleanup_errors.append(f"remove disk {disk_id}: {error}")
    return report


def register_simulated_service(cluster) -> None:
    """Bind the core's filesystem operations to Control, never to host paths."""
    from .guest_service import GuestServiceCore

    class SimulatedCore(GuestServiceCore):
        def clone(self, *, keep_history: bool = False) -> GuestServiceCore:
            core = SimulatedCore(self.service)
            if keep_history:
                self._copy_history(core)
            return core

        def _run_command(self, command: str, remaining: float) -> int:
            # Model simple explicit exits for failure tests; never invoke a shell.
            words = command.split()
            if len(words) == 2 and words[0] == "exit" and words[1].isdecimal():
                return int(words[1]) % 256
            return 0

        def _fsync_paths(self, paths: list[str]) -> tuple[list[str], list[str]]:
            files = cluster.files(self.machine)
            return [], [p for p in paths if p.encode() not in files]

        def call(
            self, method: str, payload: bytes, *, max_budget: float | None = None
        ) -> bytes:
            if method != INSPECT_METHOD:
                return super().call(method, payload, max_budget=max_budget)
            paths = json.loads(payload or b"{}").get("paths", self.config["paths"])
            files = cluster.files(self.machine)
            hashes = {p: hashlib.sha256(files[p.encode()]).hexdigest() if p.encode() in files
                      else "MISSING" for p in paths}
            # Synthetic observations, not host /proc evidence. Keep the full
            # agent schema so simulations exercise the same strict validator
            # as real guests without reading the host's processes or memory.
            return json.dumps({
                "schema": 1,
                "hostname": "simulated-guest",
                "boot_id": "simulated-boot",
                "processes": [{
                    "pid": 1, "comm": "sleep", "state": "S", "ppid": 0,
                    "rss_kb": 1024, "kernel": False,
                }],
                "sockets": [],
                "memory": {
                    "mem_total_kb": 65536, "mem_available_kb": 64512, "rss_kb": 1024,
                },
                "files": hashes,
            }).encode()

    cluster.define_guest_service(GUEST_SERVICE, hooks=_HOOKS)
    cluster.register_guest_service(GUEST_SERVICE, SimulatedCore(GUEST_SERVICE))
