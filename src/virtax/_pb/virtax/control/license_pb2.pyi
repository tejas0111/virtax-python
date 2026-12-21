import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Feature(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FEATURE_USAGE_REPORTS_OPT_OUT: _ClassVar[Feature]

class Terms(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TERMS_NONCOMMERCIAL: _ClassVar[Terms]
    TERMS_SMALL_COMPANY: _ClassVar[Terms]
    TERMS_EVALUATION: _ClassVar[Terms]
    TERMS_COMMERCIAL: _ClassVar[Terms]

class Rejection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REJECTION_NOT_A_LICENSE: _ClassVar[Rejection]
    REJECTION_NEWER_FORMAT: _ClassVar[Rejection]
    REJECTION_UNKNOWN_KEY: _ClassVar[Rejection]
    REJECTION_BAD_SIGNATURE: _ClassVar[Rejection]
    REJECTION_OTHER_CLUSTER: _ClassVar[Rejection]
    REJECTION_BAD_DATES: _ClassVar[Rejection]
    REJECTION_UNBOUND_EVALUATION: _ClassVar[Rejection]
FEATURE_USAGE_REPORTS_OPT_OUT: Feature
TERMS_NONCOMMERCIAL: Terms
TERMS_SMALL_COMPANY: Terms
TERMS_EVALUATION: Terms
TERMS_COMMERCIAL: Terms
REJECTION_NOT_A_LICENSE: Rejection
REJECTION_NEWER_FORMAT: Rejection
REJECTION_UNKNOWN_KEY: Rejection
REJECTION_BAD_SIGNATURE: Rejection
REJECTION_OTHER_CLUSTER: Rejection
REJECTION_BAD_DATES: Rejection
REJECTION_UNBOUND_EVALUATION: Rejection

class LicenseNamed(_message.Message):
    __slots__ = ("id", "licensee", "issued", "expires", "grace", "cluster", "features", "terms")
    ID_FIELD_NUMBER: _ClassVar[int]
    LICENSEE_FIELD_NUMBER: _ClassVar[int]
    ISSUED_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    GRACE_FIELD_NUMBER: _ClassVar[int]
    CLUSTER_FIELD_NUMBER: _ClassVar[int]
    FEATURES_FIELD_NUMBER: _ClassVar[int]
    TERMS_FIELD_NUMBER: _ClassVar[int]
    id: str
    licensee: str
    issued: _timestamp_pb2.Timestamp
    expires: _timestamp_pb2.Timestamp
    grace: int
    cluster: str
    features: _containers.RepeatedScalarFieldContainer[Feature]
    terms: Terms
    def __init__(self, id: _Optional[str] = ..., licensee: _Optional[str] = ..., issued: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., grace: _Optional[int] = ..., cluster: _Optional[str] = ..., features: _Optional[_Iterable[_Union[Feature, str]]] = ..., terms: _Optional[_Union[Terms, str]] = ...) -> None: ...

class LicenseSeen(_message.Message):
    __slots__ = ("cluster", "none", "valid", "expiring_soon", "grace", "expired", "rejected")
    class Unheld(_message.Message):
        __slots__ = ()
        def __init__(self) -> None: ...
    class Held(_message.Message):
        __slots__ = ("license",)
        LICENSE_FIELD_NUMBER: _ClassVar[int]
        license: LicenseNamed
        def __init__(self, license: _Optional[_Union[LicenseNamed, _Mapping]] = ...) -> None: ...
    class Refused(_message.Message):
        __slots__ = ("why",)
        WHY_FIELD_NUMBER: _ClassVar[int]
        why: Rejection
        def __init__(self, why: _Optional[_Union[Rejection, str]] = ...) -> None: ...
    CLUSTER_FIELD_NUMBER: _ClassVar[int]
    NONE_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    EXPIRING_SOON_FIELD_NUMBER: _ClassVar[int]
    GRACE_FIELD_NUMBER: _ClassVar[int]
    EXPIRED_FIELD_NUMBER: _ClassVar[int]
    REJECTED_FIELD_NUMBER: _ClassVar[int]
    cluster: str
    none: LicenseSeen.Unheld
    valid: LicenseSeen.Held
    expiring_soon: LicenseSeen.Held
    grace: LicenseSeen.Held
    expired: LicenseSeen.Held
    rejected: LicenseSeen.Refused
    def __init__(self, cluster: _Optional[str] = ..., none: _Optional[_Union[LicenseSeen.Unheld, _Mapping]] = ..., valid: _Optional[_Union[LicenseSeen.Held, _Mapping]] = ..., expiring_soon: _Optional[_Union[LicenseSeen.Held, _Mapping]] = ..., grace: _Optional[_Union[LicenseSeen.Held, _Mapping]] = ..., expired: _Optional[_Union[LicenseSeen.Held, _Mapping]] = ..., rejected: _Optional[_Union[LicenseSeen.Refused, _Mapping]] = ...) -> None: ...

class InstallRequest(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class GetRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class RemoveRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NotTaken(_message.Message):
    __slots__ = ("why",)
    WHY_FIELD_NUMBER: _ClassVar[int]
    why: Rejection
    def __init__(self, why: _Optional[_Union[Rejection, str]] = ...) -> None: ...

class NoLicense(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...
