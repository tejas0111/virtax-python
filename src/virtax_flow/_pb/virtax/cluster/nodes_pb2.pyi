from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from virtax_flow._pb.virtax.cluster import changes_pb2 as _changes_pb2
from virtax_flow._pb.virtax.cluster import cluster_pb2 as _cluster_pb2
from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.cluster import access_pb2 as _access_pb2
from virtax_flow._pb.virtax.cluster import storage_pb2 as _storage_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AgreedUpToRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class AgreedUpToAnswer(_message.Message):
    __slots__ = ("at",)
    AT_FIELD_NUMBER: _ClassVar[int]
    at: int
    def __init__(self, at: _Optional[int] = ...) -> None: ...

class SeenRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SeenAnswer(_message.Message):
    __slots__ = ("networks",)
    NETWORKS_FIELD_NUMBER: _ClassVar[int]
    networks: _containers.RepeatedCompositeFieldContainer[NetworkFigures]
    def __init__(self, networks: _Optional[_Iterable[_Union[NetworkFigures, _Mapping]]] = ...) -> None: ...

class NetworkFigures(_message.Message):
    __slots__ = ("network", "learned", "announced", "said_ns")
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    LEARNED_FIELD_NUMBER: _ClassVar[int]
    ANNOUNCED_FIELD_NUMBER: _ClassVar[int]
    SAID_NS_FIELD_NUMBER: _ClassVar[int]
    network: str
    learned: int
    announced: int
    said_ns: int
    def __init__(self, network: _Optional[str] = ..., learned: _Optional[int] = ..., announced: _Optional[int] = ..., said_ns: _Optional[int] = ...) -> None: ...

class RaiseDueRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class UsageReportsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class UsageReportsAnswer(_message.Message):
    __slots__ = ("reporting",)
    REPORTING_FIELD_NUMBER: _ClassVar[int]
    reporting: bytes
    def __init__(self, reporting: _Optional[bytes] = ...) -> None: ...

class RaiseDueAnswer(_message.Message):
    __slots__ = ("to", "due_ns")
    TO_FIELD_NUMBER: _ClassVar[int]
    DUE_NS_FIELD_NUMBER: _ClassVar[int]
    to: int
    due_ns: int
    def __init__(self, to: _Optional[int] = ..., due_ns: _Optional[int] = ...) -> None: ...

class VolumesRequest(_message.Message):
    __slots__ = ("disk", "layer")
    DISK_FIELD_NUMBER: _ClassVar[int]
    LAYER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    layer: str
    def __init__(self, disk: _Optional[str] = ..., layer: _Optional[str] = ...) -> None: ...

class VolumesAnswer(_message.Message):
    __slots__ = ("volumes",)
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    volumes: _containers.RepeatedCompositeFieldContainer[VolumeLook]
    def __init__(self, volumes: _Optional[_Iterable[_Union[VolumeLook, _Mapping]]] = ...) -> None: ...

class VolumeLook(_message.Message):
    __slots__ = ("name", "open", "held", "chain")
    NAME_FIELD_NUMBER: _ClassVar[int]
    OPEN_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    name: str
    open: str
    held: str
    chain: _containers.RepeatedCompositeFieldContainer[LayerLook]
    def __init__(self, name: _Optional[str] = ..., open: _Optional[str] = ..., held: _Optional[str] = ..., chain: _Optional[_Iterable[_Union[LayerLook, _Mapping]]] = ...) -> None: ...

class LayerLook(_message.Message):
    __slots__ = ("layer", "live", "whole", "segments")
    LAYER_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    WHOLE_FIELD_NUMBER: _ClassVar[int]
    SEGMENTS_FIELD_NUMBER: _ClassVar[int]
    layer: str
    live: bool
    whole: bool
    segments: int
    def __init__(self, layer: _Optional[str] = ..., live: _Optional[bool] = ..., whole: _Optional[bool] = ..., segments: _Optional[int] = ...) -> None: ...

class ProposeRequest(_message.Message):
    __slots__ = ("change", "trace")
    FROM_FIELD_NUMBER: _ClassVar[int]
    CHANGE_FIELD_NUMBER: _ClassVar[int]
    TRACE_FIELD_NUMBER: _ClassVar[int]
    change: _cluster_pb2.Change
    trace: _cluster_pb2.TraceContext
    def __init__(self, change: _Optional[_Union[_cluster_pb2.Change, _Mapping]] = ..., trace: _Optional[_Union[_cluster_pb2.TraceContext, _Mapping]] = ..., **kwargs) -> None: ...

class ProposeAnswer(_message.Message):
    __slots__ = ("at", "outcome")
    AT_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    at: int
    outcome: bytes
    def __init__(self, at: _Optional[int] = ..., outcome: _Optional[bytes] = ...) -> None: ...

class Usage(_message.Message):
    __slots__ = ("load", "cpu", "memory", "cpus", "memory_total", "memory_in_use", "overcommit", "memory_reclaimable", "memory_put_away", "put_away_room", "pool", "segment", "volumes", "disk", "disk_used", "disk_unpushed", "disk_cached", "endpoint", "networks", "has", "pinned", "memory_kept")
    LOAD_FIELD_NUMBER: _ClassVar[int]
    CPU_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    MEMORY_IN_USE_FIELD_NUMBER: _ClassVar[int]
    OVERCOMMIT_FIELD_NUMBER: _ClassVar[int]
    MEMORY_RECLAIMABLE_FIELD_NUMBER: _ClassVar[int]
    MEMORY_PUT_AWAY_FIELD_NUMBER: _ClassVar[int]
    PUT_AWAY_ROOM_FIELD_NUMBER: _ClassVar[int]
    POOL_FIELD_NUMBER: _ClassVar[int]
    SEGMENT_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    DISK_USED_FIELD_NUMBER: _ClassVar[int]
    DISK_UNPUSHED_FIELD_NUMBER: _ClassVar[int]
    DISK_CACHED_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    NETWORKS_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    PINNED_FIELD_NUMBER: _ClassVar[int]
    MEMORY_KEPT_FIELD_NUMBER: _ClassVar[int]
    load: float
    cpu: float
    memory: float
    cpus: int
    memory_total: int
    memory_in_use: int
    overcommit: _changes_pb2.Overcommit
    memory_reclaimable: int
    memory_put_away: int
    put_away_room: int
    pool: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PoolStretch]
    segment: int
    volumes: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PoolSeen]
    disk: int
    disk_used: int
    disk_unpushed: int
    disk_cached: int
    endpoint: _changes_pb2.EndpointSeen
    networks: _containers.RepeatedCompositeFieldContainer[NetworkSeen]
    has: _model_pb2.Has
    pinned: _containers.RepeatedCompositeFieldContainer[PinnedHere]
    memory_kept: int
    def __init__(self, load: _Optional[float] = ..., cpu: _Optional[float] = ..., memory: _Optional[float] = ..., cpus: _Optional[int] = ..., memory_total: _Optional[int] = ..., memory_in_use: _Optional[int] = ..., overcommit: _Optional[_Union[_changes_pb2.Overcommit, _Mapping]] = ..., memory_reclaimable: _Optional[int] = ..., memory_put_away: _Optional[int] = ..., put_away_room: _Optional[int] = ..., pool: _Optional[_Iterable[_Union[_changes_pb2.PoolStretch, _Mapping]]] = ..., segment: _Optional[int] = ..., volumes: _Optional[_Iterable[_Union[_changes_pb2.PoolSeen, _Mapping]]] = ..., disk: _Optional[int] = ..., disk_used: _Optional[int] = ..., disk_unpushed: _Optional[int] = ..., disk_cached: _Optional[int] = ..., endpoint: _Optional[_Union[_changes_pb2.EndpointSeen, _Mapping]] = ..., networks: _Optional[_Iterable[_Union[NetworkSeen, _Mapping]]] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ..., pinned: _Optional[_Iterable[_Union[PinnedHere, _Mapping]]] = ..., memory_kept: _Optional[int] = ...) -> None: ...

class PinnedHere(_message.Message):
    __slots__ = ("of", "whole", "lacks")
    OF_FIELD_NUMBER: _ClassVar[int]
    WHOLE_FIELD_NUMBER: _ClassVar[int]
    LACKS_FIELD_NUMBER: _ClassVar[int]
    of: _storage_pb2.StoredLayerName
    whole: bool
    lacks: int
    def __init__(self, of: _Optional[_Union[_storage_pb2.StoredLayerName, _Mapping]] = ..., whole: _Optional[bool] = ..., lacks: _Optional[int] = ...) -> None: ...

class NetworkSeen(_message.Message):
    __slots__ = ("network", "learned", "announced")
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    LEARNED_FIELD_NUMBER: _ClassVar[int]
    ANNOUNCED_FIELD_NUMBER: _ClassVar[int]
    network: str
    learned: int
    announced: int
    def __init__(self, network: _Optional[str] = ..., learned: _Optional[int] = ..., announced: _Optional[int] = ...) -> None: ...

class UsageRequest(_message.Message):
    __slots__ = ("usage", "build", "held", "applies")
    FROM_FIELD_NUMBER: _ClassVar[int]
    USAGE_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    usage: Usage
    build: str
    held: str
    applies: _changes_pb2.Applies
    def __init__(self, usage: _Optional[_Union[Usage, _Mapping]] = ..., build: _Optional[str] = ..., held: _Optional[str] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ..., **kwargs) -> None: ...

class UsageAnswer(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class HereRequest(_message.Message):
    __slots__ = ("config", "build", "held", "applies", "size", "has")
    FROM_FIELD_NUMBER: _ClassVar[int]
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    config: _ingress_pb2.IngressConfig
    build: str
    held: str
    applies: _changes_pb2.Applies
    size: _changes_pb2.Sized
    has: _model_pb2.Has
    def __init__(self, config: _Optional[_Union[_ingress_pb2.IngressConfig, _Mapping]] = ..., build: _Optional[str] = ..., held: _Optional[str] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ..., size: _Optional[_Union[_changes_pb2.Sized, _Mapping]] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ..., **kwargs) -> None: ...

class HereAnswer(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class KeysRequest(_message.Message):
    __slots__ = ("of",)
    OF_FIELD_NUMBER: _ClassVar[int]
    of: str
    def __init__(self, of: _Optional[str] = ...) -> None: ...

class KeysAnswer(_message.Message):
    __slots__ = ("keys",)
    KEYS_FIELD_NUMBER: _ClassVar[int]
    keys: _containers.RepeatedCompositeFieldContainer[_access_pb2.ApiKey]
    def __init__(self, keys: _Optional[_Iterable[_Union[_access_pb2.ApiKey, _Mapping]]] = ...) -> None: ...

class CompactRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class CompactAnswer(_message.Message):
    __slots__ = ("snapshot", "purged")
    SNAPSHOT_FIELD_NUMBER: _ClassVar[int]
    PURGED_FIELD_NUMBER: _ClassVar[int]
    snapshot: int
    purged: int
    def __init__(self, snapshot: _Optional[int] = ..., purged: _Optional[int] = ...) -> None: ...

class NoLeader(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class OutcomeUnknown(_message.Message):
    __slots__ = ("why",)
    WHY_FIELD_NUMBER: _ClassVar[int]
    why: str
    def __init__(self, why: _Optional[str] = ...) -> None: ...

class ChangeTooLarge(_message.Message):
    __slots__ = ("size", "most")
    SIZE_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    size: int
    most: int
    def __init__(self, size: _Optional[int] = ..., most: _Optional[int] = ...) -> None: ...

class KeyTooLong(_message.Message):
    __slots__ = ("kind", "length", "most")
    KIND_FIELD_NUMBER: _ClassVar[int]
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    kind: str
    length: int
    most: int
    def __init__(self, kind: _Optional[str] = ..., length: _Optional[int] = ..., most: _Optional[int] = ...) -> None: ...
