from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class StoredLayerName(_message.Message):
    __slots__ = ("disk", "memory", "state")
    DISK_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    memory: str
    state: str
    def __init__(self, disk: _Optional[str] = ..., memory: _Optional[str] = ..., state: _Optional[str] = ...) -> None: ...

class ChainLayer(_message.Message):
    __slots__ = ("layer",)
    class Is(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        IS_FROZEN: _ClassVar[ChainLayer.Is]
        IS_LIVE: _ClassVar[ChainLayer.Is]
    IS_FROZEN: ChainLayer.Is
    IS_LIVE: ChainLayer.Is
    LAYER_FIELD_NUMBER: _ClassVar[int]
    IS_FIELD_NUMBER: _ClassVar[int]
    layer: str
    def __init__(self, layer: _Optional[str] = ..., **kwargs) -> None: ...

class Volume(_message.Message):
    __slots__ = ("name", "size", "chain", "open", "held", "left", "captures", "lost")
    NAME_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    OPEN_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    LEFT_FIELD_NUMBER: _ClassVar[int]
    CAPTURES_FIELD_NUMBER: _ClassVar[int]
    LOST_FIELD_NUMBER: _ClassVar[int]
    name: str
    size: int
    chain: _containers.RepeatedCompositeFieldContainer[ChainLayer]
    open: str
    held: str
    left: LiveLeft
    captures: _containers.RepeatedCompositeFieldContainer[HeldCapture]
    lost: str
    def __init__(self, name: _Optional[str] = ..., size: _Optional[int] = ..., chain: _Optional[_Iterable[_Union[ChainLayer, _Mapping]]] = ..., open: _Optional[str] = ..., held: _Optional[str] = ..., left: _Optional[_Union[LiveLeft, _Mapping]] = ..., captures: _Optional[_Iterable[_Union[HeldCapture, _Mapping]]] = ..., lost: _Optional[str] = ...) -> None: ...

class HeldCapture(_message.Message):
    __slots__ = ("disk", "asked", "left")
    DISK_FIELD_NUMBER: _ClassVar[int]
    ASKED_FIELD_NUMBER: _ClassVar[int]
    LEFT_FIELD_NUMBER: _ClassVar[int]
    disk: str
    asked: str
    left: _containers.RepeatedCompositeFieldContainer[LeftLayer]
    def __init__(self, disk: _Optional[str] = ..., asked: _Optional[str] = ..., left: _Optional[_Iterable[_Union[LeftLayer, _Mapping]]] = ...) -> None: ...

class LeftLayer(_message.Message):
    __slots__ = ("layer", "under")
    LAYER_FIELD_NUMBER: _ClassVar[int]
    UNDER_FIELD_NUMBER: _ClassVar[int]
    layer: str
    under: str
    def __init__(self, layer: _Optional[str] = ..., under: _Optional[str] = ...) -> None: ...

class LiveLeft(_message.Message):
    __slots__ = ("layer", "end", "sequence")
    LAYER_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    layer: str
    end: int
    sequence: int
    def __init__(self, layer: _Optional[str] = ..., end: _Optional[int] = ..., sequence: _Optional[int] = ...) -> None: ...

class Segment(_message.Message):
    __slots__ = ("on", "at", "free", "held", "sealed")
    class Free(_message.Message):
        __slots__ = ()
        def __init__(self) -> None: ...
    class Held(_message.Message):
        __slots__ = ("by", "layer", "incarnation", "sequence")
        BY_FIELD_NUMBER: _ClassVar[int]
        LAYER_FIELD_NUMBER: _ClassVar[int]
        INCARNATION_FIELD_NUMBER: _ClassVar[int]
        SEQUENCE_FIELD_NUMBER: _ClassVar[int]
        by: str
        layer: StoredLayerName
        incarnation: int
        sequence: int
        def __init__(self, by: _Optional[str] = ..., layer: _Optional[_Union[StoredLayerName, _Mapping]] = ..., incarnation: _Optional[int] = ..., sequence: _Optional[int] = ...) -> None: ...
    class Sealed(_message.Message):
        __slots__ = ("layer",)
        LAYER_FIELD_NUMBER: _ClassVar[int]
        layer: StoredLayerName
        def __init__(self, layer: _Optional[_Union[StoredLayerName, _Mapping]] = ...) -> None: ...
    ON_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    FREE_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    on: str
    at: int
    free: Segment.Free
    held: Segment.Held
    sealed: Segment.Sealed
    def __init__(self, on: _Optional[str] = ..., at: _Optional[int] = ..., free: _Optional[_Union[Segment.Free, _Mapping]] = ..., held: _Optional[_Union[Segment.Held, _Mapping]] = ..., sealed: _Optional[_Union[Segment.Sealed, _Mapping]] = ...) -> None: ...

class StoredLayer(_message.Message):
    __slots__ = ("layer", "whole", "here")
    LAYER_FIELD_NUMBER: _ClassVar[int]
    WHOLE_FIELD_NUMBER: _ClassVar[int]
    HERE_FIELD_NUMBER: _ClassVar[int]
    layer: StoredLayerName
    whole: bool
    here: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, layer: _Optional[_Union[StoredLayerName, _Mapping]] = ..., whole: _Optional[bool] = ..., here: _Optional[_Iterable[str]] = ...) -> None: ...

class MemoryRegion(_message.Message):
    __slots__ = ("at", "size", "layers")
    AT_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    LAYERS_FIELD_NUMBER: _ClassVar[int]
    at: int
    size: int
    layers: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, at: _Optional[int] = ..., size: _Optional[int] = ..., layers: _Optional[_Iterable[str]] = ...) -> None: ...

class TakenDisk(_message.Message):
    __slots__ = ("name", "volume", "top")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VOLUME_FIELD_NUMBER: _ClassVar[int]
    TOP_FIELD_NUMBER: _ClassVar[int]
    name: str
    volume: str
    top: str
    def __init__(self, name: _Optional[str] = ..., volume: _Optional[str] = ..., top: _Optional[str] = ...) -> None: ...

class Taken(_message.Message):
    __slots__ = ("memory", "disks")
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    memory: _containers.RepeatedCompositeFieldContainer[MemoryRegion]
    disks: _containers.RepeatedCompositeFieldContainer[TakenDisk]
    def __init__(self, memory: _Optional[_Iterable[_Union[MemoryRegion, _Mapping]]] = ..., disks: _Optional[_Iterable[_Union[TakenDisk, _Mapping]]] = ...) -> None: ...

class PointTaken(_message.Message):
    __slots__ = ("point", "taken", "kept", "machine")
    POINT_FIELD_NUMBER: _ClassVar[int]
    TAKEN_FIELD_NUMBER: _ClassVar[int]
    KEPT_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    point: str
    taken: Taken
    kept: bool
    machine: str
    def __init__(self, point: _Optional[str] = ..., taken: _Optional[_Union[Taken, _Mapping]] = ..., kept: _Optional[bool] = ..., machine: _Optional[str] = ...) -> None: ...

class MachineRegion(_message.Message):
    __slots__ = ("machine", "at", "size", "layers")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    LAYERS_FIELD_NUMBER: _ClassVar[int]
    machine: str
    at: int
    size: int
    layers: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, machine: _Optional[str] = ..., at: _Optional[int] = ..., size: _Optional[int] = ..., layers: _Optional[_Iterable[str]] = ...) -> None: ...
