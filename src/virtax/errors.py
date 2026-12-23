"""Typed failures.

A failed Virtax call ends with a standard gRPC status. The details hold one
failure message that names exactly what went wrong, such as
``virtax.machine.NoSuchMachine``. This module turns that into a
:class:`Failure` with the same class names the Rust SDK and ``vx`` exit codes
use: ``invalid``, ``missing``, ``conflict``, ``exhausted``, ``forbidden`` and
``unavailable``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import grpc
from google.protobuf import any_pb2, symbol_database
from google.protobuf.descriptor import FieldDescriptor
from google.protobuf.message import Message

CLASSES: dict[grpc.StatusCode, str] = {
    grpc.StatusCode.INVALID_ARGUMENT: "invalid",
    grpc.StatusCode.NOT_FOUND: "missing",
    grpc.StatusCode.FAILED_PRECONDITION: "conflict",
    grpc.StatusCode.RESOURCE_EXHAUSTED: "exhausted",
    grpc.StatusCode.PERMISSION_DENIED: "forbidden",
    grpc.StatusCode.UNAUTHENTICATED: "forbidden",
    grpc.StatusCode.UNAVAILABLE: "unavailable",
    grpc.StatusCode.DEADLINE_EXCEEDED: "unavailable",
    grpc.StatusCode.CANCELLED: "unavailable",
}

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")

# The names the official SDKs give these failure types. The proto message name
# alone would say "disk-held" or "mismatch".
_RENAMED = {
    "DiskHeld": "disk-held-by-point",
    "Mismatch": "devices-do-not-line-up",
    "NotDrained": "node-not-drained",
    "NoInit": "no-init-inside",
    "NotWorker": "not-a-worker",
    "Unneeded": "unneeded-certificate",
}


def code_of(type_name: str) -> str:
    """``virtax.machine.NoSuchMachine`` becomes ``no-such-machine``."""
    short = type_name.rsplit(".", 1)[-1]
    return _RENAMED.get(short, _CAMEL.sub("-", short).lower())


def _plain(value: Any, field: FieldDescriptor | None = None) -> Any:
    if field is not None and field.type == FieldDescriptor.TYPE_ENUM:
        enum = field.enum_type
        found = enum.values_by_number.get(value) if enum else None
        return found.name.lower() if found is not None else value
    if isinstance(value, Message):
        return {
            f.name: _plain(v, f)
            for f, v in value.ListFields()
        }
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, Enum):
        return value.name.lower()
    return value


@dataclass(frozen=True)
class Failure:
    """What a failed call said, in typed form."""

    class_: str
    code: str
    message: str
    fields: Mapping[str, Any] = field(default_factory=dict)
    type: str | None = None

    @property
    def class_name(self) -> str:
        """The class as the docs spell it (``class`` is a Python keyword)."""
        return self.class_

    def __str__(self) -> str:
        if self.message and self.message != self.code.replace("-", " "):
            return f"{self.code}: {self.message}"
        return self.code


class VirtaxError(Exception):
    """A call to a Virtax cluster failed."""

    def __init__(self, failure: Failure):
        self.failure = failure
        super().__init__(str(failure))

    @property
    def code(self) -> str:
        return self.failure.code

    @property
    def class_(self) -> str:
        return self.failure.class_

    def __str__(self) -> str:
        return str(self.failure)


class InvalidError(VirtaxError):
    """The request is wrong (``invalid``)."""


class MissingError(VirtaxError):
    """Something the call names does not exist (``missing``)."""


class ConflictError(VirtaxError):
    """The state does not allow it yet (``conflict``)."""


class ExhaustedError(VirtaxError):
    """The cluster has run out of room or addresses (``exhausted``)."""


class ForbiddenError(VirtaxError):
    """The caller may not, or has not proven who it is (``forbidden``)."""


class UnavailableError(VirtaxError):
    """The cluster cannot answer now (``unavailable``)."""


BY_CLASS: dict[str, type[VirtaxError]] = {
    "invalid": InvalidError,
    "missing": MissingError,
    "conflict": ConflictError,
    "exhausted": ExhaustedError,
    "forbidden": ForbiddenError,
    "unavailable": UnavailableError,
}


def _from_grpc_details(error: grpc.RpcError) -> Failure:
    status = None
    try:
        from grpc_status import rpc_status

        status = rpc_status.from_call(error)
    except Exception:
        status = None
    code = error.code() or grpc.StatusCode.UNKNOWN
    kind = CLASSES.get(code, "unavailable")
    message = error.details() or code.name.lower().replace("_", " ")
    detail = None
    if status is not None and status.details:
        detail = status.details[0]
    type_name = None
    fields = {}
    if isinstance(detail, any_pb2.Any):
        type_name = detail.TypeName()
        try:
            unpacked = symbol_database.Default().GetSymbol(type_name)()
            detail.Unpack(unpacked)
            detail = unpacked
        except Exception:
            detail = None
    if detail is not None:
        type_name = type_name or detail.DESCRIPTOR.full_name
        fields = {f.name: _plain(v, f) for f, v in detail.ListFields()}
    short = type_name.rsplit(".", 1)[-1] if type_name else None
    if short == "OutcomeUnknown":
        # Never retried: the change may already have happened.
        return Failure("unavailable", "outcome-unknown", message, fields, type_name)
    if code == grpc.StatusCode.DEADLINE_EXCEEDED:
        return Failure("unavailable", "timed-out", message)
    if code == grpc.StatusCode.UNIMPLEMENTED and message in ("", "Not yet implemented"):
        return Failure(
            "unavailable", "not-in-api", "the API does not do this yet"
        )
    if code == grpc.StatusCode.CANCELLED:
        return Failure("unavailable", "cancelled", message)
    if type_name is not None:
        return Failure(kind, code_of(type_name), message, fields, type_name)
    return Failure(kind, code.name.lower().replace("_", "-"), message)


def from_rpc_error(error: Exception) -> VirtaxError:
    """Turn a gRPC error into the :class:`VirtaxError` subclass of its class."""
    if isinstance(error, VirtaxError):
        return error
    failure = (
        _from_grpc_details(error)
        if isinstance(error, grpc.RpcError)
        else Failure("unavailable", "connection-lost", str(error))
    )
    return BY_CLASS.get(failure.class_, VirtaxError)(failure)
