import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.control import license_pb2 as _license_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class NodeKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NODE_KIND_CONTROL: _ClassVar[NodeKind]
    NODE_KIND_WORKER: _ClassVar[NodeKind]
    NODE_KIND_INGRESS: _ClassVar[NodeKind]

class Because(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BECAUSE_NOT_TURNED_OFF: _ClassVar[Because]
    BECAUSE_NO_OPT_OUT: _ClassVar[Because]
    BECAUSE_TURNED_OFF: _ClassVar[Because]
    BECAUSE_NO_CLUSTER_ID: _ClassVar[Because]
NODE_KIND_CONTROL: NodeKind
NODE_KIND_WORKER: NodeKind
NODE_KIND_INGRESS: NodeKind
BECAUSE_NOT_TURNED_OFF: Because
BECAUSE_NO_OPT_OUT: Because
BECAUSE_TURNED_OFF: Because
BECAUSE_NO_CLUSTER_ID: Because

class GetRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NodeSize(_message.Message):
    __slots__ = ("kind", "cpus", "memory")
    KIND_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    kind: NodeKind
    cpus: int
    memory: int
    def __init__(self, kind: _Optional[_Union[NodeKind, str]] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...

class ReportLicense(_message.Message):
    __slots__ = ("none", "rejected", "valid", "expiring_soon", "grace", "expired")
    class Unheld(_message.Message):
        __slots__ = ()
        def __init__(self) -> None: ...
    class Held(_message.Message):
        __slots__ = ("id", "licensee", "features")
        ID_FIELD_NUMBER: _ClassVar[int]
        LICENSEE_FIELD_NUMBER: _ClassVar[int]
        FEATURES_FIELD_NUMBER: _ClassVar[int]
        id: str
        licensee: str
        features: _containers.RepeatedScalarFieldContainer[_license_pb2.Feature]
        def __init__(self, id: _Optional[str] = ..., licensee: _Optional[str] = ..., features: _Optional[_Iterable[_Union[_license_pb2.Feature, str]]] = ...) -> None: ...
    NONE_FIELD_NUMBER: _ClassVar[int]
    REJECTED_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    EXPIRING_SOON_FIELD_NUMBER: _ClassVar[int]
    GRACE_FIELD_NUMBER: _ClassVar[int]
    EXPIRED_FIELD_NUMBER: _ClassVar[int]
    none: ReportLicense.Unheld
    rejected: ReportLicense.Unheld
    valid: ReportLicense.Held
    expiring_soon: ReportLicense.Held
    grace: ReportLicense.Held
    expired: ReportLicense.Held
    def __init__(self, none: _Optional[_Union[ReportLicense.Unheld, _Mapping]] = ..., rejected: _Optional[_Union[ReportLicense.Unheld, _Mapping]] = ..., valid: _Optional[_Union[ReportLicense.Held, _Mapping]] = ..., expiring_soon: _Optional[_Union[ReportLicense.Held, _Mapping]] = ..., grace: _Optional[_Union[ReportLicense.Held, _Mapping]] = ..., expired: _Optional[_Union[ReportLicense.Held, _Mapping]] = ...) -> None: ...

class UsageReport(_message.Message):
    __slots__ = ("format", "cluster", "release", "commit", "sent", "license", "nodes", "controls", "workers", "ingress", "worker_cpus", "worker_memory", "machines", "machine_cpus", "machine_memory", "disks", "networks", "points")
    FORMAT_FIELD_NUMBER: _ClassVar[int]
    CLUSTER_FIELD_NUMBER: _ClassVar[int]
    RELEASE_FIELD_NUMBER: _ClassVar[int]
    COMMIT_FIELD_NUMBER: _ClassVar[int]
    SENT_FIELD_NUMBER: _ClassVar[int]
    LICENSE_FIELD_NUMBER: _ClassVar[int]
    NODES_FIELD_NUMBER: _ClassVar[int]
    CONTROLS_FIELD_NUMBER: _ClassVar[int]
    WORKERS_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    WORKER_CPUS_FIELD_NUMBER: _ClassVar[int]
    WORKER_MEMORY_FIELD_NUMBER: _ClassVar[int]
    MACHINES_FIELD_NUMBER: _ClassVar[int]
    MACHINE_CPUS_FIELD_NUMBER: _ClassVar[int]
    MACHINE_MEMORY_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    NETWORKS_FIELD_NUMBER: _ClassVar[int]
    POINTS_FIELD_NUMBER: _ClassVar[int]
    format: int
    cluster: str
    release: str
    commit: str
    sent: _timestamp_pb2.Timestamp
    license: ReportLicense
    nodes: _containers.RepeatedCompositeFieldContainer[NodeSize]
    controls: int
    workers: int
    ingress: int
    worker_cpus: int
    worker_memory: int
    machines: int
    machine_cpus: int
    machine_memory: int
    disks: int
    networks: int
    points: int
    def __init__(self, format: _Optional[int] = ..., cluster: _Optional[str] = ..., release: _Optional[str] = ..., commit: _Optional[str] = ..., sent: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., license: _Optional[_Union[ReportLicense, _Mapping]] = ..., nodes: _Optional[_Iterable[_Union[NodeSize, _Mapping]]] = ..., controls: _Optional[int] = ..., workers: _Optional[int] = ..., ingress: _Optional[int] = ..., worker_cpus: _Optional[int] = ..., worker_memory: _Optional[int] = ..., machines: _Optional[int] = ..., machine_cpus: _Optional[int] = ..., machine_memory: _Optional[int] = ..., disks: _Optional[int] = ..., networks: _Optional[int] = ..., points: _Optional[int] = ...) -> None: ...

class Reporting(_message.Message):
    __slots__ = ("sent", "because", "last", "next")
    SENT_FIELD_NUMBER: _ClassVar[int]
    BECAUSE_FIELD_NUMBER: _ClassVar[int]
    LAST_FIELD_NUMBER: _ClassVar[int]
    NEXT_FIELD_NUMBER: _ClassVar[int]
    sent: bool
    because: Because
    last: _timestamp_pb2.Timestamp
    next: UsageReport
    def __init__(self, sent: _Optional[bool] = ..., because: _Optional[_Union[Because, str]] = ..., last: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., next: _Optional[_Union[UsageReport, _Mapping]] = ...) -> None: ...
