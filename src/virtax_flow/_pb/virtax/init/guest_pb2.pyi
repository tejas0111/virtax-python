from virtax_flow._pb.virtax.init import init_pb2 as _init_pb2
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Why(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WHY_STARTED: _ClassVar[Why]
    WHY_CONFIG_CHANGED: _ClassVar[Why]
WHY_STARTED: Why
WHY_CONFIG_CHANGED: Why

class ConfigureRequest(_message.Message):
    __slots__ = ("config", "machine", "why")
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    config: str
    machine: str
    why: Why
    def __init__(self, config: _Optional[str] = ..., machine: _Optional[str] = ..., why: _Optional[_Union[Why, str]] = ...) -> None: ...

class ConfigureAnswer(_message.Message):
    __slots__ = ("configured",)
    CONFIGURED_FIELD_NUMBER: _ClassVar[int]
    configured: bool
    def __init__(self, configured: _Optional[bool] = ...) -> None: ...

class HookRequest(_message.Message):
    __slots__ = ("moment",)
    MOMENT_FIELD_NUMBER: _ClassVar[int]
    moment: _init_pb2.Hook
    def __init__(self, moment: _Optional[_Union[_init_pb2.Hook, str]] = ...) -> None: ...

class HookAnswer(_message.Message):
    __slots__ = ("done",)
    DONE_FIELD_NUMBER: _ClassVar[int]
    done: bool
    def __init__(self, done: _Optional[bool] = ...) -> None: ...
