from virtax_flow._pb.virtax.cluster import cluster_pb2 as _cluster_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Chunk(_message.Message):
    __slots__ = ("bytes",)
    BYTES_FIELD_NUMBER: _ClassVar[int]
    bytes: bytes
    def __init__(self, bytes: _Optional[bytes] = ...) -> None: ...

class CreateRequest(_message.Message):
    __slots__ = ("start", "described", "devices", "on")
    START_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    DEVICES_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    start: _model_pb2.Start
    described: _model_pb2.Described
    devices: _containers.RepeatedCompositeFieldContainer[_model_pb2.Device]
    on: str
    def __init__(self, start: _Optional[_Union[_model_pb2.Start, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., devices: _Optional[_Iterable[_Union[_model_pb2.Device, _Mapping]]] = ..., on: _Optional[str] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class ListRequest(_message.Message):
    __slots__ = ("on", "phase", "kind", "network", "disk", "matching")
    ON_FIELD_NUMBER: _ClassVar[int]
    PHASE_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    on: str
    phase: _machine_pb2.Phase
    kind: _model_pb2.Kind
    network: str
    disk: str
    matching: _model_pb2.Matching
    def __init__(self, on: _Optional[str] = ..., phase: _Optional[_Union[_machine_pb2.Phase, str]] = ..., kind: _Optional[_Union[_model_pb2.Kind, str]] = ..., network: _Optional[str] = ..., disk: _Optional[str] = ..., matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListAnswer(_message.Message):
    __slots__ = ("machines",)
    MACHINES_FIELD_NUMBER: _ClassVar[int]
    machines: _containers.RepeatedCompositeFieldContainer[_cluster_pb2.Placed]
    def __init__(self, machines: _Optional[_Iterable[_Union[_cluster_pb2.Placed, _Mapping]]] = ...) -> None: ...

class UpdateRequest(_message.Message):
    __slots__ = ("machine", "described")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    machine: str
    described: _model_pb2.Described
    def __init__(self, machine: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class RemoveAnswer(_message.Message):
    __slots__ = ("removed", "left")
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    LEFT_FIELD_NUMBER: _ClassVar[int]
    removed: str
    left: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, removed: _Optional[str] = ..., left: _Optional[_Iterable[str]] = ...) -> None: ...

class StartRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class StopRequest(_message.Message):
    __slots__ = ("machine", "force", "grace")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FORCE_FIELD_NUMBER: _ClassVar[int]
    GRACE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    force: bool
    grace: int
    def __init__(self, machine: _Optional[str] = ..., force: _Optional[bool] = ..., grace: _Optional[int] = ...) -> None: ...

class PauseRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class ResumeRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class HibernateRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class WakeRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class NotBuilt(_message.Message):
    __slots__ = ("what",)
    WHAT_FIELD_NUMBER: _ClassVar[int]
    what: str
    def __init__(self, what: _Optional[str] = ...) -> None: ...

class CaptureRequest(_message.Message):
    __slots__ = ("machine", "described")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    machine: str
    described: _model_pb2.Described
    def __init__(self, machine: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class MoveRequest(_message.Message):
    __slots__ = ("machine", "to", "held_still_at_most")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    HELD_STILL_AT_MOST_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    held_still_at_most: int
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., held_still_at_most: _Optional[int] = ...) -> None: ...

class ResizeRequest(_message.Message):
    __slots__ = ("machine", "cpus", "memory")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    cpus: int
    memory: int
    def __init__(self, machine: _Optional[str] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...

class PlugRequest(_message.Message):
    __slots__ = ("machine", "device")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    device: _model_pb2.Device
    def __init__(self, machine: _Optional[str] = ..., device: _Optional[_Union[_model_pb2.Device, _Mapping]] = ...) -> None: ...

class UnplugRequest(_message.Message):
    __slots__ = ("machine", "name")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    machine: str
    name: str
    def __init__(self, machine: _Optional[str] = ..., name: _Optional[str] = ...) -> None: ...

class NamesRequest(_message.Message):
    __slots__ = ("machine", "net", "names")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    NAMES_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    names: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ..., names: _Optional[_Iterable[str]] = ...) -> None: ...

class EgressRequest(_message.Message):
    __slots__ = ("machine", "net", "egress")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    EGRESS_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    egress: _model_pb2.Egress
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ..., egress: _Optional[_Union[_model_pb2.Egress, _Mapping]] = ...) -> None: ...

class ConsoleRequest(_message.Message):
    __slots__ = ("machine", "typed")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    TYPED_FIELD_NUMBER: _ClassVar[int]
    machine: str
    typed: Chunk
    def __init__(self, machine: _Optional[str] = ..., typed: _Optional[_Union[Chunk, _Mapping]] = ...) -> None: ...

class NotASpan(_message.Message):
    __slots__ = ("held_still_at_most",)
    HELD_STILL_AT_MOST_FIELD_NUMBER: _ClassVar[int]
    held_still_at_most: int
    def __init__(self, held_still_at_most: _Optional[int] = ...) -> None: ...

class BackRequest(_message.Message):
    __slots__ = ("machine", "silent")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    SILENT_FIELD_NUMBER: _ClassVar[int]
    machine: str
    silent: bool
    def __init__(self, machine: _Optional[str] = ..., silent: _Optional[bool] = ...) -> None: ...

class NotArriving(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class NotHeard(_message.Message):
    __slots__ = ("machine", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    on: str
    def __init__(self, machine: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...

class NotSettled(_message.Message):
    __slots__ = ("machine", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    on: str
    def __init__(self, machine: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...

class RulesNotAgreed(_message.Message):
    __slots__ = ("needs", "agreed", "waits_for")
    NEEDS_FIELD_NUMBER: _ClassVar[int]
    AGREED_FIELD_NUMBER: _ClassVar[int]
    WAITS_FOR_FIELD_NUMBER: _ClassVar[int]
    needs: int
    agreed: int
    waits_for: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, needs: _Optional[int] = ..., agreed: _Optional[int] = ..., waits_for: _Optional[_Iterable[str]] = ...) -> None: ...

class MovingRequest(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class MoveProgress(_message.Message):
    __slots__ = ("machine", "to", "step", "round", "remaining", "held_still", "why")
    class Step(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STEP_PREPARING: _ClassVar[MoveProgress.Step]
        STEP_COPYING_MEMORY: _ClassVar[MoveProgress.Step]
        STEP_SWITCHING_OVER: _ClassVar[MoveProgress.Step]
        STEP_DONE: _ClassVar[MoveProgress.Step]
        STEP_FAILED: _ClassVar[MoveProgress.Step]
    STEP_PREPARING: MoveProgress.Step
    STEP_COPYING_MEMORY: MoveProgress.Step
    STEP_SWITCHING_OVER: MoveProgress.Step
    STEP_DONE: MoveProgress.Step
    STEP_FAILED: MoveProgress.Step
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    ROUND_FIELD_NUMBER: _ClassVar[int]
    REMAINING_FIELD_NUMBER: _ClassVar[int]
    HELD_STILL_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    step: MoveProgress.Step
    round: int
    remaining: int
    held_still: int
    why: str
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., step: _Optional[_Union[MoveProgress.Step, str]] = ..., round: _Optional[int] = ..., remaining: _Optional[int] = ..., held_still: _Optional[int] = ..., why: _Optional[str] = ..., **kwargs) -> None: ...
