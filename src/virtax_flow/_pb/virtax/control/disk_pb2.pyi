from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CreateRequest(_message.Message):
    __slots__ = ("size", "described")
    SIZE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    size: int
    described: _model_pb2.Described
    def __init__(self, size: _Optional[int] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class Credentials(_message.Message):
    __slots__ = ("username", "text", "secret")
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    username: str
    text: str
    secret: _model_pb2.SecretRef
    def __init__(self, username: _Optional[str] = ..., text: _Optional[str] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...

class FromImageRequest(_message.Message):
    __slots__ = ("image", "credentials", "credential", "described", "architecture")
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    image: str
    credentials: Credentials
    credential: str
    described: _model_pb2.Described
    architecture: _machine_pb2.Architecture
    def __init__(self, image: _Optional[str] = ..., credentials: _Optional[_Union[Credentials, _Mapping]] = ..., credential: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class FromUrlRequest(_message.Message):
    __slots__ = ("url", "described")
    URL_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    url: str
    described: _model_pb2.Described
    def __init__(self, url: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class CopyRequest(_message.Message):
    __slots__ = ("disk", "described")
    DISK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    disk: str
    described: _model_pb2.Described
    def __init__(self, disk: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class GrowRequest(_message.Message):
    __slots__ = ("disk", "size")
    DISK_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    size: int
    def __init__(self, disk: _Optional[str] = ..., size: _Optional[int] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("frozen", "unused", "matching")
    FROZEN_FIELD_NUMBER: _ClassVar[int]
    UNUSED_FIELD_NUMBER: _ClassVar[int]
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    frozen: bool
    unused: bool
    matching: _model_pb2.Matching
    def __init__(self, frozen: _Optional[bool] = ..., unused: _Optional[bool] = ..., matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("disks",)
    DISKS_FIELD_NUMBER: _ClassVar[int]
    disks: _containers.RepeatedCompositeFieldContainer[_model_pb2.Disk]
    def __init__(self, disks: _Optional[_Iterable[_Union[_model_pb2.Disk, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("disk", "described")
    DISK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    disk: str
    described: _model_pb2.Described
    def __init__(self, disk: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class ReadyRequest(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...

class PinRequest(_message.Message):
    __slots__ = ("disk", "on")
    DISK_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    disk: str
    on: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, disk: _Optional[str] = ..., on: _Optional[_Iterable[str]] = ...) -> None: ...

class UnpinRequest(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...
