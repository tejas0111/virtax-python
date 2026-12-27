from virtax_flow._pb.virtax.cluster import cluster_pb2 as _cluster_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class LearnRequest(_message.Message):
    __slots__ = ("changes", "raft", "entries")
    CHANGES_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    changes: _containers.RepeatedCompositeFieldContainer[_cluster_pb2.Agreed]
    raft: bytes
    entries: _containers.RepeatedScalarFieldContainer[bytes]
    def __init__(self, changes: _Optional[_Iterable[_Union[_cluster_pb2.Agreed, _Mapping]]] = ..., raft: _Optional[bytes] = ..., entries: _Optional[_Iterable[bytes]] = ...) -> None: ...

class LearnAnswer(_message.Message):
    __slots__ = ("at", "raft", "reads_compact")
    AT_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    READS_COMPACT_FIELD_NUMBER: _ClassVar[int]
    at: int
    raft: bytes
    reads_compact: bool
    def __init__(self, at: _Optional[int] = ..., raft: _Optional[bytes] = ..., reads_compact: _Optional[bool] = ...) -> None: ...

class CompactEntry(_message.Message):
    __slots__ = ("term", "leader", "index", "blank", "proposed", "membership")
    class Blank(_message.Message):
        __slots__ = ()
        def __init__(self) -> None: ...
    class Proposed(_message.Message):
        __slots__ = ("change", "trace")
        FROM_FIELD_NUMBER: _ClassVar[int]
        CHANGE_FIELD_NUMBER: _ClassVar[int]
        TRACE_FIELD_NUMBER: _ClassVar[int]
        change: bytes
        trace: _cluster_pb2.TraceContext
        def __init__(self, change: _Optional[bytes] = ..., trace: _Optional[_Union[_cluster_pb2.TraceContext, _Mapping]] = ..., **kwargs) -> None: ...
    TERM_FIELD_NUMBER: _ClassVar[int]
    LEADER_FIELD_NUMBER: _ClassVar[int]
    INDEX_FIELD_NUMBER: _ClassVar[int]
    BLANK_FIELD_NUMBER: _ClassVar[int]
    PROPOSED_FIELD_NUMBER: _ClassVar[int]
    MEMBERSHIP_FIELD_NUMBER: _ClassVar[int]
    term: int
    leader: int
    index: int
    blank: CompactEntry.Blank
    proposed: CompactEntry.Proposed
    membership: bytes
    def __init__(self, term: _Optional[int] = ..., leader: _Optional[int] = ..., index: _Optional[int] = ..., blank: _Optional[_Union[CompactEntry.Blank, _Mapping]] = ..., proposed: _Optional[_Union[CompactEntry.Proposed, _Mapping]] = ..., membership: _Optional[bytes] = ...) -> None: ...

class RestoreRequest(_message.Message):
    __slots__ = ("state", "at", "raft")
    STATE_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    state: bytes
    at: int
    raft: bytes
    def __init__(self, state: _Optional[bytes] = ..., at: _Optional[int] = ..., raft: _Optional[bytes] = ...) -> None: ...

class RestorePiece(_message.Message):
    __slots__ = ("header", "rows", "trailer")
    HEADER_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    TRAILER_FIELD_NUMBER: _ClassVar[int]
    header: RestoreHeader
    rows: RestoredRows
    trailer: RestoreTrailer
    def __init__(self, header: _Optional[_Union[RestoreHeader, _Mapping]] = ..., rows: _Optional[_Union[RestoredRows, _Mapping]] = ..., trailer: _Optional[_Union[RestoreTrailer, _Mapping]] = ...) -> None: ...

class RestoreHeader(_message.Message):
    __slots__ = ("raft", "at", "rules")
    RAFT_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    RULES_FIELD_NUMBER: _ClassVar[int]
    raft: bytes
    at: int
    rules: int
    def __init__(self, raft: _Optional[bytes] = ..., at: _Optional[int] = ..., rules: _Optional[int] = ...) -> None: ...

class RestoredRows(_message.Message):
    __slots__ = ("rows",)
    ROWS_FIELD_NUMBER: _ClassVar[int]
    rows: _containers.RepeatedCompositeFieldContainer[RestoredRow]
    def __init__(self, rows: _Optional[_Iterable[_Union[RestoredRow, _Mapping]]] = ...) -> None: ...

class RestoredRow(_message.Message):
    __slots__ = ("kind", "key", "record")
    KIND_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    RECORD_FIELD_NUMBER: _ClassVar[int]
    kind: str
    key: bytes
    record: bytes
    def __init__(self, kind: _Optional[str] = ..., key: _Optional[bytes] = ..., record: _Optional[bytes] = ...) -> None: ...

class RestoreTrailer(_message.Message):
    __slots__ = ("counts", "sha256")
    COUNTS_FIELD_NUMBER: _ClassVar[int]
    SHA256_FIELD_NUMBER: _ClassVar[int]
    counts: _containers.RepeatedCompositeFieldContainer[RestoredCount]
    sha256: bytes
    def __init__(self, counts: _Optional[_Iterable[_Union[RestoredCount, _Mapping]]] = ..., sha256: _Optional[bytes] = ...) -> None: ...

class RestoredCount(_message.Message):
    __slots__ = ("kind", "rows")
    KIND_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    kind: str
    rows: int
    def __init__(self, kind: _Optional[str] = ..., rows: _Optional[int] = ...) -> None: ...

class RestoreAnswer(_message.Message):
    __slots__ = ("at", "raft")
    AT_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    at: int
    raft: bytes
    def __init__(self, at: _Optional[int] = ..., raft: _Optional[bytes] = ...) -> None: ...

class VoteRequest(_message.Message):
    __slots__ = ("raft",)
    FOR_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    raft: bytes
    def __init__(self, raft: _Optional[bytes] = ..., **kwargs) -> None: ...

class VoteAnswer(_message.Message):
    __slots__ = ("granted", "raft")
    GRANTED_FIELD_NUMBER: _ClassVar[int]
    RAFT_FIELD_NUMBER: _ClassVar[int]
    granted: bool
    raft: bytes
    def __init__(self, granted: _Optional[bool] = ..., raft: _Optional[bytes] = ...) -> None: ...
