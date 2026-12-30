import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Protocol(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PROTOCOL_TCP: _ClassVar[Protocol]
    PROTOCOL_UDP: _ClassVar[Protocol]

class RangeUse(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RANGE_USE_PORTS: _ClassVar[RangeUse]
    RANGE_USE_HOSTS: _ClassVar[RangeUse]

class Mode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MODE_HTTP: _ClassVar[Mode]
    MODE_TLS: _ClassVar[Mode]
    MODE_PASS: _ClassVar[Mode]

class RecordKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RECORD_KIND_A: _ClassVar[RecordKind]
    RECORD_KIND_AAAA: _ClassVar[RecordKind]
    RECORD_KIND_CNAME: _ClassVar[RecordKind]
    RECORD_KIND_TXT: _ClassVar[RecordKind]
    RECORD_KIND_MX: _ClassVar[RecordKind]
    RECORD_KIND_CAA: _ClassVar[RecordKind]

class Challenge(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CHALLENGE_HTTP_01: _ClassVar[Challenge]
    CHALLENGE_DNS_01: _ClassVar[Challenge]
PROTOCOL_TCP: Protocol
PROTOCOL_UDP: Protocol
RANGE_USE_PORTS: RangeUse
RANGE_USE_HOSTS: RangeUse
MODE_HTTP: Mode
MODE_TLS: Mode
MODE_PASS: Mode
RECORD_KIND_A: RecordKind
RECORD_KIND_AAAA: RecordKind
RECORD_KIND_CNAME: RecordKind
RECORD_KIND_TXT: RecordKind
RECORD_KIND_MX: RecordKind
RECORD_KIND_CAA: RecordKind
CHALLENGE_HTTP_01: Challenge
CHALLENGE_DNS_01: Challenge

class RangeConfig(_message.Message):
    __slots__ = ("name", "use", "blocks", "only")
    NAME_FIELD_NUMBER: _ClassVar[int]
    USE_FIELD_NUMBER: _ClassVar[int]
    BLOCKS_FIELD_NUMBER: _ClassVar[int]
    ONLY_FIELD_NUMBER: _ClassVar[int]
    name: str
    use: RangeUse
    blocks: _containers.RepeatedScalarFieldContainer[str]
    only: _containers.RepeatedCompositeFieldContainer[_model_pb2.PortRange]
    def __init__(self, name: _Optional[str] = ..., use: _Optional[_Union[RangeUse, str]] = ..., blocks: _Optional[_Iterable[str]] = ..., only: _Optional[_Iterable[_Union[_model_pb2.PortRange, _Mapping]]] = ...) -> None: ...

class Dns(_message.Message):
    __slots__ = ("address", "name")
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    address: str
    name: str
    def __init__(self, address: _Optional[str] = ..., name: _Optional[str] = ...) -> None: ...

class IngressConfig(_message.Message):
    __slots__ = ("addresses", "dns")
    ADDRESSES_FIELD_NUMBER: _ClassVar[int]
    DNS_FIELD_NUMBER: _ClassVar[int]
    addresses: _containers.RepeatedScalarFieldContainer[str]
    dns: Dns
    def __init__(self, addresses: _Optional[_Iterable[str]] = ..., dns: _Optional[_Union[Dns, _Mapping]] = ...) -> None: ...

class Range(_message.Message):
    __slots__ = ("name", "use", "blocks", "held", "only")
    class Held(_message.Message):
        __slots__ = ("address", "by")
        ADDRESS_FIELD_NUMBER: _ClassVar[int]
        BY_FIELD_NUMBER: _ClassVar[int]
        address: str
        by: str
        def __init__(self, address: _Optional[str] = ..., by: _Optional[str] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    USE_FIELD_NUMBER: _ClassVar[int]
    BLOCKS_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    ONLY_FIELD_NUMBER: _ClassVar[int]
    name: str
    use: RangeUse
    blocks: _containers.RepeatedScalarFieldContainer[str]
    held: _containers.RepeatedCompositeFieldContainer[Range.Held]
    only: _containers.RepeatedCompositeFieldContainer[_model_pb2.PortRange]
    def __init__(self, name: _Optional[str] = ..., use: _Optional[_Union[RangeUse, str]] = ..., blocks: _Optional[_Iterable[str]] = ..., held: _Optional[_Iterable[_Union[Range.Held, _Mapping]]] = ..., only: _Optional[_Iterable[_Union[_model_pb2.PortRange, _Mapping]]] = ...) -> None: ...

class Target(_message.Message):
    __slots__ = ("machine", "net", "port")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    NET_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    machine: str
    net: str
    port: int
    def __init__(self, machine: _Optional[str] = ..., net: _Optional[str] = ..., port: _Optional[int] = ...) -> None: ...

class PublicPort(_message.Message):
    __slots__ = ("id", "range", "address", "port", "protocol", "to", "name", "labels", "tags", "made")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    range: str
    address: str
    port: int
    protocol: Protocol
    to: Target
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., range: _Optional[str] = ..., address: _Optional[str] = ..., port: _Optional[int] = ..., protocol: _Optional[_Union[Protocol, str]] = ..., to: _Optional[_Union[Target, _Mapping]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., **kwargs) -> None: ...

class NoSuchRange(_message.Message):
    __slots__ = ("range",)
    RANGE_FIELD_NUMBER: _ClassVar[int]
    range: str
    def __init__(self, range: _Optional[str] = ...) -> None: ...

class NoSuchPort(_message.Message):
    __slots__ = ("port",)
    PORT_FIELD_NUMBER: _ClassVar[int]
    port: str
    def __init__(self, port: _Optional[str] = ...) -> None: ...

class NotInRange(_message.Message):
    __slots__ = ("address",)
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    address: str
    def __init__(self, address: _Optional[str] = ...) -> None: ...

class NotForPorts(_message.Message):
    __slots__ = ("range",)
    RANGE_FIELD_NUMBER: _ClassVar[int]
    range: str
    def __init__(self, range: _Optional[str] = ...) -> None: ...

class PortNotGiven(_message.Message):
    __slots__ = ("range", "port")
    RANGE_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    range: str
    port: int
    def __init__(self, range: _Optional[str] = ..., port: _Optional[int] = ...) -> None: ...

class PortTaken(_message.Message):
    __slots__ = ("port", "address")
    PORT_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    port: int
    address: str
    def __init__(self, port: _Optional[int] = ..., address: _Optional[str] = ...) -> None: ...

class NoFreePort(_message.Message):
    __slots__ = ("address",)
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    address: str
    def __init__(self, address: _Optional[str] = ...) -> None: ...

class HostTarget(_message.Message):
    __slots__ = ("machine", "port")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    machine: str
    port: int
    def __init__(self, machine: _Optional[str] = ..., port: _Optional[int] = ...) -> None: ...

class Host(_message.Message):
    __slots__ = ("id", "hostname", "mode", "to", "certificate", "proxy_protocol", "cluster", "owner", "resolves", "ready", "name", "labels", "tags", "made", "wakes")
    class ByCluster(_message.Message):
        __slots__ = ("zone",)
        ZONE_FIELD_NUMBER: _ClassVar[int]
        zone: str
        def __init__(self, zone: _Optional[str] = ...) -> None: ...
    class ByOwner(_message.Message):
        __slots__ = ("addresses",)
        ADDRESSES_FIELD_NUMBER: _ClassVar[int]
        addresses: _containers.RepeatedScalarFieldContainer[str]
        def __init__(self, addresses: _Optional[_Iterable[str]] = ...) -> None: ...
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    PROXY_PROTOCOL_FIELD_NUMBER: _ClassVar[int]
    CLUSTER_FIELD_NUMBER: _ClassVar[int]
    OWNER_FIELD_NUMBER: _ClassVar[int]
    RESOLVES_FIELD_NUMBER: _ClassVar[int]
    READY_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    WAKES_FIELD_NUMBER: _ClassVar[int]
    id: str
    hostname: str
    mode: Mode
    to: HostTarget
    certificate: str
    proxy_protocol: bool
    cluster: Host.ByCluster
    owner: Host.ByOwner
    resolves: bool
    ready: bool
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    wakes: bool
    def __init__(self, id: _Optional[str] = ..., hostname: _Optional[str] = ..., mode: _Optional[_Union[Mode, str]] = ..., to: _Optional[_Union[HostTarget, _Mapping]] = ..., certificate: _Optional[str] = ..., proxy_protocol: _Optional[bool] = ..., cluster: _Optional[_Union[Host.ByCluster, _Mapping]] = ..., owner: _Optional[_Union[Host.ByOwner, _Mapping]] = ..., resolves: _Optional[bool] = ..., ready: _Optional[bool] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., wakes: _Optional[bool] = ..., **kwargs) -> None: ...

class NoSuchHost(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class HostNameTaken(_message.Message):
    __slots__ = ("hostname",)
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    hostname: str
    def __init__(self, hostname: _Optional[str] = ...) -> None: ...

class Unneeded(_message.Message):
    __slots__ = ("host",)
    HOST_FIELD_NUMBER: _ClassVar[int]
    host: str
    def __init__(self, host: _Optional[str] = ...) -> None: ...

class DnsRecord(_message.Message):
    __slots__ = ("name", "kind", "values", "ttl", "by")
    class By(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        BY_CLUSTER: _ClassVar[DnsRecord.By]
        BY_CALLER: _ClassVar[DnsRecord.By]
    BY_CLUSTER: DnsRecord.By
    BY_CALLER: DnsRecord.By
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    VALUES_FIELD_NUMBER: _ClassVar[int]
    TTL_FIELD_NUMBER: _ClassVar[int]
    BY_FIELD_NUMBER: _ClassVar[int]
    name: str
    kind: RecordKind
    values: _containers.RepeatedScalarFieldContainer[str]
    ttl: int
    by: DnsRecord.By
    def __init__(self, name: _Optional[str] = ..., kind: _Optional[_Union[RecordKind, str]] = ..., values: _Optional[_Iterable[str]] = ..., ttl: _Optional[int] = ..., by: _Optional[_Union[DnsRecord.By, str]] = ...) -> None: ...

class Zone(_message.Message):
    __slots__ = ("id", "domain", "name_servers", "delegated", "records", "name", "labels", "tags", "made")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    DOMAIN_FIELD_NUMBER: _ClassVar[int]
    NAME_SERVERS_FIELD_NUMBER: _ClassVar[int]
    DELEGATED_FIELD_NUMBER: _ClassVar[int]
    RECORDS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    domain: str
    name_servers: _containers.RepeatedScalarFieldContainer[str]
    delegated: bool
    records: _containers.RepeatedCompositeFieldContainer[DnsRecord]
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., domain: _Optional[str] = ..., name_servers: _Optional[_Iterable[str]] = ..., delegated: _Optional[bool] = ..., records: _Optional[_Iterable[_Union[DnsRecord, _Mapping]]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class NoSuchZone(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class NoSuchRecord(_message.Message):
    __slots__ = ("name", "kind")
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    name: str
    kind: RecordKind
    def __init__(self, name: _Optional[str] = ..., kind: _Optional[_Union[RecordKind, str]] = ...) -> None: ...

class ZoneTaken(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class NotInZone(_message.Message):
    __slots__ = ("name", "zone")
    NAME_FIELD_NUMBER: _ClassVar[int]
    ZONE_FIELD_NUMBER: _ClassVar[int]
    name: str
    zone: str
    def __init__(self, name: _Optional[str] = ..., zone: _Optional[str] = ...) -> None: ...

class MadeByCluster(_message.Message):
    __slots__ = ("name", "kind")
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    name: str
    kind: RecordKind
    def __init__(self, name: _Optional[str] = ..., kind: _Optional[_Union[RecordKind, str]] = ...) -> None: ...

class AliasAlone(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class ZoneInUse(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: str
    def __init__(self, zone: _Optional[str] = ...) -> None: ...

class SshKey(_message.Message):
    __slots__ = ("id", "key", "fingerprint", "users", "name", "labels", "tags", "made")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    FINGERPRINT_FIELD_NUMBER: _ClassVar[int]
    USERS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    key: str
    fingerprint: str
    users: _containers.RepeatedScalarFieldContainer[str]
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., key: _Optional[str] = ..., fingerprint: _Optional[str] = ..., users: _Optional[_Iterable[str]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Gateway(_message.Message):
    __slots__ = ("id", "range", "address", "port", "held", "to", "host_key", "keys", "name", "labels", "tags", "made")
    class HostKey(_message.Message):
        __slots__ = ("key", "fingerprint")
        KEY_FIELD_NUMBER: _ClassVar[int]
        FINGERPRINT_FIELD_NUMBER: _ClassVar[int]
        key: str
        fingerprint: str
        def __init__(self, key: _Optional[str] = ..., fingerprint: _Optional[str] = ...) -> None: ...
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    PORT_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    HOST_KEY_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    range: str
    address: str
    port: int
    held: str
    to: str
    host_key: Gateway.HostKey
    keys: _containers.RepeatedCompositeFieldContainer[SshKey]
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., range: _Optional[str] = ..., address: _Optional[str] = ..., port: _Optional[int] = ..., held: _Optional[str] = ..., to: _Optional[str] = ..., host_key: _Optional[_Union[Gateway.HostKey, _Mapping]] = ..., keys: _Optional[_Iterable[_Union[SshKey, _Mapping]]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., **kwargs) -> None: ...

class KeptGateway(_message.Message):
    __slots__ = ("gateway", "host_key")
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    HOST_KEY_FIELD_NUMBER: _ClassVar[int]
    gateway: Gateway
    host_key: bytes
    def __init__(self, gateway: _Optional[_Union[Gateway, _Mapping]] = ..., host_key: _Optional[bytes] = ...) -> None: ...

class NoSuchGateway(_message.Message):
    __slots__ = ("gateway",)
    GATEWAY_FIELD_NUMBER: _ClassVar[int]
    gateway: str
    def __init__(self, gateway: _Optional[str] = ...) -> None: ...

class NoSuchSshKey(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...

class NotAKey(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NotABlock(_message.Message):
    __slots__ = ("block",)
    BLOCK_FIELD_NUMBER: _ClassVar[int]
    block: str
    def __init__(self, block: _Optional[str] = ...) -> None: ...

class KeyTwice(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...

class Ca(_message.Message):
    __slots__ = ("name", "certificate", "key", "days")
    NAME_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    DAYS_FIELD_NUMBER: _ClassVar[int]
    name: str
    certificate: str
    key: str
    days: int
    def __init__(self, name: _Optional[str] = ..., certificate: _Optional[str] = ..., key: _Optional[str] = ..., days: _Optional[int] = ...) -> None: ...

class Acme(_message.Message):
    __slots__ = ("name", "directory", "email", "account", "challenge", "challenges")
    class Account(_message.Message):
        __slots__ = ("key_id", "key")
        KEY_ID_FIELD_NUMBER: _ClassVar[int]
        KEY_FIELD_NUMBER: _ClassVar[int]
        key_id: str
        key: str
        def __init__(self, key_id: _Optional[str] = ..., key: _Optional[str] = ...) -> None: ...
    NAME_FIELD_NUMBER: _ClassVar[int]
    DIRECTORY_FIELD_NUMBER: _ClassVar[int]
    EMAIL_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_FIELD_NUMBER: _ClassVar[int]
    CHALLENGE_FIELD_NUMBER: _ClassVar[int]
    CHALLENGES_FIELD_NUMBER: _ClassVar[int]
    name: str
    directory: str
    email: str
    account: Acme.Account
    challenge: Challenge
    challenges: _containers.RepeatedScalarFieldContainer[Challenge]
    def __init__(self, name: _Optional[str] = ..., directory: _Optional[str] = ..., email: _Optional[str] = ..., account: _Optional[_Union[Acme.Account, _Mapping]] = ..., challenge: _Optional[_Union[Challenge, str]] = ..., challenges: _Optional[_Iterable[_Union[Challenge, str]]] = ...) -> None: ...

class Issuer(_message.Message):
    __slots__ = ("ca", "acme")
    CA_FIELD_NUMBER: _ClassVar[int]
    ACME_FIELD_NUMBER: _ClassVar[int]
    ca: Ca
    acme: Acme
    def __init__(self, ca: _Optional[_Union[Ca, _Mapping]] = ..., acme: _Optional[_Union[Acme, _Mapping]] = ...) -> None: ...

class IssuerSeen(_message.Message):
    __slots__ = ("ca", "acme")
    class Ca(_message.Message):
        __slots__ = ("name", "certificate", "days")
        NAME_FIELD_NUMBER: _ClassVar[int]
        CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
        DAYS_FIELD_NUMBER: _ClassVar[int]
        name: str
        certificate: str
        days: int
        def __init__(self, name: _Optional[str] = ..., certificate: _Optional[str] = ..., days: _Optional[int] = ...) -> None: ...
    class Acme(_message.Message):
        __slots__ = ("name", "directory", "email", "account", "challenge", "challenges")
        class Account(_message.Message):
            __slots__ = ("key_id",)
            KEY_ID_FIELD_NUMBER: _ClassVar[int]
            key_id: str
            def __init__(self, key_id: _Optional[str] = ...) -> None: ...
        NAME_FIELD_NUMBER: _ClassVar[int]
        DIRECTORY_FIELD_NUMBER: _ClassVar[int]
        EMAIL_FIELD_NUMBER: _ClassVar[int]
        ACCOUNT_FIELD_NUMBER: _ClassVar[int]
        CHALLENGE_FIELD_NUMBER: _ClassVar[int]
        CHALLENGES_FIELD_NUMBER: _ClassVar[int]
        name: str
        directory: str
        email: str
        account: IssuerSeen.Acme.Account
        challenge: Challenge
        challenges: _containers.RepeatedScalarFieldContainer[Challenge]
        def __init__(self, name: _Optional[str] = ..., directory: _Optional[str] = ..., email: _Optional[str] = ..., account: _Optional[_Union[IssuerSeen.Acme.Account, _Mapping]] = ..., challenge: _Optional[_Union[Challenge, str]] = ..., challenges: _Optional[_Iterable[_Union[Challenge, str]]] = ...) -> None: ...
    CA_FIELD_NUMBER: _ClassVar[int]
    ACME_FIELD_NUMBER: _ClassVar[int]
    ca: IssuerSeen.Ca
    acme: IssuerSeen.Acme
    def __init__(self, ca: _Optional[_Union[IssuerSeen.Ca, _Mapping]] = ..., acme: _Optional[_Union[IssuerSeen.Acme, _Mapping]] = ...) -> None: ...

class Certificate(_message.Message):
    __slots__ = ("id", "hostnames", "secrets", "issuer", "state", "why", "expires", "name", "labels", "tags", "made")
    class State(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATE_PENDING: _ClassVar[Certificate.State]
        STATE_ISSUED: _ClassVar[Certificate.State]
        STATE_FAILED: _ClassVar[Certificate.State]
        STATE_EXPIRED: _ClassVar[Certificate.State]
    STATE_PENDING: Certificate.State
    STATE_ISSUED: Certificate.State
    STATE_FAILED: Certificate.State
    STATE_EXPIRED: Certificate.State
    class FromSecrets(_message.Message):
        __slots__ = ("certificate", "key")
        CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
        KEY_FIELD_NUMBER: _ClassVar[int]
        certificate: _model_pb2.SecretRef
        key: _model_pb2.SecretRef
        def __init__(self, certificate: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., key: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...
    class FromIssuer(_message.Message):
        __slots__ = ("issuer",)
        ISSUER_FIELD_NUMBER: _ClassVar[int]
        issuer: str
        def __init__(self, issuer: _Optional[str] = ...) -> None: ...
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    HOSTNAMES_FIELD_NUMBER: _ClassVar[int]
    SECRETS_FIELD_NUMBER: _ClassVar[int]
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    id: str
    hostnames: _containers.RepeatedScalarFieldContainer[str]
    secrets: Certificate.FromSecrets
    issuer: Certificate.FromIssuer
    state: Certificate.State
    why: str
    expires: _timestamp_pb2.Timestamp
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    def __init__(self, id: _Optional[str] = ..., hostnames: _Optional[_Iterable[str]] = ..., secrets: _Optional[_Union[Certificate.FromSecrets, _Mapping]] = ..., issuer: _Optional[_Union[Certificate.FromIssuer, _Mapping]] = ..., state: _Optional[_Union[Certificate.State, str]] = ..., why: _Optional[str] = ..., expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class KeptCertificate(_message.Message):
    __slots__ = ("certificate", "key", "chain", "alone", "renewing", "ordered", "shown", "judged_certificate", "judged_key", "proofs")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    ALONE_FIELD_NUMBER: _ClassVar[int]
    RENEWING_FIELD_NUMBER: _ClassVar[int]
    ORDERED_FIELD_NUMBER: _ClassVar[int]
    SHOWN_FIELD_NUMBER: _ClassVar[int]
    JUDGED_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    JUDGED_KEY_FIELD_NUMBER: _ClassVar[int]
    PROOFS_FIELD_NUMBER: _ClassVar[int]
    certificate: Certificate
    key: bytes
    chain: str
    alone: str
    renewing: bool
    ordered: Ordered
    shown: ShownPair
    judged_certificate: bytes
    judged_key: bytes
    proofs: _containers.RepeatedCompositeFieldContainer[DnsProof]
    def __init__(self, certificate: _Optional[_Union[Certificate, _Mapping]] = ..., key: _Optional[bytes] = ..., chain: _Optional[str] = ..., alone: _Optional[str] = ..., renewing: _Optional[bool] = ..., ordered: _Optional[_Union[Ordered, _Mapping]] = ..., shown: _Optional[_Union[ShownPair, _Mapping]] = ..., judged_certificate: _Optional[bytes] = ..., judged_key: _Optional[bytes] = ..., proofs: _Optional[_Iterable[_Union[DnsProof, _Mapping]]] = ...) -> None: ...

class ShownPair(_message.Message):
    __slots__ = ("chain", "key")
    CHAIN_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    chain: str
    key: bytes
    def __init__(self, chain: _Optional[str] = ..., key: _Optional[bytes] = ...) -> None: ...

class Ordered(_message.Message):
    __slots__ = ("url", "key", "at")
    URL_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    url: str
    key: bytes
    at: int
    def __init__(self, url: _Optional[str] = ..., key: _Optional[bytes] = ..., at: _Optional[int] = ...) -> None: ...

class OwnName(_message.Message):
    __slots__ = ("program", "hostname", "certificate")
    class Program(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        PROGRAM_API: _ClassVar[OwnName.Program]
        PROGRAM_CONSOLE: _ClassVar[OwnName.Program]
    PROGRAM_API: OwnName.Program
    PROGRAM_CONSOLE: OwnName.Program
    PROGRAM_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    program: OwnName.Program
    hostname: str
    certificate: str
    def __init__(self, program: _Optional[_Union[OwnName.Program, str]] = ..., hostname: _Optional[str] = ..., certificate: _Optional[str] = ..., **kwargs) -> None: ...

class Http01(_message.Message):
    __slots__ = ("token", "answer", "hostname", "certificate")
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    ANSWER_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    token: str
    answer: str
    hostname: str
    certificate: str
    def __init__(self, token: _Optional[str] = ..., answer: _Optional[str] = ..., hostname: _Optional[str] = ..., certificate: _Optional[str] = ...) -> None: ...

class AcmeAccount(_message.Message):
    __slots__ = ("issuer", "directory", "credentials")
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    DIRECTORY_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    issuer: str
    directory: str
    credentials: bytes
    def __init__(self, issuer: _Optional[str] = ..., directory: _Optional[str] = ..., credentials: _Optional[bytes] = ...) -> None: ...

class DnsProof(_message.Message):
    __slots__ = ("name", "value")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    name: str
    value: str
    def __init__(self, name: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class NoSuchIssuer(_message.Message):
    __slots__ = ("issuer",)
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    issuer: str
    def __init__(self, issuer: _Optional[str] = ...) -> None: ...

class NoSuchCertificate(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...

class NoIssuer(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class OutsideZones(_message.Message):
    __slots__ = ("hostname",)
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    hostname: str
    def __init__(self, hostname: _Optional[str] = ...) -> None: ...

class NotCovered(_message.Message):
    __slots__ = ("certificate", "hostname")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    hostname: str
    def __init__(self, certificate: _Optional[str] = ..., hostname: _Optional[str] = ...) -> None: ...

class CannotProveWildcard(_message.Message):
    __slots__ = ("hostname",)
    HOSTNAME_FIELD_NUMBER: _ClassVar[int]
    hostname: str
    def __init__(self, hostname: _Optional[str] = ...) -> None: ...

class NotACertificate(_message.Message):
    __slots__ = ("certificate", "key")
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    certificate: _model_pb2.SecretRef
    key: _model_pb2.SecretRef
    def __init__(self, certificate: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ..., key: _Optional[_Union[_model_pb2.SecretRef, _Mapping]] = ...) -> None: ...

class NotIssued(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...

class CertificateInUse(_message.Message):
    __slots__ = ("certificate",)
    CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    certificate: str
    def __init__(self, certificate: _Optional[str] = ...) -> None: ...
