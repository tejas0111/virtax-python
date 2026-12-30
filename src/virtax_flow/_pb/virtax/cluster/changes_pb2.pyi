import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from virtax_flow._pb.virtax.cluster import access_pb2 as _access_pb2
from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.cluster import storage_pb2 as _storage_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class NodeKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NODE_KIND_INGRESS: _ClassVar[NodeKind]
    NODE_KIND_WORKER: _ClassVar[NodeKind]

class Found(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FOUND_ALIVE: _ClassVar[Found]
    FOUND_DEAD: _ClassVar[Found]

class Proof(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PROOF_SIGNED: _ClassVar[Proof]
    PROOF_HTTP_01: _ClassVar[Proof]
    PROOF_DNS_01: _ClassVar[Proof]
    PROOF_EITHER: _ClassVar[Proof]
NODE_KIND_INGRESS: NodeKind
NODE_KIND_WORKER: NodeKind
FOUND_ALIVE: Found
FOUND_DEAD: Found
PROOF_SIGNED: Proof
PROOF_HTTP_01: Proof
PROOF_DNS_01: Proof
PROOF_EITHER: Proof

class JoinNode(_message.Message):
    __slots__ = ("name", "at", "kind", "applies", "has")
    NAME_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    name: str
    at: str
    kind: NodeKind
    applies: Applies
    has: _model_pb2.Has
    def __init__(self, name: _Optional[str] = ..., at: _Optional[str] = ..., kind: _Optional[_Union[NodeKind, str]] = ..., applies: _Optional[_Union[Applies, _Mapping]] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ...) -> None: ...

class CannotFollow(_message.Message):
    __slots__ = ("applies", "agreed")
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    AGREED_FIELD_NUMBER: _ClassVar[int]
    applies: Applies
    agreed: int
    def __init__(self, applies: _Optional[_Union[Applies, _Mapping]] = ..., agreed: _Optional[int] = ...) -> None: ...

class NodeNameTaken(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class DrainNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class ExcludeNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class IncludeNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class LeaveNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class UndrainNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class FoundHealth(_message.Message):
    __slots__ = ("node", "found")
    NODE_FIELD_NUMBER: _ClassVar[int]
    FOUND_FIELD_NUMBER: _ClassVar[int]
    node: str
    found: Found
    def __init__(self, node: _Optional[str] = ..., found: _Optional[_Union[Found, str]] = ...) -> None: ...

class LeaderElected(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class CreateNetwork(_message.Message):
    __slots__ = ("id", "made", "described", "range", "extern", "own")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    EXTERN_FIELD_NUMBER: _ClassVar[int]
    OWN_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    described: _model_pb2.Described
    range: str
    extern: _model_pb2.Extern
    own: str
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., range: _Optional[str] = ..., extern: _Optional[_Union[_model_pb2.Extern, _Mapping]] = ..., own: _Optional[str] = ...) -> None: ...

class UpdateNetwork(_message.Message):
    __slots__ = ("network", "described", "extern")
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    EXTERN_FIELD_NUMBER: _ClassVar[int]
    network: str
    described: _model_pb2.Described
    extern: _model_pb2.ExternChange
    def __init__(self, network: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., extern: _Optional[_Union[_model_pb2.ExternChange, _Mapping]] = ...) -> None: ...

class RemoveNetwork(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class CreateDisk(_message.Message):
    __slots__ = ("id", "made", "size", "described", "live", "base")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    BASE_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    size: int
    described: _model_pb2.Described
    live: str
    base: str
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., size: _Optional[int] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., live: _Optional[str] = ..., base: _Optional[str] = ...) -> None: ...

class ImageCredentials(_message.Message):
    __slots__ = ("username", "sealed", "secret")
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    username: str
    sealed: bytes
    secret: _model_pb2.SecretRef
    def __init__(self, username: _Optional[str] = ..., sealed: _Optional[bytes] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...

class DiskFromImage(_message.Message):
    __slots__ = ("id", "made", "image", "credentials", "described", "live", "credential", "architecture")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    image: str
    credentials: ImageCredentials
    described: _model_pb2.Described
    live: str
    credential: str
    architecture: _machine_pb2.Architecture
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., image: _Optional[str] = ..., credentials: _Optional[_Union[ImageCredentials, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., live: _Optional[str] = ..., credential: _Optional[str] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class KeptCredential(_message.Message):
    __slots__ = ("credential", "sealed")
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    credential: _model_pb2.RegistryCredential
    sealed: bytes
    def __init__(self, credential: _Optional[_Union[_model_pb2.RegistryCredential, _Mapping]] = ..., sealed: _Optional[bytes] = ...) -> None: ...

class CreateCredential(_message.Message):
    __slots__ = ("credential", "sealed")
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    credential: _model_pb2.RegistryCredential
    sealed: bytes
    def __init__(self, credential: _Optional[_Union[_model_pb2.RegistryCredential, _Mapping]] = ..., sealed: _Optional[bytes] = ...) -> None: ...

class UpdateCredential(_message.Message):
    __slots__ = ("credential", "username", "sealed", "secret", "described")
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    credential: str
    username: str
    sealed: bytes
    secret: _model_pb2.SecretRef
    described: _model_pb2.Described
    def __init__(self, credential: _Optional[str] = ..., username: _Optional[str] = ..., sealed: _Optional[bytes] = ..., secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class NodeHeld(_message.Message):
    __slots__ = ("node", "held")
    NODE_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    node: str
    held: str
    def __init__(self, node: _Optional[str] = ..., held: _Optional[str] = ...) -> None: ...

class RemoveCredential(_message.Message):
    __slots__ = ("credential",)
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    credential: str
    def __init__(self, credential: _Optional[str] = ...) -> None: ...

class DiskFromUrl(_message.Message):
    __slots__ = ("id", "made", "url", "described", "live", "base")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    BASE_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    url: str
    described: _model_pb2.Described
    live: str
    base: str
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., url: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., live: _Optional[str] = ..., base: _Optional[str] = ...) -> None: ...

class CopyDisk(_message.Message):
    __slots__ = ("id", "made", "disk", "described", "live", "source_live")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    SOURCE_LIVE_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    disk: str
    described: _model_pb2.Described
    live: str
    source_live: str
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., disk: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., live: _Optional[str] = ..., source_live: _Optional[str] = ...) -> None: ...

class GrowDisk(_message.Message):
    __slots__ = ("disk", "size")
    DISK_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    size: int
    def __init__(self, disk: _Optional[str] = ..., size: _Optional[int] = ...) -> None: ...

class UpdateDisk(_message.Message):
    __slots__ = ("disk", "described")
    DISK_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    disk: str
    described: _model_pb2.Described
    def __init__(self, disk: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RemoveDisk(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class NewNet(_message.Message):
    __slots__ = ("name", "network", "address", "egress", "names", "pick_from", "kept")
    NAME_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    EGRESS_FIELD_NUMBER: _ClassVar[int]
    NAMES_FIELD_NUMBER: _ClassVar[int]
    PICK_FROM_FIELD_NUMBER: _ClassVar[int]
    KEPT_FIELD_NUMBER: _ClassVar[int]
    name: str
    network: str
    address: str
    egress: _model_pb2.Egress
    names: _containers.RepeatedScalarFieldContainer[str]
    pick_from: str
    kept: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., network: _Optional[str] = ..., address: _Optional[str] = ..., egress: _Optional[_Union[_model_pb2.Egress, _Mapping]] = ..., names: _Optional[_Iterable[str]] = ..., pick_from: _Optional[str] = ..., kept: _Optional[_Iterable[str]] = ...) -> None: ...

class SetNames(_message.Message):
    __slots__ = ("machine", "net", "names")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    NAMES_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    names: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ..., names: _Optional[_Iterable[str]] = ...) -> None: ...

class NewDevice(_message.Message):
    __slots__ = ("block", "net")
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    block: _model_pb2.BlockDevice
    net: NewNet
    def __init__(self, block: _Optional[_Union[_model_pb2.BlockDevice, _Mapping]] = ..., net: _Optional[_Union[NewNet, _Mapping]] = ...) -> None: ...

class CreateMachine(_message.Message):
    __slots__ = ("id", "made", "start", "described", "devices", "on")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    DEVICES_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    start: _model_pb2.Start
    described: _model_pb2.Described
    devices: _containers.RepeatedCompositeFieldContainer[NewDevice]
    on: str
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., start: _Optional[_Union[_model_pb2.Start, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., devices: _Optional[_Iterable[_Union[NewDevice, _Mapping]]] = ..., on: _Optional[str] = ...) -> None: ...

class UpdateMachine(_message.Message):
    __slots__ = ("machine", "described")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    machine: str
    described: _model_pb2.Described
    def __init__(self, machine: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RemoveMachine(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class StartMachine(_message.Message):
    __slots__ = ("machine", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    on: str
    def __init__(self, machine: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...

class StopMachine(_message.Message):
    __slots__ = ("machine", "force", "grace")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FORCE_FIELD_NUMBER: _ClassVar[int]
    GRACE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    force: bool
    grace: int
    def __init__(self, machine: _Optional[str] = ..., force: _Optional[bool] = ..., grace: _Optional[int] = ...) -> None: ...

class PauseMachine(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class ResumeMachine(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class HibernateMachine(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class WakeMachine(_message.Message):
    __slots__ = ("machine", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    on: str
    def __init__(self, machine: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...

class CapturedDisk(_message.Message):
    __slots__ = ("name", "disk", "live")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    LIVE_FIELD_NUMBER: _ClassVar[int]
    name: str
    disk: str
    live: str
    def __init__(self, name: _Optional[str] = ..., disk: _Optional[str] = ..., live: _Optional[str] = ...) -> None: ...

class CaptureMachine(_message.Message):
    __slots__ = ("machine", "point", "made", "described", "disks")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    POINT_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    machine: str
    point: str
    made: _timestamp_pb2.Timestamp
    described: _model_pb2.Described
    disks: _containers.RepeatedCompositeFieldContainer[CapturedDisk]
    def __init__(self, machine: _Optional[str] = ..., point: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., disks: _Optional[_Iterable[_Union[CapturedDisk, _Mapping]]] = ...) -> None: ...

class MoveMachine(_message.Message):
    __slots__ = ("machine", "to", "held_still_at_most", "draining")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    HELD_STILL_AT_MOST_FIELD_NUMBER: _ClassVar[int]
    DRAINING_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    held_still_at_most: int
    draining: str
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., held_still_at_most: _Optional[int] = ..., draining: _Optional[str] = ...) -> None: ...

class ResizeMachine(_message.Message):
    __slots__ = ("machine", "cpus", "memory")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    cpus: int
    memory: int
    def __init__(self, machine: _Optional[str] = ..., cpus: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...

class PlugDevice(_message.Message):
    __slots__ = ("machine", "device")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    device: NewDevice
    def __init__(self, machine: _Optional[str] = ..., device: _Optional[_Union[NewDevice, _Mapping]] = ...) -> None: ...

class UnplugDevice(_message.Message):
    __slots__ = ("machine", "name")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    machine: str
    name: str
    def __init__(self, machine: _Optional[str] = ..., name: _Optional[str] = ...) -> None: ...

class SetEgress(_message.Message):
    __slots__ = ("machine", "net", "egress")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    EGRESS_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    egress: _model_pb2.Egress
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ..., egress: _Optional[_Union[_model_pb2.Egress, _Mapping]] = ...) -> None: ...

class SetEnvironment(_message.Message):
    __slots__ = ("machine", "environment")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ENVIRONMENT_FIELD_NUMBER: _ClassVar[int]
    machine: str
    environment: _model_pb2.Environment
    def __init__(self, machine: _Optional[str] = ..., environment: _Optional[_Union[_model_pb2.Environment, _Mapping]] = ...) -> None: ...

class SetServices(_message.Message):
    __slots__ = ("machine", "services")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    SERVICES_FIELD_NUMBER: _ClassVar[int]
    machine: str
    services: _containers.RepeatedCompositeFieldContainer[_model_pb2.UsesService]
    def __init__(self, machine: _Optional[str] = ..., services: _Optional[_Iterable[_Union[_model_pb2.UsesService, _Mapping]]] = ...) -> None: ...

class UpdatePoint(_message.Message):
    __slots__ = ("point", "described")
    POINT_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    point: str
    described: _model_pb2.Described
    def __init__(self, point: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RemovePoint(_message.Message):
    __slots__ = ("point",)
    POINT_FIELD_NUMBER: _ClassVar[int]
    point: str
    def __init__(self, point: _Optional[str] = ...) -> None: ...

class CreateStore(_message.Message):
    __slots__ = ("id", "made", "sealed", "described")
    class SealedEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: bytes
        def __init__(self, key: _Optional[str] = ..., value: _Optional[bytes] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    sealed: _containers.ScalarMap[str, bytes]
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., sealed: _Optional[_Mapping[str, bytes]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class UpdateStore(_message.Message):
    __slots__ = ("store", "described")
    STORE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    store: str
    described: _model_pb2.Described
    def __init__(self, store: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class SetSecret(_message.Message):
    __slots__ = ("secret", "sealed", "made", "judged")
    SECRET_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    JUDGED_FIELD_NUMBER: _ClassVar[int]
    secret: _model_pb2.SecretRef
    sealed: bytes
    made: _timestamp_pb2.Timestamp
    judged: _containers.RepeatedCompositeFieldContainer[CertificateJudged]
    def __init__(self, secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., sealed: _Optional[bytes] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., judged: _Optional[_Iterable[_Union[CertificateJudged, _Mapping]]] = ...) -> None: ...

class SetAllSecrets(_message.Message):
    __slots__ = ("store", "sealed", "made", "judged")
    class SealedEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: bytes
        def __init__(self, key: _Optional[str] = ..., value: _Optional[bytes] = ...) -> None: ...
    STORE_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    JUDGED_FIELD_NUMBER: _ClassVar[int]
    store: str
    sealed: _containers.ScalarMap[str, bytes]
    made: _timestamp_pb2.Timestamp
    judged: _containers.RepeatedCompositeFieldContainer[CertificateJudged]
    def __init__(self, store: _Optional[str] = ..., sealed: _Optional[_Mapping[str, bytes]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., judged: _Optional[_Iterable[_Union[CertificateJudged, _Mapping]]] = ...) -> None: ...

class JudgeCertificates(_message.Message):
    __slots__ = ("judged",)
    JUDGED_FIELD_NUMBER: _ClassVar[int]
    judged: _containers.RepeatedCompositeFieldContainer[CertificateJudged]
    def __init__(self, judged: _Optional[_Iterable[_Union[CertificateJudged, _Mapping]]] = ...) -> None: ...

class CertificateJudged(_message.Message):
    __slots__ = ("certificate", "certificate_read", "key_read", "chain", "why")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_READ_FIELD_NUMBER: _ClassVar[int]
    KEY_READ_FIELD_NUMBER: _ClassVar[int]
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    certificate_read: bytes
    key_read: bytes
    chain: str
    why: str
    def __init__(self, certificate: _Optional[str] = ..., certificate_read: _Optional[bytes] = ..., key_read: _Optional[bytes] = ..., chain: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class RemoveSecret(_message.Message):
    __slots__ = ("secret",)
    SECRET_FIELD_NUMBER: _ClassVar[int]
    secret: _model_pb2.SecretRef
    def __init__(self, secret: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...

class RemoveStore(_message.Message):
    __slots__ = ("store",)
    STORE_FIELD_NUMBER: _ClassVar[int]
    store: str
    def __init__(self, store: _Optional[str] = ...) -> None: ...

class CreateKey(_message.Message):
    __slots__ = ("id", "of", "made", "expires", "described", "hash")
    ID_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    HASH_FIELD_NUMBER: _ClassVar[int]
    id: str
    of: str
    made: _timestamp_pb2.Timestamp
    expires: _timestamp_pb2.Timestamp
    described: _model_pb2.Described
    hash: bytes
    def __init__(self, id: _Optional[str] = ..., of: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., hash: _Optional[bytes] = ...) -> None: ...

class UpdateKey(_message.Message):
    __slots__ = ("key", "of", "described")
    KEY_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    key: str
    of: str
    described: _model_pb2.Described
    def __init__(self, key: _Optional[str] = ..., of: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RevokeKey(_message.Message):
    __slots__ = ("key", "of")
    KEY_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    key: str
    of: str
    def __init__(self, key: _Optional[str] = ..., of: _Optional[str] = ...) -> None: ...

class BeginSignIn(_message.Message):
    __slots__ = ("attempt", "made")
    ATTEMPT_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    attempt: _access_pb2.SignInAttempt
    made: _timestamp_pb2.Timestamp
    def __init__(self, attempt: _Optional[_Union[_access_pb2.SignInAttempt, _Mapping]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class TakeSignIn(_message.Message):
    __slots__ = ("attempt", "made")
    ATTEMPT_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    attempt: str
    made: _timestamp_pb2.Timestamp
    def __init__(self, attempt: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Pair(_message.Message):
    __slots__ = ("pairing", "made")
    PAIRING_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    pairing: _access_pb2.WaitingPairing
    made: _timestamp_pb2.Timestamp
    def __init__(self, pairing: _Optional[_Union[_access_pb2.WaitingPairing, _Mapping]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ApprovePairing(_message.Message):
    __slots__ = ("code", "session", "token", "made")
    CODE_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    code: str
    session: StartSession
    token: bytes
    made: _timestamp_pb2.Timestamp
    def __init__(self, code: _Optional[str] = ..., session: _Optional[_Union[StartSession, _Mapping]] = ..., token: _Optional[bytes] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class TakePairing(_message.Message):
    __slots__ = ("pairing", "made")
    PAIRING_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    pairing: str
    made: _timestamp_pb2.Timestamp
    def __init__(self, pairing: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class StartSession(_message.Message):
    __slots__ = ("person", "hash", "until")
    PERSON_FIELD_NUMBER: _ClassVar[int]
    HASH_FIELD_NUMBER: _ClassVar[int]
    UNTIL_FIELD_NUMBER: _ClassVar[int]
    person: _access_pb2.Person
    hash: bytes
    until: _timestamp_pb2.Timestamp
    def __init__(self, person: _Optional[_Union[_access_pb2.Person, _Mapping]] = ..., hash: _Optional[bytes] = ..., until: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class SignOut(_message.Message):
    __slots__ = ("person", "hash")
    PERSON_FIELD_NUMBER: _ClassVar[int]
    HASH_FIELD_NUMBER: _ClassVar[int]
    person: str
    hash: bytes
    def __init__(self, person: _Optional[str] = ..., hash: _Optional[bytes] = ...) -> None: ...

class Removed(_message.Message):
    __slots__ = ("removed",)
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    removed: str
    def __init__(self, removed: _Optional[str] = ...) -> None: ...

class Left(_message.Message):
    __slots__ = ("left",)
    LEFT_FIELD_NUMBER: _ClassVar[int]
    left: str
    def __init__(self, left: _Optional[str] = ...) -> None: ...

class Revoked(_message.Message):
    __slots__ = ("revoked",)
    REVOKED_FIELD_NUMBER: _ClassVar[int]
    revoked: str
    def __init__(self, revoked: _Optional[str] = ...) -> None: ...

class SignedOut(_message.Message):
    __slots__ = ("signed_out",)
    SIGNED_OUT_FIELD_NUMBER: _ClassVar[int]
    signed_out: str
    def __init__(self, signed_out: _Optional[str] = ...) -> None: ...

class Started(_message.Message):
    __slots__ = ("person", "until")
    PERSON_FIELD_NUMBER: _ClassVar[int]
    UNTIL_FIELD_NUMBER: _ClassVar[int]
    person: _access_pb2.Person
    until: _timestamp_pb2.Timestamp
    def __init__(self, person: _Optional[_Union[_access_pb2.Person, _Mapping]] = ..., until: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Noted(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Repeated(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoSuchNode(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NotDrained(_message.Message):
    __slots__ = ("node", "disks")
    NODE_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    node: str
    disks: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, node: _Optional[str] = ..., disks: _Optional[_Iterable[str]] = ...) -> None: ...

class NotWorker(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class NotItsWorker(_message.Message):
    __slots__ = ("machine", "node")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NODE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    node: str
    def __init__(self, machine: _Optional[str] = ..., node: _Optional[str] = ...) -> None: ...

class Switch(_message.Message):
    __slots__ = ("machine", "to", "volumes", "incarnation", "sequence")
    class Volume(_message.Message):
        __slots__ = ("volume", "live", "end", "sequence", "held")
        VOLUME_FIELD_NUMBER: _ClassVar[int]
        LIVE_FIELD_NUMBER: _ClassVar[int]
        END_FIELD_NUMBER: _ClassVar[int]
        SEQUENCE_FIELD_NUMBER: _ClassVar[int]
        HELD_FIELD_NUMBER: _ClassVar[int]
        volume: str
        live: str
        end: int
        sequence: int
        held: _containers.RepeatedCompositeFieldContainer[_storage_pb2.Segment]
        def __init__(self, volume: _Optional[str] = ..., live: _Optional[str] = ..., end: _Optional[int] = ..., sequence: _Optional[int] = ..., held: _Optional[_Iterable[_Union[_storage_pb2.Segment, _Mapping]]] = ...) -> None: ...
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    INCARNATION_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    volumes: _containers.RepeatedCompositeFieldContainer[Switch.Volume]
    incarnation: int
    sequence: int
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., volumes: _Optional[_Iterable[_Union[Switch.Volume, _Mapping]]] = ..., incarnation: _Optional[int] = ..., sequence: _Optional[int] = ..., **kwargs) -> None: ...

class NotArriving(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class RunsThere(_message.Message):
    __slots__ = ("machine", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    on: str
    def __init__(self, machine: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...

class NotSwitched(_message.Message):
    __slots__ = ("machine", "why")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    why: str
    def __init__(self, machine: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class NoSuchKey(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...

class Malformed(_message.Message):
    __slots__ = ("what",)
    WHAT_FIELD_NUMBER: _ClassVar[int]
    what: str
    def __init__(self, what: _Optional[str] = ...) -> None: ...

class Allocation(_message.Message):
    __slots__ = ("range", "protocol", "address", "port", "seed")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    SEED_FIELD_NUMBER: _ClassVar[int]
    range: _ingress_pb2.RangeConfig
    protocol: _ingress_pb2.Protocol
    address: str
    port: _model_pb2.PortOrRange
    seed: int
    def __init__(self, range: _Optional[_Union[_ingress_pb2.RangeConfig, _Mapping]] = ..., protocol: _Optional[_Union[_ingress_pb2.Protocol, str]] = ..., address: _Optional[str] = ..., port: _Optional[_Union[_model_pb2.PortOrRange, _Mapping]] = ..., seed: _Optional[int] = ...) -> None: ...

class AllocatePort(_message.Message):
    __slots__ = ("id", "made", "ask", "to", "described")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    ASK_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    ask: Allocation
    to: _ingress_pb2.Target
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ask: _Optional[_Union[Allocation, _Mapping]] = ..., to: _Optional[_Union[_ingress_pb2.Target, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., **kwargs) -> None: ...

class UpdatePort(_message.Message):
    __slots__ = ("port", "described")
    PORT_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    port: str
    described: _model_pb2.Described
    def __init__(self, port: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointPort(_message.Message):
    __slots__ = ("port", "to")
    PORT_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    port: str
    to: _ingress_pb2.Target
    def __init__(self, port: _Optional[str] = ..., to: _Optional[_Union[_ingress_pb2.Target, _Mapping]] = ...) -> None: ...

class AllowPort(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ..., **kwargs) -> None: ...

class ReleasePort(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ...) -> None: ...

class NewSshKey(_message.Message):
    __slots__ = ("id", "made", "key", "fingerprint", "users", "described")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    FINGERPRINT_FIELD_NUMBER: _ClassVar[int]
    USERS_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    key: str
    fingerprint: str
    users: _containers.RepeatedScalarFieldContainer[str]
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., key: _Optional[str] = ..., fingerprint: _Optional[str] = ..., users: _Optional[_Iterable[str]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class CreateGateway(_message.Message):
    __slots__ = ("id", "made", "ask", "to", "keys", "host_key", "sealed_host_key", "described")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    ASK_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    HOST_KEY_FIELD_NUMBER: _ClassVar[int]
    SEALED_HOST_KEY_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    ask: Allocation
    to: str
    keys: _containers.RepeatedCompositeFieldContainer[NewSshKey]
    host_key: _ingress_pb2.Gateway.HostKey
    sealed_host_key: bytes
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ask: _Optional[_Union[Allocation, _Mapping]] = ..., to: _Optional[str] = ..., keys: _Optional[_Iterable[_Union[NewSshKey, _Mapping]]] = ..., host_key: _Optional[_Union[_ingress_pb2.Gateway.HostKey, _Mapping]] = ..., sealed_host_key: _Optional[bytes] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., **kwargs) -> None: ...

class UpdateGateway(_message.Message):
    __slots__ = ("gateway", "described")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    described: _model_pb2.Described
    def __init__(self, gateway: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointGateway(_message.Message):
    __slots__ = ("gateway", "to")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    to: str
    def __init__(self, gateway: _Optional[str] = ..., to: _Optional[str] = ...) -> None: ...

class AllowGateway(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ..., **kwargs) -> None: ...

class AuthorizeSshKey(_message.Message):
    __slots__ = ("gateway", "key")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    key: NewSshKey
    def __init__(self, gateway: _Optional[str] = ..., key: _Optional[_Union[NewSshKey, _Mapping]] = ...) -> None: ...

class RevokeSshKey(_message.Message):
    __slots__ = ("gateway", "key")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    key: str
    def __init__(self, gateway: _Optional[str] = ..., key: _Optional[str] = ...) -> None: ...

class RemoveGateway(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ...) -> None: ...

class IssuerChosen(_message.Message):
    __slots__ = ("name", "proof")
    NAME_FIELD_NUMBER: _ClassVar[int]
    PROOF_FIELD_NUMBER: _ClassVar[int]
    name: str
    proof: Proof
    def __init__(self, name: _Optional[str] = ..., proof: _Optional[_Union[Proof, str]] = ...) -> None: ...

class IssuedFor(_message.Message):
    __slots__ = ("id", "made", "issuer")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    issuer: IssuerChosen
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., issuer: _Optional[_Union[IssuerChosen, _Mapping]] = ...) -> None: ...

class HostCertificate(_message.Message):
    __slots__ = ("certificate", "issued")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    ISSUED_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    issued: IssuedFor
    def __init__(self, certificate: _Optional[str] = ..., issued: _Optional[_Union[IssuedFor, _Mapping]] = ...) -> None: ...

class CreateHost(_message.Message):
    __slots__ = ("id", "made", "hostname", "mode", "to", "certificate", "proxy_protocol", "described", "wakes")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    PROXY_PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    WAKES_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    hostname: str
    mode: _ingress_pb2.Mode
    to: _ingress_pb2.HostTarget
    certificate: HostCertificate
    proxy_protocol: bool
    described: _model_pb2.Described
    wakes: bool
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., hostname: _Optional[str] = ..., mode: _Optional[_Union[_ingress_pb2.Mode, str]] = ..., to: _Optional[_Union[_ingress_pb2.HostTarget, _Mapping]] = ..., certificate: _Optional[_Union[HostCertificate, _Mapping]] = ..., proxy_protocol: _Optional[bool] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., wakes: _Optional[bool] = ..., **kwargs) -> None: ...

class UpdateHost(_message.Message):
    __slots__ = ("host", "described")
    HOST_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    host: str
    described: _model_pb2.Described
    def __init__(self, host: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class PointHost(_message.Message):
    __slots__ = ("host", "to")
    HOST_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    host: str
    to: _ingress_pb2.HostTarget
    def __init__(self, host: _Optional[str] = ..., to: _Optional[_Union[_ingress_pb2.HostTarget, _Mapping]] = ...) -> None: ...

class CertifyHost(_message.Message):
    __slots__ = ("host", "certificate")
    HOST_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    host: str
    certificate: HostCertificate
    def __init__(self, host: _Optional[str] = ..., certificate: _Optional[_Union[HostCertificate, _Mapping]] = ...) -> None: ...

class AllowHost(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ..., **kwargs) -> None: ...

class ProxyHost(_message.Message):
    __slots__ = ("host", "on")
    HOST_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    host: str
    on: bool
    def __init__(self, host: _Optional[str] = ..., on: _Optional[bool] = ...) -> None: ...

class RemoveHost(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class CreateZone(_message.Message):
    __slots__ = ("id", "made", "domain", "name_servers", "described")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    NAME_SERVERS_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    domain: str
    name_servers: _containers.RepeatedScalarFieldContainer[str]
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., domain: _Optional[str] = ..., name_servers: _Optional[_Iterable[str]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class HostResolved(_message.Message):
    __slots__ = ("host", "resolves")
    HOST_FIELD_NUMBER: _ClassVar[int]
    RESOLVES_FIELD_NUMBER: _ClassVar[int]
    host: str
    resolves: bool
    def __init__(self, host: _Optional[str] = ..., resolves: _Optional[bool] = ...) -> None: ...

class ZoneDelegated(_message.Message):
    __slots__ = ("zone", "delegated")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    DELEGATED_FIELD_NUMBER: _ClassVar[int]
    zone: str
    delegated: bool
    def __init__(self, zone: _Optional[str] = ..., delegated: _Optional[bool] = ...) -> None: ...

class SetOwnNames(_message.Message):
    __slots__ = ("names", "made")
    class Named(_message.Message):
        __slots__ = ("name", "issuer")
        NAME_FIELD_NUMBER: _ClassVar[int]
        ISSUER_FIELD_NUMBER: _ClassVar[int]
        name: _ingress_pb2.OwnName
        issuer: IssuerChosen
        def __init__(self, name: _Optional[_Union[_ingress_pb2.OwnName, _Mapping]] = ..., issuer: _Optional[_Union[IssuerChosen, _Mapping]] = ...) -> None: ...
    NAMES_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    names: _containers.RepeatedCompositeFieldContainer[SetOwnNames.Named]
    made: _timestamp_pb2.Timestamp
    def __init__(self, names: _Optional[_Iterable[_Union[SetOwnNames.Named, _Mapping]]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class UpdateZone(_message.Message):
    __slots__ = ("zone", "described")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    zone: str
    described: _model_pb2.Described
    def __init__(self, zone: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class SetRecord(_message.Message):
    __slots__ = ("zone", "name", "kind", "values", "ttl")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    VALUES_FIELD_NUMBER: _ClassVar[int]
    TTL_FIELD_NUMBER: _ClassVar[int]
    zone: str
    name: str
    kind: _ingress_pb2.RecordKind
    values: _containers.RepeatedScalarFieldContainer[str]
    ttl: int
    def __init__(self, zone: _Optional[str] = ..., name: _Optional[str] = ..., kind: _Optional[_Union[_ingress_pb2.RecordKind, str]] = ..., values: _Optional[_Iterable[str]] = ..., ttl: _Optional[int] = ...) -> None: ...

class UnsetRecord(_message.Message):
    __slots__ = ("zone", "name", "kind")
    ZONE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    zone: str
    name: str
    kind: _ingress_pb2.RecordKind
    def __init__(self, zone: _Optional[str] = ..., name: _Optional[str] = ..., kind: _Optional[_Union[_ingress_pb2.RecordKind, str]] = ...) -> None: ...

class RemoveZone(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class GivenCertificate(_message.Message):
    __slots__ = ("id", "made", "certificate", "key", "hostnames", "expires", "described", "certificate_read", "key_read")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    HOSTNAMES_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_READ_FIELD_NUMBER: _ClassVar[int]
    KEY_READ_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    certificate: _model_pb2.SecretRef
    key: _model_pb2.SecretRef
    hostnames: _containers.RepeatedScalarFieldContainer[str]
    expires: _timestamp_pb2.Timestamp
    described: _model_pb2.Described
    certificate_read: bytes
    key_read: bytes
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., certificate: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., key: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., hostnames: _Optional[_Iterable[str]] = ..., expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ..., certificate_read: _Optional[bytes] = ..., key_read: _Optional[bytes] = ...) -> None: ...

class IssueCertificate(_message.Message):
    __slots__ = ("id", "made", "hostnames", "issuer", "described")
    ID_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    HOSTNAMES_FIELD_NUMBER: _ClassVar[int]
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    id: str
    made: _timestamp_pb2.Timestamp
    hostnames: _containers.RepeatedScalarFieldContainer[str]
    issuer: IssuerChosen
    described: _model_pb2.Described
    def __init__(self, id: _Optional[str] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., hostnames: _Optional[_Iterable[str]] = ..., issuer: _Optional[_Union[IssuerChosen, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class UpdateCertificate(_message.Message):
    __slots__ = ("certificate", "described")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    described: _model_pb2.Described
    def __init__(self, certificate: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RenewCertificate(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...

class RemoveCertificate(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...

class SegmentTaken(_message.Message):
    __slots__ = ("on", "at")
    ON_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    on: str
    at: int
    def __init__(self, on: _Optional[str] = ..., at: _Optional[int] = ...) -> None: ...

class RangeHeld(_message.Message):
    __slots__ = ("range", "address", "use", "blocks", "only")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    USE_FIELD_NUMBER: _ClassVar[int]
    BLOCKS_FIELD_NUMBER: _ClassVar[int]
    ONLY_FIELD_NUMBER: _ClassVar[int]
    range: str
    address: str
    use: _ingress_pb2.RangeUse
    blocks: _containers.RepeatedScalarFieldContainer[str]
    only: _containers.RepeatedCompositeFieldContainer[_model_pb2.PortRange]
    def __init__(self, range: _Optional[str] = ..., address: _Optional[str] = ..., use: _Optional[_Union[_ingress_pb2.RangeUse, str]] = ..., blocks: _Optional[_Iterable[str]] = ..., only: _Optional[_Iterable[_Union[_model_pb2.PortRange, _Mapping]]] = ...) -> None: ...

class Applies(_message.Message):
    __slots__ = ("to",)
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    to: int
    def __init__(self, to: _Optional[int] = ..., **kwargs) -> None: ...

class BringBack(_message.Message):
    __slots__ = ("machine", "to")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: str
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., **kwargs) -> None: ...

class RaiseRules(_message.Message):
    __slots__ = ("to", "judged", "controls")
    TO_FIELD_NUMBER: _ClassVar[int]
    JUDGED_FIELD_NUMBER: _ClassVar[int]
    CONTROLS_FIELD_NUMBER: _ClassVar[int]
    to: int
    judged: _containers.RepeatedCompositeFieldContainer[CertificateJudged]
    controls: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, to: _Optional[int] = ..., judged: _Optional[_Iterable[_Union[CertificateJudged, _Mapping]]] = ..., controls: _Optional[_Iterable[str]] = ...) -> None: ...

class Built(_message.Message):
    __slots__ = ("node", "build", "applies", "size", "of_itself")
    NODE_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    OF_ITSELF_FIELD_NUMBER: _ClassVar[int]
    node: str
    build: str
    applies: Applies
    size: Sized
    of_itself: bool
    def __init__(self, node: _Optional[str] = ..., build: _Optional[str] = ..., applies: _Optional[_Union[Applies, _Mapping]] = ..., size: _Optional[_Union[Sized, _Mapping]] = ..., of_itself: _Optional[bool] = ...) -> None: ...

class Sized(_message.Message):
    __slots__ = ("cpus", "memory_total")
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    memory_total: int
    def __init__(self, cpus: _Optional[int] = ..., memory_total: _Optional[int] = ...) -> None: ...

class HasSaid(_message.Message):
    __slots__ = ("node", "has")
    NODE_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    node: str
    has: _model_pb2.Has
    def __init__(self, node: _Optional[str] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ...) -> None: ...

class EndpointSaid(_message.Message):
    __slots__ = ("node", "endpoint")
    NODE_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    node: str
    endpoint: EndpointSeen
    def __init__(self, node: _Optional[str] = ..., endpoint: _Optional[_Union[EndpointSeen, _Mapping]] = ...) -> None: ...

class EndpointSeen(_message.Message):
    __slots__ = ("endpoint", "links")
    AS_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    LINKS_FIELD_NUMBER: _ClassVar[int]
    endpoint: str
    links: _containers.RepeatedCompositeFieldContainer[LinkSeen]
    def __init__(self, endpoint: _Optional[str] = ..., links: _Optional[_Iterable[_Union[LinkSeen, _Mapping]]] = ..., **kwargs) -> None: ...

class LinkSeen(_message.Message):
    __slots__ = ("link", "up")
    LINK_FIELD_NUMBER: _ClassVar[int]
    UP_FIELD_NUMBER: _ClassVar[int]
    link: str
    up: bool
    def __init__(self, link: _Optional[str] = ..., up: _Optional[bool] = ...) -> None: ...

class Identify(_message.Message):
    __slots__ = ("id",)
    ID_FIELD_NUMBER: _ClassVar[int]
    id: bytes
    def __init__(self, id: _Optional[bytes] = ...) -> None: ...

class SetLicense(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class Capacity(_message.Message):
    __slots__ = ("node", "cpus", "memory_total", "memory_in_use", "overcommit", "memory_reclaimable", "memory_put_away", "put_away_room", "pool", "segment", "volumes", "disk", "disk_used", "disk_unpushed", "disk_cached", "put_away_told", "disk_told", "memory_kept")
    NODE_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    MEMORY_IN_USE_FIELD_NUMBER: _ClassVar[int]
    OVERCOMMIT_FIELD_NUMBER: _ClassVar[int]
    MEMORY_RECLAIMABLE_FIELD_NUMBER: _ClassVar[int]
    MEMORY_PUT_AWAY_FIELD_NUMBER: _ClassVar[int]
    PUT_AWAY_ROOM_FIELD_NUMBER: _ClassVar[int]
    POOL_FIELD_NUMBER: _ClassVar[int]
    SEGMENT_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    DISK_USED_FIELD_NUMBER: _ClassVar[int]
    DISK_UNPUSHED_FIELD_NUMBER: _ClassVar[int]
    DISK_CACHED_FIELD_NUMBER: _ClassVar[int]
    PUT_AWAY_TOLD_FIELD_NUMBER: _ClassVar[int]
    DISK_TOLD_FIELD_NUMBER: _ClassVar[int]
    MEMORY_KEPT_FIELD_NUMBER: _ClassVar[int]
    node: str
    cpus: int
    memory_total: int
    memory_in_use: int
    overcommit: Overcommit
    memory_reclaimable: int
    memory_put_away: int
    put_away_room: int
    pool: _containers.RepeatedCompositeFieldContainer[PoolStretch]
    segment: int
    volumes: _containers.RepeatedCompositeFieldContainer[PoolSeen]
    disk: int
    disk_used: int
    disk_unpushed: int
    disk_cached: int
    put_away_told: bool
    disk_told: bool
    memory_kept: int
    def __init__(self, node: _Optional[str] = ..., cpus: _Optional[int] = ..., memory_total: _Optional[int] = ..., memory_in_use: _Optional[int] = ..., overcommit: _Optional[_Union[Overcommit, _Mapping]] = ..., memory_reclaimable: _Optional[int] = ..., memory_put_away: _Optional[int] = ..., put_away_room: _Optional[int] = ..., pool: _Optional[_Iterable[_Union[PoolStretch, _Mapping]]] = ..., segment: _Optional[int] = ..., volumes: _Optional[_Iterable[_Union[PoolSeen, _Mapping]]] = ..., disk: _Optional[int] = ..., disk_used: _Optional[int] = ..., disk_unpushed: _Optional[int] = ..., disk_cached: _Optional[int] = ..., put_away_told: _Optional[bool] = ..., disk_told: _Optional[bool] = ..., memory_kept: _Optional[int] = ...) -> None: ...

class PoolSeen(_message.Message):
    __slots__ = ("pool", "size")
    POOL_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    pool: str
    size: int
    def __init__(self, pool: _Optional[str] = ..., size: _Optional[int] = ...) -> None: ...

class RoomHanded(_message.Message):
    __slots__ = ("piece",)
    PIECE_FIELD_NUMBER: _ClassVar[int]
    piece: PoolStretch
    def __init__(self, piece: _Optional[_Union[PoolStretch, _Mapping]] = ...) -> None: ...

class PoolFull(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SegmentAt(_message.Message):
    __slots__ = ("on", "at")
    ON_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    on: str
    at: int
    def __init__(self, on: _Optional[str] = ..., at: _Optional[int] = ...) -> None: ...

class PlaceRun(_message.Message):
    __slots__ = ("on", "at", "length")
    ON_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    on: str
    at: int
    length: int
    def __init__(self, on: _Optional[str] = ..., at: _Optional[int] = ..., length: _Optional[int] = ...) -> None: ...

class PoolStretch(_message.Message):
    __slots__ = ("pool", "to")
    POOL_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    pool: str
    to: int
    def __init__(self, pool: _Optional[str] = ..., to: _Optional[int] = ..., **kwargs) -> None: ...

class Overcommit(_message.Message):
    __slots__ = ("times", "disabled")
    TIMES_FIELD_NUMBER: _ClassVar[int]
    DISABLED_FIELD_NUMBER: _ClassVar[int]
    times: float
    disabled: bool
    def __init__(self, times: _Optional[float] = ..., disabled: _Optional[bool] = ...) -> None: ...

class HoldAddresses(_message.Message):
    __slots__ = ("node", "held", "dns")
    NODE_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    DNS_FIELD_NUMBER: _ClassVar[int]
    node: str
    held: _containers.RepeatedCompositeFieldContainer[RangeHeld]
    dns: _ingress_pb2.Dns
    def __init__(self, node: _Optional[str] = ..., held: _Optional[_Iterable[_Union[RangeHeld, _Mapping]]] = ..., dns: _Optional[_Union[_ingress_pb2.Dns, _Mapping]] = ...) -> None: ...

class CertificateIssued(_message.Message):
    __slots__ = ("certificate", "chain", "key", "expires")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    chain: str
    key: bytes
    expires: _timestamp_pb2.Timestamp
    def __init__(self, certificate: _Optional[str] = ..., chain: _Optional[str] = ..., key: _Optional[bytes] = ..., expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CertificateFailed(_message.Message):
    __slots__ = ("certificate", "why")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    why: str
    def __init__(self, certificate: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class CertificateOrdered(_message.Message):
    __slots__ = ("certificate", "url", "key", "at")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    url: str
    key: bytes
    at: int
    def __init__(self, certificate: _Optional[str] = ..., url: _Optional[str] = ..., key: _Optional[bytes] = ..., at: _Optional[int] = ...) -> None: ...

class Prove(_message.Message):
    __slots__ = ("certificate", "dns", "http")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    DNS_FIELD_NUMBER: _ClassVar[int]
    HTTP_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    dns: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.DnsProof]
    http: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Http01]
    def __init__(self, certificate: _Optional[str] = ..., dns: _Optional[_Iterable[_Union[_ingress_pb2.DnsProof, _Mapping]]] = ..., http: _Optional[_Iterable[_Union[_ingress_pb2.Http01, _Mapping]]] = ...) -> None: ...

class Proved(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...

class WakeForHost(_message.Message):
    __slots__ = ("host", "machine")
    HOST_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    host: str
    machine: str
    def __init__(self, host: _Optional[str] = ..., machine: _Optional[str] = ...) -> None: ...

class DiskInDoubt(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class NotHibernated(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class HostDoesNotWake(_message.Message):
    __slots__ = ("host", "machine")
    HOST_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    host: str
    machine: str
    def __init__(self, host: _Optional[str] = ..., machine: _Optional[str] = ...) -> None: ...

class NotItsVolume(_message.Message):
    __slots__ = ("volume", "node")
    VOLUME_FIELD_NUMBER: _ClassVar[int]
    NODE_FIELD_NUMBER: _ClassVar[int]
    volume: str
    node: str
    def __init__(self, volume: _Optional[str] = ..., node: _Optional[str] = ...) -> None: ...

class Pin(_message.Message):
    __slots__ = ("disk", "point", "pinned", "to")
    DISK_FIELD_NUMBER: _ClassVar[int]
    POINT_FIELD_NUMBER: _ClassVar[int]
    PINNED_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    disk: str
    point: str
    pinned: bool
    to: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, disk: _Optional[str] = ..., point: _Optional[str] = ..., pinned: _Optional[bool] = ..., to: _Optional[_Iterable[str]] = ...) -> None: ...

class PinnedSaid(_message.Message):
    __slots__ = ("node", "whole", "lacking")
    NODE_FIELD_NUMBER: _ClassVar[int]
    WHOLE_FIELD_NUMBER: _ClassVar[int]
    LACKING_FIELD_NUMBER: _ClassVar[int]
    node: str
    whole: _containers.RepeatedCompositeFieldContainer[_storage_pb2.StoredLayerName]
    lacking: _containers.RepeatedCompositeFieldContainer[PinLacking]
    def __init__(self, node: _Optional[str] = ..., whole: _Optional[_Iterable[_Union[_storage_pb2.StoredLayerName, _Mapping]]] = ..., lacking: _Optional[_Iterable[_Union[PinLacking, _Mapping]]] = ...) -> None: ...

class PinLacking(_message.Message):
    __slots__ = ("layer", "lacks")
    LAYER_FIELD_NUMBER: _ClassVar[int]
    LACKS_FIELD_NUMBER: _ClassVar[int]
    layer: _storage_pb2.StoredLayerName
    lacks: int
    def __init__(self, layer: _Optional[_Union[_storage_pb2.StoredLayerName, _Mapping]] = ..., lacks: _Optional[int] = ...) -> None: ...
