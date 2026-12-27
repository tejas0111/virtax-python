from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CertificateChoice(_message.Message):
    __slots__ = ("certificate", "issuer")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    issuer: str
    def __init__(self, certificate: _Optional[str] = ..., issuer: _Optional[str] = ...) -> None: ...

class CreateRequest(_message.Message):
    __slots__ = ("hostname", "mode", "to", "certificate", "proxy_protocol", "described", "wakes")
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    PROXY_PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    WAKES_FIELD_NUMBER: _ClassVar[int]
    hostname: str
    mode: _ingress_pb2.Mode
    to: _ingress_pb2.HostTarget
    certificate: CertificateChoice
    proxy_protocol: bool
    described: _model_pb2.Described
    wakes: bool
    def __init__(self, hostname: _Optional[str] = ..., mode: _Optional[_Union[_ingress_pb2.Mode, str]] = ..., to: _Optional[_Union[_ingress_pb2.HostTarget, _Mapping]] = ..., certificate: _Optional[_Union[CertificateChoice, _Mapping]] = ..., proxy_protocol: _Optional[bool] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., wakes: _Optional[bool] = ..., **kwargs) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("machine", "certificate", "matching")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    machine: str
    certificate: str
    matching: _model_pb2.Matching
    def __init__(self, machine: _Optional[str] = ..., certificate: _Optional[str] = ..., matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("hosts",)
    HOSTS_FIELD_NUMBER: _ClassVar[int]
    hosts: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Host]
    def __init__(self, hosts: _Optional[_Iterable[_Union[_ingress_pb2.Host, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("host", "described")
    HOST_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    host: str
    described: _model_pb2.Described
    def __init__(self, host: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointRequest(_message.Message):
    __slots__ = ("host", "to")
    HOST_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    host: str
    to: _ingress_pb2.HostTarget
    def __init__(self, host: _Optional[str] = ..., to: _Optional[_Union[_ingress_pb2.HostTarget, _Mapping]] = ...) -> None: ...

class CertifyRequest(_message.Message):
    __slots__ = ("host", "certificate")
    HOST_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    host: str
    certificate: CertificateChoice
    def __init__(self, host: _Optional[str] = ..., certificate: _Optional[_Union[CertificateChoice, _Mapping]] = ...) -> None: ...

class AllowRequest(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ..., **kwargs) -> None: ...

class ProxyProtocolRequest(_message.Message):
    __slots__ = ("host", "on")
    HOST_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    host: str
    on: bool
    def __init__(self, host: _Optional[str] = ..., on: _Optional[bool] = ...) -> None: ...

class ReadyRequest(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...
