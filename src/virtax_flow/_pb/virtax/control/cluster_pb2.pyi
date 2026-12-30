import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.cluster import changes_pb2 as _changes_pb2
from virtax_flow._pb.virtax.cluster import cluster_pb2 as _cluster_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class NoSuchNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NotDrained(_message.Message):
    __slots__ = ("node", "disks")
    NODE_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    node: str
    disks: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, node: _Optional[str] = ..., disks: _Optional[_Iterable[str]] = ...) -> None: ...

class NotWorker(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class JoinRequest(_message.Message):
    __slots__ = ("node", "applies")
    NODE_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    node: _cluster_pb2.Learner
    applies: _changes_pb2.Applies
    def __init__(self, node: _Optional[_Union[_cluster_pb2.Learner, _Mapping]] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ...) -> None: ...

class DrainRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class ExcludeRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class IncludeRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class LeaveRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class LeaveAnswer(_message.Message):
    __slots__ = ("left",)
    LEFT_FIELD_NUMBER: _ClassVar[int]
    left: str
    def __init__(self, left: _Optional[str] = ...) -> None: ...

class NodesRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NodesAnswer(_message.Message):
    __slots__ = ("controls", "members", "leader")
    CONTROLS_FIELD_NUMBER: _ClassVar[int]
    MEMBERS_FIELD_NUMBER: _ClassVar[int]
    LEADER_FIELD_NUMBER: _ClassVar[int]
    controls: _containers.RepeatedCompositeFieldContainer[_cluster_pb2.Control]
    members: _containers.RepeatedCompositeFieldContainer[_cluster_pb2.Member]
    leader: str
    def __init__(self, controls: _Optional[_Iterable[_Union[_cluster_pb2.Control, _Mapping]]] = ..., members: _Optional[_Iterable[_Union[_cluster_pb2.Member, _Mapping]]] = ..., leader: _Optional[str] = ...) -> None: ...

class NodeRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NodeAnswer(_message.Message):
    __slots__ = ("control", "member")
    CONTROL_FIELD_NUMBER: _ClassVar[int]
    MEMBER_FIELD_NUMBER: _ClassVar[int]
    control: _cluster_pb2.Control
    member: _cluster_pb2.Member
    def __init__(self, control: _Optional[_Union[_cluster_pb2.Control, _Mapping]] = ..., member: _Optional[_Union[_cluster_pb2.Member, _Mapping]] = ...) -> None: ...

class UndrainRequest(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class VersionRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class VersionAnswer(_message.Message):
    __slots__ = ("build", "differing", "rules")
    BUILD_FIELD_NUMBER: _ClassVar[int]
    DIFFERING_FIELD_NUMBER: _ClassVar[int]
    RULES_FIELD_NUMBER: _ClassVar[int]
    RAISE_FIELD_NUMBER: _ClassVar[int]
    build: str
    differing: _containers.RepeatedScalarFieldContainer[str]
    rules: int
    def __init__(self, build: _Optional[str] = ..., differing: _Optional[_Iterable[str]] = ..., rules: _Optional[int] = ..., **kwargs) -> None: ...

class Raise(_message.Message):
    __slots__ = ("to", "waits_for", "due")
    TO_FIELD_NUMBER: _ClassVar[int]
    WAITS_FOR_FIELD_NUMBER: _ClassVar[int]
    DUE_FIELD_NUMBER: _ClassVar[int]
    to: int
    waits_for: _containers.RepeatedCompositeFieldContainer[RaiseWaitsFor]
    due: _timestamp_pb2.Timestamp
    def __init__(self, to: _Optional[int] = ..., waits_for: _Optional[_Iterable[_Union[RaiseWaitsFor, _Mapping]]] = ..., due: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class RaiseWaitsFor(_message.Message):
    __slots__ = ("node", "applies", "holds")
    NODE_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    HOLDS_FIELD_NUMBER: _ClassVar[int]
    node: str
    applies: _changes_pb2.Applies
    holds: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, node: _Optional[str] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ..., holds: _Optional[_Iterable[str]] = ...) -> None: ...

class LeadershipRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class LeadershipAnswer(_message.Message):
    __slots__ = ("leader",)
    LEADER_FIELD_NUMBER: _ClassVar[int]
    leader: _cluster_pb2.Control
    def __init__(self, leader: _Optional[_Union[_cluster_pb2.Control, _Mapping]] = ...) -> None: ...

class EventsRequest(_message.Message):
    __slots__ = ("after", "follow", "machine", "node")
    AFTER_FIELD_NUMBER: _ClassVar[int]
    FOLLOW_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NODE_FIELD_NUMBER: _ClassVar[int]
    after: int
    follow: bool
    machine: str
    node: str
    def __init__(self, after: _Optional[int] = ..., follow: _Optional[bool] = ..., machine: _Optional[str] = ..., node: _Optional[str] = ...) -> None: ...

class Event(_message.Message):
    __slots__ = ("at", "time", "machine_created", "machine_removed", "machine_phase", "machine_moved", "disk_created", "disk_ready", "disk_removed", "point_captured", "point_ready", "point_removed", "network_created", "network_removed", "node_joined", "node_left", "node_membership", "node_health", "node_placement", "leader_elected", "changed", "machine_called_off", "point_failed")
    AT_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    MACHINE_CREATED_FIELD_NUMBER: _ClassVar[int]
    MACHINE_REMOVED_FIELD_NUMBER: _ClassVar[int]
    MACHINE_PHASE_FIELD_NUMBER: _ClassVar[int]
    MACHINE_MOVED_FIELD_NUMBER: _ClassVar[int]
    DISK_CREATED_FIELD_NUMBER: _ClassVar[int]
    DISK_READY_FIELD_NUMBER: _ClassVar[int]
    DISK_REMOVED_FIELD_NUMBER: _ClassVar[int]
    POINT_CAPTURED_FIELD_NUMBER: _ClassVar[int]
    POINT_READY_FIELD_NUMBER: _ClassVar[int]
    POINT_REMOVED_FIELD_NUMBER: _ClassVar[int]
    NETWORK_CREATED_FIELD_NUMBER: _ClassVar[int]
    NETWORK_REMOVED_FIELD_NUMBER: _ClassVar[int]
    NODE_JOINED_FIELD_NUMBER: _ClassVar[int]
    NODE_LEFT_FIELD_NUMBER: _ClassVar[int]
    NODE_MEMBERSHIP_FIELD_NUMBER: _ClassVar[int]
    NODE_HEALTH_FIELD_NUMBER: _ClassVar[int]
    NODE_PLACEMENT_FIELD_NUMBER: _ClassVar[int]
    LEADER_ELECTED_FIELD_NUMBER: _ClassVar[int]
    CHANGED_FIELD_NUMBER: _ClassVar[int]
    MACHINE_CALLED_OFF_FIELD_NUMBER: _ClassVar[int]
    POINT_FAILED_FIELD_NUMBER: _ClassVar[int]
    at: int
    time: _timestamp_pb2.Timestamp
    machine_created: MachineCreated
    machine_removed: MachineRemoved
    machine_phase: MachinePhase
    machine_moved: MachineMoved
    disk_created: DiskCreated
    disk_ready: DiskReady
    disk_removed: DiskRemoved
    point_captured: PointCaptured
    point_ready: PointReady
    point_removed: PointRemoved
    network_created: NetworkCreated
    network_removed: NetworkRemoved
    node_joined: NodeJoined
    node_left: NodeLeft
    node_membership: NodeMembership
    node_health: NodeHealth
    node_placement: NodePlacement
    leader_elected: LeaderElected
    changed: Changed
    machine_called_off: MachineCalledOff
    point_failed: PointFailed
    def __init__(self, at: _Optional[int] = ..., time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., machine_created: _Optional[_Union[MachineCreated, _Mapping]] = ..., machine_removed: _Optional[_Union[MachineRemoved, _Mapping]] = ..., machine_phase: _Optional[_Union[MachinePhase, _Mapping]] = ..., machine_moved: _Optional[_Union[MachineMoved, _Mapping]] = ..., disk_created: _Optional[_Union[DiskCreated, _Mapping]] = ..., disk_ready: _Optional[_Union[DiskReady, _Mapping]] = ..., disk_removed: _Optional[_Union[DiskRemoved, _Mapping]] = ..., point_captured: _Optional[_Union[PointCaptured, _Mapping]] = ..., point_ready: _Optional[_Union[PointReady, _Mapping]] = ..., point_removed: _Optional[_Union[PointRemoved, _Mapping]] = ..., network_created: _Optional[_Union[NetworkCreated, _Mapping]] = ..., network_removed: _Optional[_Union[NetworkRemoved, _Mapping]] = ..., node_joined: _Optional[_Union[NodeJoined, _Mapping]] = ..., node_left: _Optional[_Union[NodeLeft, _Mapping]] = ..., node_membership: _Optional[_Union[NodeMembership, _Mapping]] = ..., node_health: _Optional[_Union[NodeHealth, _Mapping]] = ..., node_placement: _Optional[_Union[NodePlacement, _Mapping]] = ..., leader_elected: _Optional[_Union[LeaderElected, _Mapping]] = ..., changed: _Optional[_Union[Changed, _Mapping]] = ..., machine_called_off: _Optional[_Union[MachineCalledOff, _Mapping]] = ..., point_failed: _Optional[_Union[PointFailed, _Mapping]] = ...) -> None: ...

class MachineCreated(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class MachineRemoved(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class MachinePhase(_message.Message):
    __slots__ = ("machine", "to")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: _machine_pb2.Phase
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[_Union[_machine_pb2.Phase, str]] = ..., **kwargs) -> None: ...

class PointFailed(_message.Message):
    __slots__ = ("point", "of", "why")
    POINT_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    point: str
    of: str
    why: str
    def __init__(self, point: _Optional[str] = ..., of: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class MachineCalledOff(_message.Message):
    __slots__ = ("machine", "doing", "why")
    class Doing(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        DOING_MOVE: _ClassVar[MachineCalledOff.Doing]
        DOING_HIBERNATION: _ClassVar[MachineCalledOff.Doing]
        DOING_START: _ClassVar[MachineCalledOff.Doing]
        DOING_RUN: _ClassVar[MachineCalledOff.Doing]
    DOING_MOVE: MachineCalledOff.Doing
    DOING_HIBERNATION: MachineCalledOff.Doing
    DOING_START: MachineCalledOff.Doing
    DOING_RUN: MachineCalledOff.Doing
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DOING_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    doing: MachineCalledOff.Doing
    why: str
    def __init__(self, machine: _Optional[str] = ..., doing: _Optional[_Union[MachineCalledOff.Doing, str]] = ..., why: _Optional[str] = ...) -> None: ...

class MachineMoved(_message.Message):
    __slots__ = ("machine", "to")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., **kwargs) -> None: ...

class DiskCreated(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class DiskReady(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class DiskRemoved(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class PointCaptured(_message.Message):
    __slots__ = ("point", "of")
    POINT_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    point: str
    of: str
    def __init__(self, point: _Optional[str] = ..., of: _Optional[str] = ...) -> None: ...

class PointReady(_message.Message):
    __slots__ = ("point", "of")
    POINT_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    point: str
    of: str
    def __init__(self, point: _Optional[str] = ..., of: _Optional[str] = ...) -> None: ...

class PointRemoved(_message.Message):
    __slots__ = ("point", "of")
    POINT_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    point: str
    of: str
    def __init__(self, point: _Optional[str] = ..., of: _Optional[str] = ...) -> None: ...

class NetworkCreated(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class NetworkRemoved(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class NodeJoined(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NodeLeft(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NodeMembership(_message.Message):
    __slots__ = ("node", "to")
    class To(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        TO_SERVING: _ClassVar[NodeMembership.To]
        TO_DRAINING: _ClassVar[NodeMembership.To]
        TO_DRAINED: _ClassVar[NodeMembership.To]
    TO_SERVING: NodeMembership.To
    TO_DRAINING: NodeMembership.To
    TO_DRAINED: NodeMembership.To
    NODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    node: str
    to: NodeMembership.To
    def __init__(self, node: _Optional[str] = ..., to: _Optional[_Union[NodeMembership.To, str]] = ...) -> None: ...

class NodeHealth(_message.Message):
    __slots__ = ("node", "to")
    class To(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        TO_ALIVE: _ClassVar[NodeHealth.To]
        TO_DEAD: _ClassVar[NodeHealth.To]
    TO_ALIVE: NodeHealth.To
    TO_DEAD: NodeHealth.To
    NODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    node: str
    to: NodeHealth.To
    def __init__(self, node: _Optional[str] = ..., to: _Optional[_Union[NodeHealth.To, str]] = ...) -> None: ...

class NodePlacement(_message.Message):
    __slots__ = ("node", "to")
    class To(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        TO_INCLUDED: _ClassVar[NodePlacement.To]
        TO_EXCLUDED: _ClassVar[NodePlacement.To]
    TO_INCLUDED: NodePlacement.To
    TO_EXCLUDED: NodePlacement.To
    NODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    node: str
    to: NodePlacement.To
    def __init__(self, node: _Optional[str] = ..., to: _Optional[_Union[NodePlacement.To, str]] = ...) -> None: ...

class LeaderElected(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class Changed(_message.Message):
    __slots__ = ("of", "id", "gone")
    class Of(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        OF_MACHINE: _ClassVar[Changed.Of]
        OF_DISK: _ClassVar[Changed.Of]
        OF_POINT: _ClassVar[Changed.Of]
        OF_NETWORK: _ClassVar[Changed.Of]
        OF_PORT: _ClassVar[Changed.Of]
        OF_GATEWAY: _ClassVar[Changed.Of]
        OF_HOST: _ClassVar[Changed.Of]
        OF_ZONE: _ClassVar[Changed.Of]
        OF_CERTIFICATE: _ClassVar[Changed.Of]
        OF_STORE: _ClassVar[Changed.Of]
        OF_NODE: _ClassVar[Changed.Of]
        OF_CREDENTIAL: _ClassVar[Changed.Of]
    OF_MACHINE: Changed.Of
    OF_DISK: Changed.Of
    OF_POINT: Changed.Of
    OF_NETWORK: Changed.Of
    OF_PORT: Changed.Of
    OF_GATEWAY: Changed.Of
    OF_HOST: Changed.Of
    OF_ZONE: Changed.Of
    OF_CERTIFICATE: Changed.Of
    OF_STORE: Changed.Of
    OF_NODE: Changed.Of
    OF_CREDENTIAL: Changed.Of
    OF_FIELD_NUMBER: _ClassVar[int]
    ID_FIELD_NUMBER: _ClassVar[int]
    GONE_FIELD_NUMBER: _ClassVar[int]
    of: Changed.Of
    id: str
    gone: bool
    def __init__(self, of: _Optional[_Union[Changed.Of, str]] = ..., id: _Optional[str] = ..., gone: _Optional[bool] = ...) -> None: ...

class PoolRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class PoolAnswer(_message.Message):
    __slots__ = ("volumes", "reserve")
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    RESERVE_FIELD_NUMBER: _ClassVar[int]
    volumes: _containers.RepeatedCompositeFieldContainer[PoolVolumeSeen]
    reserve: int
    def __init__(self, volumes: _Optional[_Iterable[_Union[PoolVolumeSeen, _Mapping]]] = ..., reserve: _Optional[int] = ...) -> None: ...

class PoolVolumeSeen(_message.Message):
    __slots__ = ("volume", "size", "used", "handed", "by")
    VOLUME_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    USED_FIELD_NUMBER: _ClassVar[int]
    HANDED_FIELD_NUMBER: _ClassVar[int]
    BY_FIELD_NUMBER: _ClassVar[int]
    volume: str
    size: int
    used: int
    handed: int
    by: _containers.RepeatedCompositeFieldContainer[PoolHandedTo]
    def __init__(self, volume: _Optional[str] = ..., size: _Optional[int] = ..., used: _Optional[int] = ..., handed: _Optional[int] = ..., by: _Optional[_Iterable[_Union[PoolHandedTo, _Mapping]]] = ...) -> None: ...

class PoolHandedTo(_message.Message):
    __slots__ = ("node", "handed", "used")
    NODE_FIELD_NUMBER: _ClassVar[int]
    HANDED_FIELD_NUMBER: _ClassVar[int]
    USED_FIELD_NUMBER: _ClassVar[int]
    node: str
    handed: int
    used: int
    def __init__(self, node: _Optional[str] = ..., handed: _Optional[int] = ..., used: _Optional[int] = ...) -> None: ...

class TotalsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Totals(_message.Message):
    __slots__ = ("workers", "machines", "cpus", "memory", "memory_used", "pool", "pool_used", "by_architecture")
    WORKERS_FIELD_NUMBER: _ClassVar[int]
    MACHINES_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    MEMORY_USED_FIELD_NUMBER: _ClassVar[int]
    POOL_FIELD_NUMBER: _ClassVar[int]
    POOL_USED_FIELD_NUMBER: _ClassVar[int]
    BY_ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    workers: int
    machines: int
    cpus: int
    memory: int
    memory_used: int
    pool: int
    pool_used: int
    by_architecture: _containers.RepeatedCompositeFieldContainer[ArchitectureTotals]
    def __init__(self, workers: _Optional[int] = ..., machines: _Optional[int] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ..., memory_used: _Optional[int] = ..., pool: _Optional[int] = ..., pool_used: _Optional[int] = ..., by_architecture: _Optional[_Iterable[_Union[ArchitectureTotals, _Mapping]]] = ...) -> None: ...

class ArchitectureTotals(_message.Message):
    __slots__ = ("architecture", "workers", "machines", "cpus", "memory", "memory_used")
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    WORKERS_FIELD_NUMBER: _ClassVar[int]
    MACHINES_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    MEMORY_USED_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    workers: int
    machines: int
    cpus: int
    memory: int
    memory_used: int
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., workers: _Optional[int] = ..., machines: _Optional[int] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ..., memory_used: _Optional[int] = ...) -> None: ...
