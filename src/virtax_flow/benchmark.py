"""Measure fork speed on a real cluster - and refuse to guess from a fake.

    python -m virtax_flow benchmark --json benchmark.json

On a real cluster this measures cold boot, capture, disk copy and starting a
machine from a point, then reports medians. Against `virtax_flow.testing.control`
it returns `simulated=True` and no performance figures: a fake has no
hypervisor, and its timings are Python bookkeeping, not evidence.
"""

from __future__ import annotations

import json
import statistics
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from .errors import Failure, VirtaxError

DEFAULT_IMAGE = "docker.io/library/busybox:1.37"


@dataclass(frozen=True)
class Benchmark:
    """Measured medians on a real cluster, or an explicit simulated marker."""

    build: str
    endpoint: str
    simulated: bool
    at: str
    rounds: int = 0
    cold_boot: float | None = None
    capture: float | None = None
    disk_copy: float | None = None
    start_from_point: float | None = None
    samples: dict[str, list[float]] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    def format(self) -> str:
        lines = [
            f"benchmark   {self.endpoint}  build {self.build}",
            f"at          {self.at}",
        ]
        if self.simulated:
            lines.append(
                "  simulated: the fake has no hypervisor, so no timings are reported"
            )
            lines.append("  run against a real cluster with VIRTAX_API to measure")
            return "\n".join(lines)
        for name in ("cold_boot", "capture", "disk_copy", "start_from_point"):
            value = getattr(self, name)
            lines.append(f"  {name:<18} {value:.3f}s median" if value is not None else f"  {name:<18} n/a")
        return "\n".join(lines)


def run(client, *, image: str = DEFAULT_IMAGE, rounds: int = 3) -> Benchmark:
    """Measure the four fork steps on a real cluster."""
    build = client.cluster.version().build
    endpoint = client.endpoint.target
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if build == "virtax-fake":
        return Benchmark(build=build, endpoint=endpoint, simulated=True, at=at)

    boot = client.image.oci(image, timeout=600)
    samples: dict[str, list[float]] = {
        "cold_boot": [],
        "capture": [],
        "disk_copy": [],
        "start_from_point": [],
    }
    try:
        for _ in range(rounds):
            machine = None
            fork = None
            point = None
            copy = None
            try:
                began = time.monotonic()
                machine = client.machine.create(
                    boot.id, args=["sleep", "300"], wait=True, timeout=600
                )
                samples["cold_boot"].append(time.monotonic() - began)

                began = time.monotonic()
                point = client.machine.capture(
                    machine.id, name="benchmark", wait=True, timeout=600
                )
                samples["capture"].append(time.monotonic() - began)

                boot_disk = point.disks.get("boot")
                if boot_disk is None:
                    raise VirtaxError(
                        Failure("conflict", "no-boot-disk", "the point has no boot disk")
                    )
                began = time.monotonic()
                copy = client.disk.copy(boot_disk, name="benchmark-boot")
                copy = client.disk.ready(copy.id, timeout=600, strict=True)
                samples["disk_copy"].append(time.monotonic() - began)

                began = time.monotonic()
                fork = client.machine.create(
                    point=point.id, point_disk=copy.id, wait=True, timeout=600
                )
                samples["start_from_point"].append(time.monotonic() - began)
            finally:
                for one in (fork, machine):
                    if one is not None:
                        with suppress(VirtaxError):
                            client.machine.stop(one.id)
                        with suppress(VirtaxError):
                            client.machine.until(one.id, "stopped", timeout=600)
                        with suppress(VirtaxError):
                            client.machine.remove(one.id, disks="all" if one is fork else "none")
                if point is not None:
                    with suppress(VirtaxError):
                        client.point.remove(point.id)
                if copy is not None:
                    with suppress(VirtaxError):
                        client.disk.remove(copy.id)
    finally:
        with suppress(VirtaxError):
            client.disk.remove(boot.id)
    return Benchmark(
        build=build,
        endpoint=endpoint,
        simulated=False,
        at=at,
        rounds=rounds,
        cold_boot=statistics.median(samples["cold_boot"]) if samples["cold_boot"] else None,
        capture=statistics.median(samples["capture"]) if samples["capture"] else None,
        disk_copy=statistics.median(samples["disk_copy"]) if samples["disk_copy"] else None,
        start_from_point=(
            statistics.median(samples["start_from_point"])
            if samples["start_from_point"]
            else None
        ),
        samples=samples,
    )
