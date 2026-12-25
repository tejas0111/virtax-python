"""Run `virtax_flow` workflows on the official `virtax` SDK client.

`virtax_flow` installs under its own import name, so it can be installed
alongside boxd's official `virtax` Python SDK in the same environment.
``adapt(client)`` wraps an official ``virtax.Client`` in the small interface
the workflow layer needs, so every workflow can drive the sponsor's client
directly instead of a parallel one:

    import virtax                       # official PyPI SDK
    from virtax_flow import adapt, bisect

    with virtax.Client(API, proof=KEY) as official:
        result = bisect(
            adapt(official), steps, ["health"], from_=machine_id
        )

The adapter implements only the operations the workflows call; for full
control-API access, keep using the official client directly. Where official
methods lack a per-call `timeout`, `_with_deadline` enforces it in a worker
thread and raises `unavailable/timed-out` instead of hanging; `strict=True`
on readiness raises typed `disk-failed`/`point-failed`, and `cluster.events`
supports `resume=` and `timeout=` via a daemon reader thread. `inside.exec` forwards `timeout`
as a `timedelta`. `adapt()` wraps the official synchronous ``Client``; for
async workflows use ``virtax_flow.aconnect()``.
"""

from __future__ import annotations

import dataclasses
import logging
import queue
import re
import threading
import time
from contextlib import suppress
from datetime import timedelta
from typing import Any

from . import models
from ._pb.virtax.control import inside_pb2
from .errors import Failure, VirtaxError

_LOG = logging.getLogger("virtax_flow.compat")


def _with_deadline(call, timeout: float | None, label: str):
    """Enforce a workflow deadline on an official SDK call that lacks one.

    A daemon worker runs the call; a deadline returns immediately with a typed
    `unavailable/timed-out` error, without waiting for the RPC to finish or
    blocking interpreter shutdown (no ThreadPoolExecutor.join on exit).

    This is a **client-side** deadline only: the abandoned RPC may still
    complete on the server, so treat a timed-out mutation as `outcome-unknown`
    and never blindly retry a non-idempotent call (the same rule the main
    client's `Retry` enforces).
    """
    if timeout is None:
        return call()
    results: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

    def worker() -> None:
        try:
            results.put((True, call()))
        except BaseException as error:  # propagate any error on the caller's thread
            results.put((False, error))

    threading.Thread(target=worker, daemon=True).start()
    try:
        ok, value = results.get(timeout=timeout)
    except queue.Empty:
        raise VirtaxError(
            Failure("unavailable", "timed-out", f"{label} did not finish within {timeout}s")
        ) from None
    if not ok:
        raise value
    return value


def _name(value: Any) -> str:
    if isinstance(value, str):
        return value
    return str(getattr(value, "name", value)).lower().replace("phase_", "")


def _machine(placed: Any) -> models.Machine:
    m = getattr(placed, "machine", placed)
    shape = getattr(m, "shape", None)
    return models.Machine(
        id=str(m.id),
        name=str(getattr(m, "name", "")),
        phase=_name(getattr(m, "phase", "running")),
        wanted=_name(getattr(m, "wanted", "running")),
        on=str(m.on) if getattr(m, "on", None) else None,
        cpus=int(getattr(shape, "cpus", 1)),
        memory=int(getattr(shape, "memory", 0)),
        kind=str(getattr(shape, "kind", "oci")),
    )


def _point(point: Any) -> models.Point:
    disks: dict[str, str] = {}
    for entry in getattr(point, "disks", ()) or ():
        if dataclasses.is_dataclass(entry) and not isinstance(entry, type):
            item: Any = entry
            disks[str(item.name)] = str(item.disk)
        elif isinstance(entry, dict):
            disks[str(entry["name"])] = str(entry["disk"])
    return models.Point(
        id=str(point.id),
        of=str(getattr(point, "of", "")),
        name=str(getattr(point, "name", "")),
        ready=bool(getattr(point, "ready", False)),
        disks=disks,
        failed=getattr(point, "failed", None),
    )


def _disk(disk: Any) -> models.Disk:
    return models.Disk(
        id=str(disk.id),
        name=str(getattr(disk, "name", "") or ""),
        size=int(getattr(disk, "size", 0)),
        ready=bool(getattr(disk, "ready", False)),
        frozen=bool(getattr(disk, "frozen", False)),
        waiting=getattr(disk, "waiting", None),
        failed=getattr(disk, "failed", None),
        architecture=getattr(disk, "architecture", None),
    )


def _entry(entry: Any) -> Any:
    """Keep the official SDK's entry shape; workflows read `.path`/`.type`/`.size`."""
    return entry


class _ImageNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def oci(self, image: str, **kwargs: Any) -> models.Disk:
        timeout = kwargs.get("timeout")
        allowed = {k: v for k, v in kwargs.items()
                   if k in ("credentials", "architecture", "name", "labels", "tags")}
        start = _with_deadline(
            lambda: self.adapter._official.image.oci(image, **allowed),
            timeout, "image.oci",
        )
        return models.Disk(id=str(start.disk), name=image, size=0, ready=True, frozen=False)

    def point(self, point: Any, **kwargs: Any) -> models.Disk:
        allowed = {k: v for k, v in kwargs.items() if k == "disk"}
        start = self.adapter._official.image.point(point, **allowed)
        return models.Disk(id=str(start.disk), name="boot", size=0, ready=True, frozen=False)


class _DiskNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def copy(self, disk: str, *, name: str | None = None) -> models.Disk:
        return _disk(self.adapter._official.disk.copy(disk, name=name, wait=True))

    def ready(self, disk: str, *, timeout: float | None = None, strict: bool = False) -> models.Disk:
        answer = _disk(_with_deadline(
            lambda: self.adapter._official.disk.ready(disk), timeout, "disk.ready"
        ))
        if strict and answer.failed:
            raise VirtaxError(
                Failure("conflict", "disk-failed", str(answer.failed), {"disk": answer.id})
            )
        return answer

    def remove(self, disk: str) -> Any:
        return self.adapter._official.disk.remove(disk)


class _PointNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def ready(self, point: str, *, timeout: float | None = None, strict: bool = False) -> models.Point:
        answer = _point(_with_deadline(
            lambda: self.adapter._official.point.ready(point), timeout, "point.ready"
        ))
        if strict and answer.failed:
            raise VirtaxError(
                Failure("conflict", "point-failed", str(answer.failed), {"point": answer.id})
            )
        return answer

    def remove(self, point: str) -> Any:
        return self.adapter._official.point.remove(point)


class _PortNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def get(self, port: str) -> models.PublicPort:
        given = self.adapter._official.port.get(port)
        target = getattr(given, "to", None)
        return models.PublicPort(
            id=str(given.id),
            address=str(getattr(given, "address", "")),
            port=int(getattr(given, "port", 0)),
            protocol=str(getattr(given, "protocol", "tcp")),
            to=str(target.machine) if target else None,
            net=str(target.net) if target else None,
            inside=int(target.port) if target else None,
            from_=(),
            name=str(getattr(given, "name", "")),
        )

    def allocate(self, range: str, protocol: str, *, to=None, **kwargs) -> models.PublicPort:
        import virtax

        target = virtax.Target(machine=to[0], net=to[1], port=to[2]) if to else None
        given = self.adapter._official.port.allocate(range, protocol, to=target, **kwargs)
        return self.get(str(given.id))

    def point(self, port: str, *, to=None) -> models.PublicPort:
        import virtax

        target = virtax.Target(machine=to[0], net=to[1], port=to[2]) if to else None
        self.adapter._official.port.point(port, to=target)
        return self.get(port)


class OfficialProcess:
    """A cancellable command for `race`, backed by the official `inside.exec`.

    The official SDK's `Command` is a synchronous iterator over `Output`,
    `Errors` and `Exited`/`Signalled` messages. A daemon thread pumps those
    into a queue translated to our `Written` protobufs so `speculate.race`
    can cancel losing branches exactly as it does on `virtax_flow.connect()`.
    """

    def __init__(self, command: Any) -> None:
        self._command = command
        self._queue: queue.Queue[inside_pb2.Written | None] = queue.Queue()
        self._cancelled = threading.Event()
        self._error: Exception | None = None

        def pump() -> None:
            import virtax

            try:
                for part in command:
                    written = inside_pb2.Written()
                    if isinstance(part, virtax.Output):
                        written.output = part.bytes
                    elif isinstance(part, virtax.Errors):
                        written.errors = part.bytes
                    elif isinstance(part, virtax.Exited):
                        written.exited.code = part.code
                    elif isinstance(part, virtax.Signalled):
                        written.exited.signal = str(part.signal)
                    else:
                        continue  # Taken or another non-output marker
                    self._queue.put(written)
            except Exception as error:
                if not self._cancelled.is_set():
                    self._error = error
            finally:
                self._queue.put(None)

        threading.Thread(target=pump, daemon=True).start()

    def cancel(self) -> None:
        self._cancelled.set()
        with suppress(Exception):
            self._command.close()
        self._queue.put(None)

    def end(self) -> None:
        if self._cancelled.is_set():
            return
        with suppress(Exception):
            self._command.end()

    def read(self):
        while True:
            item = self._queue.get()
            if item is None:
                if self._error is not None and not self._cancelled.is_set():
                    raise self._error
                return
            yield item


class _MachineNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def _devices(self, devices):
        """Accept official NetDevice/BlockDevice or our protobuf Device views."""
        if not devices:
            return None
        import virtax

        made = []
        for device in devices:
            if isinstance(device, (virtax.NetDevice, virtax.BlockDevice)):
                made.append(device)
            elif hasattr(device, "net") and device.net:
                made.append(virtax.NetDevice(name=device.net.name, network=device.net.network))
            elif hasattr(device, "block") and device.block:
                made.append(virtax.BlockDevice(
                    name=device.block.name, disk=device.block.disk,
                    mount_at=getattr(device.block, "mount_at", None) or None,
                ))
        return made or None

    def create(
        self,
        from_: str | None = None,
        *,
        point: str | None = None,
        point_disk: str | None = None,
        point_disks: dict[str, str] | None = None,
        name: str | None = None,
        devices=None,
        wait: bool = True,
        timeout: float | None = None,
        **kwargs: Any,
    ) -> models.Machine:
        import virtax

        start: Any
        if point is not None:
            disk = point_disk or self.adapter.point.ready(point).disks["boot"]
            start = virtax.FromPoint(point=point, disk=disk)
        elif from_ is not None:
            start = virtax.FromOci(disk=from_)
        else:
            raise ValueError("give from_ or point=")
        supported = {
            key: value for key, value in kwargs.items()
            if key in ("args", "command", "env", "cpus", "memory", "labels", "tags")
        }
        all_devices = list(self._devices(devices) or ())
        for disk_name, disk_id in (point_disks or {}).items():
            all_devices.append(virtax.BlockDevice(name=disk_name, disk=disk_id))
        placed = _with_deadline(
            lambda: self.adapter._official.machine.create(
                start, name=name, devices=all_devices or None, wait=wait, **supported
            ),
            timeout, "machine.create",
        )
        return _machine(placed)

    def get(self, machine: str) -> models.Machine:
        return _machine(self.adapter._official.machine.get(machine))

    def until(self, machine: str, phase: str, *, timeout: float | None = None) -> models.Machine:
        return _machine(_with_deadline(
            lambda: self.adapter._official.machine.until(machine, phase),
            timeout, "machine.until",
        ))

    def capture(
        self,
        machine: str,
        *,
        name: str | None = None,
        labels: dict[str, str] | None = None,
        tags=None,
        wait: bool = False,
        timeout: float | None = None,
    ) -> models.Point:
        return _point(_with_deadline(
            lambda: self.adapter._official.machine.capture(
                machine, name=name, labels=labels, tags=tags, wait=wait
            ),
            timeout, "machine.capture",
        ))

    def exec(self, machine: str, command, *, timeout: float | None = None) -> models.ExecResult:
        import virtax

        limit = timedelta(seconds=timeout) if timeout is not None else None
        output, errors = bytearray(), bytearray()
        code: int | None = None
        signal: str | None = None
        with self.adapter._official.inside.exec(machine, command, timeout=limit) as cmd:
            cmd.end()
            for part in cmd:
                if isinstance(part, virtax.Output):
                    output += part.bytes
                elif isinstance(part, virtax.Errors):
                    errors += part.bytes
                elif isinstance(part, virtax.Exited):
                    code = getattr(part, "code", None)
                    signal = getattr(part, "signal", None)
        return models.ExecResult(bytes(output), bytes(errors), code, signal)

    def spawn(self, machine: str, command, *, timeout: float | None = None) -> OfficialProcess:
        limit = timedelta(seconds=timeout) if timeout is not None else None
        return OfficialProcess(
            self.adapter._official.inside.exec(machine, command, timeout=limit)
        )

    def stop(self, machine: str, **kwargs: Any) -> Any:
        return self.adapter._official.machine.stop(machine, **kwargs)

    def remove(self, machine: str, *, disks: str | None = None) -> Any:
        return self.adapter._official.machine.remove(
            machine, disks="all" if disks == "all" else ("boot" if disks == "boot" else None)
        )

    def fork_many(self, machine: str, count: int = 3, *, name=None, devices=None,
                  wait: bool = True, timeout: float | None = None,
                  keep_point: bool = False,
                  point_out: list[str] | None = None) -> list[models.Machine]:
        """The documented four-step fork recipe on an official client."""
        if count < 1:
            raise ValueError("count is at least 1")
        source = self.get(machine)
        label = name or source.name or source.id
        point = self.capture(source.id, name=f"branches of {label}", wait=True, timeout=timeout)
        if "boot" not in point.disks:
            raise ValueError("the point has no boot disk")
        made: list[models.Machine] = []
        copies: list[str] = []
        try:
            for index in range(count):
                extra: dict[str, str] = {}
                boot_copy = ""
                for disk_name, disk_id in point.disks.items():
                    copy = self.adapter.disk.copy(disk_id, name=f"{label}-{index}-{disk_name}")
                    copies.append(copy.id)
                    ready = self.adapter.disk.ready(copy.id, timeout=timeout)
                    if disk_name == "boot":
                        boot_copy = ready.id
                    else:
                        extra[disk_name] = ready.id
                placed = self.create(
                    point=point.id, point_disk=boot_copy, point_disks=extra,
                    devices=devices, name=f"{label}-{index}", wait=wait, timeout=timeout,
                )
                made.append(placed)
        except BaseException:
            for one in made:
                self._cleanup(one.id)
            for copy_id in copies:
                self.adapter.disk.remove(copy_id)
            self.adapter.point.remove(point.id)
            raise
        if point_out is not None:
            point_out.append(point.id)
        if not keep_point:
            self.adapter.point.remove(point.id)
        return made

    def _cleanup(self, machine_id: str) -> None:
        import contextlib
        with contextlib.suppress(Exception):
            self.stop(machine_id)
        with contextlib.suppress(Exception):
            self.until(machine_id, "stopped")
        with contextlib.suppress(Exception):
            self.remove(machine_id, disks="all")

    def branches(self, machine: str, count: int = 3, *, name=None, devices=None,
                 timeout: float | None = None, keep: set[str] | None = None):
        from contextlib import contextmanager

        @contextmanager
        def manager():
            held: list[str] = []
            made = self.fork_many(
                machine, count, name=name, devices=devices, wait=True, timeout=timeout,
                keep_point=True, point_out=held,
            )
            branch_set = models.Branches(made)
            branch_set.points = [str(point_id) for point_id in held]
            try:
                yield branch_set
            finally:
                for one in made:
                    if keep and one.id in keep:
                        continue
                    self._cleanup(one.id)
                # Release the point only when every branch is gone: a real
                # cluster may share the point's memory pages with a kept winner.
                if not keep:
                    for point_id in reversed(held):
                        with suppress(Exception):
                            self.adapter.point.remove(point_id)
        return manager()

    def fork(self, machine: str, *, name=None, devices=None, wait: bool = True,
             timeout: float | None = None, keep_point: bool = False,
             point_out: list[str] | None = None) -> models.Machine:
        return self.fork_many(
            machine, count=1, name=name, devices=devices, wait=wait, timeout=timeout,
            keep_point=keep_point, point_out=point_out,
        )[0]

    @property
    def fs(self) -> _FsNamespace:
        return _FsNamespace(self.adapter)


class _FsNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def list(self, machine: str, path: str):
        from ._pb.virtax.control import fs_pb2

        types = {
            "file": fs_pb2.ENTRY_TYPE_FILE,
            "directory": fs_pb2.ENTRY_TYPE_DIRECTORY,
            "symlink": fs_pb2.ENTRY_TYPE_SYMLINK,
        }
        for entry in self.adapter._official.fs.list(machine, path):
            out = fs_pb2.Entry(
                path=entry.path,
                type=types.get(_name(getattr(entry, "type", "file")), fs_pb2.ENTRY_TYPE_FILE),
                size=int(getattr(entry, "size", 0)),
                mode=int(getattr(entry, "mode", 0)),
            )
            if getattr(entry, "symlink", None):
                out.symlink = entry.symlink
            yield out

    def read(self, machine: str, path: str):
        import virtax

        for part in self.adapter._official.fs.read(machine, path):
            if isinstance(part, virtax.Chunk):
                yield part.bytes


class _ClusterNamespace:
    def __init__(self, adapter: OfficialAdapter) -> None:
        self.adapter = adapter

    def events(self, *, after: int | None = None, follow: bool | None = False,
               resume: bool = False, timeout: float | None = None):
        """Yield `{"kind", "data"}` records compatible with `Lineage`.

        The official `cluster.events` accepts only `after` and `follow`.
        `resume=True` reopens the stream from the last observed `at` sequence
        when it reaches the end or fails with `unavailable` (leader change),
        with a short backoff between reopens; `timeout=` bounds the total wait
        with a typed `unavailable/timed-out` error. A daemon thread pumps the
        read-only stream into a queue and is cancelled (closing its official
        `Stream`) in `finally`, so a deadline or early `break` leaks neither a
        thread nor a gRPC stream.
        """
        deadline = None if timeout is None else time.monotonic() + timeout
        cursor = after
        while True:
            stop = threading.Event()
            streams: list[Any] = []
            got: queue.Queue[tuple[bool, Any] | None] = queue.Queue()
            begin = cursor

            def pump(start: Any = begin, out: Any = got, cancelled: Any = stop,
                     collect: Any = streams) -> None:
                stream = None
                try:
                    stream = self.adapter._official.cluster.events(
                        after=start, follow=follow
                    )
                    collect.append(stream)
                    for event in stream:
                        if cancelled.is_set():
                            return
                        out.put((True, event))
                except BaseException as error:  # propagate on the caller's thread
                    if not cancelled.is_set():
                        out.put((False, error))
                finally:
                    with suppress(Exception):
                        if stream is not None:
                            stream.close()
                    out.put(None)

            threading.Thread(target=pump, daemon=True).start()
            delivered = 0
            reopen_on_unavailable = False
            try:
                while True:
                    remaining = (
                        None if deadline is None else max(0.0, deadline - time.monotonic())
                    )
                    try:
                        item = got.get(timeout=remaining)
                    except queue.Empty:
                        raise VirtaxError(
                            Failure("unavailable", "timed-out", "cluster.events timed out")
                        ) from None
                    if item is None:
                        break
                    ok, event = item
                    if not ok:
                        code = getattr(event, "code", None) or getattr(
                            getattr(event, "failure", None), "code", None
                        )
                        if resume and follow and code == "unavailable":
                            reopen_on_unavailable = True
                            break
                        raise event
                    delivered += 1
                    seq = getattr(event, "at", None)
                    if isinstance(seq, int):
                        cursor = seq
                    kind = re.sub(r"(?<!^)(?=[A-Z])", "_", type(event).__name__).lower()
                    data = {}
                    for field in dataclasses.fields(event):
                        value = getattr(event, field.name)
                        if dataclasses.is_dataclass(value) and not isinstance(value, type):
                            value = dataclasses.asdict(value)
                        data[field.name] = value
                    yield {"kind": kind, "data": data}
            finally:
                stop.set()
                for stream in streams:
                    with suppress(Exception):
                        stream.close()
            if not resume or (deadline is not None and time.monotonic() >= deadline):
                return
            if delivered == 0 and not reopen_on_unavailable:
                return
            pause = 0.1 if deadline is None else min(0.1, max(0.0, deadline - time.monotonic()))
            if pause:
                time.sleep(pause)


class OfficialAdapter:
    """A thin workflow-facing view over an official ``virtax.Client``."""

    def __init__(self, official: Any) -> None:
        self._official = official
        self.image = _ImageNamespace(self)
        self.disk = _DiskNamespace(self)
        self.point = _PointNamespace(self)
        self.port = _PortNamespace(self)
        self.cluster = _ClusterNamespace(self)
        self._machine = _MachineNamespace(self)

    @property
    def machine(self) -> _MachineNamespace:
        return self._machine

    def close(self) -> None:
        self._official.close()

    def __enter__(self) -> OfficialAdapter:
        self._official.__enter__()
        return self

    def __exit__(self, *exc: object) -> None:
        self._official.__exit__(*exc)


def adapt(official: Any) -> OfficialAdapter:
    """Wrap an official ``virtax.Client`` for use with `virtax_flow` workflows."""
    return OfficialAdapter(official)
