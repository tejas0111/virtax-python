from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class GatewayKey(_message.Message):
    __slots__ = ("key", "users", "name")
    KEY_FIELD_NUMBER: _ClassVar[int]
    USERS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    key: str
    users: _containers.RepeatedScalarFieldContainer[str]
    name: str
    def __init__(self, key: _Optional[str] = ..., users: _Optional[_Iterable[str]] = ..., name: _Optional[str] = ...) -> None: ...

class CreateRequest(_message.Message):
    __slots__ = ("range", "address", "port", "to", "keys", "described")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    range: str
    address: str
    port: _model_pb2.PortOrRange
    to: str
    keys: _containers.RepeatedCompositeFieldContainer[GatewayKey]
    described: _model_pb2.Described
    def __init__(self, range: _Optional[str] = ..., address: _Optional[str] = ..., port: _Optional[_Union[_model_pb2.PortOrRange, _Mapping]] = ..., to: _Optional[str] = ..., keys: _Optional[_Iterable[_Union[GatewayKey, _Mapping]]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., **kwargs) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("range", "machine", "matching")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    range: str
    machine: str
    matching: _model_pb2.Matching
    def __init__(self, range: _Optional[str] = ..., machine: _Optional[str] = ..., matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("gateways",)
    GATEWAYS_FIELD_NUMBER: _ClassVar[int]
    gateways: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Gateway]
    def __init__(self, gateways: _Optional[_Iterable[_Union[_ingress_pb2.Gateway, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("gateway", "described")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    described: _model_pb2.Described
    def __init__(self, gateway: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointRequest(_message.Message):
    __slots__ = ("gateway", "to")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    to: str
    def __init__(self, gateway: _Optional[str] = ..., to: _Optional[str] = ...) -> None: ...

class AllowRequest(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ..., **kwargs) -> None: ...

class AuthorizeRequest(_message.Message):
    __slots__ = ("gateway", "key", "users", "described")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    USERS_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    key: str
    users: _containers.RepeatedScalarFieldContainer[str]
    described: _model_pb2.Described
    def __init__(self, gateway: _Optional[str] = ..., key: _Optional[str] = ..., users: _Optional[_Iterable[str]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RevokeRequest(_message.Message):
    __slots__ = ("gateway", "key")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    key: str
    def __init__(self, gateway: _Optional[str] = ..., key: _Optional[str] = ...) -> None: ...

class RevokeAnswer(_message.Message):
    __slots__ = ("revoked",)
    REVOKED_FIELD_NUMBER: _ClassVar[int]
    revoked: str
    def __init__(self, revoked: _Optional[str] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...
