import datetime

from google.protobuf import timestamp_pb2 as _timestamp_pb2
from virtax_flow._pb.virtax.machine import model_pb2 as _model_pb2
from virtax_flow._pb.virtax.cluster import access_pb2 as _access_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Session(_message.Message):
    __slots__ = ("token", "person", "until")
    TOKEN_FIELD_NUMBER: _ClassVar[int]
    PERSON_FIELD_NUMBER: _ClassVar[int]
    UNTIL_FIELD_NUMBER: _ClassVar[int]
    token: str
    person: _access_pb2.Person
    until: _timestamp_pb2.Timestamp
    def __init__(self, token: _Optional[str] = ..., person: _Optional[_Union[_access_pb2.Person, _Mapping]] = ..., until: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ProviderRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ProviderAnswer(_message.Message):
    __slots__ = ("issuer",)
    ISSUER_FIELD_NUMBER: _ClassVar[int]
    issuer: str
    def __init__(self, issuer: _Optional[str] = ...) -> None: ...

class BeginRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class BeginAnswer(_message.Message):
    __slots__ = ("attempt", "at")
    ATTEMPT_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    attempt: str
    at: str
    def __init__(self, attempt: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...

class FinishRequest(_message.Message):
    __slots__ = ("attempt", "answer")
    ATTEMPT_FIELD_NUMBER: _ClassVar[int]
    ANSWER_FIELD_NUMBER: _ClassVar[int]
    attempt: str
    answer: str
    def __init__(self, attempt: _Optional[str] = ..., answer: _Optional[str] = ...) -> None: ...

class PairRequest(_message.Message):
    __slots__ = ("what",)
    WHAT_FIELD_NUMBER: _ClassVar[int]
    what: str
    def __init__(self, what: _Optional[str] = ...) -> None: ...

class PairAnswer(_message.Message):
    __slots__ = ("pairing", "code", "at")
    PAIRING_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    pairing: str
    code: str
    at: str
    def __init__(self, pairing: _Optional[str] = ..., code: _Optional[str] = ..., at: _Optional[str] = ...) -> None: ...

class PairingRequest(_message.Message):
    __slots__ = ("code",)
    CODE_FIELD_NUMBER: _ClassVar[int]
    code: str
    def __init__(self, code: _Optional[str] = ...) -> None: ...

class PairingAnswer(_message.Message):
    __slots__ = ("what", "since")
    WHAT_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIELD_NUMBER: _ClassVar[int]
    what: str
    since: _timestamp_pb2.Timestamp
    def __init__(self, what: _Optional[str] = ..., since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ApproveRequest(_message.Message):
    __slots__ = ("code",)
    CODE_FIELD_NUMBER: _ClassVar[int]
    code: str
    def __init__(self, code: _Optional[str] = ...) -> None: ...

class ApproveAnswer(_message.Message):
    __slots__ = ("approved",)
    APPROVED_FIELD_NUMBER: _ClassVar[int]
    approved: str
    def __init__(self, approved: _Optional[str] = ...) -> None: ...

class PairedRequest(_message.Message):
    __slots__ = ("pairing",)
    PAIRING_FIELD_NUMBER: _ClassVar[int]
    pairing: str
    def __init__(self, pairing: _Optional[str] = ...) -> None: ...

class MeRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class MeAnswer(_message.Message):
    __slots__ = ("person", "session", "key")
    PERSON_FIELD_NUMBER: _ClassVar[int]
    SESSION_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    person: _access_pb2.Person
    session: bool
    key: str
    def __init__(self, person: _Optional[_Union[_access_pb2.Person, _Mapping]] = ..., session: _Optional[bool] = ..., key: _Optional[str] = ...) -> None: ...

class SignOutRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SignOutAnswer(_message.Message):
    __slots__ = ("signed_out",)
    SIGNED_OUT_FIELD_NUMBER: _ClassVar[int]
    signed_out: str
    def __init__(self, signed_out: _Optional[str] = ...) -> None: ...

class CreateKeyRequest(_message.Message):
    __slots__ = ("expires", "described")
    EXPIRES_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    expires: _timestamp_pb2.Timestamp
    described: _model_pb2.Described
    def __init__(self, expires: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class CreateKeyAnswer(_message.Message):
    __slots__ = ("key", "secret")
    KEY_FIELD_NUMBER: _ClassVar[int]
    SECRET_FIELD_NUMBER: _ClassVar[int]
    key: _access_pb2.ApiKey
    secret: str
    def __init__(self, key: _Optional[_Union[_access_pb2.ApiKey, _Mapping]] = ..., secret: _Optional[str] = ...) -> None: ...

class GetKeyRequest(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...

class ListKeysRequest(_message.Message):
    __slots__ = ("matching",)
    MATCHING_FIELD_NUMBER: _ClassVar[int]
    matching: _model_pb2.Matching
    def __init__(self, matching: _Optional[_Union[_model_pb2.Matching, _Mapping]] = ...) -> None: ...

class ListKeysAnswer(_message.Message):
    __slots__ = ("keys",)
    KEYS_FIELD_NUMBER: _ClassVar[int]
    keys: _containers.RepeatedCompositeFieldContainer[_access_pb2.ApiKey]
    def __init__(self, keys: _Optional[_Iterable[_Union[_access_pb2.ApiKey, _Mapping]]] = ...) -> None: ...

class UpdateKeyRequest(_message.Message):
    __slots__ = ("key", "described")
    KEY_FIELD_NUMBER: _ClassVar[int]
    DESCRIBED_FIELD_NUMBER: _ClassVar[int]
    key: str
    described: _model_pb2.Described
    def __init__(self, key: _Optional[str] = ..., described: _Optional[_Union[_model_pb2.Described, _Mapping]] = ...) -> None: ...

class RevokeKeyRequest(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...

class RevokeKeyAnswer(_message.Message):
    __slots__ = ("revoked",)
    REVOKED_FIELD_NUMBER: _ClassVar[int]
    revoked: str
    def __init__(self, revoked: _Optional[str] = ...) -> None: ...

class Unproven(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NeedsPerson(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Refused(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoProvider(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class IssuerNotHttps(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoSuchAttempt(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class TooManyWaiting(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NotAdmitted(_message.Message):
    __slots__ = ("email",)
    EMAIL_FIELD_NUMBER: _ClassVar[int]
    email: str
    def __init__(self, email: _Optional[str] = ...) -> None: ...

class NoSuchPairing(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class NoSuchKey(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: str
    def __init__(self, key: _Optional[str] = ...) -> None: ...
