from virtax_flow._pb.virtax.cluster import services_pb2 as _services_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class GetRequest(_message.Message):
    __slots__ = ("service",)
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    service: str
    def __init__(self, service: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("host_services",)
    HOST_SERVICES_FIELD_NUMBER: _ClassVar[int]
    host_services: _containers.RepeatedCompositeFieldContainer[_services_pb2.HostService]
    def __init__(self, host_services: _Optional[_Iterable[_Union[_services_pb2.HostService, _Mapping]]] = ...) -> None: ...
