"""Deterministic application writes and point restores on the in-process Control."""

from __future__ import annotations

import json
from contextlib import suppress
from threading import Event
from typing import Any

from .._pb.virtax.cluster import services_pb2
from ..client import Client
from ..fleet import FleetCutReport, fleet_cut
from ..guest_service import HOOK_BEFORE_CAPTURE, GuestServiceCore
from .fake import Control

TICK = "/demo.Writer/Tick"
TIERS = ("web", "db", "cache")


class FleetDemoCore(GuestServiceCore):
    """The writer and the guest barrier share one lock and one admission gate."""

    def __init__(self, service: str, files: dict[bytes, bytes], race: Event) -> None:
        super().__init__(service)
        self.race = race
        self.files = files
        self.files.setdefault(b"/epoch", b"0")

    def clone(self, *, keep_history: bool = False) -> FleetDemoCore:
        candidate = FleetDemoCore(self.service, self.files, self.race)
        if keep_history:
            self._copy_history(candidate)
        return candidate

    def tick(self) -> int:
        with self._operation:
            if self.cut is not None:
                raise RuntimeError("writer fenced")
            epoch = int(self.files[b"/epoch"]) + 1
            self.files[b"/epoch"] = str(epoch).encode()
            return epoch

    def call(
        self, method: str, payload: bytes, *, max_budget: float | None = None
    ) -> bytes:
        if method == TICK:
            return json.dumps(self.tick()).encode()
        return super().call(method, payload, max_budget=max_budget)

    def hook(self, moment: Any, *, max_budget: float | None = None) -> bool:
        if moment == HOOK_BEFORE_CAPTURE and self.race.is_set():
            # Force a racing write at every fenced capture; a broken gate changes
            # the epoch in the restored point and fails the demonstration.
            with suppress(RuntimeError):
                self.tick()
        return super().hook(moment, max_budget=max_budget)


def _remove(client: Client, mid: str) -> None:
    client.machine.stop(mid)
    client.machine.until(mid, "stopped", timeout=60)
    client.machine.remove(mid, disks="all")


def _restore(client: Client, points: list[str]) -> list[int]:
    epochs = []
    for pid in points:
        restored = client.machine.create(pid, wait=True)
        try:
            epochs.append(int(client.machine.fs.read_text(restored.id, "/epoch")))
        finally:
            _remove(client, restored.id)
    return epochs


def run_demo(
    *, service: str = "virtax-flow", timeout: float | None = None
) -> tuple[FleetCutReport, list[int], list[int], list[int]]:
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service(service, hooks=[services_pb2.HOOK_BEFORE_CAPTURE])
        machines = []
        race = Event()
        for tier in TIERS:
            boot = client.image.oci("alpine")
            config = {"quiesce": ["true"], "resume": ["true"]}
            mid = client.machine.create(
                boot.id, name=tier, services=[(service, config)], wait=True
            ).id
            machines.append(mid)
            cluster.register_guest_service(
                service, FleetDemoCore(service, cluster.files(mid), race), machine=mid
            )

        def advance() -> list[int]:
            return [int(client.machine.call(mid, service, TICK)) for mid in machines]

        independent = []
        for mid in machines:
            advance()
            independent.append(client.machine.capture(mid, wait=True).id)
        torn = _restore(client, independent)
        race.set()
        report = fleet_cut(client, machines, service=service, timeout=timeout)
        if report.status != "consistent":
            return report, torn, [], []
        live = advance()
        frozen = _restore(client, list(report.points.values()))
        for pid in [*independent, *report.points.values()]:
            client.point.remove(pid)
        for mid in machines:
            _remove(client, mid)
        return report, torn, frozen, live
