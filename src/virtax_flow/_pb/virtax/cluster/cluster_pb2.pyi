import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as _machine_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from virtax_flow._pb.virtax.cluster import ingress_pb2 as _ingress_pb2
from virtax_flow._pb.virtax.cluster import access_pb2 as _access_pb2
from virtax_flow._pb.virtax.cluster import storage_pb2 as _storage_pb2
from virtax_flow._pb.virtax.cluster import changes_pb2 as _changes_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Membership(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MEMBERSHIP_SERVING: _ClassVar[Membership]
    MEMBERSHIP_DRAINING: _ClassVar[Membership]
    MEMBERSHIP_DRAINED: _ClassVar[Membership]

class Placement(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PLACEMENT_INCLUDED: _ClassVar[Placement]
    PLACEMENT_EXCLUDED: _ClassVar[Placement]

class Health(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    HEALTH_ALIVE: _ClassVar[Health]
    HEALTH_DEAD: _ClassVar[Health]

class Doing(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DOING_MOVE: _ClassVar[Doing]
    DOING_HIBERNATION: _ClassVar[Doing]
    DOING_START: _ClassVar[Doing]
    DOING_RUN: _ClassVar[Doing]
MEMBERSHIP_SERVING: Membership
MEMBERSHIP_DRAINING: Membership
MEMBERSHIP_DRAINED: Membership
PLACEMENT_INCLUDED: Placement
PLACEMENT_EXCLUDED: Placement
HEALTH_ALIVE: Health
HEALTH_DEAD: Health
DOING_MOVE: Doing
DOING_HIBERNATION: Doing
DOING_START: Doing
DOING_RUN: Doing

class Control(_message.Message):
    __slots__ = ("name", "at", "build", "held", "applies", "cpus", "memory_total", "has")
    NAME_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    name: str
    at: str
    build: str
    held: str
    applies: _changes_pb2.Applies
    cpus: int
    memory_total: int
    has: _model_pb2.Has
    def __init__(self, name: _Optional[str] = ..., at: _Optional[str] = ..., build: _Optional[str] = ..., held: _Optional[str] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ..., cpus: _Optional[int] = ..., memory_total: _Optional[int] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ...) -> None: ...

class Ingress(_message.Message):
    __slots__ = ("name", "at")
    NAME_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    name: str
    at: str
    def __init__(self, name: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...

class Worker(_message.Message):
    __slots__ = ("name", "at")
    NAME_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    name: str
    at: str
    def __init__(self, name: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...

class Learner(_message.Message):
    __slots__ = ("ingress", "worker")
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    WORKER_FIELD_NUMBER: _ClassVar[int]
    ingress: Ingress
    worker: Worker
    def __init__(self, ingress: _Optional[_Union[Ingress, _Mapping]] = ..., worker: _Optional[_Union[Worker, _Mapping]] = ...) -> None: ...

class Node(_message.Message):
    __slots__ = ("control", "ingress", "worker")
    CONTROL_FIELD_NUMBER: _ClassVar[int]
    INGRESS_FIELD_NUMBER: _ClassVar[int]
    WORKER_FIELD_NUMBER: _ClassVar[int]
    control: Control
    ingress: Ingress
    worker: Worker
    def __init__(self, control: _Optional[_Union[Control, _Mapping]] = ..., ingress: _Optional[_Union[Ingress, _Mapping]] = ..., worker: _Optional[_Union[Worker, _Mapping]] = ...) -> None: ...

class Member(_message.Message):
    __slots__ = ("node", "membership", "placement", "health", "build", "cpus", "memory_total", "memory_in_use", "memory_given", "overcommit", "memory_reclaimable", "memory_put_away", "put_away_room", "pool", "pool_free", "held", "disk", "disk_used", "disk_unpushed", "disk_cached", "applies", "endpoint", "has", "holding", "memory_kept")
    NODE_FIELD_NUMBER: _ClassVar[int]
    MEMBERSHIP_FIELD_NUMBER: _ClassVar[int]
    PLACEMENT_FIELD_NUMBER: _ClassVar[int]
    HEALTH_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    CPUS_FIELD_NUMBER: _ClassVar[int]
    MEMORY_TOTAL_FIELD_NUMBER: _ClassVar[int]
    MEMORY_IN_USE_FIELD_NUMBER: _ClassVar[int]
    MEMORY_GIVEN_FIELD_NUMBER: _ClassVar[int]
    OVERCOMMIT_FIELD_NUMBER: _ClassVar[int]
    MEMORY_RECLAIMABLE_FIELD_NUMBER: _ClassVar[int]
    MEMORY_PUT_AWAY_FIELD_NUMBER: _ClassVar[int]
    PUT_AWAY_ROOM_FIELD_NUMBER: _ClassVar[int]
    POOL_FIELD_NUMBER: _ClassVar[int]
    POOL_FREE_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    DISK_FIELD_NUMBER: _ClassVar[int]
    DISK_USED_FIELD_NUMBER: _ClassVar[int]
    DISK_UNPUSHED_FIELD_NUMBER: _ClassVar[int]
    DISK_CACHED_FIELD_NUMBER: _ClassVar[int]
    APPLIES_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_FIELD_NUMBER: _ClassVar[int]
    HAS_FIELD_NUMBER: _ClassVar[int]
    HOLDING_FIELD_NUMBER: _ClassVar[int]
    MEMORY_KEPT_FIELD_NUMBER: _ClassVar[int]
    node: Learner
    membership: Membership
    placement: Placement
    health: Health
    build: str
    cpus: int
    memory_total: int
    memory_in_use: int
    memory_given: int
    overcommit: _changes_pb2.Overcommit
    memory_reclaimable: int
    memory_put_away: int
    put_away_room: int
    pool: int
    pool_free: int
    held: str
    disk: int
    disk_used: int
    disk_unpushed: int
    disk_cached: int
    applies: _changes_pb2.Applies
    endpoint: _changes_pb2.EndpointSeen
    has: _model_pb2.Has
    holding: Holding
    memory_kept: int
    def __init__(self, node: _Optional[_Union[Learner, _Mapping]] = ..., membership: _Optional[_Union[Membership, str]] = ..., placement: _Optional[_Union[Placement, str]] = ..., health: _Optional[_Union[Health, str]] = ..., build: _Optional[str] = ..., cpus: _Optional[int] = ..., memory_total: _Optional[int] = ..., memory_in_use: _Optional[int] = ..., memory_given: _Optional[int] = ..., overcommit: _Optional[_Union[_changes_pb2.Overcommit, _Mapping]] = ..., memory_reclaimable: _Optional[int] = ..., memory_put_away: _Optional[int] = ..., put_away_room: _Optional[int] = ..., pool: _Optional[int] = ..., pool_free: _Optional[int] = ..., held: _Optional[str] = ..., disk: _Optional[int] = ..., disk_used: _Optional[int] = ..., disk_unpushed: _Optional[int] = ..., disk_cached: _Optional[int] = ..., applies: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ..., endpoint: _Optional[_Union[_changes_pb2.EndpointSeen, _Mapping]] = ..., has: _Optional[_Union[_model_pb2.Has, _Mapping]] = ..., holding: _Optional[_Union[Holding, _Mapping]] = ..., memory_kept: _Optional[int] = ...) -> None: ...

class Holding(_message.Message):
    __slots__ = ("disks", "arriving")
    DISKS_FIELD_NUMBER: _ClassVar[int]
    ARRIVING_FIELD_NUMBER: _ClassVar[int]
    disks: _containers.RepeatedScalarFieldContainer[str]
    arriving: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, disks: _Optional[_Iterable[str]] = ..., arriving: _Optional[_Iterable[str]] = ...) -> None: ...

class WorkerPool(_message.Message):
    __slots__ = ("stretches", "segment")
    STRETCHES_FIELD_NUMBER: _ClassVar[int]
    SEGMENT_FIELD_NUMBER: _ClassVar[int]
    stretches: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PoolStretch]
    segment: int
    def __init__(self, stretches: _Optional[_Iterable[_Union[_changes_pb2.PoolStretch, _Mapping]]] = ..., segment: _Optional[int] = ...) -> None: ...

class Change(_message.Message):
    __slots__ = ("reported", "join", "drain", "exclude", "include", "leave", "undrain", "health", "leader_elected", "create_network", "update_network", "remove_network", "create_disk", "disk_from_image", "disk_from_url", "copy_disk", "grow_disk", "update_disk", "remove_disk", "create_machine", "update_machine", "remove_machine", "start_machine", "stop_machine", "pause_machine", "resume_machine", "hibernate_machine", "wake_machine", "capture_machine", "move_machine", "resize_machine", "plug_device", "unplug_device", "set_egress", "set_environment", "set_services", "update_point", "remove_point", "create_store", "update_store", "set_secret", "set_all_secrets", "remove_secret", "remove_store", "create_key", "update_key", "revoke_key", "start_session", "sign_out", "allocate_port", "update_port", "point_port", "allow_port", "release_port", "create_gateway", "update_gateway", "point_gateway", "allow_gateway", "authorize_ssh_key", "revoke_ssh_key", "remove_gateway", "create_host", "update_host", "point_host", "certify_host", "allow_host", "proxy_host", "remove_host", "create_zone", "update_zone", "set_record", "unset_record", "remove_zone", "zone_delegated", "host_resolved", "begin_sign_in", "take_sign_in", "pair", "approve_pairing", "take_pairing", "set_names", "built", "capacity", "create_credential", "update_credential", "remove_credential", "node_held", "certificate_ordered", "switch", "wake_for_host", "reported_many", "set_own_names", "given_certificate", "issue_certificate", "update_certificate", "renew_certificate", "remove_certificate", "hold_addresses", "certificate_issued", "certificate_failed", "acme_account", "prove", "proved", "raise_rules", "bring_back", "identify", "set_license", "endpoint_said", "judge_certificates", "has_said", "pin", "pinned_said")
    REPORTED_FIELD_NUMBER: _ClassVar[int]
    JOIN_FIELD_NUMBER: _ClassVar[int]
    DRAIN_FIELD_NUMBER: _ClassVar[int]
    EXCLUDE_FIELD_NUMBER: _ClassVar[int]
    INCLUDE_FIELD_NUMBER: _ClassVar[int]
    LEAVE_FIELD_NUMBER: _ClassVar[int]
    UNDRAIN_FIELD_NUMBER: _ClassVar[int]
    HEALTH_FIELD_NUMBER: _ClassVar[int]
    LEADER_ELECTED_FIELD_NUMBER: _ClassVar[int]
    CREATE_NETWORK_FIELD_NUMBER: _ClassVar[int]
    UPDATE_NETWORK_FIELD_NUMBER: _ClassVar[int]
    REMOVE_NETWORK_FIELD_NUMBER: _ClassVar[int]
    CREATE_DISK_FIELD_NUMBER: _ClassVar[int]
    DISK_FROM_IMAGE_FIELD_NUMBER: _ClassVar[int]
    DISK_FROM_URL_FIELD_NUMBER: _ClassVar[int]
    COPY_DISK_FIELD_NUMBER: _ClassVar[int]
    GROW_DISK_FIELD_NUMBER: _ClassVar[int]
    UPDATE_DISK_FIELD_NUMBER: _ClassVar[int]
    REMOVE_DISK_FIELD_NUMBER: _ClassVar[int]
    CREATE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    UPDATE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    REMOVE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    START_MACHINE_FIELD_NUMBER: _ClassVar[int]
    STOP_MACHINE_FIELD_NUMBER: _ClassVar[int]
    PAUSE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    RESUME_MACHINE_FIELD_NUMBER: _ClassVar[int]
    HIBERNATE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    WAKE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    CAPTURE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    MOVE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    RESIZE_MACHINE_FIELD_NUMBER: _ClassVar[int]
    PLUG_DEVICE_FIELD_NUMBER: _ClassVar[int]
    UNPLUG_DEVICE_FIELD_NUMBER: _ClassVar[int]
    SET_EGRESS_FIELD_NUMBER: _ClassVar[int]
    SET_ENVIRONMENT_FIELD_NUMBER: _ClassVar[int]
    SET_SERVICES_FIELD_NUMBER: _ClassVar[int]
    UPDATE_POINT_FIELD_NUMBER: _ClassVar[int]
    REMOVE_POINT_FIELD_NUMBER: _ClassVar[int]
    CREATE_STORE_FIELD_NUMBER: _ClassVar[int]
    UPDATE_STORE_FIELD_NUMBER: _ClassVar[int]
    SET_SECRET_FIELD_NUMBER: _ClassVar[int]
    SET_ALL_SECRETS_FIELD_NUMBER: _ClassVar[int]
    REMOVE_SECRET_FIELD_NUMBER: _ClassVar[int]
    REMOVE_STORE_FIELD_NUMBER: _ClassVar[int]
    CREATE_KEY_FIELD_NUMBER: _ClassVar[int]
    UPDATE_KEY_FIELD_NUMBER: _ClassVar[int]
    REVOKE_KEY_FIELD_NUMBER: _ClassVar[int]
    START_SESSION_FIELD_NUMBER: _ClassVar[int]
    SIGN_OUT_FIELD_NUMBER: _ClassVar[int]
    ALLOCATE_PORT_FIELD_NUMBER: _ClassVar[int]
    UPDATE_PORT_FIELD_NUMBER: _ClassVar[int]
    POINT_PORT_FIELD_NUMBER: _ClassVar[int]
    ALLOW_PORT_FIELD_NUMBER: _ClassVar[int]
    RELEASE_PORT_FIELD_NUMBER: _ClassVar[int]
    CREATE_GATEWAY_FIELD_NUMBER: _ClassVar[int]
    UPDATE_GATEWAY_FIELD_NUMBER: _ClassVar[int]
    POINT_GATEWAY_FIELD_NUMBER: _ClassVar[int]
    ALLOW_GATEWAY_FIELD_NUMBER: _ClassVar[int]
    AUTHORIZE_SSH_KEY_FIELD_NUMBER: _ClassVar[int]
    REVOKE_SSH_KEY_FIELD_NUMBER: _ClassVar[int]
    REMOVE_GATEWAY_FIELD_NUMBER: _ClassVar[int]
    CREATE_HOST_FIELD_NUMBER: _ClassVar[int]
    UPDATE_HOST_FIELD_NUMBER: _ClassVar[int]
    POINT_HOST_FIELD_NUMBER: _ClassVar[int]
    CERTIFY_HOST_FIELD_NUMBER: _ClassVar[int]
    ALLOW_HOST_FIELD_NUMBER: _ClassVar[int]
    PROXY_HOST_FIELD_NUMBER: _ClassVar[int]
    REMOVE_HOST_FIELD_NUMBER: _ClassVar[int]
    CREATE_ZONE_FIELD_NUMBER: _ClassVar[int]
    UPDATE_ZONE_FIELD_NUMBER: _ClassVar[int]
    SET_RECORD_FIELD_NUMBER: _ClassVar[int]
    UNSET_RECORD_FIELD_NUMBER: _ClassVar[int]
    REMOVE_ZONE_FIELD_NUMBER: _ClassVar[int]
    ZONE_DELEGATED_FIELD_NUMBER: _ClassVar[int]
    HOST_RESOLVED_FIELD_NUMBER: _ClassVar[int]
    BEGIN_SIGN_IN_FIELD_NUMBER: _ClassVar[int]
    TAKE_SIGN_IN_FIELD_NUMBER: _ClassVar[int]
    PAIR_FIELD_NUMBER: _ClassVar[int]
    APPROVE_PAIRING_FIELD_NUMBER: _ClassVar[int]
    TAKE_PAIRING_FIELD_NUMBER: _ClassVar[int]
    SET_NAMES_FIELD_NUMBER: _ClassVar[int]
    BUILT_FIELD_NUMBER: _ClassVar[int]
    CAPACITY_FIELD_NUMBER: _ClassVar[int]
    CREATE_CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    UPDATE_CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    REMOVE_CREDENTIAL_FIELD_NUMBER: _ClassVar[int]
    NODE_HELD_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_ORDERED_FIELD_NUMBER: _ClassVar[int]
    SWITCH_FIELD_NUMBER: _ClassVar[int]
    WAKE_FOR_HOST_FIELD_NUMBER: _ClassVar[int]
    REPORTED_MANY_FIELD_NUMBER: _ClassVar[int]
    SET_OWN_NAMES_FIELD_NUMBER: _ClassVar[int]
    GIVEN_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    ISSUE_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    UPDATE_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    RENEW_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    REMOVE_CERTIFICATE_FIELD_NUMBER: _ClassVar[int]
    HOLD_ADDRESSES_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_ISSUED_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATE_FAILED_FIELD_NUMBER: _ClassVar[int]
    ACME_ACCOUNT_FIELD_NUMBER: _ClassVar[int]
    PROVE_FIELD_NUMBER: _ClassVar[int]
    PROVED_FIELD_NUMBER: _ClassVar[int]
    RAISE_RULES_FIELD_NUMBER: _ClassVar[int]
    BRING_BACK_FIELD_NUMBER: _ClassVar[int]
    IDENTIFY_FIELD_NUMBER: _ClassVar[int]
    SET_LICENSE_FIELD_NUMBER: _ClassVar[int]
    ENDPOINT_SAID_FIELD_NUMBER: _ClassVar[int]
    JUDGE_CERTIFICATES_FIELD_NUMBER: _ClassVar[int]
    HAS_SAID_FIELD_NUMBER: _ClassVar[int]
    PIN_FIELD_NUMBER: _ClassVar[int]
    PINNED_SAID_FIELD_NUMBER: _ClassVar[int]
    reported: Reported
    join: _changes_pb2.JoinNode
    drain: _changes_pb2.DrainNode
    exclude: _changes_pb2.ExcludeNode
    include: _changes_pb2.IncludeNode
    leave: _changes_pb2.LeaveNode
    undrain: _changes_pb2.UndrainNode
    health: _changes_pb2.FoundHealth
    leader_elected: _changes_pb2.LeaderElected
    create_network: _changes_pb2.CreateNetwork
    update_network: _changes_pb2.UpdateNetwork
    remove_network: _changes_pb2.RemoveNetwork
    create_disk: _changes_pb2.CreateDisk
    disk_from_image: _changes_pb2.DiskFromImage
    disk_from_url: _changes_pb2.DiskFromUrl
    copy_disk: _changes_pb2.CopyDisk
    grow_disk: _changes_pb2.GrowDisk
    update_disk: _changes_pb2.UpdateDisk
    remove_disk: _changes_pb2.RemoveDisk
    create_machine: _changes_pb2.CreateMachine
    update_machine: _changes_pb2.UpdateMachine
    remove_machine: _changes_pb2.RemoveMachine
    start_machine: _changes_pb2.StartMachine
    stop_machine: _changes_pb2.StopMachine
    pause_machine: _changes_pb2.PauseMachine
    resume_machine: _changes_pb2.ResumeMachine
    hibernate_machine: _changes_pb2.HibernateMachine
    wake_machine: _changes_pb2.WakeMachine
    capture_machine: _changes_pb2.CaptureMachine
    move_machine: _changes_pb2.MoveMachine
    resize_machine: _changes_pb2.ResizeMachine
    plug_device: _changes_pb2.PlugDevice
    unplug_device: _changes_pb2.UnplugDevice
    set_egress: _changes_pb2.SetEgress
    set_environment: _changes_pb2.SetEnvironment
    set_services: _changes_pb2.SetServices
    update_point: _changes_pb2.UpdatePoint
    remove_point: _changes_pb2.RemovePoint
    create_store: _changes_pb2.CreateStore
    update_store: _changes_pb2.UpdateStore
    set_secret: _changes_pb2.SetSecret
    set_all_secrets: _changes_pb2.SetAllSecrets
    remove_secret: _changes_pb2.RemoveSecret
    remove_store: _changes_pb2.RemoveStore
    create_key: _changes_pb2.CreateKey
    update_key: _changes_pb2.UpdateKey
    revoke_key: _changes_pb2.RevokeKey
    start_session: _changes_pb2.StartSession
    sign_out: _changes_pb2.SignOut
    allocate_port: _changes_pb2.AllocatePort
    update_port: _changes_pb2.UpdatePort
    point_port: _changes_pb2.PointPort
    allow_port: _changes_pb2.AllowPort
    release_port: _changes_pb2.ReleasePort
    create_gateway: _changes_pb2.CreateGateway
    update_gateway: _changes_pb2.UpdateGateway
    point_gateway: _changes_pb2.PointGateway
    allow_gateway: _changes_pb2.AllowGateway
    authorize_ssh_key: _changes_pb2.AuthorizeSshKey
    revoke_ssh_key: _changes_pb2.RevokeSshKey
    remove_gateway: _changes_pb2.RemoveGateway
    create_host: _changes_pb2.CreateHost
    update_host: _changes_pb2.UpdateHost
    point_host: _changes_pb2.PointHost
    certify_host: _changes_pb2.CertifyHost
    allow_host: _changes_pb2.AllowHost
    proxy_host: _changes_pb2.ProxyHost
    remove_host: _changes_pb2.RemoveHost
    create_zone: _changes_pb2.CreateZone
    update_zone: _changes_pb2.UpdateZone
    set_record: _changes_pb2.SetRecord
    unset_record: _changes_pb2.UnsetRecord
    remove_zone: _changes_pb2.RemoveZone
    zone_delegated: _changes_pb2.ZoneDelegated
    host_resolved: _changes_pb2.HostResolved
    begin_sign_in: _changes_pb2.BeginSignIn
    take_sign_in: _changes_pb2.TakeSignIn
    pair: _changes_pb2.Pair
    approve_pairing: _changes_pb2.ApprovePairing
    take_pairing: _changes_pb2.TakePairing
    set_names: _changes_pb2.SetNames
    built: _changes_pb2.Built
    capacity: _changes_pb2.Capacity
    create_credential: _changes_pb2.CreateCredential
    update_credential: _changes_pb2.UpdateCredential
    remove_credential: _changes_pb2.RemoveCredential
    node_held: _changes_pb2.NodeHeld
    certificate_ordered: _changes_pb2.CertificateOrdered
    switch: _changes_pb2.Switch
    wake_for_host: _changes_pb2.WakeForHost
    reported_many: ReportedMany
    set_own_names: _changes_pb2.SetOwnNames
    given_certificate: _changes_pb2.GivenCertificate
    issue_certificate: _changes_pb2.IssueCertificate
    update_certificate: _changes_pb2.UpdateCertificate
    renew_certificate: _changes_pb2.RenewCertificate
    remove_certificate: _changes_pb2.RemoveCertificate
    hold_addresses: _changes_pb2.HoldAddresses
    certificate_issued: _changes_pb2.CertificateIssued
    certificate_failed: _changes_pb2.CertificateFailed
    acme_account: _ingress_pb2.AcmeAccount
    prove: _changes_pb2.Prove
    proved: _changes_pb2.Proved
    raise_rules: _changes_pb2.RaiseRules
    bring_back: _changes_pb2.BringBack
    identify: _changes_pb2.Identify
    set_license: _changes_pb2.SetLicense
    endpoint_said: _changes_pb2.EndpointSaid
    judge_certificates: _changes_pb2.JudgeCertificates
    has_said: _changes_pb2.HasSaid
    pin: _changes_pb2.Pin
    pinned_said: _changes_pb2.PinnedSaid
    def __init__(self, reported: _Optional[_Union[Reported, _Mapping]] = ..., join: _Optional[_Union[_changes_pb2.JoinNode, _Mapping]] = ..., drain: _Optional[_Union[_changes_pb2.DrainNode, _Mapping]] = ..., exclude: _Optional[_Union[_changes_pb2.ExcludeNode, _Mapping]] = ..., include: _Optional[_Union[_changes_pb2.IncludeNode, _Mapping]] = ..., leave: _Optional[_Union[_changes_pb2.LeaveNode, _Mapping]] = ..., undrain: _Optional[_Union[_changes_pb2.UndrainNode, _Mapping]] = ..., health: _Optional[_Union[_changes_pb2.FoundHealth, _Mapping]] = ..., leader_elected: _Optional[_Union[_changes_pb2.LeaderElected, _Mapping]] = ..., create_network: _Optional[_Union[_changes_pb2.CreateNetwork, _Mapping]] = ..., update_network: _Optional[_Union[_changes_pb2.UpdateNetwork, _Mapping]] = ..., remove_network: _Optional[_Union[_changes_pb2.RemoveNetwork, _Mapping]] = ..., create_disk: _Optional[_Union[_changes_pb2.CreateDisk, _Mapping]] = ..., disk_from_image: _Optional[_Union[_changes_pb2.DiskFromImage, _Mapping]] = ..., disk_from_url: _Optional[_Union[_changes_pb2.DiskFromUrl, _Mapping]] = ..., copy_disk: _Optional[_Union[_changes_pb2.CopyDisk, _Mapping]] = ..., grow_disk: _Optional[_Union[_changes_pb2.GrowDisk, _Mapping]] = ..., update_disk: _Optional[_Union[_changes_pb2.UpdateDisk, _Mapping]] = ..., remove_disk: _Optional[_Union[_changes_pb2.RemoveDisk, _Mapping]] = ..., create_machine: _Optional[_Union[_changes_pb2.CreateMachine, _Mapping]] = ..., update_machine: _Optional[_Union[_changes_pb2.UpdateMachine, _Mapping]] = ..., remove_machine: _Optional[_Union[_changes_pb2.RemoveMachine, _Mapping]] = ..., start_machine: _Optional[_Union[_changes_pb2.StartMachine, _Mapping]] = ..., stop_machine: _Optional[_Union[_changes_pb2.StopMachine, _Mapping]] = ..., pause_machine: _Optional[_Union[_changes_pb2.PauseMachine, _Mapping]] = ..., resume_machine: _Optional[_Union[_changes_pb2.ResumeMachine, _Mapping]] = ..., hibernate_machine: _Optional[_Union[_changes_pb2.HibernateMachine, _Mapping]] = ..., wake_machine: _Optional[_Union[_changes_pb2.WakeMachine, _Mapping]] = ..., capture_machine: _Optional[_Union[_changes_pb2.CaptureMachine, _Mapping]] = ..., move_machine: _Optional[_Union[_changes_pb2.MoveMachine, _Mapping]] = ..., resize_machine: _Optional[_Union[_changes_pb2.ResizeMachine, _Mapping]] = ..., plug_device: _Optional[_Union[_changes_pb2.PlugDevice, _Mapping]] = ..., unplug_device: _Optional[_Union[_changes_pb2.UnplugDevice, _Mapping]] = ..., set_egress: _Optional[_Union[_changes_pb2.SetEgress, _Mapping]] = ..., set_environment: _Optional[_Union[_changes_pb2.SetEnvironment, _Mapping]] = ..., set_services: _Optional[_Union[_changes_pb2.SetServices, _Mapping]] = ..., update_point: _Optional[_Union[_changes_pb2.UpdatePoint, _Mapping]] = ..., remove_point: _Optional[_Union[_changes_pb2.RemovePoint, _Mapping]] = ..., create_store: _Optional[_Union[_changes_pb2.CreateStore, _Mapping]] = ..., update_store: _Optional[_Union[_changes_pb2.UpdateStore, _Mapping]] = ..., set_secret: _Optional[_Union[_changes_pb2.SetSecret, _Mapping]] = ..., set_all_secrets: _Optional[_Union[_changes_pb2.SetAllSecrets, _Mapping]] = ..., remove_secret: _Optional[_Union[_changes_pb2.RemoveSecret, _Mapping]] = ..., remove_store: _Optional[_Union[_changes_pb2.RemoveStore, _Mapping]] = ..., create_key: _Optional[_Union[_changes_pb2.CreateKey, _Mapping]] = ..., update_key: _Optional[_Union[_changes_pb2.UpdateKey, _Mapping]] = ..., revoke_key: _Optional[_Union[_changes_pb2.RevokeKey, _Mapping]] = ..., start_session: _Optional[_Union[_changes_pb2.StartSession, _Mapping]] = ..., sign_out: _Optional[_Union[_changes_pb2.SignOut, _Mapping]] = ..., allocate_port: _Optional[_Union[_changes_pb2.AllocatePort, _Mapping]] = ..., update_port: _Optional[_Union[_changes_pb2.UpdatePort, _Mapping]] = ..., point_port: _Optional[_Union[_changes_pb2.PointPort, _Mapping]] = ..., allow_port: _Optional[_Union[_changes_pb2.AllowPort, _Mapping]] = ..., release_port: _Optional[_Union[_changes_pb2.ReleasePort, _Mapping]] = ..., create_gateway: _Optional[_Union[_changes_pb2.CreateGateway, _Mapping]] = ..., update_gateway: _Optional[_Union[_changes_pb2.UpdateGateway, _Mapping]] = ..., point_gateway: _Optional[_Union[_changes_pb2.PointGateway, _Mapping]] = ..., allow_gateway: _Optional[_Union[_changes_pb2.AllowGateway, _Mapping]] = ..., authorize_ssh_key: _Optional[_Union[_changes_pb2.AuthorizeSshKey, _Mapping]] = ..., revoke_ssh_key: _Optional[_Union[_changes_pb2.RevokeSshKey, _Mapping]] = ..., remove_gateway: _Optional[_Union[_changes_pb2.RemoveGateway, _Mapping]] = ..., create_host: _Optional[_Union[_changes_pb2.CreateHost, _Mapping]] = ..., update_host: _Optional[_Union[_changes_pb2.UpdateHost, _Mapping]] = ..., point_host: _Optional[_Union[_changes_pb2.PointHost, _Mapping]] = ..., certify_host: _Optional[_Union[_changes_pb2.CertifyHost, _Mapping]] = ..., allow_host: _Optional[_Union[_changes_pb2.AllowHost, _Mapping]] = ..., proxy_host: _Optional[_Union[_changes_pb2.ProxyHost, _Mapping]] = ..., remove_host: _Optional[_Union[_changes_pb2.RemoveHost, _Mapping]] = ..., create_zone: _Optional[_Union[_changes_pb2.CreateZone, _Mapping]] = ..., update_zone: _Optional[_Union[_changes_pb2.UpdateZone, _Mapping]] = ..., set_record: _Optional[_Union[_changes_pb2.SetRecord, _Mapping]] = ..., unset_record: _Optional[_Union[_changes_pb2.UnsetRecord, _Mapping]] = ..., remove_zone: _Optional[_Union[_changes_pb2.RemoveZone, _Mapping]] = ..., zone_delegated: _Optional[_Union[_changes_pb2.ZoneDelegated, _Mapping]] = ..., host_resolved: _Optional[_Union[_changes_pb2.HostResolved, _Mapping]] = ..., begin_sign_in: _Optional[_Union[_changes_pb2.BeginSignIn, _Mapping]] = ..., take_sign_in: _Optional[_Union[_changes_pb2.TakeSignIn, _Mapping]] = ..., pair: _Optional[_Union[_changes_pb2.Pair, _Mapping]] = ..., approve_pairing: _Optional[_Union[_changes_pb2.ApprovePairing, _Mapping]] = ..., take_pairing: _Optional[_Union[_changes_pb2.TakePairing, _Mapping]] = ..., set_names: _Optional[_Union[_changes_pb2.SetNames, _Mapping]] = ..., built: _Optional[_Union[_changes_pb2.Built, _Mapping]] = ..., capacity: _Optional[_Union[_changes_pb2.Capacity, _Mapping]] = ..., create_credential: _Optional[_Union[_changes_pb2.CreateCredential, _Mapping]] = ..., update_credential: _Optional[_Union[_changes_pb2.UpdateCredential, _Mapping]] = ..., remove_credential: _Optional[_Union[_changes_pb2.RemoveCredential, _Mapping]] = ..., node_held: _Optional[_Union[_changes_pb2.NodeHeld, _Mapping]] = ..., certificate_ordered: _Optional[_Union[_changes_pb2.CertificateOrdered, _Mapping]] = ..., switch: _Optional[_Union[_changes_pb2.Switch, _Mapping]] = ..., wake_for_host: _Optional[_Union[_changes_pb2.WakeForHost, _Mapping]] = ..., reported_many: _Optional[_Union[ReportedMany, _Mapping]] = ..., set_own_names: _Optional[_Union[_changes_pb2.SetOwnNames, _Mapping]] = ..., given_certificate: _Optional[_Union[_changes_pb2.GivenCertificate, _Mapping]] = ..., issue_certificate: _Optional[_Union[_changes_pb2.IssueCertificate, _Mapping]] = ..., update_certificate: _Optional[_Union[_changes_pb2.UpdateCertificate, _Mapping]] = ..., renew_certificate: _Optional[_Union[_changes_pb2.RenewCertificate, _Mapping]] = ..., remove_certificate: _Optional[_Union[_changes_pb2.RemoveCertificate, _Mapping]] = ..., hold_addresses: _Optional[_Union[_changes_pb2.HoldAddresses, _Mapping]] = ..., certificate_issued: _Optional[_Union[_changes_pb2.CertificateIssued, _Mapping]] = ..., certificate_failed: _Optional[_Union[_changes_pb2.CertificateFailed, _Mapping]] = ..., acme_account: _Optional[_Union[_ingress_pb2.AcmeAccount, _Mapping]] = ..., prove: _Optional[_Union[_changes_pb2.Prove, _Mapping]] = ..., proved: _Optional[_Union[_changes_pb2.Proved, _Mapping]] = ..., raise_rules: _Optional[_Union[_changes_pb2.RaiseRules, _Mapping]] = ..., bring_back: _Optional[_Union[_changes_pb2.BringBack, _Mapping]] = ..., identify: _Optional[_Union[_changes_pb2.Identify, _Mapping]] = ..., set_license: _Optional[_Union[_changes_pb2.SetLicense, _Mapping]] = ..., endpoint_said: _Optional[_Union[_changes_pb2.EndpointSaid, _Mapping]] = ..., judge_certificates: _Optional[_Union[_changes_pb2.JudgeCertificates, _Mapping]] = ..., has_said: _Optional[_Union[_changes_pb2.HasSaid, _Mapping]] = ..., pin: _Optional[_Union[_changes_pb2.Pin, _Mapping]] = ..., pinned_said: _Optional[_Union[_changes_pb2.PinnedSaid, _Mapping]] = ...) -> None: ...

class TraceContext(_message.Message):
    __slots__ = ("traceparent", "tracestate")
    TRACEPARENT_FIELD_NUMBER: _ClassVar[int]
    TRACESTATE_FIELD_NUMBER: _ClassVar[int]
    traceparent: str
    tracestate: str
    def __init__(self, traceparent: _Optional[str] = ..., tracestate: _Optional[str] = ...) -> None: ...

class Agreed(_message.Message):
    __slots__ = ("change", "at", "trace")
    CHANGE_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    TRACE_FIELD_NUMBER: _ClassVar[int]
    change: Change
    at: int
    trace: TraceContext
    def __init__(self, change: _Optional[_Union[Change, _Mapping]] = ..., at: _Optional[int] = ..., trace: _Optional[_Union[TraceContext, _Mapping]] = ...) -> None: ...

class Arriving(_message.Message):
    __slots__ = ()
    FROM_FIELD_NUMBER: _ClassVar[int]
    def __init__(self, **kwargs) -> None: ...

class Placed(_message.Message):
    __slots__ = ("id", "shape", "inside", "code", "signal", "on", "phase", "wanted", "name", "labels", "tags", "made", "waiting", "moving", "gently", "called_off", "held_still_at_most", "arriving", "needs")
    class LabelsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    ID_FIELD_NUMBER: _ClassVar[int]
    SHAPE_FIELD_NUMBER: _ClassVar[int]
    INSIDE_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    PHASE_FIELD_NUMBER: _ClassVar[int]
    WANTED_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LABELS_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    WAITING_FIELD_NUMBER: _ClassVar[int]
    MOVING_FIELD_NUMBER: _ClassVar[int]
    GENTLY_FIELD_NUMBER: _ClassVar[int]
    CALLED_OFF_FIELD_NUMBER: _ClassVar[int]
    HELD_STILL_AT_MOST_FIELD_NUMBER: _ClassVar[int]
    ARRIVING_FIELD_NUMBER: _ClassVar[int]
    NEEDS_FIELD_NUMBER: _ClassVar[int]
    id: str
    shape: _model_pb2.Shape
    inside: _model_pb2.Inside
    code: int
    signal: str
    on: str
    phase: _machine_pb2.Phase
    wanted: _machine_pb2.Phase
    name: str
    labels: _containers.ScalarMap[str, str]
    tags: _containers.RepeatedScalarFieldContainer[str]
    made: _timestamp_pb2.Timestamp
    waiting: str
    moving: str
    gently: int
    called_off: LastCalledOff
    held_still_at_most: int
    arriving: Arriving
    needs: _model_pb2.Needs
    def __init__(self, id: _Optional[str] = ..., shape: _Optional[_Union[_model_pb2.Shape, _Mapping]] = ..., inside: _Optional[_Union[_model_pb2.Inside, _Mapping]] = ..., code: _Optional[int] = ..., signal: _Optional[str] = ..., on: _Optional[str] = ..., phase: _Optional[_Union[_machine_pb2.Phase, str]] = ..., wanted: _Optional[_Union[_machine_pb2.Phase, str]] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., waiting: _Optional[str] = ..., moving: _Optional[str] = ..., gently: _Optional[int] = ..., called_off: _Optional[_Union[LastCalledOff, _Mapping]] = ..., held_still_at_most: _Optional[int] = ..., arriving: _Optional[_Union[Arriving, _Mapping]] = ..., needs: _Optional[_Union[_model_pb2.Needs, _Mapping]] = ..., **kwargs) -> None: ...

class LastCalledOff(_message.Message):
    __slots__ = ("doing", "why", "at")
    DOING_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    doing: Doing
    why: str
    at: _timestamp_pb2.Timestamp
    def __init__(self, doing: _Optional[_Union[Doing, str]] = ..., why: _Optional[str] = ..., at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CalledOff(_message.Message):
    __slots__ = ("doing", "why", "times", "at")
    DOING_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    TIMES_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    doing: Doing
    why: str
    times: int
    at: _timestamp_pb2.Timestamp
    def __init__(self, doing: _Optional[_Union[Doing, str]] = ..., why: _Optional[str] = ..., times: _Optional[int] = ..., at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Wanted(_message.Message):
    __slots__ = ("machine", "wanted", "gently")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    WANTED_FIELD_NUMBER: _ClassVar[int]
    GENTLY_FIELD_NUMBER: _ClassVar[int]
    machine: str
    wanted: _machine_pb2.Phase
    gently: int
    def __init__(self, machine: _Optional[str] = ..., wanted: _Optional[_Union[_machine_pb2.Phase, str]] = ..., gently: _Optional[int] = ...) -> None: ...

class Transition(_message.Message):
    __slots__ = ("machine", "to", "on")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    TO_FIELD_NUMBER: _ClassVar[int]
    ON_FIELD_NUMBER: _ClassVar[int]
    machine: str
    to: _machine_pb2.Phase
    on: str
    def __init__(self, machine: _Optional[str] = ..., to: _Optional[_Union[_machine_pb2.Phase, str]] = ..., on: _Optional[str] = ...) -> None: ...

class State(_message.Message):
    __slots__ = ("members", "machines", "networks", "disks", "points", "ranges", "ports", "gateways", "hosts", "zones", "certificates", "own_names", "stores", "keys", "challenges", "accounts", "volumes", "segments", "layers", "taken", "regions", "sessions", "people", "attempts", "pairings", "making", "images", "image_names", "listeners", "control_builds", "reported", "carried", "point_on", "credentials", "pools", "pool_sizes", "called_off", "asked_on", "rules", "control_applies", "members_taken", "counted", "networks_taken", "ports_taken", "gateways_taken", "machines_taken", "hosts_taken", "zones_taken", "certificates_taken", "stores_taken", "keys_taken", "credentials_taken", "points_taken", "disks_taken", "id", "license", "pins_held", "waiting_said")
    class ControlBuildsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    class CarriedEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    class PointOnEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    class PoolsEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: WorkerPool
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[WorkerPool, _Mapping]] = ...) -> None: ...
    class PoolSizesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: int
        def __init__(self, key: _Optional[str] = ..., value: _Optional[int] = ...) -> None: ...
    class CalledOffEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: CalledOff
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[CalledOff, _Mapping]] = ...) -> None: ...
    class AskedOnEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    class ControlAppliesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: _changes_pb2.Applies
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[_changes_pb2.Applies, _Mapping]] = ...) -> None: ...
    MEMBERS_FIELD_NUMBER: _ClassVar[int]
    MACHINES_FIELD_NUMBER: _ClassVar[int]
    NETWORKS_FIELD_NUMBER: _ClassVar[int]
    DISKS_FIELD_NUMBER: _ClassVar[int]
    POINTS_FIELD_NUMBER: _ClassVar[int]
    RANGES_FIELD_NUMBER: _ClassVar[int]
    PORTS_FIELD_NUMBER: _ClassVar[int]
    GATEWAYS_FIELD_NUMBER: _ClassVar[int]
    HOSTS_FIELD_NUMBER: _ClassVar[int]
    ZONES_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATES_FIELD_NUMBER: _ClassVar[int]
    OWN_NAMES_FIELD_NUMBER: _ClassVar[int]
    STORES_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    CHALLENGES_FIELD_NUMBER: _ClassVar[int]
    ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    VOLUMES_FIELD_NUMBER: _ClassVar[int]
    SEGMENTS_FIELD_NUMBER: _ClassVar[int]
    LAYERS_FIELD_NUMBER: _ClassVar[int]
    TAKEN_FIELD_NUMBER: _ClassVar[int]
    REGIONS_FIELD_NUMBER: _ClassVar[int]
    SESSIONS_FIELD_NUMBER: _ClassVar[int]
    PEOPLE_FIELD_NUMBER: _ClassVar[int]
    ATTEMPTS_FIELD_NUMBER: _ClassVar[int]
    PAIRINGS_FIELD_NUMBER: _ClassVar[int]
    MAKING_FIELD_NUMBER: _ClassVar[int]
    IMAGES_FIELD_NUMBER: _ClassVar[int]
    IMAGE_NAMES_FIELD_NUMBER: _ClassVar[int]
    LISTENERS_FIELD_NUMBER: _ClassVar[int]
    CONTROL_BUILDS_FIELD_NUMBER: _ClassVar[int]
    REPORTED_FIELD_NUMBER: _ClassVar[int]
    CARRIED_FIELD_NUMBER: _ClassVar[int]
    POINT_ON_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    POOLS_FIELD_NUMBER: _ClassVar[int]
    POOL_SIZES_FIELD_NUMBER: _ClassVar[int]
    CALLED_OFF_FIELD_NUMBER: _ClassVar[int]
    ASKED_ON_FIELD_NUMBER: _ClassVar[int]
    RULES_FIELD_NUMBER: _ClassVar[int]
    CONTROL_APPLIES_FIELD_NUMBER: _ClassVar[int]
    MEMBERS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    COUNTED_FIELD_NUMBER: _ClassVar[int]
    NETWORKS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    PORTS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    GATEWAYS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    MACHINES_TAKEN_FIELD_NUMBER: _ClassVar[int]
    HOSTS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    ZONES_TAKEN_FIELD_NUMBER: _ClassVar[int]
    CERTIFICATES_TAKEN_FIELD_NUMBER: _ClassVar[int]
    STORES_TAKEN_FIELD_NUMBER: _ClassVar[int]
    KEYS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    POINTS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    DISKS_TAKEN_FIELD_NUMBER: _ClassVar[int]
    ID_FIELD_NUMBER: _ClassVar[int]
    LICENSE_FIELD_NUMBER: _ClassVar[int]
    PINS_HELD_FIELD_NUMBER: _ClassVar[int]
    WAITING_SAID_FIELD_NUMBER: _ClassVar[int]
    members: _containers.RepeatedCompositeFieldContainer[Member]
    machines: _containers.RepeatedCompositeFieldContainer[Placed]
    networks: _containers.RepeatedCompositeFieldContainer[KeptNetwork]
    disks: _containers.RepeatedCompositeFieldContainer[_model_pb2.Disk]
    points: _containers.RepeatedCompositeFieldContainer[_model_pb2.Point]
    ranges: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Range]
    ports: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.PublicPort]
    gateways: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.KeptGateway]
    hosts: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Host]
    zones: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Zone]
    certificates: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.KeptCertificate]
    own_names: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.OwnName]
    stores: _containers.RepeatedCompositeFieldContainer[KeptStore]
    keys: _containers.RepeatedCompositeFieldContainer[KeptKey]
    challenges: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.Http01]
    accounts: _containers.RepeatedCompositeFieldContainer[_ingress_pb2.AcmeAccount]
    volumes: _containers.RepeatedCompositeFieldContainer[_storage_pb2.Volume]
    segments: _containers.RepeatedCompositeFieldContainer[_storage_pb2.Segment]
    layers: _containers.RepeatedCompositeFieldContainer[_storage_pb2.StoredLayer]
    taken: _containers.RepeatedCompositeFieldContainer[_storage_pb2.PointTaken]
    regions: _containers.RepeatedCompositeFieldContainer[_storage_pb2.MachineRegion]
    sessions: _containers.RepeatedCompositeFieldContainer[KeptSession]
    people: _containers.RepeatedCompositeFieldContainer[_access_pb2.Person]
    attempts: _containers.RepeatedCompositeFieldContainer[_access_pb2.SignInAttempt]
    pairings: _containers.RepeatedCompositeFieldContainer[_access_pb2.WaitingPairing]
    making: _containers.RepeatedCompositeFieldContainer[Making]
    images: _containers.RepeatedCompositeFieldContainer[ImageLayer]
    image_names: int
    listeners: _containers.RepeatedCompositeFieldContainer[Listener]
    control_builds: _containers.ScalarMap[str, str]
    reported: _containers.RepeatedCompositeFieldContainer[ReportsUpTo]
    carried: _containers.ScalarMap[str, str]
    point_on: _containers.ScalarMap[str, str]
    credentials: _containers.RepeatedCompositeFieldContainer[_changes_pb2.KeptCredential]
    pools: _containers.MessageMap[str, WorkerPool]
    pool_sizes: _containers.ScalarMap[str, int]
    called_off: _containers.MessageMap[str, CalledOff]
    asked_on: _containers.ScalarMap[str, str]
    rules: int
    control_applies: _containers.MessageMap[str, _changes_pb2.Applies]
    members_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    counted: _containers.RepeatedCompositeFieldContainer[Counter]
    networks_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    ports_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    gateways_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    machines_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    hosts_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    zones_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    certificates_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    stores_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    keys_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    credentials_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    points_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    disks_taken: _containers.RepeatedCompositeFieldContainer[TakenIn]
    id: bytes
    license: str
    pins_held: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PinnedSaid]
    waiting_said: _containers.RepeatedCompositeFieldContainer[WaitingSaid]
    def __init__(self, members: _Optional[_Iterable[_Union[Member, _Mapping]]] = ..., machines: _Optional[_Iterable[_Union[Placed, _Mapping]]] = ..., networks: _Optional[_Iterable[_Union[KeptNetwork, _Mapping]]] = ..., disks: _Optional[_Iterable[_Union[_model_pb2.Disk, _Mapping]]] = ..., points: _Optional[_Iterable[_Union[_model_pb2.Point, _Mapping]]] = ..., ranges: _Optional[_Iterable[_Union[_ingress_pb2.Range, _Mapping]]] = ..., ports: _Optional[_Iterable[_Union[_ingress_pb2.PublicPort, _Mapping]]] = ..., gateways: _Optional[_Iterable[_Union[_ingress_pb2.KeptGateway, _Mapping]]] = ..., hosts: _Optional[_Iterable[_Union[_ingress_pb2.Host, _Mapping]]] = ..., zones: _Optional[_Iterable[_Union[_ingress_pb2.Zone, _Mapping]]] = ..., certificates: _Optional[_Iterable[_Union[_ingress_pb2.KeptCertificate, _Mapping]]] = ..., own_names: _Optional[_Iterable[_Union[_ingress_pb2.OwnName, _Mapping]]] = ..., stores: _Optional[_Iterable[_Union[KeptStore, _Mapping]]] = ..., keys: _Optional[_Iterable[_Union[KeptKey, _Mapping]]] = ..., challenges: _Optional[_Iterable[_Union[_ingress_pb2.Http01, _Mapping]]] = ..., accounts: _Optional[_Iterable[_Union[_ingress_pb2.AcmeAccount, _Mapping]]] = ..., volumes: _Optional[_Iterable[_Union[_storage_pb2.Volume, _Mapping]]] = ..., segments: _Optional[_Iterable[_Union[_storage_pb2.Segment, _Mapping]]] = ..., layers: _Optional[_Iterable[_Union[_storage_pb2.StoredLayer, _Mapping]]] = ..., taken: _Optional[_Iterable[_Union[_storage_pb2.PointTaken, _Mapping]]] = ..., regions: _Optional[_Iterable[_Union[_storage_pb2.MachineRegion, _Mapping]]] = ..., sessions: _Optional[_Iterable[_Union[KeptSession, _Mapping]]] = ..., people: _Optional[_Iterable[_Union[_access_pb2.Person, _Mapping]]] = ..., attempts: _Optional[_Iterable[_Union[_access_pb2.SignInAttempt, _Mapping]]] = ..., pairings: _Optional[_Iterable[_Union[_access_pb2.WaitingPairing, _Mapping]]] = ..., making: _Optional[_Iterable[_Union[Making, _Mapping]]] = ..., images: _Optional[_Iterable[_Union[ImageLayer, _Mapping]]] = ..., image_names: _Optional[int] = ..., listeners: _Optional[_Iterable[_Union[Listener, _Mapping]]] = ..., control_builds: _Optional[_Mapping[str, str]] = ..., reported: _Optional[_Iterable[_Union[ReportsUpTo, _Mapping]]] = ..., carried: _Optional[_Mapping[str, str]] = ..., point_on: _Optional[_Mapping[str, str]] = ..., credentials: _Optional[_Iterable[_Union[_changes_pb2.KeptCredential, _Mapping]]] = ..., pools: _Optional[_Mapping[str, WorkerPool]] = ..., pool_sizes: _Optional[_Mapping[str, int]] = ..., called_off: _Optional[_Mapping[str, CalledOff]] = ..., asked_on: _Optional[_Mapping[str, str]] = ..., rules: _Optional[int] = ..., control_applies: _Optional[_Mapping[str, _changes_pb2.Applies]] = ..., members_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., counted: _Optional[_Iterable[_Union[Counter, _Mapping]]] = ..., networks_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., ports_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., gateways_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., machines_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., hosts_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., zones_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., certificates_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., stores_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., keys_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., credentials_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., points_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., disks_taken: _Optional[_Iterable[_Union[TakenIn, _Mapping]]] = ..., id: _Optional[bytes] = ..., license: _Optional[str] = ..., pins_held: _Optional[_Iterable[_Union[_changes_pb2.PinnedSaid, _Mapping]]] = ..., waiting_said: _Optional[_Iterable[_Union[WaitingSaid, _Mapping]]] = ...) -> None: ...

class WaitingSaid(_message.Message):
    __slots__ = ("machine", "words")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    WORDS_FIELD_NUMBER: _ClassVar[int]
    machine: str
    words: _containers.RepeatedCompositeFieldContainer[WaitingWords]
    def __init__(self, machine: _Optional[str] = ..., words: _Optional[_Iterable[_Union[WaitingWords, _Mapping]]] = ...) -> None: ...

class WaitingWords(_message.Message):
    __slots__ = ("by", "why")
    BY_FIELD_NUMBER: _ClassVar[int]
    WHY_FIELD_NUMBER: _ClassVar[int]
    by: str
    why: str
    def __init__(self, by: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...

class TakenIn(_message.Message):
    __slots__ = ("number", "thing")
    NUMBER_FIELD_NUMBER: _ClassVar[int]
    THING_FIELD_NUMBER: _ClassVar[int]
    number: int
    thing: str
    def __init__(self, number: _Optional[int] = ..., thing: _Optional[str] = ...) -> None: ...

class Counter(_message.Message):
    __slots__ = ("kind", "given")
    KIND_FIELD_NUMBER: _ClassVar[int]
    GIVEN_FIELD_NUMBER: _ClassVar[int]
    kind: str
    given: int
    def __init__(self, kind: _Optional[str] = ..., given: _Optional[int] = ...) -> None: ...

class Listener(_message.Message):
    __slots__ = ("node", "dns")
    NODE_FIELD_NUMBER: _ClassVar[int]
    DNS_FIELD_NUMBER: _ClassVar[int]
    node: str
    dns: _ingress_pb2.Dns
    def __init__(self, node: _Optional[str] = ..., dns: _Optional[_Union[_ingress_pb2.Dns, _Mapping]] = ...) -> None: ...

class ImageLayer(_message.Message):
    __slots__ = ("digest", "generation", "layer", "made", "size", "says", "maker")
    DIGEST_FIELD_NUMBER: _ClassVar[int]
    GENERATION_FIELD_NUMBER: _ClassVar[int]
    LAYER_FIELD_NUMBER: _ClassVar[int]
    MADE_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    SAYS_FIELD_NUMBER: _ClassVar[int]
    MAKER_FIELD_NUMBER: _ClassVar[int]
    digest: str
    generation: int
    layer: str
    made: bool
    size: int
    says: _model_pb2.ImageSays
    maker: str
    def __init__(self, digest: _Optional[str] = ..., generation: _Optional[int] = ..., layer: _Optional[str] = ..., made: _Optional[bool] = ..., size: _Optional[int] = ..., says: _Optional[_Union[_model_pb2.ImageSays, _Mapping]] = ..., maker: _Optional[str] = ...) -> None: ...

class KeptStore(_message.Message):
    __slots__ = ("store", "sealed", "set")
    class SealedEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: bytes
        def __init__(self, key: _Optional[str] = ..., value: _Optional[bytes] = ...) -> None: ...
    class SetEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: _timestamp_pb2.Timestamp
        def __init__(self, key: _Optional[str] = ..., value: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...
    STORE_FIELD_NUMBER: _ClassVar[int]
    SEALED_FIELD_NUMBER: _ClassVar[int]
    SET_FIELD_NUMBER: _ClassVar[int]
    store: _model_pb2.SecretStore
    sealed: _containers.ScalarMap[str, bytes]
    set: _containers.MessageMap[str, _timestamp_pb2.Timestamp]
    def __init__(self, store: _Optional[_Union[_model_pb2.SecretStore, _Mapping]] = ..., sealed: _Optional[_Mapping[str, bytes]] = ..., set: _Optional[_Mapping[str, _timestamp_pb2.Timestamp]] = ...) -> None: ...

class KeptKey(_message.Message):
    __slots__ = ("key", "hash")
    KEY_FIELD_NUMBER: _ClassVar[int]
    HASH_FIELD_NUMBER: _ClassVar[int]
    key: _access_pb2.ApiKey
    hash: bytes
    def __init__(self, key: _Optional[_Union[_access_pb2.ApiKey, _Mapping]] = ..., hash: _Optional[bytes] = ...) -> None: ...

class KeptSession(_message.Message):
    __slots__ = ("person", "hash", "until")
    PERSON_FIELD_NUMBER: _ClassVar[int]
    HASH_FIELD_NUMBER: _ClassVar[int]
    UNTIL_FIELD_NUMBER: _ClassVar[int]
    person: _access_pb2.Person
    hash: bytes
    until: _timestamp_pb2.Timestamp
    def __init__(self, person: _Optional[_Union[_access_pb2.Person, _Mapping]] = ..., hash: _Optional[bytes] = ..., until: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Making(_message.Message):
    __slots__ = ("disk", "image", "url", "empty", "credentials", "digest", "architecture")
    DISK_FIELD_NUMBER: _ClassVar[int]
    IMAGE_FIELD_NUMBER: _ClassVar[int]
    URL_FIELD_NUMBER: _ClassVar[int]
    EMPTY_FIELD_NUMBER: _ClassVar[int]
    CREDENTIALS_FIELD_NUMBER: _ClassVar[int]
    DIGEST_FIELD_NUMBER: _ClassVar[int]
    ARCHITECTURE_FIELD_NUMBER: _ClassVar[int]
    disk: str
    image: str
    url: str
    empty: int
    credentials: _changes_pb2.ImageCredentials
    digest: str
    architecture: _machine_pb2.Architecture
    def __init__(self, disk: _Optional[str] = ..., image: _Optional[str] = ..., url: _Optional[str] = ..., empty: _Optional[int] = ..., credentials: _Optional[_Union[_changes_pb2.ImageCredentials, _Mapping]] = ..., digest: _Optional[str] = ..., architecture: _Optional[_Union[_machine_pb2.Architecture, str]] = ...) -> None: ...

class ReadyDisk(_message.Message):
    __slots__ = ("disk", "size", "says", "layer")
    DISK_FIELD_NUMBER: _ClassVar[int]
    SIZE_FIELD_NUMBER: _ClassVar[int]
    SAYS_FIELD_NUMBER: _ClassVar[int]
    LAYER_FIELD_NUMBER: _ClassVar[int]
    disk: str
    size: int
    says: _model_pb2.ImageSays
    layer: str
    def __init__(self, disk: _Optional[str] = ..., size: _Optional[int] = ..., says: _Optional[_Union[_model_pb2.ImageSays, _Mapping]] = ..., layer: _Optional[str] = ...) -> None: ...

class TakenHere(_message.Message):
    __slots__ = ("point", "of", "machine")
    POINT_FIELD_NUMBER: _ClassVar[int]
    OF_FIELD_NUMBER: _ClassVar[int]
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    point: str
    of: _storage_pb2.Taken
    machine: str
    def __init__(self, point: _Optional[str] = ..., of: _Optional[_Union[_storage_pb2.Taken, _Mapping]] = ..., machine: _Optional[str] = ...) -> None: ...

class Regions(_message.Message):
    __slots__ = ("machine", "are", "put", "removed", "changed")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    ARE_FIELD_NUMBER: _ClassVar[int]
    PUT_FIELD_NUMBER: _ClassVar[int]
    REMOVED_FIELD_NUMBER: _ClassVar[int]
    CHANGED_FIELD_NUMBER: _ClassVar[int]
    machine: str
    are: _containers.RepeatedCompositeFieldContainer[_storage_pb2.MemoryRegion]
    put: _containers.RepeatedCompositeFieldContainer[_storage_pb2.MemoryRegion]
    removed: _containers.RepeatedScalarFieldContainer[int]
    changed: bool
    def __init__(self, machine: _Optional[str] = ..., are: _Optional[_Iterable[_Union[_storage_pb2.MemoryRegion, _Mapping]]] = ..., put: _Optional[_Iterable[_Union[_storage_pb2.MemoryRegion, _Mapping]]] = ..., removed: _Optional[_Iterable[int]] = ..., changed: _Optional[bool] = ...) -> None: ...

class Ended(_message.Message):
    __slots__ = ("machine", "code", "signal")
    MACHINE_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    SIGNAL_FIELD_NUMBER: _ClassVar[int]
    machine: str
    code: int
    signal: str
    def __init__(self, machine: _Optional[str] = ..., code: _Optional[int] = ..., signal: _Optional[str] = ...) -> None: ...

class Reported(_message.Message):
    __slots__ = ("transition", "granted", "whole", "frozen", "here", "gone", "kept", "ready", "failed", "taken", "regions", "ended", "resolved", "unreadable", "moved", "stayed", "empty", "waiting", "disk_waiting", "room_wanted", "room_given", "given_back", "dropped", "local", "holds_nothing", "reached", "lost", "found", "by", "incarnation", "sequence", "made_of")
    class Granted(_message.Message):
        __slots__ = ("granted", "to", "by", "also", "runs")
        GRANTED_FIELD_NUMBER: _ClassVar[int]
        TO_FIELD_NUMBER: _ClassVar[int]
        BY_FIELD_NUMBER: _ClassVar[int]
        ALSO_FIELD_NUMBER: _ClassVar[int]
        RUNS_FIELD_NUMBER: _ClassVar[int]
        granted: _storage_pb2.Segment
        to: _storage_pb2.StoredLayerName
        by: str
        also: _containers.RepeatedCompositeFieldContainer[_storage_pb2.Segment]
        runs: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PlaceRun]
        def __init__(self, granted: _Optional[_Union[_storage_pb2.Segment, _Mapping]] = ..., to: _Optional[_Union[_storage_pb2.StoredLayerName, _Mapping]] = ..., by: _Optional[str] = ..., also: _Optional[_Iterable[_Union[_storage_pb2.Segment, _Mapping]]] = ..., runs: _Optional[_Iterable[_Union[_changes_pb2.PlaceRun, _Mapping]]] = ...) -> None: ...
    class Frozen(_message.Message):
        __slots__ = ("frozen", "live")
        FROZEN_FIELD_NUMBER: _ClassVar[int]
        LIVE_FIELD_NUMBER: _ClassVar[int]
        frozen: str
        live: str
        def __init__(self, frozen: _Optional[str] = ..., live: _Optional[str] = ...) -> None: ...
    class Here(_message.Message):
        __slots__ = ("here", "on")
        HERE_FIELD_NUMBER: _ClassVar[int]
        ON_FIELD_NUMBER: _ClassVar[int]
        here: str
        on: str
        def __init__(self, here: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...
    class Gone(_message.Message):
        __slots__ = ("gone", "on")
        GONE_FIELD_NUMBER: _ClassVar[int]
        ON_FIELD_NUMBER: _ClassVar[int]
        gone: str
        on: str
        def __init__(self, gone: _Optional[str] = ..., on: _Optional[str] = ...) -> None: ...
    class Failed(_message.Message):
        __slots__ = ("failed", "why")
        FAILED_FIELD_NUMBER: _ClassVar[int]
        WHY_FIELD_NUMBER: _ClassVar[int]
        failed: str
        why: str
        def __init__(self, failed: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...
    class Resolved(_message.Message):
        __slots__ = ("disk", "digest")
        DISK_FIELD_NUMBER: _ClassVar[int]
        DIGEST_FIELD_NUMBER: _ClassVar[int]
        disk: str
        digest: str
        def __init__(self, disk: _Optional[str] = ..., digest: _Optional[str] = ...) -> None: ...
    class Unreadable(_message.Message):
        __slots__ = ("layer", "why")
        LAYER_FIELD_NUMBER: _ClassVar[int]
        WHY_FIELD_NUMBER: _ClassVar[int]
        layer: str
        why: str
        def __init__(self, layer: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...
    class Moved(_message.Message):
        __slots__ = ("machine", "to")
        MACHINE_FIELD_NUMBER: _ClassVar[int]
        TO_FIELD_NUMBER: _ClassVar[int]
        FROM_FIELD_NUMBER: _ClassVar[int]
        machine: str
        to: str
        def __init__(self, machine: _Optional[str] = ..., to: _Optional[str] = ..., **kwargs) -> None: ...
    class Stayed(_message.Message):
        __slots__ = ("machine", "why", "doing", "at", "point")
        MACHINE_FIELD_NUMBER: _ClassVar[int]
        WHY_FIELD_NUMBER: _ClassVar[int]
        DOING_FIELD_NUMBER: _ClassVar[int]
        AT_FIELD_NUMBER: _ClassVar[int]
        POINT_FIELD_NUMBER: _ClassVar[int]
        machine: str
        why: str
        doing: Doing
        at: _timestamp_pb2.Timestamp
        point: str
        def __init__(self, machine: _Optional[str] = ..., why: _Optional[str] = ..., doing: _Optional[_Union[Doing, str]] = ..., at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., point: _Optional[str] = ...) -> None: ...
    class Dropped(_message.Message):
        __slots__ = ("node", "volumes")
        NODE_FIELD_NUMBER: _ClassVar[int]
        VOLUMES_FIELD_NUMBER: _ClassVar[int]
        node: str
        volumes: _containers.RepeatedScalarFieldContainer[str]
        def __init__(self, node: _Optional[str] = ..., volumes: _Optional[_Iterable[str]] = ...) -> None: ...
    class GivenBack(_message.Message):
        __slots__ = ("layer", "segments", "node", "runs")
        LAYER_FIELD_NUMBER: _ClassVar[int]
        SEGMENTS_FIELD_NUMBER: _ClassVar[int]
        NODE_FIELD_NUMBER: _ClassVar[int]
        RUNS_FIELD_NUMBER: _ClassVar[int]
        layer: _storage_pb2.StoredLayerName
        segments: _containers.RepeatedCompositeFieldContainer[_changes_pb2.SegmentAt]
        node: str
        runs: _containers.RepeatedCompositeFieldContainer[_changes_pb2.PlaceRun]
        def __init__(self, layer: _Optional[_Union[_storage_pb2.StoredLayerName, _Mapping]] = ..., segments: _Optional[_Iterable[_Union[_changes_pb2.SegmentAt, _Mapping]]] = ..., node: _Optional[str] = ..., runs: _Optional[_Iterable[_Union[_changes_pb2.PlaceRun, _Mapping]]] = ...) -> None: ...
    class Local(_message.Message):
        __slots__ = ("layers", "incarnation", "sequence", "not_kept", "changed")
        LAYERS_FIELD_NUMBER: _ClassVar[int]
        INCARNATION_FIELD_NUMBER: _ClassVar[int]
        SEQUENCE_FIELD_NUMBER: _ClassVar[int]
        NOT_KEPT_FIELD_NUMBER: _ClassVar[int]
        CHANGED_FIELD_NUMBER: _ClassVar[int]
        layers: _containers.RepeatedCompositeFieldContainer[_storage_pb2.StoredLayerName]
        incarnation: int
        sequence: int
        not_kept: _containers.RepeatedCompositeFieldContainer[_storage_pb2.StoredLayerName]
        changed: bool
        def __init__(self, layers: _Optional[_Iterable[_Union[_storage_pb2.StoredLayerName, _Mapping]]] = ..., incarnation: _Optional[int] = ..., sequence: _Optional[int] = ..., not_kept: _Optional[_Iterable[_Union[_storage_pb2.StoredLayerName, _Mapping]]] = ..., changed: _Optional[bool] = ...) -> None: ...
    class RoomWanted(_message.Message):
        __slots__ = ("node",)
        NODE_FIELD_NUMBER: _ClassVar[int]
        node: str
        def __init__(self, node: _Optional[str] = ...) -> None: ...
    class RoomGiven(_message.Message):
        __slots__ = ("node", "piece")
        NODE_FIELD_NUMBER: _ClassVar[int]
        PIECE_FIELD_NUMBER: _ClassVar[int]
        node: str
        piece: _changes_pb2.PoolStretch
        def __init__(self, node: _Optional[str] = ..., piece: _Optional[_Union[_changes_pb2.PoolStretch, _Mapping]] = ...) -> None: ...
    class DiskWaiting(_message.Message):
        __slots__ = ("disk", "why")
        DISK_FIELD_NUMBER: _ClassVar[int]
        WHY_FIELD_NUMBER: _ClassVar[int]
        disk: str
        why: str
        def __init__(self, disk: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...
    class Waiting(_message.Message):
        __slots__ = ("machine", "why")
        MACHINE_FIELD_NUMBER: _ClassVar[int]
        WHY_FIELD_NUMBER: _ClassVar[int]
        machine: str
        why: str
        def __init__(self, machine: _Optional[str] = ..., why: _Optional[str] = ...) -> None: ...
    class Reached(_message.Message):
        __slots__ = ("machine", "asked", "memory")
        MACHINE_FIELD_NUMBER: _ClassVar[int]
        ASKED_FIELD_NUMBER: _ClassVar[int]
        MEMORY_FIELD_NUMBER: _ClassVar[int]
        machine: str
        asked: int
        memory: int
        def __init__(self, machine: _Optional[str] = ..., asked: _Optional[int] = ..., memory: _Optional[int] = ...) -> None: ...
    class Lost(_message.Message):
        __slots__ = ("volume", "live")
        VOLUME_FIELD_NUMBER: _ClassVar[int]
        LIVE_FIELD_NUMBER: _ClassVar[int]
        volume: str
        live: str
        def __init__(self, volume: _Optional[str] = ..., live: _Optional[str] = ...) -> None: ...
    class Found(_message.Message):
        __slots__ = ("volume", "live")
        VOLUME_FIELD_NUMBER: _ClassVar[int]
        LIVE_FIELD_NUMBER: _ClassVar[int]
        volume: str
        live: str
        def __init__(self, volume: _Optional[str] = ..., live: _Optional[str] = ...) -> None: ...
    TRANSITION_FIELD_NUMBER: _ClassVar[int]
    GRANTED_FIELD_NUMBER: _ClassVar[int]
    WHOLE_FIELD_NUMBER: _ClassVar[int]
    FROZEN_FIELD_NUMBER: _ClassVar[int]
    HERE_FIELD_NUMBER: _ClassVar[int]
    GONE_FIELD_NUMBER: _ClassVar[int]
    KEPT_FIELD_NUMBER: _ClassVar[int]
    READY_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    TAKEN_FIELD_NUMBER: _ClassVar[int]
    REGIONS_FIELD_NUMBER: _ClassVar[int]
    ENDED_FIELD_NUMBER: _ClassVar[int]
    RESOLVED_FIELD_NUMBER: _ClassVar[int]
    UNREADABLE_FIELD_NUMBER: _ClassVar[int]
    MOVED_FIELD_NUMBER: _ClassVar[int]
    STAYED_FIELD_NUMBER: _ClassVar[int]
    EMPTY_FIELD_NUMBER: _ClassVar[int]
    WAITING_FIELD_NUMBER: _ClassVar[int]
    DISK_WAITING_FIELD_NUMBER: _ClassVar[int]
    ROOM_WANTED_FIELD_NUMBER: _ClassVar[int]
    ROOM_GIVEN_FIELD_NUMBER: _ClassVar[int]
    GIVEN_BACK_FIELD_NUMBER: _ClassVar[int]
    DROPPED_FIELD_NUMBER: _ClassVar[int]
    LOCAL_FIELD_NUMBER: _ClassVar[int]
    HOLDS_NOTHING_FIELD_NUMBER: _ClassVar[int]
    REACHED_FIELD_NUMBER: _ClassVar[int]
    LOST_FIELD_NUMBER: _ClassVar[int]
    FOUND_FIELD_NUMBER: _ClassVar[int]
    BY_FIELD_NUMBER: _ClassVar[int]
    INCARNATION_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    MADE_OF_FIELD_NUMBER: _ClassVar[int]
    transition: Transition
    granted: Reported.Granted
    whole: _storage_pb2.StoredLayerName
    frozen: Reported.Frozen
    here: Reported.Here
    gone: Reported.Gone
    kept: str
    ready: ReadyDisk
    failed: Reported.Failed
    taken: TakenHere
    regions: Regions
    ended: Ended
    resolved: Reported.Resolved
    unreadable: Reported.Unreadable
    moved: Reported.Moved
    stayed: Reported.Stayed
    empty: str
    waiting: Reported.Waiting
    disk_waiting: Reported.DiskWaiting
    room_wanted: Reported.RoomWanted
    room_given: Reported.RoomGiven
    given_back: Reported.GivenBack
    dropped: Reported.Dropped
    local: Reported.Local
    holds_nothing: str
    reached: Reported.Reached
    lost: Reported.Lost
    found: Reported.Found
    by: str
    incarnation: int
    sequence: int
    made_of: Places
    def __init__(self, transition: _Optional[_Union[Transition, _Mapping]] = ..., granted: _Optional[_Union[Reported.Granted, _Mapping]] = ..., whole: _Optional[_Union[_storage_pb2.StoredLayerName, _Mapping]] = ..., frozen: _Optional[_Union[Reported.Frozen, _Mapping]] = ..., here: _Optional[_Union[Reported.Here, _Mapping]] = ..., gone: _Optional[_Union[Reported.Gone, _Mapping]] = ..., kept: _Optional[str] = ..., ready: _Optional[_Union[ReadyDisk, _Mapping]] = ..., failed: _Optional[_Union[Reported.Failed, _Mapping]] = ..., taken: _Optional[_Union[TakenHere, _Mapping]] = ..., regions: _Optional[_Union[Regions, _Mapping]] = ..., ended: _Optional[_Union[Ended, _Mapping]] = ..., resolved: _Optional[_Union[Reported.Resolved, _Mapping]] = ..., unreadable: _Optional[_Union[Reported.Unreadable, _Mapping]] = ..., moved: _Optional[_Union[Reported.Moved, _Mapping]] = ..., stayed: _Optional[_Union[Reported.Stayed, _Mapping]] = ..., empty: _Optional[str] = ..., waiting: _Optional[_Union[Reported.Waiting, _Mapping]] = ..., disk_waiting: _Optional[_Union[Reported.DiskWaiting, _Mapping]] = ..., room_wanted: _Optional[_Union[Reported.RoomWanted, _Mapping]] = ..., room_given: _Optional[_Union[Reported.RoomGiven, _Mapping]] = ..., given_back: _Optional[_Union[Reported.GivenBack, _Mapping]] = ..., dropped: _Optional[_Union[Reported.Dropped, _Mapping]] = ..., local: _Optional[_Union[Reported.Local, _Mapping]] = ..., holds_nothing: _Optional[str] = ..., reached: _Optional[_Union[Reported.Reached, _Mapping]] = ..., lost: _Optional[_Union[Reported.Lost, _Mapping]] = ..., found: _Optional[_Union[Reported.Found, _Mapping]] = ..., by: _Optional[str] = ..., incarnation: _Optional[int] = ..., sequence: _Optional[int] = ..., made_of: _Optional[_Union[Places, _Mapping]] = ...) -> None: ...

class Places(_message.Message):
    __slots__ = ("places",)
    PLACES_FIELD_NUMBER: _ClassVar[int]
    places: _containers.RepeatedCompositeFieldContainer[_changes_pb2.SegmentAt]
    def __init__(self, places: _Optional[_Iterable[_Union[_changes_pb2.SegmentAt, _Mapping]]] = ...) -> None: ...

class ReportsUpTo(_message.Message):
    __slots__ = ("node", "incarnation", "sequence")
    NODE_FIELD_NUMBER: _ClassVar[int]
    INCARNATION_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    node: str
    incarnation: int
    sequence: int
    def __init__(self, node: _Optional[str] = ..., incarnation: _Optional[int] = ..., sequence: _Optional[int] = ...) -> None: ...

class ReportedMany(_message.Message):
    __slots__ = ("reports",)
    REPORTS_FIELD_NUMBER: _ClassVar[int]
    reports: _containers.RepeatedCompositeFieldContainer[Reported]
    def __init__(self, reports: _Optional[_Iterable[_Union[Reported, _Mapping]]] = ...) -> None: ...

class ReportOutcomes(_message.Message):
    __slots__ = ("outcomes",)
    class Answered(_message.Message):
        __slots__ = ("type_name", "bytes")
        TYPE_NAME_FIELD_NUMBER: _ClassVar[int]
        BYTES_FIELD_NUMBER: _ClassVar[int]
        type_name: str
        bytes: bytes
        def __init__(self, type_name: _Optional[str] = ..., bytes: _Optional[bytes] = ...) -> None: ...
    class Refused(_message.Message):
        __slots__ = ("code", "reason", "detail_type", "detail")
        CODE_FIELD_NUMBER: _ClassVar[int]
        REASON_FIELD_NUMBER: _ClassVar[int]
        DETAIL_TYPE_FIELD_NUMBER: _ClassVar[int]
        DETAIL_FIELD_NUMBER: _ClassVar[int]
        code: int
        reason: str
        detail_type: str
        detail: bytes
        def __init__(self, code: _Optional[int] = ..., reason: _Optional[str] = ..., detail_type: _Optional[str] = ..., detail: _Optional[bytes] = ...) -> None: ...
    class Outcome(_message.Message):
        __slots__ = ("answered", "refused")
        ANSWERED_FIELD_NUMBER: _ClassVar[int]
        REFUSED_FIELD_NUMBER: _ClassVar[int]
        answered: ReportOutcomes.Answered
        refused: ReportOutcomes.Refused
        def __init__(self, answered: _Optional[_Union[ReportOutcomes.Answered, _Mapping]] = ..., refused: _Optional[_Union[ReportOutcomes.Refused, _Mapping]] = ...) -> None: ...
    OUTCOMES_FIELD_NUMBER: _ClassVar[int]
    outcomes: _containers.RepeatedCompositeFieldContainer[ReportOutcomes.Outcome]
    def __init__(self, outcomes: _Optional[_Iterable[_Union[ReportOutcomes.Outcome, _Mapping]]] = ...) -> None: ...

class KeptNetwork(_message.Message):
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
    extern: _model_pb2.Extern
    def __init__(self, id: _Optional[str] = ..., name: _Optional[str] = ..., labels: _Optional[_Mapping[str, str]] = ..., tags: _Optional[_Iterable[str]] = ..., made: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., range: _Optional[str] = ..., extern: _Optional[_Union[_model_pb2.Extern, _Mapping]] = ...) -> None: ...

class NodeNameTooLong(_message.Message):
    __slots__ = ("length", "most")
    LENGTH_FIELD_NUMBER: _ClassVar[int]
    MOST_FIELD_NUMBER: _ClassVar[int]
    length: int
    most: int
    def __init__(self, length: _Optional[int] = ..., most: _Optional[int] = ...) -> None: ...

class WorkerNotAtAnIpv4Address(_message.Message):
    __slots__ = ("at",)
    AT_FIELD_NUMBER: _ClassVar[int]
    at: str
    def __init__(self, at: _Optional[str] = ...) -> None: ...
