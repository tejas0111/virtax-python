"""Pythonic views of the cluster's answers.

Each view keeps the protobuf message it came from in ``raw``, so nothing the
API offers is lost. Fields the API leaves empty are ``None`` (or an empty
mapping/list where that is more natural).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ._pb.virtax.cluster import cluster_pb2 as cluster_model
from ._pb.virtax.cluster import ingress_pb2 as ingress_model
from ._pb.virtax.machine import machine_pb2 as machine_model
from ._pb.virtax.machine import model_pb2 as model


def _phase(value: int) -> str:
    return machine_model.Phase.Name(value).removeprefix("PHASE_").lower()


def _enum(value: int, enum: Any, prefix: str = "") -> str:
    return enum.Name(value).removeprefix(prefix).lower()


def _when(value) -> datetime | None:
    return value.ToDatetime() if value and value.seconds else None


@dataclass(frozen=True)
class Machine:
    """A machine, as the cluster last placed it."""

    id: str
    name: str
    phase: str
    wanted: str
    on: str | None
    cpus: int
    memory: int
    kind: str
    command: tuple[str, ...] = ()
    args: tuple[str, ...] = ()
    waiting: str | None = None
    arriving: str | None = None
    called_off: str | None = None
    made: datetime | None = None
    raw: cluster_model.Placed = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, placed: cluster_model.Placed) -> Machine:
        inside = placed.inside
        run = inside.run if inside and inside.HasField("run") else None
        called = placed.called_off.doing if placed.HasField("called_off") else None
        return cls(
            id=placed.id,
            name=placed.name,
            phase=_phase(placed.phase),
            wanted=_phase(placed.wanted),
            on=placed.on or None,
            cpus=placed.shape.cpus,
            memory=placed.shape.memory,
            kind=_enum(placed.shape.kind, model.Kind, "KIND_"),
            command=tuple(run.command) if run else (),
            args=tuple(run.args) if run else (),
            waiting=placed.waiting or None,
            arriving=(
                getattr(placed.arriving, "from") if placed.HasField("arriving") else None
            ),
            called_off=_enum(called, cluster_model.Doing, "DOING_") if called is not None else None,
            made=_when(placed.made),
            raw=placed,
        )

    @property
    def running(self) -> bool:
        return self.phase == "running"


@dataclass(frozen=True)
class Disk:
    id: str
    name: str
    size: int
    ready: bool
    frozen: bool
    waiting: str | None = None
    failed: str | None = None
    doubtful: str | None = None
    lost: str | None = None
    architecture: str | None = None
    raw: model.Disk = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, disk: model.Disk) -> Disk:
        return cls(
            id=disk.id,
            name=disk.name,
            size=disk.size,
            ready=disk.ready,
            frozen=disk.frozen,
            waiting=disk.waiting or None,
            failed=disk.failed or None,
            doubtful=disk.doubtful or None,
            lost=disk.lost or None,
            architecture=(
                _enum(disk.architecture, machine_model.Architecture, "ARCHITECTURE_")
                if disk.HasField("architecture")
                else None
            ),
            raw=disk,
        )


@dataclass(frozen=True)
class Point:
    """A machine at one instant: memory, processors, devices and disks."""

    id: str
    of: str
    name: str
    ready: bool
    disks: dict[str, str]
    failed: str | None = None
    doubtful: str | None = None
    labels: dict[str, str] = field(default_factory=dict)
    raw: model.Point = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, point: model.Point) -> Point:
        return cls(
            id=point.id,
            of=point.of,
            name=point.name,
            ready=point.ready,
            disks={each.name: each.disk for each in point.disks},
            failed=point.failed or None,
            doubtful=point.doubtful or None,
            labels=dict(point.labels),
            raw=point,
        )


@dataclass(frozen=True)
class Network:
    id: str
    name: str
    range: str | None = None
    raw: model.Network = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, network: model.Network) -> Network:
        return cls(
            id=network.id,
            name=network.name,
            range=network.range or None,
            raw=network,
        )


@dataclass(frozen=True)
class Range:
    name: str
    use: str
    blocks: tuple[str, ...]
    ports: tuple[str, ...] = ()
    raw: ingress_model.Range = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, span: ingress_model.Range) -> Range:
        return cls(
            name=span.name,
            use=_enum(span.use, ingress_model.RangeUse, "RANGE_USE_"),
            blocks=tuple(span.blocks),
            ports=tuple(f"{getattr(each, 'from')}-{each.to}" for each in span.only),
            raw=span,
        )


@dataclass(frozen=True)
class PublicPort:
    id: str
    address: str
    port: int
    protocol: str
    to: str | None
    net: str | None
    inside: int | None
    from_: tuple[str, ...]
    name: str
    raw: ingress_model.PublicPort = field(repr=False, default=None)  # type: ignore[assignment]

    @classmethod
    def from_proto(cls, port: ingress_model.PublicPort) -> PublicPort:
        target = port.to if port.HasField("to") else None
        return cls(
            id=port.id,
            address=port.address,
            port=port.port,
            protocol=_enum(port.protocol, ingress_model.Protocol, "PROTOCOL_"),
            to=target.machine if target else None,
            net=target.net if target else None,
            inside=target.port if target else None,
            from_=tuple(getattr(port, "from")),
            name=port.name,
            raw=port,
        )

    @property
    def url(self) -> str:
        return f"{self.address}:{self.port}"


@dataclass(frozen=True)
class ExecResult:
    """What a command in a machine wrote and how it ended."""

    output: bytes
    errors: bytes
    code: int | None = None
    signal: str | None = None

    @property
    def text(self) -> str:
        return self.output.decode("utf-8", "replace")

    @property
    def error_text(self) -> str:
        return self.errors.decode("utf-8", "replace")

    @property
    def ok(self) -> bool:
        return self.code == 0


class Branches(list):
    """A list of forked machines, carrying the source point ids in `.points`."""

    points: list[str]
