import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    KIND_OCI: _ClassVar[Kind]
    KIND_EFI: _ClassVar[Kind]

class WhenItEnds(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WHEN_IT_ENDS_STOP: _ClassVar[WhenItEnds]
    WHEN_IT_ENDS_RESTART: _ClassVar[WhenItEnds]
    WHEN_IT_ENDS_RESTART_ON_FAILURE: _ClassVar[WhenItEnds]
KIND_OCI: Kind
KIND_EFI: Kind
WHEN_IT_ENDS_STOP: WhenItEnds
WHEN_IT_ENDS_RESTART: WhenItEnds
WHEN_IT_ENDS_RESTART_ON_FAILURE: WhenItEnds

class Labels(_message.Message):
    __slots__ = ("labels",)
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    LABELS_FIELD_NUMBER: _ClassVar[int]
    labels: _containers.ScalarMap[str, str]
    def __init__(self, labels: _Optional[_Mapping[str, str]] = ...) -> None: ...

class Tags(_message.Message):
    __slots__ = ("tags",)
    TAGS_FIELD_NUMBER: _ClassVar[int]
    tags: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, tags: _Optional[_Iterable[str]] = ...) -> None: ...

class Described(_message.Message):
    __slots__ = ("name", "labels", "tags")
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    name: str
    labels: Labels
    tags: Tags
    def __init__(self, name: _Optional[str] = ..., labels: _Optional[_Union[Labels, _Mapping]] = ..., tags: _Optional[_Union[Tags, _Mapping]] = ...) -> None: ...

class Made(_message.Message):
    __slots__ = ("made",)
    MADE_FIELD_NUMBER: _ClassVar[int]
    made: _timestamp_pb2.Timestamp
    def __init__(self, made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Matching(_message.Message):
    __slots__ = ("name", "labels", "tags")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ...) -> None: ...

class OverLimit(_message.Message):
    __slots__ = ("what",)
    class What(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        WHAT_NAME: _ClassVar[OverLimit.What]
        WHAT_LABELS: _ClassVar[OverLimit.What]
        WHAT_KEY: _ClassVar[OverLimit.What]
        WHAT_VALUE: _ClassVar[OverLimit.What]
        WHAT_TAGS: _ClassVar[OverLimit.What]
        WHAT_TAG: _ClassVar[OverLimit.What]
        WHAT_RULES: _ClassVar[OverLimit.What]
        WHAT_FROM: _ClassVar[OverLimit.What]
        WHAT_NAMES: _ClassVar[OverLimit.What]
        WHAT_TARGETS: _ClassVar[OverLimit.What]
        WHAT_WHAT: _ClassVar[OverLimit.What]
    WHAT_NAME: OverLimit.What
    WHAT_LABELS: OverLimit.What
    WHAT_KEY: OverLimit.What
    WHAT_VALUE: OverLimit.What
    WHAT_TAGS: OverLimit.What
    WHAT_TAG: OverLimit.What
    WHAT_RULES: OverLimit.What
    WHAT_FROM: OverLimit.What
    WHAT_NAMES: OverLimit.What
    WHAT_TARGETS: OverLimit.What
    WHAT_WHAT: OverLimit.What
    WHAT_FIELD_NUMBER: _ClassVar[int]
    what: OverLimit.What
    def __init__(self, what: _Optional[_Union[OverLimit.What, str]] = ...) -> None: ...

class NotAName(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class RuleNotRead(_message.Message):
    __slots__ = ("rule", "what")
    class What(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        WHAT_ACTION: _ClassVar[RuleNotRead.What]
        WHAT_TO: _ClassVar[RuleNotRead.What]
        WHAT_PROTOCOL: _ClassVar[RuleNotRead.What]
        WHAT_PORTS: _ClassVar[RuleNotRead.What]
    WHAT_ACTION: RuleNotRead.What
    WHAT_TO: RuleNotRead.What
    WHAT_PROTOCOL: RuleNotRead.What
    WHAT_PORTS: RuleNotRead.What
    RULE_FIELD_NUMBER: _ClassVar[int]
    WHAT_FIELD_NUMBER: _ClassVar[int]
    rule: int
    what: RuleNotRead.What
    def __init__(self, rule: _Optional[int] = ..., what: _Optional[_Union[RuleNotRead.What, str]] = ...) -> None: ...

class Network(_message.Message):
    __slots__ = ("id", "name", "labels", "tags", "made", "range", "extern")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    EXTERN_FIELD_NUMBER: _ClassVar[int]
    id: str
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    range: str
    extern: ExternSeen
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., range: _Optional[str] = ..., extern: _Optional[_Union[ExternSeen, _Mapping]] = ...) -> None: ...

class Extern(_message.Message):
    __slots__ = ("evpn",)
    EVPN_FIELD_NUMBER: _ClassVar[int]
    evpn: Evpn
    def __init__(self, evpn: _Optional[_Union[Evpn, _Mapping]] = ...) -> None: ...

class Evpn(_message.Message):
    __slots__ = ("vni", "export")
    VNI_FIELD_NUMBER: _ClassVar[int]
    IMPORT_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FIELD_NUMBER: _ClassVar[int]
    vni: int
    export: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, vni: _Optional[int] = ..., export: _Optional[_Iterable[str]] = ..., **kwargs) -> None: ...

class ExternChange(_message.Message):
    __slots__ = ("evpn",)
    EVPN_FIELD_NUMBER: _ClassVar[int]
    evpn: EvpnChange
    def __init__(self, evpn: _Optional[_Union[EvpnChange, _Mapping]] = ...) -> None: ...

class EvpnChange(_message.Message):
    __slots__ = ("export",)
    IMPORT_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FIELD_NUMBER: _ClassVar[int]
    export: Targets
    def __init__(self, export: _Optional[_Union[Targets, _Mapping]] = ..., **kwargs) -> None: ...

class Targets(_message.Message):
    __slots__ = ("targets",)
    TARGETS_FIELD_NUMBER: _ClassVar[int]
    targets: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, targets: _Optional[_Iterable[str]] = ...) -> None: ...

class ExternSeen(_message.Message):
    __slots__ = ("evpn",)
    EVPN_FIELD_NUMBER: _ClassVar[int]
    evpn: EvpnSeen
    def __init__(self, evpn: _Optional[_Union[EvpnSeen, _Mapping]] = ...) -> None: ...

class EvpnSeen(_message.Message):
    __slots__ = ("vni", "export", "routes", "sessions", "said")
    VNI_FIELD_NUMBER: _ClassVar[int]
    IMPORT_FIELD_NUMBER: _ClassVar[int]
    EXPORT_FIELD_NUMBER: _ClassVar[int]
    ROUTES_FIELD_NUMBER: _ClassVar[int]
    SESSIONS_FIELD_NUMBER: _ClassVar[int]
    SAID_FIELD_NUMBER: _ClassVar[int]
    vni: int
    export: _containers.RepeatedScalarFieldContainer[str]
    routes: Routes
    sessions: Sessions
    said: _timestamp_pb2.Timestamp
    def __init__(self, vni: _Optional[int] = ..., export: _Optional[_Iterable[str]] = ..., routes: _Optional[_Union[Routes, _Mapping]] = ..., sessions: _Optional[_Union[Sessions, _Mapping]] = ..., said: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., **kwargs) -> None: ...

class Routes(_message.Message):
    __slots__ = ("learned", "announced")
    LEARNED_FIELD_NUMBER: _ClassVar[int]
    ANNOUNCED_FIELD_NUMBER: _ClassVar[int]
    learned: int
    announced: int
    def __init__(self, learned: _Optional[int] = ..., announced: _Optional[int] = ...) -> None: ...

class Sessions(_message.Message):
    __slots__ = ("up", "of")
    UP_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    up: int
    of: int
    def __init__(self, up: _Optional[int] = ..., of: _Optional[int] = ...) -> None: ...

class NotAVni(_message.Message):
    __slots__ = ("vni",)
    VNI_FIELD_NUMBER: _ClassVar[int]
    vni: int
    def __init__(self, vni: _Optional[int] = ...) -> None: ...

class NotATarget(_message.Message):
    __slots__ = ("target",)
    TARGET_FIELD_NUMBER: _ClassVar[int]
    target: str
    def __init__(self, target: _Optional[str] = ...) -> None: ...

class NoTargets(_message.Message):
    __slots__ = ("missing",)
    class Missing(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        MISSING_UNSPECIFIED: _ClassVar[NoTargets.Missing]
        MISSING_IMPORT: _ClassVar[NoTargets.Missing]
        MISSING_EXPORT: _ClassVar[NoTargets.Missing]
    MISSING_UNSPECIFIED: NoTargets.Missing
    MISSING_IMPORT: NoTargets.Missing
    MISSING_EXPORT: NoTargets.Missing
    MISSING_FIELD_NUMBER: _ClassVar[int]
    missing: NoTargets.Missing
    def __init__(self, missing: _Optional[_Union[NoTargets.Missing, str]] = ...) -> None: ...

class NoRangeGiven(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class InOwnAddresses(_message.Message):
    __slots__ = ("range", "addresses")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESSES_FIELD_NUMBER: _ClassVar[int]
    range: str
    addresses: str
    def __init__(self, range: _Optional[str] = ..., addresses: _Optional[str] = ...) -> None: ...

class NotConnected(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class NetConnected(_message.Message):
    __slots__ = ("machine", "net")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ...) -> None: ...

class NoEndpointThere(_message.Message):
    __slots__ = ("node",)
    NODE_FIELD_NUMBER: _ClassVar[int]
    node: str
    def __init__(self, node: _Optional[str] = ...) -> None: ...

class ReservedInTheFabric(_message.Message):
    __slots__ = ("vni", "targets")
    VNI_FIELD_NUMBER: _ClassVar[int]
    TARGETS_FIELD_NUMBER: _ClassVar[int]
    vni: int
    targets: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, vni: _Optional[int] = ..., targets: _Optional[_Iterable[str]] = ...) -> None: ...

class NotOfTheNetwork(_message.Message):
    __slots__ = ("address", "range")
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    address: str
    range: str
    def __init__(self, address: _Optional[str] = ..., range: _Optional[str] = ...) -> None: ...

class RangeTaken(_message.Message):
    __slots__ = ("range", "network", "address")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    range: str
    network: str
    address: str
    def __init__(self, range: _Optional[str] = ..., network: _Optional[str] = ..., address: _Optional[str] = ...) -> None: ...

class NotInAddresses(_message.Message):
    __slots__ = ("range", "addresses")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESSES_FIELD_NUMBER: _ClassVar[int]
    range: str
    addresses: str
    def __init__(self, range: _Optional[str] = ..., addresses: _Optional[str] = ...) -> None: ...

class ImageSays(_message.Message):
    __slots__ = ("image", "command", "args", "env", "workdir", "user", "stop_signal")
    class EnvEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    ARGS_FIELD_NUMBER: _ClassVar[int]
    ENV_FIELD_NUMBER: _ClassVar[int]
    WORKDIR_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    STOP_SIGNAL_FIELD_NUMBER: _ClassVar[int]
    image: str
    command: _containers.RepeatedScalarFieldContainer[str]
    args: _containers.RepeatedScalarFieldContainer[str]
    env: _containers.ScalarMap[str, str]
    workdir: str
    user: str
    stop_signal: str
    def __init__(self, image: _Optional[str] = ..., command: _Optional[_Iterable[str]] = ..., args: _Optional[_Iterable[str]] = ..., env: _Optional[_Mapping[str, str]] = ..., workdir: _Optional[str] = ..., user: _Optional[str] = ..., stop_signal: _Optional[str] = ...) -> None: ...

class Disk(_message.Message):
    __slots__ = ("id", "size", "ready", "frozen", "says", "failed", "name", "labels", "tags", "made", "waiting", "doubtful", "architecture", "pinned", "lost")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    READY_FIELD_NUMBER: _ClassVar[int]
    FROZEN_FIELD_NUMBER: _ClassVar[int]
    SAYS_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    WAITING_FIELD_NUMBER: _ClassVar[int]
    DOUBTFUL_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    PINNED_FIELD_NUMBER: _ClassVar[int]
    LOST_FIELD_NUMBER: _ClassVar[int]
    id: str
    size: int
    ready: bool
    frozen: bool
    says: ImageSays
    failed: str
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    waiting: str
    doubtful: str
    architecture: _machine_pb2.Architecture
    pinned: Pinned
    lost: str
    def __init__(self, id: _Optional[str] = ..., size: _Optional[int] = ..., ready: _Optional[bool] = ..., frozen: _Optional[bool] = ..., says: _Optional[_Union[ImageSays, _Mapping]] = ..., failed: _Optional[str] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., waiting: _Optional[str] = ..., doubtful: _Optional[str] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., pinned: _Optional[_Union[Pinned, _Mapping]] = ..., lost: _Optional[str] = ...) -> None: ...

class Pinned(_message.Message):
    __slots__ = ("on", "workers", "waiting", "to")
    ON_FIELD_NUMBER: _ClassVar[int]
    WORKERS_FIELD_NUMBER: _ClassVar[int]
    WAITING_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    on: _containers.RepeatedScalarFieldContainer[str]
    workers: int
    waiting: str
    to: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, on: _Optional[_Iterable[str]] = ..., workers: _Optional[int] = ..., waiting: _Optional[str] = ..., to: _Optional[_Iterable[str]] = ...) -> None: ...

class PortRange(_message.Message):
    __slots__ = ("to",)
    FROM_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    to: int
    def __init__(self, to: _Optional[int] = ..., **kwargs) -> None: ...

class PortOrRange(_message.Message):
    __slots__ = ("port", "ports")
    PORT_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    port: int
    ports: PortRange
    def __init__(self, port: _Optional[int] = ..., ports: _Optional[_Union[PortRange, _Mapping]] = ...) -> None: ...

class Rule(_message.Message):
    __slots__ = ("action", "to", "protocol", "ports")
    class Action(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        ACTION_ALLOW: _ClassVar[Rule.Action]
        ACTION_DENY: _ClassVar[Rule.Action]
    ACTION_ALLOW: Rule.Action
    ACTION_DENY: Rule.Action
    class Protocol(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        PROTOCOL_TCP: _ClassVar[Rule.Protocol]
        PROTOCOL_UDP: _ClassVar[Rule.Protocol]
        PROTOCOL_ICMP: _ClassVar[Rule.Protocol]
    PROTOCOL_TCP: Rule.Protocol
    PROTOCOL_UDP: Rule.Protocol
    PROTOCOL_ICMP: Rule.Protocol
    ACTION_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    action: Rule.Action
    to: str
    protocol: Rule.Protocol
    ports: _containers.RepeatedCompositeFieldContainer[PortOrRange]
    def __init__(self, action: _Optional[_Union[Rule.Action, str]] = ..., to: _Optional[str] = ..., protocol: _Optional[_Union[Rule.Protocol, str]] = ..., ports: _Optional[_Iterable[_Union[PortOrRange, _Mapping]]] = ...) -> None: ...

class Rules(_message.Message):
    __slots__ = ("rules",)
    RULES_FIELD_NUMBER: _ClassVar[int]
    rules: _containers.RepeatedCompositeFieldContainer[Rule]
    def __init__(self, rules: _Optional[_Iterable[_Union[Rule, _Mapping]]] = ...) -> None: ...

class Egress(_message.Message):
    __slots__ = ("everything", "rules")
    EVERYTHING_FIELD_NUMBER: _ClassVar[int]
    RULES_FIELD_NUMBER: _ClassVar[int]
    everything: bool
    rules: Rules
    def __init__(self, everything: _Optional[bool] = ..., rules: _Optional[_Union[Rules, _Mapping]] = ...) -> None: ...

class BlockDevice(_message.Message):
    __slots__ = ("name", "disk", "mount_at")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    MOUNT_AT_FIELD_NUMBER: _ClassVar[int]
    name: str
    disk: str
    mount_at: str
    def __init__(self, name: _Optional[str] = ..., disk: _Optional[str] = ..., mount_at: _Optional[str] = ...) -> None: ...

class NetDevice(_message.Message):
    __slots__ = ("name", "network", "address", "egress", "names", "scope")
    NAME_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    EGRESS_FIELD_NUMBER: _ClassVar[int]
    NAMES_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    name: str
    network: str
    address: str
    egress: Egress
    names: _containers.RepeatedScalarFieldContainer[str]
    scope: int
    def __init__(self, name: _Optional[str] = ..., network: _Optional[str] = ..., address: _Optional[str] = ..., egress: _Optional[_Union[Egress, _Mapping]] = ..., names: _Optional[_Iterable[str]] = ..., scope: _Optional[int] = ...) -> None: ...

class Device(_message.Message):
    __slots__ = ("block", "net")
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    block: BlockDevice
    net: NetDevice
    def __init__(self, block: _Optional[_Union[BlockDevice, _Mapping]] = ..., net: _Optional[_Union[NetDevice, _Mapping]] = ...) -> None: ...

class Size(_message.Message):
    __slots__ = ("cpus", "memory", "most")
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    memory: int
    most: MostGiven
    def __init__(self, cpus: _Optional[int] = ..., memory: _Optional[int] = ..., most: _Optional[_Union[MostGiven, _Mapping]] = ...) -> None: ...

class MostGiven(_message.Message):
    __slots__ = ("cpus", "memory")
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    memory: int
    def __init__(self, cpus: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...

class Shape(_message.Message):
    __slots__ = ("cpus", "memory", "most", "kind", "devices")
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    DEVICES_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    memory: int
    most: _machine_pb2.Most
    kind: Kind
    devices: _containers.RepeatedCompositeFieldContainer[Device]
    def __init__(self, cpus: _Optional[int] = ..., memory: _Optional[int] = ..., most: _Optional[_Union[_machine_pb2.Most, _Mapping]] = ..., kind: _Optional[_Union[Kind, str]] = ..., devices: _Optional[_Iterable[_Union[Device, _Mapping]]] = ...) -> None: ...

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

class SecretRef(_message.Message):
    __slots__ = ("store", "name")
    STORE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    store: str
    name: str
    def __init__(self, store: _Optional[str] = ..., name: _Optional[str] = ...) -> None: ...

class EnvValue(_message.Message):
    __slots__ = ("value", "secret")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    value: str
    secret: SecretRef
    def __init__(self, value: _Optional[str] = ..., secret: _Optional[_Union[SecretRef, _Mapping]] = ...) -> None: ...

class SecretFile(_message.Message):
    __slots__ = ("path", "secret", "mode", "user")
    PATH_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    USER_FIELD_NUMBER: _ClassVar[int]
    path: str
    secret: SecretRef
    mode: int
    user: str
    def __init__(self, path: _Optional[str] = ..., secret: _Optional[_Union[SecretRef, _Mapping]] = ..., mode: _Optional[int] = ..., user: _Optional[str] = ...) -> None: ...

class Environment(_message.Message):
    __slots__ = ("env", "env_from", "files")
    class EnvEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: EnvValue
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[EnvValue, _Mapping]] = ...) -> None: ...
    ENV_FIELD_NUMBER: _ClassVar[int]
    ENV_FROM_FIELD_NUMBER: _ClassVar[int]
    FILES_FIELD_NUMBER: _ClassVar[int]
    env: _containers.MessageMap[str, EnvValue]
    env_from: _containers.RepeatedScalarFieldContainer[str]
    files: _containers.RepeatedCompositeFieldContainer[SecretFile]
    def __init__(self, env: _Optional[_Mapping[str, EnvValue]] = ..., env_from: _Optional[_Iterable[str]] = ..., files: _Optional[_Iterable[_Union[SecretFile, _Mapping]]] = ...) -> None: ...

class UsesService(_message.Message):
    __slots__ = ("service", "config")
    SERVICE_FIELD_NUMBER: _ClassVar[int]
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    service: str
    config: str
    def __init__(self, service: _Optional[str] = ..., config: _Optional[str] = ...) -> None: ...

class Inside(_message.Message):
    __slots__ = ("run", "environment", "services")
    RUN_FIELD_NUMBER: _ClassVar[int]
    ENVIRONMENT_FIELD_NUMBER: _ClassVar[int]
    SERVICES_FIELD_NUMBER: _ClassVar[int]
    run: Run
    environment: Environment
    services: _containers.RepeatedCompositeFieldContainer[UsesService]
    def __init__(self, run: _Optional[_Union[Run, _Mapping]] = ..., environment: _Optional[_Union[Environment, _Mapping]] = ..., services: _Optional[_Iterable[_Union[UsesService, _Mapping]]] = ...) -> None: ...

class FromOci(_message.Message):
    __slots__ = ("disk", "size", "inside", "interrupt_controller")
    DISK_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    INSIDE_FIELD_NUMBER: _ClassVar[int]
    INTERRUPT_CONTROLLER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    size: Size
    inside: Inside
    interrupt_controller: _machine_pb2.InterruptController
    def __init__(self, disk: _Optional[str] = ..., size: _Optional[_Union[Size, _Mapping]] = ..., inside: _Optional[_Union[Inside, _Mapping]] = ..., interrupt_controller: _Optional[_Union[_machine_pb2.InterruptController, str]] = ...) -> None: ...

class FromEfi(_message.Message):
    __slots__ = ("disk", "size", "architecture")
    DISK_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    size: Size
    architecture: _machine_pb2.Architecture
    def __init__(self, disk: _Optional[str] = ..., size: _Optional[_Union[Size, _Mapping]] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class Needs(_message.Message):
    __slots__ = ("architecture", "interrupt_controller")
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    INTERRUPT_CONTROLLER_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    interrupt_controller: _machine_pb2.InterruptController
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., interrupt_controller: _Optional[_Union[_machine_pb2.InterruptController, str]] = ...) -> None: ...

class Has(_message.Message):
    __slots__ = ("architecture", "interrupt_controllers")
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    INTERRUPT_CONTROLLERS_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    interrupt_controllers: _containers.RepeatedScalarFieldContainer[_machine_pb2.InterruptController]
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., interrupt_controllers: _Optional[_Iterable[_Union[_machine_pb2.InterruptController, str]]] = ...) -> None: ...

class FromPoint(_message.Message):
    __slots__ = ("point", "disk")
    POINT_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    point: str
    disk: str
    def __init__(self, point: _Optional[str] = ..., disk: _Optional[str] = ...) -> None: ...

class Start(_message.Message):
    __slots__ = ("oci", "efi", "point")
    OCI_FIELD_NUMBER: _ClassVar[int]
    EFI_FIELD_NUMBER: _ClassVar[int]
    POINT_FIELD_NUMBER: _ClassVar[int]
    oci: FromOci
    efi: FromEfi
    point: FromPoint
    def __init__(self, oci: _Optional[_Union[FromOci, _Mapping]] = ..., efi: _Optional[_Union[FromEfi, _Mapping]] = ..., point: _Optional[_Union[FromPoint, _Mapping]] = ...) -> None: ...

class PointDisk(_message.Message):
    __slots__ = ("name", "disk")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    name: str
    disk: str
    def __init__(self, name: _Optional[str] = ..., disk: _Optional[str] = ...) -> None: ...

class Point(_message.Message):
    __slots__ = ("id", "of", "shape", "disks", "ready", "name", "labels", "tags", "made", "inside", "failed", "doubtful", "needs", "pinned")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    SHAPE_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    READY_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    INSIDE_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    DOUBTFUL_FIELD_NUMBER: _ClassVar[int]
    NEEDS_FIELD_NUMBER: _ClassVar[int]
    PINNED_FIELD_NUMBER: _ClassVar[int]
    id: str
    of: str
    shape: Shape
    disks: _containers.RepeatedCompositeFieldContainer[PointDisk]
    ready: bool
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    inside: Inside
    failed: str
    doubtful: str
    needs: Needs
    pinned: Pinned
    def __init__(self, id: _Optional[str] = ..., of: _Optional[str] = ..., shape: _Optional[_Union[Shape, _Mapping]] = ..., disks: _Optional[_Iterable[_Union[PointDisk, _Mapping]]] = ..., ready: _Optional[bool] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., inside: _Optional[_Union[Inside, _Mapping]] = ..., failed: _Optional[str] = ..., doubtful: _Optional[str] = ..., needs: _Optional[_Union[Needs, _Mapping]] = ..., pinned: _Optional[_Union[Pinned, _Mapping]] = ...) -> None: ...

class PointFailed(_message.Message):
    __slots__ = ("point", "why")
    POINT_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    point: str
    why: str
    def __init__(self, point: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class NoSuchNetwork(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class NoSuchDisk(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class NoSuchPoint(_message.Message):
    __slots__ = ("point",)
    POINT_FIELD_NUMBER: _ClassVar[int]
    point: str
    def __init__(self, point: _Optional[str] = ...) -> None: ...

class NetworkInUse(_message.Message):
    __slots__ = ("network",)
    NETWORK_FIELD_NUMBER: _ClassVar[int]
    network: str
    def __init__(self, network: _Optional[str] = ...) -> None: ...

class DiskInUse(_message.Message):
    __slots__ = ("disk", "machine")
    DISK_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    machine: str
    def __init__(self, disk: _Optional[str] = ..., machine: _Optional[str] = ...) -> None: ...

class DiskFrozen(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class DiskHeld(_message.Message):
    __slots__ = ("disk", "point")
    DISK_FIELD_NUMBER: _ClassVar[int]
    POINT_FIELD_NUMBER: _ClassVar[int]
    disk: str
    point: str
    def __init__(self, disk: _Optional[str] = ..., point: _Optional[str] = ...) -> None: ...

class DiskNotLetGo(_message.Message):
    __slots__ = ("disk", "worker")
    DISK_FIELD_NUMBER: _ClassVar[int]
    WORKER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    worker: str
    def __init__(self, disk: _Optional[str] = ..., worker: _Optional[str] = ...) -> None: ...

class DiskLost(_message.Message):
    __slots__ = ("disk", "worker")
    DISK_FIELD_NUMBER: _ClassVar[int]
    WORKER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    worker: str
    def __init__(self, disk: _Optional[str] = ..., worker: _Optional[str] = ...) -> None: ...

class DiskNotWhole(_message.Message):
    __slots__ = ("disk", "worker")
    DISK_FIELD_NUMBER: _ClassVar[int]
    WORKER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    worker: str
    def __init__(self, disk: _Optional[str] = ..., worker: _Optional[str] = ...) -> None: ...

class NeverReady(_message.Message):
    __slots__ = ("disk", "why")
    DISK_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    disk: str
    why: str
    def __init__(self, disk: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class NotMoving(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class NotReady(_message.Message):
    __slots__ = ("disk", "point")
    DISK_FIELD_NUMBER: _ClassVar[int]
    POINT_FIELD_NUMBER: _ClassVar[int]
    disk: str
    point: str
    def __init__(self, disk: _Optional[str] = ..., point: _Optional[str] = ...) -> None: ...

class NameTwice(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class NothingToRun(_message.Message):
    __slots__ = ("disk",)
    DISK_FIELD_NUMBER: _ClassVar[int]
    disk: str
    def __init__(self, disk: _Optional[str] = ...) -> None: ...

class NotSmaller(_message.Message):
    __slots__ = ("size",)
    SIZE_FIELD_NUMBER: _ClassVar[int]
    size: int
    def __init__(self, size: _Optional[int] = ...) -> None: ...

class Mismatch(_message.Message):
    __slots__ = ("device",)
    DEVICE_FIELD_NUMBER: _ClassVar[int]
    device: str
    def __init__(self, device: _Optional[str] = ...) -> None: ...

class AddressTaken(_message.Message):
    __slots__ = ("address",)
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    address: str
    def __init__(self, address: _Optional[str] = ...) -> None: ...

class NoInit(_message.Message):
    __slots__ = ("machine",)
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    machine: str
    def __init__(self, machine: _Optional[str] = ...) -> None: ...

class WorkerOtherArchitecture(_message.Message):
    __slots__ = ("worker", "architecture", "pinned")
    WORKER_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    PINNED_FIELD_NUMBER: _ClassVar[int]
    worker: str
    architecture: _machine_pb2.Architecture
    pinned: _machine_pb2.Architecture
    def __init__(self, worker: _Optional[str] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., pinned: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class NoRoomToPin(_message.Message):
    __slots__ = ("worker", "lacks")
    WORKER_FIELD_NUMBER: _ClassVar[int]
    LACKS_FIELD_NUMBER: _ClassVar[int]
    worker: str
    lacks: int
    def __init__(self, worker: _Optional[str] = ..., lacks: _Optional[int] = ...) -> None: ...

class NoRoom(_message.Message):
    __slots__ = ("why", "lacks")
    WHY_FIELD_NUMBER: _ClassVar[int]
    LACKS_FIELD_NUMBER: _ClassVar[int]
    why: str
    lacks: _containers.RepeatedCompositeFieldContainer[Lacking]
    def __init__(self, why: _Optional[str] = ..., lacks: _Optional[_Iterable[_Union[Lacking, _Mapping]]] = ...) -> None: ...

class Lacking(_message.Message):
    __slots__ = ("architecture", "interrupt_controller")
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    INTERRUPT_CONTROLLER_FIELD_NUMBER: _ClassVar[int]
    architecture: ArchitectureLacking
    interrupt_controller: InterruptControllerLacking
    def __init__(self, architecture: _Optional[_Union[ArchitectureLacking, _Mapping]] = ..., interrupt_controller: _Optional[_Union[InterruptControllerLacking, _Mapping]] = ...) -> None: ...

class InterruptControllerLacking(_message.Message):
    __slots__ = ("has", "needs")
    HAS_FIELD_NUMBER: _ClassVar[int]
    NEEDS_FIELD_NUMBER: _ClassVar[int]
    has: _containers.RepeatedScalarFieldContainer[_machine_pb2.InterruptController]
    needs: _machine_pb2.InterruptController
    def __init__(self, has: _Optional[_Iterable[_Union[_machine_pb2.InterruptController, str]]] = ..., needs: _Optional[_Union[_machine_pb2.InterruptController, str]] = ...) -> None: ...

class GicV2Processors(_message.Message):
    __slots__ = ("cpus",)
    CPUS_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    def __init__(self, cpus: _Optional[int] = ...) -> None: ...

class TooManyProcessors(_message.Message):
    __slots__ = ("cpus",)
    CPUS_FIELD_NUMBER: _ClassVar[int]
    cpus: int
    def __init__(self, cpus: _Optional[int] = ...) -> None: ...

class NoInterruptControllerThere(_message.Message):
    __slots__ = ("architecture",)
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class ArchitectureLacking(_message.Message):
    __slots__ = ("has", "needs")
    HAS_FIELD_NUMBER: _ClassVar[int]
    NEEDS_FIELD_NUMBER: _ClassVar[int]
    has: _machine_pb2.Architecture
    needs: _machine_pb2.Architecture
    def __init__(self, has: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., needs: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class NoFirmwareThere(_message.Message):
    __slots__ = ("architecture",)
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class NoPlugThere(_message.Message):
    __slots__ = ("architecture",)
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    architecture: _machine_pb2.Architecture
    def __init__(self, architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class OtherArchitecture(_message.Message):
    __slots__ = ("disk", "disk_architecture", "machine")
    DISK_FIELD_NUMBER: _ClassVar[int]
    DISK_ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    disk_architecture: _machine_pb2.Architecture
    machine: _machine_pb2.Architecture
    def __init__(self, disk: _Optional[str] = ..., disk_architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ..., machine: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class SecretStore(_message.Message):
    __slots__ = ("id", "secrets", "name", "labels", "tags", "made")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    SECRETS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    secrets: _containers.RepeatedScalarFieldContainer[str]
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., secrets: _Optional[_Iterable[str]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class NoSuchStore(_message.Message):
    __slots__ = ("store",)
    STORE_FIELD_NUMBER: _ClassVar[int]
    store: str
    def __init__(self, store: _Optional[str] = ...) -> None: ...

class RegistryCredential(_message.Message):
    __slots__ = ("id", "registry", "username", "secret", "name", "labels", "tags", "made")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_FIELD_NUMBER: _ClassVar[int]
    USERNAME_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    registry: str
    username: str
    secret: SecretRef
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., registry: _Optional[str] = ..., username: _Optional[str] = ..., secret: _Optional[_Union[SecretRef, _Mapping]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class NoSuchCredential(_message.Message):
    __slots__ = ("credential",)
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    credential: str
    def __init__(self, credential: _Optional[str] = ...) -> None: ...

class OtherRegistry(_message.Message):
    __slots__ = ("credential", "registry", "image")
    CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    REGISTRY_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    credential: str
    registry: str
    image: str
    def __init__(self, credential: _Optional[str] = ..., registry: _Optional[str] = ..., image: _Optional[str] = ...) -> None: ...

class NoSuchSecret(_message.Message):
    __slots__ = ("secret",)
    SECRET_FIELD_NUMBER: _ClassVar[int]
    secret: SecretRef
    def __init__(self, secret: _Optional[_Union[SecretRef, _Mapping]] = ...) -> None: ...

class SecretInUse(_message.Message):
    __slots__ = ("secret",)
    SECRET_FIELD_NUMBER: _ClassVar[int]
    secret: SecretRef
    def __init__(self, secret: _Optional[_Union[SecretRef, _Mapping]] = ...) -> None: ...

class StoreInUse(_message.Message):
    __slots__ = ("store",)
    STORE_FIELD_NUMBER: _ClassVar[int]
    store: str
    def __init__(self, store: _Optional[str] = ...) -> None: ...

class AddressBlocks(_message.Message):
    __slots__ = ("blocks",)
    BLOCKS_FIELD_NUMBER: _ClassVar[int]
    blocks: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, blocks: _Optional[_Iterable[str]] = ...) -> None: ...
