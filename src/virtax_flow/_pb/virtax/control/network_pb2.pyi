from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CreateRequest(_message.Message):
    __slots__ = ("described", "range", "extern")
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    EXTERN_FIELD_NUMBER: _ClassVar[int]
    described: _model_pb2.Described
    range: str
    extern: _model_pb2.Extern
    def __init__(self, described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., range: _Optional[str] = ..., extern: _Optional[_Union[_model_pb2.Extern, _Mapping]] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("matching",)
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    matching: _model_pb2.Matching
    def __init__(self, matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("networks",)
    NETWORKS_FIELD_NUMBER: _ClassVar[int]
    networks: _containers.RepeatedCompositeFieldContainer[_model_pb2.Network]
    def __init__(self, networks: _Optional[_Iterable[_Union[_model_pb2.Network, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("network", "described", "extern")
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    EXTERN_FIELD_NUMBER: _ClassVar[int]
    network: str
    described: _model_pb2.Described
    extern: _model_pb2.ExternChange
    def __init__(self, network: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., extern: _Optional[_Union[_model_pb2.ExternChange, _Mapping]] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...
