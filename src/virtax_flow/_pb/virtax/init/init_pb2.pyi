import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class WhenItEnds(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WHEN_IT_ENDS_STOP: _ClassVar[WhenItEnds]
    WHEN_IT_ENDS_RESTART: _ClassVar[WhenItEnds]
    WHEN_IT_ENDS_RESTART_ON_FAILURE: _ClassVar[WhenItEnds]

class Signal(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIGNAL_INT: _ClassVar[Signal]
    SIGNAL_TERM: _ClassVar[Signal]
    SIGNAL_KILL: _ClassVar[Signal]
    SIGNAL_HUP: _ClassVar[Signal]

class Stream(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STREAM_OUTPUT: _ClassVar[Stream]
    STREAM_ERRORS: _ClassVar[Stream]

class Hook(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    HOOK_BEFORE_CAPTURE: _ClassVar[Hook]
    HOOK_AFTER_START_FROM_POINT: _ClassVar[Hook]
    HOOK_AFTER_WAKE: _ClassVar[Hook]
WHEN_IT_ENDS_STOP: WhenItEnds
WHEN_IT_ENDS_RESTART: WhenItEnds
WHEN_IT_ENDS_RESTART_ON_FAILURE: WhenItEnds
SIGNAL_INT: Signal
SIGNAL_TERM: Signal
SIGNAL_KILL: Signal
SIGNAL_HUP: Signal
STREAM_OUTPUT: Stream
STREAM_ERRORS: Stream
HOOK_BEFORE_CAPTURE: Hook
HOOK_AFTER_START_FROM_POINT: Hook
HOOK_AFTER_WAKE: Hook

class Chunk(_message.Message):
    __slots__ = ("bytes", "ended", "cut")
    BYTES_FIELD_NUMBER: _ClassVar[int]
    ENDED_FIELD_NUMBER: _ClassVar[int]
    CUT_FIELD_NUMBER: _ClassVar[int]
    bytes: bytes
    ended: bool
    cut: bool
    def __init__(self, bytes: _Optional[bytes] = ..., ended: _Optional[bool] = ..., cut: _Optional[bool] = ...) -> None: ...

class Run(_message.Message):
    __slots__ = ("command", "args", "workdir", "user", "when_it_ends", "stop_signal")
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    ARGS_FIELD_NUMBER: _ClassVar[int]
    WORKDIR_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    WHEN_IT_ENDS_FIELD_NUMBER: _ClassVar[int]
    STOP_SIGNAL_FIELD_NUMBER: _ClassVar[int]
    command: _containers.RepeatedScalarFieldContainer[str]
    args: _containers.RepeatedScalarFieldContainer[str]
    workdir: str
    user: str
    when_it_ends: WhenItEnds
    stop_signal: str
    def __init__(self, command: _Optional[_Iterable[str]] = ..., args: _Optional[_Iterable[str]] = ..., workdir: _Optional[str] = ..., user: _Optional[str] = ..., when_it_ends: _Optional[_Union[WhenItEnds, str]] = ..., stop_signal: _Optional[str] = ...) -> None: ...

class File(_message.Message):
    __slots__ = ("path", "bytes", "mode", "user")
    PATH_FIELD_NUMBER: _ClassVar[int]
    BYTES_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    path: str
    bytes: bytes
    mode: int
    user: str
    def __init__(self, path: _Optional[str] = ..., bytes: _Optional[bytes] = ..., mode: _Optional[int] = ..., user: _Optional[str] = ...) -> None: ...

class Mount(_message.Message):
    __slots__ = ("block", "at")
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    block: str
    at: str
    def __init__(self, block: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...

class UsesService(_message.Message):
    __slots__ = ("service", "config")
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    service: str
    config: str
    def __init__(self, service: _Optional[str] = ..., config: _Optional[str] = ...) -> None: ...

class NetSettings(_message.Message):
    __slots__ = ("net", "address", "gateway", "largest", "name_servers", "routes", "former")
    NET_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    LARGEST_FIELD_NUMBER: _ClassVar[int]
    NAME_SERVERS_FIELD_NUMBER: _ClassVar[int]
    ROUTES_FIELD_NUMBER: _ClassVar[int]
    FORMER_FIELD_NUMBER: _ClassVar[int]
    net: str
    address: str
    gateway: str
    largest: int
    name_servers: _containers.RepeatedScalarFieldContainer[str]
    routes: _containers.RepeatedScalarFieldContainer[str]
    former: str
    def __init__(self, net: _Optional[str] = ..., address: _Optional[str] = ..., gateway: _Optional[str] = ..., largest: _Optional[int] = ..., name_servers: _Optional[_Iterable[str]] = ..., routes: _Optional[_Iterable[str]] = ..., former: _Optional[str] = ...) -> None: ...

class BeginRequest(_message.Message):
    __slots__ = ("run", "env", "files", "mounts", "services", "machine", "nets", "name")
    class EnvEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: bytes
        def __init__(self, key: _Optional[str] = ..., value: _Optional[bytes] = ...) -> None: ...
    RUN_FIELD_NUMBER: _ClassVar[int]
    ENV_FIELD_NUMBER: _ClassVar[int]
    FILES_FIELD_NUMBER: _ClassVar[int]
    MOUNTS_FIELD_NUMBER: _ClassVar[int]
    SERVICES_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NETS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    run: Run
    env: _containers.ScalarMap[str, bytes]
    files: _containers.RepeatedCompositeFieldContainer[File]
    mounts: _containers.RepeatedCompositeFieldContainer[Mount]
    services: _containers.RepeatedCompositeFieldContainer[UsesService]
    machine: str
    nets: _containers.RepeatedCompositeFieldContainer[NetSettings]
    name: str
    def __init__(self, run: _Optional[_Union[Run, _Mapping]] = ..., env: _Optional[_Mapping[str, bytes]] = ..., files: _Optional[_Iterable[_Union[File, _Mapping]]] = ..., mounts: _Optional[_Iterable[_Union[Mount, _Mapping]]] = ..., services: _Optional[_Iterable[_Union[UsesService, _Mapping]]] = ..., machine: _Optional[str] = ..., nets: _Optional[_Iterable[_Union[NetSettings, _Mapping]]] = ..., name: _Optional[str] = ...) -> None: ...

class BeginAnswer(_message.Message):
    __slots__ = ("began", "unset")
    BEGAN_FIELD_NUMBER: _ClassVar[int]
    UNSET_FIELD_NUMBER: _ClassVar[int]
    began: str
    unset: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, began: _Optional[str] = ..., unset: _Optional[_Iterable[str]] = ...) -> None: ...

class Terminal(_message.Message):
    __slots__ = ("columns", "rows")
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    columns: int
    rows: int
    def __init__(self, columns: _Optional[int] = ..., rows: _Optional[int] = ...) -> None: ...

class Resize(_message.Message):
    __slots__ = ("columns", "rows")
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    columns: int
    rows: int
    def __init__(self, columns: _Optional[int] = ..., rows: _Optional[int] = ...) -> None: ...

class Typed(_message.Message):
    __slots__ = ("chunk", "resize", "signal", "end")
    CHUNK_FIELD_NUMBER: _ClassVar[int]
    RESIZE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    chunk: Chunk
    resize: Resize
    signal: Signal
    end: bool
    def __init__(self, chunk: _Optional[_Union[Chunk, _Mapping]] = ..., resize: _Optional[_Union[Resize, _Mapping]] = ..., signal: _Optional[_Union[Signal, str]] = ..., end: _Optional[bool] = ...) -> None: ...

class ExecRequest(_message.Message):
    __slots__ = ("command", "cwd", "env", "user", "terminal", "timeout", "typed", "keep", "name")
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
    TYPED_FIELD_NUMBER: _ClassVar[int]
    KEEP_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    command: _containers.RepeatedScalarFieldContainer[str]
    cwd: str
    env: _containers.ScalarMap[str, str]
    user: str
    terminal: Terminal
    timeout: float
    typed: Typed
    keep: bool
    name: str
    def __init__(self, command: _Optional[_Iterable[str]] = ..., cwd: _Optional[str] = ..., env: _Optional[_Mapping[str, str]] = ..., user: _Optional[str] = ..., terminal: _Optional[_Union[Terminal, _Mapping]] = ..., timeout: _Optional[float] = ..., typed: _Optional[_Union[Typed, _Mapping]] = ..., keep: _Optional[bool] = ..., name: _Optional[str] = ...) -> None: ...

class JoinRequest(_message.Message):
    __slots__ = ("exec", "typed", "had")
    EXEC_FIELD_NUMBER: _ClassVar[int]
    TYPED_FIELD_NUMBER: _ClassVar[int]
    HAD_FIELD_NUMBER: _ClassVar[int]
    exec: str
    typed: Typed
    had: int
    def __init__(self, exec: _Optional[str] = ..., typed: _Optional[_Union[Typed, _Mapping]] = ..., had: _Optional[int] = ...) -> None: ...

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

class ForgetRequest(_message.Message):
    __slots__ = ("exec",)
    EXEC_FIELD_NUMBER: _ClassVar[int]
    exec: str
    def __init__(self, exec: _Optional[str] = ...) -> None: ...

class ForgetAnswer(_message.Message):
    __slots__ = ("forgotten",)
    FORGOTTEN_FIELD_NUMBER: _ClassVar[int]
    forgotten: bool
    def __init__(self, forgotten: _Optional[bool] = ...) -> None: ...

class Taken(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Joined(_message.Message):
    __slots__ = ("read",)
    READ_FIELD_NUMBER: _ClassVar[int]
    read: int
    def __init__(self, read: _Optional[int] = ...) -> None: ...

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

class Port(_message.Message):
    __slots__ = ("port", "address")
    PORT_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    port: int
    address: str
    def __init__(self, port: _Optional[int] = ..., address: _Optional[str] = ...) -> None: ...

class Place(_message.Message):
    __slots__ = ("port", "socket")
    PORT_FIELD_NUMBER: _ClassVar[int]
    SOCKET_FIELD_NUMBER: _ClassVar[int]
    port: Port
    socket: str
    def __init__(self, port: _Optional[_Union[Port, _Mapping]] = ..., socket: _Optional[str] = ...) -> None: ...

class TunnelRequest(_message.Message):
    __slots__ = ("to", "sent", "halves")
    TO_FIELD_NUMBER: _ClassVar[int]
    SENT_FIELD_NUMBER: _ClassVar[int]
    AS_FIELD_NUMBER: _ClassVar[int]
    HALVES_FIELD_NUMBER: _ClassVar[int]
    to: Place
    sent: Chunk
    halves: bool
    def __init__(self, to: _Optional[_Union[Place, _Mapping]] = ..., sent: _Optional[_Union[Chunk, _Mapping]] = ..., halves: _Optional[bool] = ..., **kwargs) -> None: ...

class ListenRequest(_message.Message):
    __slots__ = ("at",)
    AT_FIELD_NUMBER: _ClassVar[int]
    FOR_FIELD_NUMBER: _ClassVar[int]
    AS_FIELD_NUMBER: _ClassVar[int]
    at: Place
    def __init__(self, at: _Optional[_Union[Place, _Mapping]] = ..., **kwargs) -> None: ...

class ListenAnswer(_message.Message):
    __slots__ = ("connection",)
    CONNECTION_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    connection: str
    def __init__(self, connection: _Optional[str] = ..., **kwargs) -> None: ...

class AcceptRequest(_message.Message):
    __slots__ = ("connection", "sent", "halves")
    CONNECTION_FIELD_NUMBER: _ClassVar[int]
    SENT_FIELD_NUMBER: _ClassVar[int]
    HALVES_FIELD_NUMBER: _ClassVar[int]
    connection: str
    sent: Chunk
    halves: bool
    def __init__(self, connection: _Optional[str] = ..., sent: _Optional[_Union[Chunk, _Mapping]] = ..., halves: _Optional[bool] = ...) -> None: ...

class LogsRequest(_message.Message):
    __slots__ = ("follow", "tail")
    FOLLOW_FIELD_NUMBER: _ClassVar[int]
    TAIL_FIELD_NUMBER: _ClassVar[int]
    follow: bool
    tail: int
    def __init__(self, follow: _Optional[bool] = ..., tail: _Optional[int] = ...) -> None: ...

class Line(_message.Message):
    __slots__ = ("at", "stream", "line")
    AT_FIELD_NUMBER: _ClassVar[int]
    STREAM_FIELD_NUMBER: _ClassVar[int]
    LINE_FIELD_NUMBER: _ClassVar[int]
    at: _timestamp_pb2.Timestamp
    stream: Stream
    line: str
    def __init__(self, at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., stream: _Optional[_Union[Stream, str]] = ..., line: _Optional[str] = ...) -> None: ...

class CallRequest(_message.Message):
    __slots__ = ("service", "method", "said")
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    METHOD_FIELD_NUMBER: _ClassVar[int]
    SAID_FIELD_NUMBER: _ClassVar[int]
    service: str
    method: str
    said: Chunk
    def __init__(self, service: _Optional[str] = ..., method: _Optional[str] = ..., said: _Optional[_Union[Chunk, _Mapping]] = ...) -> None: ...

class ToldRequest(_message.Message):
    __slots__ = ("moment",)
    MOMENT_FIELD_NUMBER: _ClassVar[int]
    moment: Hook
    def __init__(self, moment: _Optional[_Union[Hook, str]] = ...) -> None: ...

class ToldAnswer(_message.Message):
    __slots__ = ("answered",)
    ANSWERED_FIELD_NUMBER: _ClassVar[int]
    answered: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, answered: _Optional[_Iterable[str]] = ...) -> None: ...

class EndedRequest(_message.Message):
    __slots__ = ("after",)
    AFTER_FIELD_NUMBER: _ClassVar[int]
    after: int
    def __init__(self, after: _Optional[int] = ...) -> None: ...

class EndedAnswer(_message.Message):
    __slots__ = ("end",)
    END_FIELD_NUMBER: _ClassVar[int]
    end: End
    def __init__(self, end: _Optional[_Union[End, _Mapping]] = ...) -> None: ...

class End(_message.Message):
    __slots__ = ("number", "code", "signal", "goes_off")
    NUMBER_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    GOES_OFF_FIELD_NUMBER: _ClassVar[int]
    number: int
    code: int
    signal: str
    goes_off: bool
    def __init__(self, number: _Optional[int] = ..., code: _Optional[int] = ..., signal: _Optional[str] = ..., goes_off: _Optional[bool] = ...) -> None: ...

class StopRequest(_message.Message):
    __slots__ = ("grace",)
    GRACE_FIELD_NUMBER: _ClassVar[int]
    grace: float
    def __init__(self, grace: _Optional[float] = ...) -> None: ...

class StopAnswer(_message.Message):
    __slots__ = ("stopped",)
    STOPPED_FIELD_NUMBER: _ClassVar[int]
    stopped: bool
    def __init__(self, stopped: _Optional[bool] = ...) -> None: ...

class NoSuchService(_message.Message):
    __slots__ = ("service",)
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    service: str
    def __init__(self, service: _Optional[str] = ...) -> None: ...

class NoSuchUser(_message.Message):
    __slots__ = ("user",)
    USER_FIELD_NUMBER: _ClassVar[int]
    user: str
    def __init__(self, user: _Optional[str] = ...) -> None: ...

class InUse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NotAllowed(_message.Message):
    __slots__ = ("user",)
    USER_FIELD_NUMBER: _ClassVar[int]
    user: str
    def __init__(self, user: _Optional[str] = ...) -> None: ...

class NoUserSaid(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoSuchConnection(_message.Message):
    __slots__ = ("connection",)
    CONNECTION_FIELD_NUMBER: _ClassVar[int]
    connection: str
    def __init__(self, connection: _Optional[str] = ...) -> None: ...

class NothingListens(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DiskBusy(_message.Message):
    __slots__ = ("block", "at")
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    block: str
    at: str
    def __init__(self, block: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...
