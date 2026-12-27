from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class GetRequest(_message.Message):
    __slots__ = ("issuer",)
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    issuer: str
    def __init__(self, issuer: _Optional[str] = ...) -> None: ...

class GetAnswer(_message.Message):
    __slots__ = ("issuer", "default")
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_FIELD_NUMBER: _ClassVar[int]
    issuer: _ingress_pb2.IssuerSeen
    default: bool
    def __init__(self, issuer: _Optional[_Union[_ingress_pb2.IssuerSeen, _Mapping]] = ..., default: _Optional[bool] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("issuers", "default")
    ISSUERS_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_FIELD_NUMBER: _ClassVar[int]
    issuers: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.IssuerSeen]
    default: str
    def __init__(self, issuers: _Optional[_Iterable[_Union[_ingress_pb2.IssuerSeen, _Mapping]]] = ..., default: _Optional[str] = ...) -> None: ...
