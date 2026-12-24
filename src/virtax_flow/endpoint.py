"""The two ways the SDK reaches a cluster.

``https://api.example.com`` goes through the cluster's ingress nodes on 443
with TLS. A bare ``api.example.com`` goes straight to the control nodes on
7400 without TLS. The same rules as ``vx`` and the TypeScript SDK apply; an
explicit port is accepted for local development and for the fake control
plane.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


class BadEndpoint(ValueError):
    """The API address is not one of the two forms ``vx`` accepts."""


@dataclass(frozen=True)
class Endpoint:
    """Where to connect: a gRPC target, and whether the connection uses TLS."""

    target: str
    secure: bool
    authority: str | None = None

    @classmethod
    def parse(cls, api: str) -> Endpoint:
        """Read ``https://name`` or ``name[:port]`` as :class:`Endpoint`."""
        text = api.strip()
        if not text:
            raise BadEndpoint("the API address is empty")
        if "://" in text:
            parts = urlsplit(text)
            if parts.scheme not in ("http", "https"):
                raise BadEndpoint(f"the API address must be http(s):// or a bare name, not {text!r}")
            if parts.query or parts.fragment:
                raise BadEndpoint(f"the API address takes no query or fragment: {text!r}")
            if parts.path not in ("", "/"):
                raise BadEndpoint(f"the API address takes no path: {text!r}")
            if not parts.hostname:
                raise BadEndpoint(f"the API address has no host: {text!r}")
            secure = parts.scheme == "https"
            port = parts.port or (443 if secure else 7400)
            host = parts.hostname or ""
            if ":" in host:
                host = f"[{host}]"
            return cls(f"{host}:{port}", secure)
        if any(c in text for c in (" ", "\t", "\n")):
            raise BadEndpoint(f"the API address has spaces: {text!r}")
        # A bare name, or name:port, goes straight to the control nodes.
        if text.startswith("["):
            close = text.find("]")
            if close < 0:
                raise BadEndpoint(f"the IPv6 address has no closing bracket: {text!r}")
            rest = text[close + 1 :]
            if rest == "":
                return cls(f"{text}:7400", False)
            if rest.startswith(":") and rest[1:].isdigit():
                return cls(f"{text[: close + 1]}:{rest[1:]}", False)
            raise BadEndpoint(f"give the API as [address] or [address]:port: {text!r}")
        if text.count(":") > 1:
            raise BadEndpoint(f"give the API as a host name, or host:port: {text!r}")
        if ":" in text:
            host, _, given = text.rpartition(":")
            if not host or not given.isdigit():
                raise BadEndpoint(f"the port of the API address is not a number: {text!r}")
            return cls(f"{host}:{given}", False)
        return cls(f"{text}:7400", False)

    def credentials(self, ca: bytes | None = None):
        """The channel credentials for this endpoint, or ``None`` without TLS."""
        if not self.secure:
            return None
        import grpc

        if ca is None:
            return grpc.ssl_channel_credentials()
        return grpc.ssl_channel_credentials(root_certificates=ca)


def resolve(
    endpoint: str | None = None,
    api_key: str | None = None,
    ca: bytes | None = None,
) -> tuple[Endpoint, str | None, bytes | None]:
    """Apply the environment: ``VIRTAX_API``, ``VIRTAX_API_KEY`` and ``VIRTAX_CA``.

    What is passed wins over the environment, as in ``vx`` and the SDKs.
    """
    api = endpoint or os.environ.get("VIRTAX_API")
    if not api:
        raise BadEndpoint("no API: pass endpoint= or set VIRTAX_API")
    key = api_key if api_key is not None else os.environ.get("VIRTAX_API_KEY")
    if ca is None:
        ca_path = os.environ.get("VIRTAX_CA")
        if ca_path:
            with open(ca_path, "rb") as file:
                ca = file.read()
    return Endpoint.parse(api), key, ca
