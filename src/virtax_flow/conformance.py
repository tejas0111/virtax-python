"""A conformance suite that runs the same checks against a fake or a cluster.

    from virtax_flow.conformance import run
    report = run(client)
    print(report.format())
    assert report.ok

Every check names one semantic claim about the control API, cleans up after
itself, and reports its own failure without hiding the other checks. This is
how a cluster run proves that the SDK and the fake agree with virtax itself,
rather than only with each other.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from ._version import __version__
from .errors import MissingError, VirtaxError

DEFAULT_IMAGE = "docker.io/library/busybox:1.37"


def _source_digest() -> str | None:
    """Fingerprint package sources without relying on a Git checkout or cwd."""
    root = Path(__file__).parent
    digest = hashlib.sha256()
    def fail(error: OSError) -> None:
        raise error

    try:
        files = sorted(
            (Path(directory) / name for directory, _, names in os.walk(root, onerror=fail)
             for name in names if name.endswith(".py")),
            key=lambda p: p.relative_to(root).as_posix(),
        )
        if not files:
            return None
        for path in files:
            digest.update(path.relative_to(root).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    except (OSError, UnicodeError):
        return None
    return digest.hexdigest()


@dataclass(frozen=True)
class Check:
    """One named check and what it observed."""

    name: str
    ok: bool
    seconds: float
    detail: str = ""
    error: str | None = None


@dataclass(frozen=True)
class Report:
    """The results of a conformance run."""

    build: str
    endpoint: str
    at: str
    checks: tuple[Check, ...] = field(default_factory=tuple)
    server_rules: int | None = None
    client_version: str | None = None
    client_source_sha256: str | None = None

    @property
    def ok(self) -> bool:
        return all(each.ok for each in self.checks)

    @property
    def passed(self) -> int:
        return sum(each.ok for each in self.checks)

    @property
    def failed(self) -> int:
        return len(self.checks) - self.passed

    def to_dict(self) -> dict:
        return json.loads(json.dumps(asdict(self)))

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def format(self) -> str:
        lines = [
            f"conformance  {self.endpoint}  build {self.build}",
            f"server rules {self.server_rules if self.server_rules is not None else 'unknown'}",
            f"virtax-flow  {self.client_version or 'unknown'}  source {self.client_source_sha256 or 'unknown'}",
            f"at           {self.at}",
        ]
        for each in self.checks:
            state = "ok  " if each.ok else "FAIL"
            detail = f"  ({each.detail})" if each.detail else ""
            error = f"  -> {each.error}" if each.error else ""
            lines.append(
                f"  {state}  {each.name:<24} {each.seconds:6.3f}s{detail}{error}"
            )
        lines.append(f"{self.passed} passed, {self.failed} failed")
        return "\n".join(lines)


def run(
    client,
    *,
    image: str = DEFAULT_IMAGE,
    timeout: float | None = 600.0,
    name_prefix: str = "virtax-conformance",
) -> Report:
    """Run every conformance check against ``client`` and return the report."""
    checks: list[Check] = []
    source_digest = _source_digest()
    build = "unknown"
    rules: int | None = None
    machine = None
    boot = None
    network = None

    def check(name: str, fn, *, detail=None):
        began = time.monotonic()
        try:
            note = fn() if detail is None else detail(fn())
        except VirtaxError as error:
            checks.append(
                Check(name, False, time.monotonic() - began, error=f"{error.code}: {error}")
            )
        except Exception as error:
            checks.append(
                Check(name, False, time.monotonic() - began, error=f"{type(error).__name__}: {error}")
            )
        else:
            checks.append(
                Check(name, True, time.monotonic() - began, detail=note or "")
            )

    try:
        def version():
            nonlocal build, rules
            answer = client.cluster.version()
            build, rules = answer.build, answer.rules
            return build

        def leader():
            return client.cluster.leader(timeout=5).leader.name

        def nodes():
            return f"{len(client.cluster.nodes().members)} members"

        def events():
            return f"{len(list(client.cluster.events(after=0, follow=False)))} past events"

        def network_check():
            nonlocal network
            network = client.network.create(name=f"{name_prefix}-net")
            assert client.network.get(network.id).id == network.id
            assert any(each.id == network.id for each in client.network.list())
            return network.id

        def boot_check():
            nonlocal boot
            boot = client.image.oci(image, timeout=timeout)
            assert boot.ready and boot.id.startswith("dsk_")
            return boot.id

        def disk_check():
            assert boot is not None
            copy = client.disk.copy(boot.id, name=f"{name_prefix}-copy")
            ready = client.disk.ready(copy.id, timeout=timeout, strict=True)
            grown = client.disk.grow(ready.id, ready.size + 2**30)
            assert grown.size == ready.size + 2**30
            client.disk.remove(ready.id)
            return "copy, ready, grow, remove"

        def machine_check():
            nonlocal machine
            assert boot is not None and network is not None
            machine = client.machine.create(
                boot.id,
                args=["sleep", "3600"],
                devices=[client.machine.device.net("eth0", network.id)],
                name=f"{name_prefix}-1",
                wait=True,
                timeout=timeout,
            )
            assert machine.phase == "running"
            answer = client.machine.exec(machine.id, ["hostname"])
            assert answer.ok
            # OCI images may set their own hostname; require a real answer,
            # not an exact match with the control plane's machine name.
            assert answer.text.strip()
            client.machine.fs.write(machine.id, "/virtax-conformance", "ok\n")
            assert client.machine.fs.read_text(machine.id, "/virtax-conformance") == "ok\n"
            return machine.id

        def until_check():
            assert machine is not None
            client.machine.stop(machine.id)
            stopped = client.machine.until(machine.id, "stopped", timeout=timeout)
            assert stopped.phase == "stopped"
            client.machine.start(machine.id)
            running = client.machine.until(machine.id, "running", timeout=timeout)
            assert running.phase == "running"
            return "stopped and started again"

        def point_check():
            assert machine is not None
            point = client.machine.capture(machine.id, name="conformance", wait=True, timeout=timeout)
            assert point.ready and "boot" in point.disks
            # Copy every disk the point holds (the same multi-disk recipe
            # bisect._resume uses), not only the boot disk.
            copies: dict[str, str] = {}
            for disk_name, disk_id in point.disks.items():
                copy = client.disk.copy(disk_id, name=f"{name_prefix}-{disk_name}")
                ready = client.disk.ready(copy.id, timeout=timeout, strict=True)
                copies[disk_name] = ready.id
            fork = client.machine.create(
                point=point.id,
                point_disk=copies["boot"],
                point_disks={k: v for k, v in copies.items() if k != "boot"} or None,
                name=f"{name_prefix}-fork",
                wait=True,
                timeout=timeout,
            )
            try:
                assert fork.phase == "running"
                assert client.machine.fs.read_text(
                    fork.id, "/virtax-conformance"
                ) == "ok\n"
                return fork.id
            finally:
                client.machine.stop(fork.id)
                client.machine.until(fork.id, "stopped", timeout=timeout)
                client.machine.remove(fork.id, disks="all")
                client.point.remove(point.id)

        def port_check():
            assert machine is not None
            # Real clusters name their public range themselves; discover it
            # instead of assuming the fake's "public" name.
            ranges = client.range.list()
            chosen = next(
                (each.name for each in ranges if str(each.use).lower() == "ports"),
                ranges[0].name if ranges else "public",
            )
            port = client.port.allocate(
                chosen, "tcp", to=(machine.id, "eth0", 80), name="conformance"
            )
            try:
                assert port.to == machine.id
                client.port.allow(port.id, ["203.0.113.0/24"])
                routed = client.port.point(port.id, to=(machine.id, "eth0", 8080))
                assert routed.inside == 8080
                return port.url
            finally:
                client.port.release(port.id)

        def failure_check():
            try:
                client.machine.get("mch_0000000000000000000")
            except MissingError as error:
                assert error.failure.class_ == "missing"
                return error.code
            raise AssertionError("a missing machine was returned")

        def secret_check():
            store = client.secret.create_store(name=f"{name_prefix}-store", secrets={"K": "v"})
            try:
                assert client.secret.get(store.id, "K").name == "K"
                return store.id
            finally:
                client.secret.remove_store(store.id)

        check("cluster.version", version)
        check("cluster.leader", leader)
        check("cluster.nodes", nodes)
        check("cluster.events", events)
        check("network lifecycle", network_check)
        check("image.oci", boot_check, detail=lambda value: value)
        check("disk lifecycle", disk_check)
        check("machine create/exec/fs", machine_check)
        check("machine.until", until_check)
        check("point and fork", point_check)
        check("port lifecycle", port_check)
        check("typed failure", failure_check)
        check("secret store", secret_check)
    finally:
        if machine is not None:
            with suppress(VirtaxError):
                client.machine.stop(machine.id)
            with suppress(VirtaxError):
                client.machine.until(machine.id, "stopped", timeout=30)
            with suppress(VirtaxError):
                client.machine.remove(machine.id, disks="all")
        else:
            if boot is not None:
                with suppress(VirtaxError):
                    client.disk.remove(boot.id)
        if network is not None:
            with suppress(VirtaxError):
                client.network.remove(network.id)

    try:
        endpoint = client.endpoint.target
    except Exception:
        endpoint = "unknown"
    return Report(
        build=build,
        server_rules=rules,
        client_version=__version__,
        client_source_sha256=source_digest,
        endpoint=endpoint,
        at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        checks=tuple(checks),
    )
