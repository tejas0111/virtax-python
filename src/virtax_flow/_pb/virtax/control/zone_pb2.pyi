from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CreateRequest(_message.Message):
    __slots__ = ("domain", "described")
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    domain: str
    described: _model_pb2.Described
    def __init__(self, domain: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("matching",)
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    matching: _model_pb2.Matching
    def __init__(self, matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("zones",)
    ZONES_FIELD_NUMBER: _ClassVar[int]
    zones: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Zone]
    def __init__(self, zones: _Optional[_Iterable[_Union[_ingress_pb2.Zone, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("zone", "described")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    zone: str
    described: _model_pb2.Described
    def __init__(self, zone: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class SetRequest(_message.Message):
    __slots__ = ("zone", "name", "kind", "values", "ttl")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    VALUES_FIELD_NUMBER: _ClassVar[int]
    TTL_FIELD_NUMBER: _ClassVar[int]
    zone: str
    name: str
    kind: _ingress_pb2.RecordKind
    values: _containers.RepeatedScalarFieldContainer[str]
    ttl: int
    def __init__(self, zone: _Optional[str] = ..., name: _Optional[str] = ..., kind: _Optional[_Union[_ingress_pb2.RecordKind, str]] = ..., values: _Optional[_Iterable[str]] = ..., ttl: _Optional[int] = ...) -> None: ...

class UnsetRequest(_message.Message):
    __slots__ = ("zone", "name", "kind")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    zone: str
    name: str
    kind: _ingress_pb2.RecordKind
    def __init__(self, zone: _Optional[str] = ..., name: _Optional[str] = ..., kind: _Optional[_Union[_ingress_pb2.RecordKind, str]] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...
