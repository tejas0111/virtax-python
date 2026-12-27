from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AllocateRequest(_message.Message):
    __slots__ = ("range", "protocol", "address", "port", "to", "described")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    range: str
    protocol: _ingress_pb2.Protocol
    address: str
    port: _model_pb2.PortOrRange
    to: _ingress_pb2.Target
    described: _model_pb2.Described
    def __init__(self, range: _Optional[str] = ..., protocol: _Optional[_Union[_ingress_pb2.Protocol, str]] = ..., address: _Optional[str] = ..., port: _Optional[_Union[_model_pb2.PortOrRange, _Mapping]] = ..., to: _Optional[_Union[_ingress_pb2.Target, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., **kwargs) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ...) -> None: ...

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
    __slots__ = ("ports",)
    PORTS_FIELD_NUMBER: _ClassVar[int]
    ports: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.PublicPort]
    def __init__(self, ports: _Optional[_Iterable[_Union[_ingress_pb2.PublicPort, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("port", "described")
    PORT_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    port: str
    described: _model_pb2.Described
    def __init__(self, port: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointRequest(_message.Message):
    __slots__ = ("port", "to")
    PORT_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    port: str
    to: _ingress_pb2.Target
    def __init__(self, port: _Optional[str] = ..., to: _Optional[_Union[_ingress_pb2.Target, _Mapping]] = ...) -> None: ...

class AllowRequest(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ..., **kwargs) -> None: ...

class ReleaseRequest(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ...) -> None: ...

class ReleaseAnswer(_message.Message):
    __slots__ = ("released",)
    RELEASED_FIELD_NUMBER: _ClassVar[int]
    released: str
    def __init__(self, released: _Optional[str] = ...) -> None: ...

class NotAPort(_message.Message):
    __slots__ = ("port", "ports")
    PORT_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    port: int
    ports: _model_pb2.PortRange
    def __init__(self, port: _Optional[int] = ..., ports: _Optional[_Union[_model_pb2.PortRange, _Mapping]] = ...) -> None: ...
