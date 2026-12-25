"""``python -m virtax_flow``: version, doctor, conformance, bisect, lineage.

    python -m virtax_flow version
    python -m virtax_flow doctor                 # VIRTAX_API and VIRTAX_API_KEY
    python -m virtax_flow doctor --api 10.0.0.10
    python -m virtax_flow conformance            # every semantic check, fake or cluster
    python -m virtax_flow conformance --json report.json

The doctor never prints the API key or the request bodies.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from ._version import __version__
from .benchmark import run as run_benchmark
from .bisect import bisect as run_bisect
from .client import Client
from .conformance import run as run_conformance
from .endpoint import BadEndpoint
from .errors import Failure, VirtaxError
from .lineage import Lineage
from .minimize import minimize as run_minimize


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
    """Run every conformance check on the fake or a real cluster."""
    manager = None
    try:
        if endpoint is None and not os.environ.get("VIRTAX_API"):
            from .testing import control

            manager = control()
            cluster = manager.__enter__()
            client = Client(cluster.endpoint, "test", timeout=timeout)
        else:
            client = Client(endpoint, api_key, timeout=timeout)
    except BadEndpoint as error:
        print(f"conformance  FAIL  {error}")
        return 1
    try:
        report = run_conformance(client, timeout=timeout)
    finally:
        client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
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


def bisect(
    scenario: str,
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    strategy: str | None = None,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> int:
    """Find the first bad step of a JSON scenario (fake or real cluster).

    Scenario format:
        {"image": "docker.io/library/busybox:1.37",
         "steps": [["sh", "-c", "..."], ...],
         "check": ["sh", "-c", "..."]}
    """
    with open(scenario, encoding="utf-8") as source:
        spec = json.load(source)
    if not isinstance(spec, dict) or "steps" not in spec or "check" not in spec:
        print("bisect  FAIL  scenario needs 'steps' and 'check'")
        return 1
    fake = endpoint is None
    client = None
    try:
        if fake:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
        else:
            manager = None
            client = Client(endpoint, api_key, timeout=600)
        if manager is not None:
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        assert client is not None
        try:
            result = run_bisect(
                client,
                spec["steps"],
                spec["check"],
                image=spec.get("image", "docker.io/library/busybox:1.37"),
                name=spec.get("name", "bisect"),
                timeout=600.0,
                strategy=strategy if strategy is not None else spec.get("strategy", "auto"),
                segment_size=(
                    segment_size if segment_size is not None else spec.get("segment_size")
                ),
                max_points=(
                    max_points if max_points is not None else spec.get("max_points")
                ),
            )
        finally:
            client.close()
            if manager is not None:
                manager.__exit__(None, None, None)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"bisect  FAIL  {error}")
        return 1
    print(result.format())
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(result.as_dict(), output, indent=2)
            output.write("\n")
    return 0 if result.reproduced and result.error is None else 1


def lineage(
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
) -> int:
    """Reconstruct fork provenance from Cluster/Events; print Mermaid or JSON."""
    manager = None
    client = None
    try:
        if endpoint is None:
            from .testing import control

            manager = control()
            cluster = manager.__enter__()
            client = Client(cluster.endpoint, "test", timeout=600)
            boot = client.image.oci("docker.io/library/busybox:1.37")
            base = client.machine.create(boot.id, name="base", wait=True)
            client.machine.capture(base.id, name="checkpoint", wait=True)
            client.machine.fork(base.id, name="branch")
        else:
            client = Client(endpoint, api_key, timeout=600)
        graph = Lineage.from_client(client)
    except (VirtaxError, BadEndpoint, OSError) as error:
        print(f"lineage  FAIL  {error}")
        return 1
    finally:
        if client is not None:
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    data = graph.as_dict()
    print(f"lineage  {data['events']} events, {data['nodes']} objects, {data['removed']} removed")
    print(graph.to_mermaid())
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    return 0


def minimize(
    scenario: str,
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
) -> int:
    """Delta-debug a failing step sequence; print a minimal failing subset."""
    with open(scenario, encoding="utf-8") as source:
        spec = json.load(source)
    if not isinstance(spec, dict) or "steps" not in spec or "check" not in spec:
        print("minimize  FAIL  scenario needs 'steps' and 'check'")
        return 1
    manager = None
    guest = None
    client = None
    try:
        if endpoint is None:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        else:
            client = Client(endpoint, api_key, timeout=600)
        boot = client.image.oci(spec.get("image", "docker.io/library/busybox:1.37"), timeout=600)
        base = client.machine.create(boot.id, name="ddmin-base", wait=True, timeout=600)
        result = run_minimize(client, spec["steps"], spec["check"], from_=base.id)
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"minimize  FAIL  {error}")
        return 1
    finally:
        if client is not None:
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    print(result.format())
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(result.as_dict(), output, indent=2)
            output.write("\n")
    return 0 if result.reproduced else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m virtax_flow", description="Check, bisect and trace point workflows for virtax."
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
    split = commands.add_parser(
        "bisect", help="find the first bad step of a JSON scenario using points"
    )
    split.add_argument("scenario", help="JSON file with 'steps' and 'check'")
    split.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    split.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    split.add_argument(
        "--strategy", choices=["auto", "linear", "segmented", "checkpointed"],
        default=None, help="cost-based strategy selection (default: auto or scenario strategy)",
    )
    split.add_argument("--segment-size", type=int, default=None, help="segment stride")
    split.add_argument(
        "--max-points", type=int, default=None,
        help="cap live frozen memory points / point disks (storage budget)",
    )
    state_cmd = commands.add_parser(
        "state-fidelity", help="measure real guest state preserved across a memory point and fork"
    )
    state_cmd.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    state_cmd.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    state_cmd.add_argument("--paths", nargs="*", default=[], help="files to hash inside the guest")
    guest = commands.add_parser(
        "guest-service",
        help="serve the virtax-flow guest service (Configure/Hook/State) on a unix socket",
    )
    guest.add_argument("socket_path", nargs="?", default=None)
    guest.add_argument("--socket", dest="socket_opt", default=None)
    guest.add_argument("--paths", nargs="*", default=[])
    guest.add_argument("--config", default=None)
    tree = commands.add_parser(
        "lineage", help="reconstruct fork provenance from Cluster/Events"
    )
    mini = commands.add_parser(
        "minimize", help="delta-debug a failing step sequence with ddmin"
    )
    mini.add_argument("scenario", help="JSON file with 'steps' and 'check'")
    mini.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    mini.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    tree.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    tree.add_argument("--json", dest="json_path", default=None, help="save the graph as JSON")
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
    if args.command == "bisect":
        return bisect(
            args.scenario, endpoint=args.api, json_path=args.json_path,
            strategy=args.strategy, segment_size=args.segment_size,
            max_points=args.max_points,
        )
    if args.command == "state-fidelity":
        return state_fidelity_cmd(
            endpoint=args.api, json_path=args.json_path, paths=args.paths
        )
    if args.command == "lineage":
        return lineage(endpoint=args.api, json_path=args.json_path)
    if args.command == "minimize":
        return minimize(args.scenario, endpoint=args.api, json_path=args.json_path)
    if args.command == "guest-service":
        return guest_service_cmd(
            socket_path=args.socket_opt or args.socket_path,
            paths=args.paths,
            config=args.config,
        )
    parser.print_help()
    return 0




def guest_service_cmd(
    *,
    socket_path: str | None = None,
    paths: Sequence[str] = (),
    config: str | None = None,
) -> int:
    """Serve the virtax-flow guest service on the unix socket init gave us."""
    from .guest_service import GuestServiceCore, serve_forever

    core = GuestServiceCore("virtax-flow")
    if config is not None or paths:
        data = json.loads(config) if config else {}
        if paths:
            data["paths"] = [str(path) for path in paths]
        core.configure(json.dumps(data), os.environ.get("VIRTAX_MACHINE", ""), 0)
    target = socket_path or "/run/virtax/services/virtax-flow.sock"
    print(f"virtax-flow guest service listening on {target}", flush=True)
    return serve_forever(target, core)


def state_fidelity_cmd(
    endpoint: str | None = None,
    *,
    paths: Sequence[str] = (),
    json_path: str | None = None,
) -> int:
    """Measure real /proc processes, sockets, memory and file hashes across a fork."""
    import json
    import os

    from .state import state_fidelity as measure

    api = endpoint or os.environ.get("VIRTAX_API")
    if not api:
        print("state-fidelity  FAIL  give --api or set VIRTAX_API")
        return 1
    api_key = os.environ.get("VIRTAX_API_KEY", "")
    from .bisect import _cleanup, _remove_disk_quietly

    with Client(api, api_key, timeout=600) as client:
        boot = client.image.oci("python:3.13-slim", timeout=600)
        machine_gone = False
        try:
            machine = client.machine.create(
                boot.id, args=["sleep", "3600"], wait=True, timeout=600
            )
            try:
                report = measure(client, machine.id, paths, timeout=600)
            finally:
                machine_gone = _cleanup(client, machine.id)
        finally:
            if machine_gone:
                _remove_disk_quietly(client, boot.id)
            else:
                raise VirtaxError(
                    Failure(
                        "conflict",
                        "cleanup-failed",
                        "base machine is still present; boot disk retained",
                        {"machine": machine.id},
                    )
                )
    diff = report["diff"]
    print(
        f"state-fidelity  {'IDENTICAL' if diff['identical'] else 'DIFF'}  "
        f"processes={len(report['after']['processes'])} "
        f"sockets={len(report['after']['sockets'])} "
        f"rss_delta={diff['memory_delta_kb']}kB "
        f"files_changed={len(diff['files_changed'])} "
        f"hostname_changed={diff['hostnames_differ']}"
    )
    if json_path:
        Path(json_path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
