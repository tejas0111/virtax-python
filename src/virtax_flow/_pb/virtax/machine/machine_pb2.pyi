from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Architecture(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ARCHITECTURE_X86_64: _ClassVar[Architecture]
    ARCHITECTURE_ARM64: _ClassVar[Architecture]

class InterruptController(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INTERRUPT_CONTROLLER_GIC_V3: _ClassVar[InterruptController]
    INTERRUPT_CONTROLLER_GIC_V2: _ClassVar[InterruptController]

class Phase(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PHASE_STOPPED: _ClassVar[Phase]
    PHASE_RUNNING: _ClassVar[Phase]
    PHASE_PAUSED: _ClassVar[Phase]
    PHASE_HIBERNATED: _ClassVar[Phase]
ARCHITECTURE_X86_64: Architecture
ARCHITECTURE_ARM64: Architecture
INTERRUPT_CONTROLLER_GIC_V3: InterruptController
INTERRUPT_CONTROLLER_GIC_V2: InterruptController
PHASE_STOPPED: Phase
PHASE_RUNNING: Phase
PHASE_PAUSED: Phase
PHASE_HIBERNATED: Phase

class Block(_message.Message):
    __slots__ = ("name", "volume")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VOLUME_FIELD_NUMBER: _ClassVar[int]
    name: str
    volume: str
    def __init__(self, name: _Optional[str] = ..., volume: _Optional[str] = ...) -> None: ...

class Net(_message.Message):
    __slots__ = ("name", "address")
    NAME_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    name: str
    address: str
    def __init__(self, name: _Optional[str] = ..., address: _Optional[str] = ...) -> None: ...

class Boot(_message.Message):
    __slots__ = ("by", "block")
    class By(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        BY_KERNEL: _ClassVar[Boot.By]
        BY_FIRMWARE: _ClassVar[Boot.By]
    BY_KERNEL: Boot.By
    BY_FIRMWARE: Boot.By
    BY_FIELD_NUMBER: _ClassVar[int]
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    by: Boot.By
    block: str
    def __init__(self, by: _Optional[_Union[Boot.By, str]] = ..., block: _Optional[str] = ...) -> None: ...

class Most(_message.Message):
    __slots__ = ("cpus", "memory")
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    memory: int
    def __init__(self, cpus: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...

class Machine(_message.Message):
    __slots__ = ("id", "cpus", "memory", "most", "blocks", "boot", "nets")
    ID_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    BLOCKS_FIELD_NUMBER: _ClassVar[int]
    BOOT_FIELD_NUMBER: _ClassVar[int]
    NETS_FIELD_NUMBER: _ClassVar[int]
    id: str
    cpus: int
    memory: int
    most: Most
    blocks: _containers.RepeatedCompositeFieldContainer[Block]
    boot: Boot
    nets: _containers.RepeatedCompositeFieldContainer[Net]
    def __init__(self, id: _Optional[str] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ..., most: _Optional[_Union[Most, _Mapping]] = ..., blocks: _Optional[_Iterable[_Union[Block, _Mapping]]] = ..., boot: _Optional[_Union[Boot, _Mapping]] = ..., nets: _Optional[_Iterable[_Union[Net, _Mapping]]] = ...) -> None: ...

class NoBootBlock(_message.Message):
    __slots__ = ("block",)
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    block: str
    def __init__(self, block: _Optional[str] = ...) -> None: ...

class NoSuchMachine(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class WrongPhase(_message.Message):
    __slots__ = ("phase", "toward")
    PHASE_FIELD_NUMBER: _ClassVar[int]
    TOWARD_FIELD_NUMBER: _ClassVar[int]
    phase: Phase
    toward: Phase
    def __init__(self, phase: _Optional[_Union[Phase, str]] = ..., toward: _Optional[_Union[Phase, str]] = ...) -> None: ...

class NameInUse(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class NoSuchDevice(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class NotAStep(_message.Message):
    __slots__ = ("below", "above")
    BELOW_FIELD_NUMBER: _ClassVar[int]
    ABOVE_FIELD_NUMBER: _ClassVar[int]
    below: int
    above: int
    def __init__(self, below: _Optional[int] = ..., above: _Optional[int] = ...) -> None: ...

class NotASignal(_message.Message):
    __slots__ = ("signal",)
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    signal: str
    def __init__(self, signal: _Optional[str] = ...) -> None: ...

class OverMost(_message.Message):
    __slots__ = ("most",)
    MOST_FIELD_NUMBER: _ClassVar[int]
    most: Most
    def __init__(self, most: _Optional[_Union[Most, _Mapping]] = ...) -> None: ...

class WrongFittings(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoTap(_message.Message):
    __slots__ = ("net",)
    NET_FIELD_NUMBER: _ClassVar[int]
    net: str
    def __init__(self, net: _Optional[str] = ...) -> None: ...

class BootBlockStays(_message.Message):
    __slots__ = ("block",)
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    block: str
    def __init__(self, block: _Optional[str] = ...) -> None: ...

class CannotStart(_message.Message):
    __slots__ = ("why",)
    WHY_FIELD_NUMBER: _ClassVar[int]
    why: str
    def __init__(self, why: _Optional[str] = ...) -> None: ...

class CannotSave(_message.Message):
    __slots__ = ("why",)
    WHY_FIELD_NUMBER: _ClassVar[int]
    why: str
    def __init__(self, why: _Optional[str] = ...) -> None: ...
