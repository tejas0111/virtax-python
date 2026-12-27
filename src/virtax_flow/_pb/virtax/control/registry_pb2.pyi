from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class CreateRequest(_message.Message):
    __slots__ = ("registry", "username", "text", "secret", "described")
    REGISTRY_FIELD_NUMBER: _ClassVar[int]
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    registry: str
    username: str
    text: str
    secret: _model_pb2.SecretRef
    described: _model_pb2.Described
    def __init__(self, registry: _Optional[str] = ..., username: _Optional[str] = ..., text: _Optional[str] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("credential",)
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    credential: str
    def __init__(self, credential: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("matching", "registry")
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_FIELD_NUMBER: _ClassVar[int]
    matching: _model_pb2.Matching
    registry: str
    def __init__(self, matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ..., registry: _Optional[str] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("credentials",)
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    credentials: _containers.RepeatedCompositeFieldContainer[_model_pb2.RegistryCredential]
    def __init__(self, credentials: _Optional[_Iterable[_Union[_model_pb2.RegistryCredential, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("credential", "username", "text", "secret", "described")
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    credential: str
    username: str
    text: str
    secret: _model_pb2.SecretRef
    described: _model_pb2.Described
    def __init__(self, credential: _Optional[str] = ..., username: _Optional[str] = ..., text: _Optional[str] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("credential",)
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    credential: str
    def __init__(self, credential: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...
