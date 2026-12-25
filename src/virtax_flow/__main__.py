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



def _choose_target(
    endpoint: str | None, simulate: bool, command: str
) -> tuple[bool, str | None]:
    """Resolve one explicit target, or require --simulate for the fake."""
    target = endpoint or os.environ.get("VIRTAX_API") or None
    if not simulate and not target:
        print(
            f"{command}  FAIL  no target: give --api or set VIRTAX_API "
            "(or pass --simulate to run on the fake control plane)"
        )
        return False, None
    return True, target


def _backend(client, simulated: bool, endpoint: str | None) -> dict[str, object]:
    from contextlib import suppress

    build = ""
    with suppress(Exception):
        build = str(client.cluster.version().build)
    return {"simulated": simulated, "build": build, "endpoint": endpoint or "fake"}


def _target_mismatch(client, command: str, simulated: bool) -> bool:
    try:
        build = str(client.cluster.version().build)
    except Exception:
        return False
    is_fake = build == "virtax-fake"
    if simulated and not is_fake:
        print(
            f"{command}  FAIL  --simulate is only for the fake control plane; "
            f"target build is {build}"
        )
        return True
    if not simulated and is_fake:
        print(
            f"{command}  FAIL  target is the fake control plane (build virtax-fake); "
            "pass --simulate to run against it deliberately"
        )
        return True
    return False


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
    simulate: bool = False,
) -> int:
    """Find the first bad step of a JSON scenario on a cluster or the fake."""
    with open(scenario, encoding="utf-8") as source:
        spec = json.load(source)
    if not isinstance(spec, dict) or "steps" not in spec or "check" not in spec:
        print("bisect  FAIL  scenario needs 'steps' and 'check'")
        return 2
    ok, target = _choose_target(endpoint, simulate, "bisect")
    if not ok:
        return 2
    fake = target is None
    client = None
    manager = None
    backend: dict[str, object] = {
        "simulated": simulate, "build": "virtax-fake" if fake else "", "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        else:
            client = Client(target, api_key, timeout=600)
            if _target_mismatch(client, "bisect", simulate):
                return 2
        backend = _backend(client, simulate, target)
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
    except (OSError, ValueError, json.JSONDecodeError, BadEndpoint, VirtaxError) as error:
        print(f"bisect  FAIL  {error}")
        return 1
    print(result.format())
    data = result.as_dict()
    data["backend"] = backend
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    return 0 if result.reproduced and result.error is None else 1


def lineage(
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    simulate: bool = False,
) -> int:
    """Reconstruct fork provenance from Cluster/Events; print Mermaid or JSON."""
    ok, target = _choose_target(endpoint, simulate, "lineage")
    if not ok:
        return 2
    fake = target is None
    manager = None
    client = None
    backend: dict[str, object] = {
        "simulated": simulate, "build": "virtax-fake" if fake else "", "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import control

            manager = control()
            cluster = manager.__enter__()
            client = Client(cluster.endpoint, "test", timeout=600)
            boot = client.image.oci("docker.io/library/busybox:1.37")
            base = client.machine.create(boot.id, name="base", wait=True)
            client.machine.capture(base.id, name="checkpoint", wait=True)
            client.machine.fork(base.id, name="branch")
        else:
            client = Client(target, api_key, timeout=600)
            if _target_mismatch(client, "lineage", simulate):
                return 2
        backend = _backend(client, simulate, target)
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
    data["backend"] = backend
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
    max_probes: int | None = None,
    simulate: bool = False,
) -> int:
    """Delta-debug a failing step sequence; print a minimal failing subset."""
    with open(scenario, encoding="utf-8") as source:
        spec = json.load(source)
    if not isinstance(spec, dict) or "steps" not in spec or "check" not in spec:
        print("minimize  FAIL  scenario needs 'steps' and 'check'")
        return 2
    ok, target = _choose_target(endpoint, simulate, "minimize")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    boot_id: str | None = None
    base_id: str | None = None
    cleanup_error = ""
    backend: dict[str, object] = {
        "simulated": simulate, "build": "virtax-fake" if fake else "", "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        else:
            client = Client(target, api_key, timeout=600)
            if _target_mismatch(client, "minimize", simulate):
                return 2
        backend = _backend(client, simulate, target)
        boot = client.image.oci(spec.get("image", "docker.io/library/busybox:1.37"), timeout=600)
        boot_id = boot.id
        base = client.machine.create(boot.id, name="ddmin-base", wait=True, timeout=600)
        base_id = base.id
        limit = max_probes if max_probes is not None else spec.get("max_probes", 100)
        result = run_minimize(
            client, spec["steps"], spec["check"], from_=base.id, max_probes=int(limit)
        )
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"minimize  FAIL  {error}")
        return 1
    finally:
        if client is not None and base_id is not None:
            from contextlib import suppress

            from .bisect import _cleanup, _remove_disk_quietly

            machine_gone = _cleanup(client, base_id)
            if not machine_gone:
                cleanup_error = f"base machine {base_id} is still present"
            elif boot_id is not None:
                with suppress(VirtaxError):
                    _remove_disk_quietly(client, boot_id)
        if client is not None:
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    print(result.format())
    data = result.as_dict()
    data["backend"] = backend
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    if cleanup_error:
        print(f"cleanup  FAIL  {cleanup_error}")
        return 4
    return 0 if result.reproduced else 1


def schedules(
    scenario: str,
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    simulate: bool = False,
    max_forks: int | None = None,
    max_points: int | None = None,
    replay: str | None = None,
) -> int:
    """Model-check legal actor interleavings on forks; or replay one order."""
    from contextlib import suppress

    from .bisect import _cleanup, _remove_disk_quietly
    from .schedules import explore_schedules, replay_schedule

    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        print(f"schedules  FAIL  {error}")
        return 2
    if (
        not isinstance(spec, dict)
        or not isinstance(spec.get("actors"), dict)
        or "invariant" not in spec
    ):
        print("schedules  FAIL  scenario needs 'actors' and 'invariant'")
        return 2
    ok, target = _choose_target(endpoint, simulate, "schedules")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    boot_id: str | None = None
    base_id: str | None = None
    cleanup_error = ""
    backend: dict[str, object] = {
        "simulated": simulate,
        "build": "virtax-fake" if fake else "",
        "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        else:
            client = Client(target, api_key, timeout=600)
            if _target_mismatch(client, "schedules", simulate):
                return 2
        backend = _backend(client, simulate, target)
        boot = client.image.oci(
            spec.get("image", "docker.io/library/busybox:1.37"), timeout=600
        )
        boot_id = boot.id
        base = client.machine.create(
            boot.id, name="schedules-base", wait=True, timeout=600
        )
        base_id = base.id
        seed = spec.get("seed", {})
        if not isinstance(seed, dict):
            print("schedules  FAIL  seed must be an object of path -> text")
            return 2
        for path, text in seed.items():
            client.machine.fs.write(base.id, str(path), str(text))
        requires = spec.get("requires", [])
        limit_forks = int(max_forks if max_forks is not None else spec.get("max_forks", 32))
        limit_points = int(
            max_points if max_points is not None else spec.get("max_points", 0)
        )
        if replay is not None:
            order = [item.strip() for item in replay.split(",") if item.strip()]
            replayed = replay_schedule(
                client, spec["actors"], spec["invariant"], order,
                from_=base.id, requires=requires, timeout=600,
            )
            print(
                f"schedules replay  {replayed.status}  reproduced={replayed.reproduced}  "
                + " ".join(replayed.order)
            )
            if replayed.text:
                print("  " + replayed.text.splitlines()[0][:200])
            data = replayed.as_dict()
            data["backend"] = backend
            if json_path:
                with open(json_path, "w", encoding="utf-8") as output:
                    json.dump(data, output, indent=2)
                    output.write("\n")
            if not replayed.cleanup_ok:
                print("cleanup  FAIL  " + "; ".join(replayed.cleanup_errors))
                return 4
            return 1 if replayed.reproduced else (0 if replayed.status == "pass" else 3)
        report = explore_schedules(
            client, spec["actors"], spec["invariant"],
            from_=base.id, requires=requires,
            max_forks=limit_forks, max_points=limit_points, timeout=600,
        )
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"schedules  FAIL  {error}")
        return 2
    finally:
        if client is not None and base_id is not None:
            machine_gone = _cleanup(client, base_id)
            if not machine_gone:
                cleanup_error = f"base machine {base_id} is still present"
            elif boot_id is not None:
                with suppress(VirtaxError):
                    _remove_disk_quietly(client, boot_id)
        if client is not None:
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    print(report.format())
    data = report.as_dict()
    data["backend"] = backend
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    if cleanup_error or not report.cleanup_ok:
        print("cleanup  FAIL  " + (cleanup_error or "; ".join(report.cleanup_errors)))
        return 4
    if report.status == "violation":
        return 1
    if report.status == "all-pass":
        return 0
    return 3


def horizon(
    scenario: str,
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    simulate: bool = False,
) -> int:
    """Scan forward boundaries for old-reader compatibility after rollback."""
    from contextlib import suppress

    from .bisect import _cleanup, _remove_disk_quietly
    from .horizon import rollback_horizon

    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        print(f"horizon  FAIL  {error}")
        return 2
    if (
        not isinstance(spec, dict)
        or not isinstance(spec.get("steps"), list)
        or "new_reader" not in spec
        or "old_reader" not in spec
    ):
        print("horizon  FAIL  scenario needs 'steps', 'new_reader' and 'old_reader'")
        return 2
    ok, target = _choose_target(endpoint, simulate, "horizon")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    boot_id: str | None = None
    base_id: str | None = None
    cleanup_error = ""
    backend: dict[str, object] = {
        "simulated": simulate,
        "build": "virtax-fake" if fake else "",
        "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import StatefulGuest, control

            guest = StatefulGuest()
            manager = control(exec_handler=guest.handler)
            cluster = manager.__enter__()
            guest.bind(cluster)
            client = Client(cluster.endpoint, "test", timeout=600)
        else:
            client = Client(target, api_key, timeout=600)
            if _target_mismatch(client, "horizon", simulate):
                return 2
        backend = _backend(client, simulate, target)
        boot = client.image.oci(
            spec.get("image", "docker.io/library/busybox:1.37"), timeout=600
        )
        boot_id = boot.id
        base = client.machine.create(
            boot.id, name="horizon-base", wait=True, timeout=600
        )
        base_id = base.id
        seed = spec.get("seed", {})
        if not isinstance(seed, dict):
            print("horizon  FAIL  seed must be an object of path -> text")
            return 2
        for path, text in seed.items():
            client.machine.fs.write(base.id, str(path), str(text))
        report = rollback_horizon(
            client,
            spec["steps"],
            new_reader=spec["new_reader"],
            old_reader=spec["old_reader"],
            from_=base.id,
            downgrade=spec.get("downgrade", []),
            timeout=600,
        )
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"horizon  FAIL  {error}")
        return 2
    finally:
        if client is not None and base_id is not None:
            machine_gone = _cleanup(client, base_id)
            if not machine_gone:
                cleanup_error = f"base machine {base_id} is still present"
            elif boot_id is not None:
                with suppress(VirtaxError):
                    _remove_disk_quietly(client, boot_id)
        if client is not None:
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    print(report.format())
    data = report.as_dict()
    data["backend"] = backend
    if json_path:
        with open(json_path, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
    if cleanup_error or not report.cleanup_ok:
        print("cleanup  FAIL  " + (cleanup_error or "; ".join(report.cleanup_errors)))
        return 4
    if report.status == "safe":
        return 0
    if report.status in ("rollback-window", "rollback-failure"):
        return 1
    return 3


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
    split.add_argument("--simulate", action="store_true", help="run on the bundled fake control plane")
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
    hor = commands.add_parser(
        "horizon", help="scan forward boundaries for old-reader rollback compatibility"
    )
    hor.add_argument("scenario", help="JSON file with steps, new_reader, old_reader")
    hor.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    hor.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    hor.add_argument("--simulate", action="store_true", help="run on the bundled fake control plane")
    sched = commands.add_parser(
        "schedules", help="model-check legal actor interleavings on forks"
    )
    sched.add_argument("scenario", help="JSON file with actors, invariant and optional requires/seed")
    sched.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    sched.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    sched.add_argument("--max-forks", type=int, default=None, help="maximum schedules to execute")
    sched.add_argument("--max-points", type=int, default=None, help="cached prefix memory points")
    sched.add_argument("--replay", default=None, help="comma-separated step order to replay")
    sched.add_argument("--simulate", action="store_true", help="run on the bundled fake control plane")
    tree = commands.add_parser(
        "lineage", help="reconstruct fork provenance from Cluster/Events"
    )
    mini = commands.add_parser(
        "minimize", help="delta-debug a failing step sequence with ddmin"
    )
    mini.add_argument("scenario", help="JSON file with 'steps' and 'check'")
    mini.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    mini.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    mini.add_argument("--max-probes", type=int, default=None, help="probe budget including the two baselines")
    mini.add_argument("--simulate", action="store_true", help="run on the bundled fake control plane")
    tree.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    tree.add_argument("--json", dest="json_path", default=None, help="save the graph as JSON")
    tree.add_argument("--simulate", action="store_true", help="run on the bundled fake control plane")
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
            max_points=args.max_points, simulate=args.simulate,
        )
    if args.command == "state-fidelity":
        return state_fidelity_cmd(
            endpoint=args.api, json_path=args.json_path, paths=args.paths
        )
    if args.command == "horizon":
        return horizon(
            args.scenario, endpoint=args.api, json_path=args.json_path,
            simulate=args.simulate,
        )
    if args.command == "schedules":
        return schedules(
            args.scenario, endpoint=args.api, json_path=args.json_path,
            simulate=args.simulate, max_forks=args.max_forks,
            max_points=args.max_points, replay=args.replay,
        )
    if args.command == "lineage":
        return lineage(endpoint=args.api, json_path=args.json_path, simulate=args.simulate)
    if args.command == "minimize":
        return minimize(
            args.scenario, endpoint=args.api, json_path=args.json_path,
            max_probes=args.max_probes, simulate=args.simulate,
        )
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
        machine_id = ""
        machine_gone = True
        try:
            machine = client.machine.create(
                boot.id, args=["sleep", "3600"], wait=True, timeout=600
            )
            machine_id = machine.id
            try:
                report = measure(client, machine_id, paths, timeout=600)
            finally:
                machine_gone = _cleanup(client, machine_id)
        finally:
            if machine_gone:
                _remove_disk_quietly(client, boot.id)
            else:
                raise VirtaxError(
                    Failure(
                        "conflict",
                        "cleanup-failed",
                        "base machine is still present; boot disk retained",
                        {"machine": machine_id},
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
