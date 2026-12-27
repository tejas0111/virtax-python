from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Hook(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    HOOK_BEFORE_CAPTURE: _ClassVar[Hook]
    HOOK_AFTER_START_FROM_POINT: _ClassVar[Hook]
    HOOK_AFTER_WAKE: _ClassVar[Hook]
HOOK_BEFORE_CAPTURE: Hook
HOOK_AFTER_START_FROM_POINT: Hook
HOOK_AFTER_WAKE: Hook

class HostService(_message.Message):
    __slots__ = ("name", "at", "image", "command", "args", "config", "variables")
    class Variable(_message.Message):
        __slots__ = ("text", "secret")
        TEXT_FIELD_NUMBER: _ClassVar[int]
        SECRET_FIELD_NUMBER: _ClassVar[int]
        text: str
        secret: _model_pb2.SecretRef
        def __init__(self, text: _Optional[str] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...
    class VariablesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: HostService.Variable
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[HostService.Variable, _Mapping]] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    ARGS_FIELD_NUMBER: _ClassVar[int]
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    VARIABLES_FIELD_NUMBER: _ClassVar[int]
    name: str
    at: str
    image: str
    command: _containers.RepeatedScalarFieldContainer[str]
    args: _containers.RepeatedScalarFieldContainer[str]
    config: str
    variables: _containers.MessageMap[str, HostService.Variable]
    def __init__(self, name: _Optional[str] = ..., at: _Optional[str] = ..., image: _Optional[str] = ..., command: _Optional[_Iterable[str]] = ..., args: _Optional[_Iterable[str]] = ..., config: _Optional[str] = ..., variables: _Optional[_Mapping[str, HostService.Variable]] = ...) -> None: ...

class GuestService(_message.Message):
    __slots__ = ("name", "image", "command", "hooks", "keeps")
    NAME_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    HOOKS_FIELD_NUMBER: _ClassVar[int]
    KEEPS_FIELD_NUMBER: _ClassVar[int]
    name: str
    image: str
    command: _containers.RepeatedScalarFieldContainer[str]
    hooks: _containers.RepeatedScalarFieldContainer[Hook]
    keeps: str
    def __init__(self, name: _Optional[str] = ..., image: _Optional[str] = ..., command: _Optional[_Iterable[str]] = ..., hooks: _Optional[_Iterable[_Union[Hook, str]]] = ..., keeps: _Optional[str] = ...) -> None: ...

class NoSuchHostService(_message.Message):
    __slots__ = ("service",)
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    service: str
    def __init__(self, service: _Optional[str] = ...) -> None: ...

class NoSuchGuestService(_message.Message):
    __slots__ = ("service",)
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    service: str
    def __init__(self, service: _Optional[str] = ...) -> None: ...

class NoSuchCaller(_message.Message):
    __slots__ = ("address",)
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    address: str
    def __init__(self, address: _Optional[str] = ...) -> None: ...
