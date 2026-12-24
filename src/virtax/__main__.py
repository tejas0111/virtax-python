"""``python -m virtax``: version, doctor and conformance.

    python -m virtax version
    python -m virtax doctor                 # VIRTAX_API and VIRTAX_API_KEY
    python -m virtax doctor --api 10.0.0.10
    python -m virtax conformance            # every semantic check, fake or cluster
    python -m virtax conformance --json report.json

The doctor never prints the API key or the request bodies.
"""

from __future__ import annotations

import argparse
import sys

from ._version import __version__
from .benchmark import run as run_benchmark
from .client import Client
from .conformance import run as run_conformance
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


def conformance(
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    timeout: float = 600.0,
) -> int:
    """Run every conformance check; print the report, optionally save JSON."""
    try:
        client = Client(endpoint, api_key, timeout=timeout)
    except BadEndpoint as error:
        print(f"conformance  FAIL  {error}")
        return 1
    try:
        report = run_conformance(client, timeout=timeout)
    finally:
        client.close()
    print(report.format())
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            output.write(report.to_json() + "\n")
    return 0 if report.ok else 1


def benchmark(
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    rounds: int = 3,
) -> int:
    """Measure fork steps on a real cluster; refuse timings from a fake."""
    try:
        client = Client(endpoint, api_key, timeout=600)
    except BadEndpoint as error:
        print(f"benchmark  FAIL  {error}")
        return 1
    try:
        result = run_benchmark(client, rounds=rounds)
    finally:
        client.close()
    print(result.format())
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            output.write(result.to_json() + "\n")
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
    conform = commands.add_parser(
        "conformance", help="run every semantic check (fake or real cluster)"
    )
    conform.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    conform.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    bench = commands.add_parser(
        "benchmark", help="measure fork steps on a real cluster (never on a fake)"
    )
    bench.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    bench.add_argument("--rounds", type=int, default=3, help="rounds to measure")
    bench.add_argument("--json", dest="json_path", default=None, help="save the result as JSON")
    args = parser.parse_args(argv)

    if args.command == "version":
        print(__version__)
        return 0
    if args.command == "doctor":
        return doctor(endpoint=args.api, timeout=args.timeout)
    if args.command == "conformance":
        return conformance(endpoint=args.api, json_path=args.json_path)
    if args.command == "benchmark":
        return benchmark(endpoint=args.api, rounds=args.rounds, json_path=args.json_path)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
