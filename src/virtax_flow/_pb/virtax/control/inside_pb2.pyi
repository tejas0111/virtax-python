import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from virtax_flow._pb.virtax.cluster import cluster_pb2 as _cluster_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Signal(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIGNAL_INT: _ClassVar[Signal]
    SIGNAL_TERM: _ClassVar[Signal]
    SIGNAL_KILL: _ClassVar[Signal]
    SIGNAL_HUP: _ClassVar[Signal]
SIGNAL_INT: Signal
SIGNAL_TERM: Signal
SIGNAL_KILL: Signal
SIGNAL_HUP: Signal

class Chunk(_message.Message):
    __slots__ = ("bytes", "ended", "cut")
    BYTES_FIELD_NUMBER: _ClassVar[int]
    ENDED_FIELD_NUMBER: _ClassVar[int]
    CUT_FIELD_NUMBER: _ClassVar[int]
    bytes: bytes
    ended: bool
    cut: bool
    def __init__(self, bytes: _Optional[bytes] = ..., ended: _Optional[bool] = ..., cut: _Optional[bool] = ...) -> None: ...

class Terminal(_message.Message):
    __slots__ = ("columns", "rows")
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    columns: int
    rows: int
    def __init__(self, columns: _Optional[int] = ..., rows: _Optional[int] = ...) -> None: ...

class Exec(_message.Message):
    __slots__ = ("command", "cwd", "env", "user", "terminal", "timeout", "keep")
    class EnvEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    CWD_FIELD_NUMBER: _ClassVar[int]
    ENV_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    TERMINAL_FIELD_NUMBER: _ClassVar[int]
    TIMEOUT_FIELD_NUMBER: _ClassVar[int]
    AS_FIELD_NUMBER: _ClassVar[int]
    KEEP_FIELD_NUMBER: _ClassVar[int]
    command: _containers.RepeatedScalarFieldContainer[str]
    cwd: str
    env: _containers.ScalarMap[str, str]
    user: str
    terminal: Terminal
    timeout: int
    keep: bool
    def __init__(self, command: _Optional[_Iterable[str]] = ..., cwd: _Optional[str] = ..., env: _Optional[_Mapping[str, str]] = ..., user: _Optional[str] = ..., terminal: _Optional[_Union[Terminal, _Mapping]] = ..., timeout: _Optional[int] = ..., keep: _Optional[bool] = ..., **kwargs) -> None: ...

class Resize(_message.Message):
    __slots__ = ("columns", "rows")
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    columns: int
    rows: int
    def __init__(self, columns: _Optional[int] = ..., rows: _Optional[int] = ...) -> None: ...

class Typed(_message.Message):
    __slots__ = ("bytes", "resize", "signal", "end")
    BYTES_FIELD_NUMBER: _ClassVar[int]
    RESIZE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    bytes: bytes
    resize: Resize
    signal: Signal
    end: bool
    def __init__(self, bytes: _Optional[bytes] = ..., resize: _Optional[_Union[Resize, _Mapping]] = ..., signal: _Optional[_Union[Signal, str]] = ..., end: _Optional[bool] = ...) -> None: ...

class Exited(_message.Message):
    __slots__ = ("code", "signal")
    CODE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    code: int
    signal: str
    def __init__(self, code: _Optional[int] = ..., signal: _Optional[str] = ...) -> None: ...

class Written(_message.Message):
    __slots__ = ("output", "errors", "exited", "taken", "joined", "missed")
    OUTPUT_FIELD_NUMBER: _ClassVar[int]
    ERRORS_FIELD_NUMBER: _ClassVar[int]
    EXITED_FIELD_NUMBER: _ClassVar[int]
    TAKEN_FIELD_NUMBER: _ClassVar[int]
    JOINED_FIELD_NUMBER: _ClassVar[int]
    MISSED_FIELD_NUMBER: _ClassVar[int]
    output: bytes
    errors: bytes
    exited: Exited
    taken: Taken
    joined: Joined
    missed: int
    def __init__(self, output: _Optional[bytes] = ..., errors: _Optional[bytes] = ..., exited: _Optional[_Union[Exited, _Mapping]] = ..., taken: _Optional[_Union[Taken, _Mapping]] = ..., joined: _Optional[_Union[Joined, _Mapping]] = ..., missed: _Optional[int] = ...) -> None: ...

class Taken(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Joined(_message.Message):
    __slots__ = ("read",)
    READ_FIELD_NUMBER: _ClassVar[int]
    read: int
    def __init__(self, read: _Optional[int] = ...) -> None: ...

class Line(_message.Message):
    __slots__ = ("at", "stream", "line")
    class Stream(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STREAM_OUTPUT: _ClassVar[Line.Stream]
        STREAM_ERRORS: _ClassVar[Line.Stream]
    STREAM_OUTPUT: Line.Stream
    STREAM_ERRORS: Line.Stream
    AT_FIELD_NUMBER: _ClassVar[int]
    STREAM_FIELD_NUMBER: _ClassVar[int]
    LINE_FIELD_NUMBER: _ClassVar[int]
    at: _timestamp_pb2.Timestamp
    stream: Line.Stream
    line: str
    def __init__(self, at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., stream: _Optional[_Union[Line.Stream, str]] = ..., line: _Optional[str] = ...) -> None: ...

class ExecStart(_message.Message):
    __slots__ = ("machine", "exec")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    EXEC_FIELD_NUMBER: _ClassVar[int]
    machine: str
    exec: Exec
    def __init__(self, machine: _Optional[str] = ..., exec: _Optional[_Union[Exec, _Mapping]] = ...) -> None: ...

class ExecRequest(_message.Message):
    __slots__ = ("start", "typed")
    START_FIELD_NUMBER: _ClassVar[int]
    TYPED_FIELD_NUMBER: _ClassVar[int]
    start: ExecStart
    typed: Typed
    def __init__(self, start: _Optional[_Union[ExecStart, _Mapping]] = ..., typed: _Optional[_Union[Typed, _Mapping]] = ...) -> None: ...

class JoinStart(_message.Message):
    __slots__ = ("machine", "exec", "had")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    EXEC_FIELD_NUMBER: _ClassVar[int]
    HAD_FIELD_NUMBER: _ClassVar[int]
    machine: str
    exec: str
    had: int
    def __init__(self, machine: _Optional[str] = ..., exec: _Optional[str] = ..., had: _Optional[int] = ...) -> None: ...

class JoinRequest(_message.Message):
    __slots__ = ("start", "typed")
    START_FIELD_NUMBER: _ClassVar[int]
    TYPED_FIELD_NUMBER: _ClassVar[int]
    start: JoinStart
    typed: Typed
    def __init__(self, start: _Optional[_Union[JoinStart, _Mapping]] = ..., typed: _Optional[_Union[Typed, _Mapping]] = ...) -> None: ...

class ExecNameTaken(_message.Message):
    __slots__ = ("exec",)
    EXEC_FIELD_NUMBER: _ClassVar[int]
    exec: str
    def __init__(self, exec: _Optional[str] = ...) -> None: ...

class NoSuchExec(_message.Message):
    __slots__ = ("exec",)
    EXEC_FIELD_NUMBER: _ClassVar[int]
    exec: str
    def __init__(self, exec: _Optional[str] = ...) -> None: ...

class Port(_message.Message):
    __slots__ = ("port", "address")
    PORT_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    port: int
    address: str
    def __init__(self, port: _Optional[int] = ..., address: _Optional[str] = ...) -> None: ...

class TunnelStart(_message.Message):
    __slots__ = ("machine", "port", "socket", "halves")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    SOCKET_FIELD_NUMBER: _ClassVar[int]
    HALVES_FIELD_NUMBER: _ClassVar[int]
    machine: str
    port: Port
    socket: str
    halves: bool
    def __init__(self, machine: _Optional[str] = ..., port: _Optional[_Union[Port, _Mapping]] = ..., socket: _Optional[str] = ..., halves: _Optional[bool] = ...) -> None: ...

class TunnelRequest(_message.Message):
    __slots__ = ("start", "chunk")
    START_FIELD_NUMBER: _ClassVar[int]
    CHUNK_FIELD_NUMBER: _ClassVar[int]
    start: TunnelStart
    chunk: Chunk
    def __init__(self, start: _Optional[_Union[TunnelStart, _Mapping]] = ..., chunk: _Optional[_Union[Chunk, _Mapping]] = ...) -> None: ...

class LogsRequest(_message.Message):
    __slots__ = ("machine", "follow", "tail")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FOLLOW_FIELD_NUMBER: _ClassVar[int]
    TAIL_FIELD_NUMBER: _ClassVar[int]
    machine: str
    follow: bool
    tail: int
    def __init__(self, machine: _Optional[str] = ..., follow: _Optional[bool] = ..., tail: _Optional[int] = ...) -> None: ...

class CallStart(_message.Message):
    __slots__ = ("machine", "service", "method")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    METHOD_FIELD_NUMBER: _ClassVar[int]
    machine: str
    service: str
    method: str
    def __init__(self, machine: _Optional[str] = ..., service: _Optional[str] = ..., method: _Optional[str] = ...) -> None: ...

class CallRequest(_message.Message):
    __slots__ = ("start", "chunk")
    START_FIELD_NUMBER: _ClassVar[int]
    CHUNK_FIELD_NUMBER: _ClassVar[int]
    start: CallStart
    chunk: Chunk
    def __init__(self, start: _Optional[_Union[CallStart, _Mapping]] = ..., chunk: _Optional[_Union[Chunk, _Mapping]] = ...) -> None: ...

class EnvironmentRequest(_message.Message):
    __slots__ = ("machine", "environment")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ENVIRONMENT_FIELD_NUMBER: _ClassVar[int]
    machine: str
    environment: _model_pb2.Environment
    def __init__(self, machine: _Optional[str] = ..., environment: _Optional[_Union[_model_pb2.Environment, _Mapping]] = ...) -> None: ...

class ServicesRequest(_message.Message):
    __slots__ = ("machine", "services")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    SERVICES_FIELD_NUMBER: _ClassVar[int]
    machine: str
    services: _containers.RepeatedCompositeFieldContainer[_model_pb2.UsesService]
    def __init__(self, machine: _Optional[str] = ..., services: _Optional[_Iterable[_Union[_model_pb2.UsesService, _Mapping]]] = ...) -> None: ...

class Unreachable(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class NoSuchUser(_message.Message):
    __slots__ = ("user",)
    USER_FIELD_NUMBER: _ClassVar[int]
    user: str
    def __init__(self, user: _Optional[str] = ...) -> None: ...

class NothingListens(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoSuchService(_message.Message):
    __slots__ = ("service",)
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    service: str
    def __init__(self, service: _Optional[str] = ...) -> None: ...
