"""``python -m virtax``: a version, and a doctor that checks a cluster.

    python -m virtax version
    python -m virtax doctor                 # VIRTAX_API and VIRTAX_API_KEY
    python -m virtax doctor --api 10.0.0.10

The doctor never prints the API key or the request bodies.
"""

from __future__ import annotations

import argparse
import sys

from ._version import __version__
from .client import Client
from .endpoint import BadEndpoint
from .errors import VirtaxError


def doctor(
    endpoint: str | None = None,
    api_key: str | None = None,
    timeout: float = 3.0,
) -> int:
    """Check the address, the connection, the build and the leader. 0 or 1."""
    print("virtax doctor")
    try:
        client = Client(endpoint, api_key, timeout=timeout)
    except BadEndpoint as error:
        print(f"  api      FAIL  {error}")
        print("  hint: set VIRTAX_API, for example https://api.example.com or 10.0.0.10:7400")
        return 1
    kind = "TLS" if client.endpoint.secure else "plain gRPC"
    print(f"  api      ok    {client.endpoint.target}  ({kind})")
    try:
        version = client.cluster.version()
    except VirtaxError as error:
        print(f"  connect  FAIL  {error}")
        print("  hint: is the address right, and the cluster reachable from here?")
        client.close()
        return 1
    print(f"  build    ok    {version.build}  (rules {version.rules})")
    try:
        leader = client.cluster.leader(timeout=timeout)
    except VirtaxError as error:
        print(f"  leader   FAIL  {error}")
        client.close()
        return 1
    print(f"  leader   ok    {leader.leader.name}  at {leader.leader.at}")
    client.close()
    print("everything the client needs answers.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m virtax", description="The Python SDK for virtax."
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("version", help="print the SDK version")
    check = commands.add_parser("doctor", help="check the API, the build and the leader")
    check.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    check.add_argument("--timeout", type=float, default=3.0, help="seconds per call")
    args = parser.parse_args(argv)

    if args.command == "version":
        print(__version__)
        return 0
    if args.command == "doctor":
        return doctor(endpoint=args.api, timeout=args.timeout)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
