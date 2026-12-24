"""Typed resource ids.

Virtax ids carry their resource in a prefix, such as ``mch_`` for a machine.
These helpers check a string read from the outside (a CLI argument, a JSON
field) before it is used as an id, the way the TypeScript SDK's ``id`` helpers
do.
"""

from __future__ import annotations

from typing import Final

PREFIXES: Final[dict[str, str]] = {
    "machine": "mch_",
    "disk": "dsk_",
    "point": "pnt_",
    "network": "net_",
    "port": "prt_",
    "host": "hst_",
    "gateway": "gtw_",
    "secret_store": "sto_",
    "zone": "zon_",
    "certificate": "crt_",
    "registry_credential": "rgc_",
    "key": "key_",
}


class InvalidId(ValueError):
    """A string does not have the prefix of the resource it is used as."""


def _check(value: str, kind: str) -> str:
    prefix = PREFIXES[kind]
    if not isinstance(value, str) or not value.startswith(prefix) or len(value) == len(prefix):
        raise InvalidId(f"not a {kind} id: expected {prefix}... got {value!r}")
    return value


def machine(value: str) -> str:
    """Check that ``value`` is a machine id (``mch_...``)."""
    return _check(value, "machine")


def disk(value: str) -> str:
    """Check that ``value`` is a disk id (``dsk_...``)."""
    return _check(value, "disk")


def point(value: str) -> str:
    """Check that ``value`` is a point id (``pnt_...``)."""
    return _check(value, "point")


def network(value: str) -> str:
    """Check that ``value`` is a network id (``net_...``)."""
    return _check(value, "network")


def port(value: str) -> str:
    """Check that ``value`` is a public port id (``prt_...``)."""
    return _check(value, "port")


def host(value: str) -> str:
    """Check that ``value`` is a host id (``hst_...``)."""
    return _check(value, "host")


def gateway(value: str) -> str:
    """Check that ``value`` is an SSH gateway id (``gtw_...``)."""
    return _check(value, "gateway")


def secret_store(value: str) -> str:
    """Check that ``value`` is a secret store id (``sto_...``)."""
    return _check(value, "secret_store")


def key(value: str) -> str:
    """Check that ``value`` is an API key id (``key_...``)."""
    return _check(value, "key")


def zone(value: str) -> str:
    """Check that ``value`` is a DNS zone id (``zon_...``)."""
    return _check(value, "zone")


def certificate(value: str) -> str:
    """Check that ``value`` is a certificate id (``crt_...``)."""
    return _check(value, "certificate")


def registry_credential(value: str) -> str:
    """Check that ``value`` is a registry credential id (``rgc_...``)."""
    return _check(value, "registry_credential")


def kind(value: str) -> str:
    """The resource a prefixed id names, or raise :class:`InvalidId`."""
    for name, prefix in PREFIXES.items():
        if value.startswith(prefix):
            return name
    raise InvalidId(f"not a virtax id: {value!r}")


class _Id:
    """``id.machine("mch_...")`` reads like the TypeScript SDK's ``id``."""

    machine = staticmethod(machine)
    disk = staticmethod(disk)
    point = staticmethod(point)
    network = staticmethod(network)
    port = staticmethod(port)
    host = staticmethod(host)
    gateway = staticmethod(gateway)
    secret_store = staticmethod(secret_store)
    key = staticmethod(key)
    zone = staticmethod(zone)
    certificate = staticmethod(certificate)
    registry_credential = staticmethod(registry_credential)
    kind = staticmethod(kind)


id = _Id()
