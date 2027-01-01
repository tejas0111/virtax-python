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
import time
from collections.abc import Sequence
from contextlib import ExitStack, suppress
from dataclasses import asdict, dataclass
from pathlib import Path

from . import capacity, models
from ._version import __version__
from .benchmark import run as run_benchmark
from .bisect import BisectResult, _validate_options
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


def _choose_target(endpoint: str | None, simulate: bool, command: str) -> tuple[bool, str | None]:
    """Resolve one explicit target, or require --simulate for the fake."""
    # Only an explicit --api can direct --simulate to an existing fake.
    target = endpoint if simulate else endpoint or os.environ.get("VIRTAX_API") or None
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
    except Exception as error:
        print(f"{command}  FAIL  could not verify the target build: {error}")
        return True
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
    if json_path is not None and _write_json(json_path, report.to_dict()):
        return 2
    return 0 if report.ok else 1


def benchmark(
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    rounds: int = 3,
) -> int:
    """Measure fork steps on a real cluster; refuse timings from a fake."""
    if rounds < 1:
        print("benchmark  FAIL  --rounds must be at least 1")
        return 2
    try:
        client = Client(endpoint, api_key, timeout=600)
    except BadEndpoint as error:
        print(f"benchmark  FAIL  {error}")
        return 1
    try:
        try:
            result = run_benchmark(client, rounds=rounds)
        except VirtaxError as error:
            print(f"benchmark  FAIL  {error}")
            return 1
    finally:
        client.close()
    print(result.format())
    if json_path is not None and _write_json(json_path, asdict(result)):
        return 2
    return 0


def _valid_command(action: object) -> bool:
    if isinstance(action, str):
        return bool(action.strip())
    return isinstance(action, list) and bool(action) and all(isinstance(s, str) for s in action)


def _valid_commands(spec: object) -> bool:
    if not isinstance(spec, dict) or not _valid_command(spec.get("check")):
        return False
    steps = spec.get("steps")
    return isinstance(steps, list) and bool(steps) and all(map(_valid_command, steps))


def bisect(
    scenario: str,
    endpoint: str | None = None,
    api_key: str | None = None,
    *,
    json_path: str | None = None,
    strategy: str | None = None,
    allow_in_place: bool = False,
    segment_size: int | None = None,
    max_points: int | None = None,
    simulate: bool = False,
) -> int:
    """Find the first bad step of a JSON scenario on a cluster or the fake."""
    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, ValueError) as error:
        print(f"bisect  FAIL  {error}")
        return 2
    if not _valid_commands(spec):
        print("bisect  FAIL  scenario needs 'steps' and 'check'")
        return 2
    expected = spec.get("expected_first_bad")
    # Step zero represents a failure in the initial state.
    if "expected_first_bad" in spec and (type(expected) is not int or expected < 0):
        print("bisect  FAIL  expected_first_bad must be a non-negative integer")
        return 2
    scenario_in_place = spec.get("allow_in_place", False)
    if not isinstance(scenario_in_place, bool):
        print("bisect  FAIL  allow_in_place must be a boolean")
        return 2
    image = spec.get("image", "docker.io/library/busybox:1.37")
    name = spec.get("name", "bisect")
    chosen_strategy = strategy if strategy is not None else spec.get("strategy", "auto")
    chosen_segment_size = segment_size if segment_size is not None else spec.get("segment_size")
    chosen_max_points = max_points if max_points is not None else spec.get("max_points")
    try:
        # Validate the effective options before choosing a backend or allocating
        # resources. Command-line overrides intentionally win over JSON values.
        if image is None:
            raise ValueError("image must be a non-empty string")
        _validate_options(image, name, chosen_strategy, chosen_segment_size, chosen_max_points)
    except ValueError as error:
        print(f"bisect  FAIL  {error}")
        return 2
    ok, target = _choose_target(endpoint, simulate, "bisect")
    if not ok:
        return 2
    fake = target is None
    client = None
    manager = None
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
            if _target_mismatch(client, "bisect", simulate):
                client.close()
                return 2
        backend = _backend(client, simulate, target)
        try:
            result = run_bisect(
                client,
                spec["steps"],
                spec["check"],
                image=image,
                name=name,
                timeout=600.0,
                strategy=chosen_strategy,
                allow_in_place=allow_in_place or scenario_in_place,
                segment_size=chosen_segment_size,
                max_points=chosen_max_points,
            )
        except RuntimeError as error:
            # A failed step can abort the forward pass before any culprit is found.
            result = BisectResult(
                first_bad=None,
                reproduced=False,
                steps=len(spec["steps"]),
                error=str(error),
                strategy="unknown",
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
    success = result.reproduced and result.error is None
    if expected is not None:
        met = result.reproduced and result.first_bad == expected
        data["expected_first_bad"] = expected
        data["expectation_met"] = met
        if not met:
            print(f"bisect  FAIL  expected first bad step {expected}, got {result.first_bad}")
            success = False
    if json_path is not None and _write_json(json_path, data):
        return 2
    return 0 if success else 1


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
        "simulated": simulate,
        "build": "virtax-fake" if fake else "",
        "endpoint": target or "fake",
    }
    try:
        if fake:
            from .testing import control

            manager = control()
            cluster = manager.__enter__()
            client = Client(cluster.endpoint, "test", timeout=600)
            # This disposable Control owns the entire example graph.
            boot = _create_boot_disk(client, "docker.io/library/busybox:1.37", 600, owned=_Owned())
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
    if json_path is not None and _write_json(json_path, data):
        return 2
    return 0


@dataclass
class _Owned:
    boot_id: str | None = None
    machine_id: str | None = None


def _create_boot_disk(client: Client, image: str, timeout: float, *, owned: _Owned) -> models.Disk:
    disk = client.disk.from_image(image)
    owned.boot_id = disk.id
    return client.disk.ready(disk.id, timeout=timeout, strict=True)


def _create_running(
    client: Client,
    boot_id: str,
    name: str | None,
    timeout: float = 600,
    *,
    owned: _Owned,
    args: Sequence[str] | None = None,
) -> models.Machine:
    """Record machine ownership before startup can fail."""
    machine = client.machine.create(
        boot_id,
        name=name,
        args=["sleep", "3600"] if args is None else args,
        wait=False,
        timeout=timeout,
    )
    owned.machine_id = machine.id
    return client.machine.until(machine.id, "running", timeout=timeout)


def _cleanup_owned(client: Client, machine_id: str | None, boot_id: str | None) -> str:
    """Remove owned resources, retaining the boot disk if its machine survives."""
    from .bisect import _remove_disk_quietly

    if machine_id is not None:
        with suppress(OSError, VirtaxError):
            client.machine.stop(machine_id)
        with suppress(OSError, VirtaxError):
            client.machine.until(machine_id, "stopped", timeout=60)
        try:
            client.machine.remove(machine_id, disks="none")
        except VirtaxError as error:
            if error.class_ != "missing" and error.code != "no-such-machine":
                return f"machine {machine_id} is still present"
        except OSError:
            return f"machine {machine_id} is still present"
    if boot_id is not None:
        try:
            _remove_disk_quietly(client, boot_id)
        except (OSError, VirtaxError) as error:
            return f"disk {boot_id} could not be removed: {error}"
    return ""


def _write_json(path: str, data: object) -> str | None:
    try:
        Path(path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    except OSError as error:
        message = f"FAIL could not write JSON to {path}: {error}"
        print(message)
        return message
    return None


def _finish_result(result, backend, json_path: str | None, cleanup_error: str) -> int:
    """Return an overriding failure code, or zero to use the command's verdict."""
    write_error = None
    if result is not None and json_path is not None:
        data = result.as_dict()
        data["backend"] = backend
        if cleanup_error:
            data["cleanup_ok"] = False
            data.setdefault("cleanup_errors", []).append(cleanup_error)
        write_error = _write_json(json_path, data)
    if cleanup_error:
        print(f"cleanup  FAIL  {cleanup_error}")
    if cleanup_error or not getattr(result, "cleanup_ok", True):
        return 4
    return 2 if write_error or result is None else 0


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
    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, ValueError) as error:
        print(f"minimize  FAIL  {error}")
        return 2
    if not _valid_commands(spec):
        print("minimize  FAIL  scenario needs 'steps' and 'check'")
        return 2
    limit = max_probes if max_probes is not None else spec.get("max_probes", 100)
    if not isinstance(limit, int) or limit < 2:
        print("minimize  FAIL  max_probes must be an integer >= 2")
        return 2
    result = None
    ok, target = _choose_target(endpoint, simulate, "minimize")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    owned = _Owned()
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
            if _target_mismatch(client, "minimize", simulate):
                return 2
        backend = _backend(client, simulate, target)
        boot = _create_boot_disk(
            client, spec.get("image", "docker.io/library/busybox:1.37"), 600, owned=owned
        )
        base = _create_running(client, boot.id, "ddmin-base", owned=owned)
        result = run_minimize(client, spec["steps"], spec["check"], from_=base.id, max_probes=limit)
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"minimize  FAIL  {error}")
    finally:
        if client is not None:
            cleanup_error = _cleanup_owned(client, owned.machine_id, owned.boot_id)
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    if result is not None:
        print(result.format())
    failure = _finish_result(result, backend, json_path, cleanup_error)
    if failure or result is None:
        return failure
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
    from .schedules import (
        ReplayResult,
        ScheduleReport,
        explore_schedules,
        replay_schedule,
        validate_schedule_limits,
        validate_schedule_spec,
    )

    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, ValueError) as error:
        print(f"schedules  FAIL  {error}")
        return 2
    if (
        not isinstance(spec, dict)
        or not isinstance(spec.get("actors"), dict)
        or "invariant" not in spec
    ):
        print("schedules  FAIL  scenario needs 'actors' and 'invariant'")
        return 2
    seed = spec.get("seed", {})
    requires = spec.get("requires", [])
    limit_forks = max_forks if max_forks is not None else spec.get("max_forks", 32)
    limit_points = max_points if max_points is not None else spec.get("max_points", 0)
    order = [item.strip() for item in replay.split(",")] if replay is not None else None
    try:
        if not isinstance(seed, dict):
            raise ValueError("seed must be an object of path -> text")
        validate_schedule_limits(limit_forks, limit_points)
        validate_schedule_spec(spec["actors"], spec["invariant"], requires, order=order)
    except ValueError as error:
        print(f"schedules  FAIL  {error}")
        return 2
    report: ReplayResult | ScheduleReport | None = None
    ok, target = _choose_target(endpoint, simulate, "schedules")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    owned = _Owned()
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
        boot = _create_boot_disk(
            client, spec.get("image", "docker.io/library/busybox:1.37"), 600, owned=owned
        )
        base = _create_running(client, boot.id, "schedules-base", owned=owned)
        for path, text in seed.items():
            client.machine.fs.write(base.id, str(path), str(text))
        if order is not None:
            report = replay_schedule(
                client,
                spec["actors"],
                spec["invariant"],
                order,
                from_=base.id,
                requires=requires,
                timeout=600,
            )
        else:
            report = explore_schedules(
                client,
                spec["actors"],
                spec["invariant"],
                from_=base.id,
                requires=requires,
                max_forks=limit_forks,
                max_points=limit_points,
                timeout=600,
            )
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"schedules  FAIL  {error}")
    finally:
        if client is not None:
            cleanup_error = _cleanup_owned(client, owned.machine_id, owned.boot_id)
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    if isinstance(report, ReplayResult):
        print(
            f"schedules replay  {report.status}  reproduced={report.reproduced}  "
            + " ".join(report.order)
        )
        if report.text:
            print("  " + report.text.splitlines()[0][:200])
        if not report.cleanup_ok:
            print("cleanup  FAIL  " + "; ".join(report.cleanup_errors))
    elif report is not None:
        print(report.format())
    failure = _finish_result(report, backend, json_path, cleanup_error)
    if failure or report is None:
        return failure
    if isinstance(report, ReplayResult):
        return 1 if report.reproduced else (0 if report.status == "pass" else 3)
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
    from .horizon import rollback_horizon, validate_horizon_spec

    try:
        with open(scenario, encoding="utf-8") as source:
            spec = json.load(source)
    except (OSError, ValueError) as error:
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
    seed = spec.get("seed", {})
    downgrade = spec.get("downgrade", [])
    try:
        if not isinstance(seed, dict):
            raise ValueError("seed must be an object of path -> text")
        validate_horizon_spec(spec["steps"], spec["new_reader"], spec["old_reader"], downgrade)
    except ValueError as error:
        print(f"horizon  FAIL  {error}")
        return 2
    report = None
    ok, target = _choose_target(endpoint, simulate, "horizon")
    if not ok:
        return 2
    fake = target is None
    manager = None
    guest = None
    client = None
    owned = _Owned()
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
        boot = _create_boot_disk(
            client, spec.get("image", "docker.io/library/busybox:1.37"), 600, owned=owned
        )
        base = _create_running(client, boot.id, "horizon-base", owned=owned)
        for path, text in seed.items():
            client.machine.fs.write(base.id, str(path), str(text))
        report = rollback_horizon(
            client,
            spec["steps"],
            new_reader=spec["new_reader"],
            old_reader=spec["old_reader"],
            from_=base.id,
            downgrade=downgrade,
            timeout=600,
        )
    except (OSError, ValueError, json.JSONDecodeError, VirtaxError, BadEndpoint) as error:
        print(f"horizon  FAIL  {error}")
    finally:
        if client is not None:
            cleanup_error = _cleanup_owned(client, owned.machine_id, owned.boot_id)
            client.close()
        if manager is not None:
            manager.__exit__(None, None, None)
    if report is not None:
        print(report.format())
    failure = _finish_result(report, backend, json_path, cleanup_error)
    if failure or report is None:
        return failure
    if report.status == "safe":
        return 0
    if report.status in ("rollback-window", "rollback-failure"):
        return 1
    return 3


def guest_hooks_cmd(args: argparse.Namespace) -> int:
    from contextlib import ExitStack

    from .hooks import register_simulated_service, verify_guest_hooks

    ok, target = _choose_target(args.api, args.simulate, "guest-hooks")
    if not ok:
        return 2
    try:
        with ExitStack() as stack:
            if target is None:
                from .testing import Control, StatefulGuest

                guest = StatefulGuest()
                cluster = stack.enter_context(Control(exec_handler=guest.handler))
                guest.bind(cluster)
                register_simulated_service(cluster)
                client = stack.enter_context(Client(cluster.endpoint, "test", timeout=600))
            else:
                client = stack.enter_context(Client(target, timeout=600))
                if _target_mismatch(client, "guest-hooks", args.simulate):
                    return 2
            backend = _backend(client, args.simulate, target)
            report = verify_guest_hooks(client, image=args.image, paths=args.paths, timeout=600)
        print(report.format())
        failure = _finish_result(report, backend, args.json_path, "")
    except ValueError as error:
        print(f"guest-hooks  FAIL  {error}")
        return 2
    except (VirtaxError, OSError) as error:
        print(f"guest-hooks  FAIL  {error}")
        return 1
    if failure:
        return failure
    if report.status == "unavailable":
        return 0 if args.optional else 3
    return 0 if report.status == "verified" else 1


def fleet_cut_cmd(args: argparse.Namespace) -> int:
    from .fleet import _demo_journal, fleet_cut, recover_fleet_cut, validate_options
    from .guest_service import validate_participants

    if not args.simulate and args.recover is None and not args.machines:
        print(
            "fleet-cut  FAIL  supply --machines with --api or VIRTAX_API for a live cut, "
            "or use --simulate for the fenced demo"
        )
        return 2
    ok, target = _choose_target(args.api, args.simulate, "fleet-cut")
    if not ok:
        return 2
    try:
        service = "virtax-flow" if args.service is None else args.service
        validate_options(service, args.timeout)
        if args.recover is not None and (
            args.journal is not None or args.machines is not None or args.simulate
        ):
            raise ValueError("--recover excludes --journal, --machines and --simulate")
        if args.cleanup_points and args.recover is None:
            raise ValueError("--cleanup-points requires --recover")
        if args.checkpoint_only and args.simulate:
            raise ValueError(
                "--checkpoint-only cannot be combined with --simulate; "
                "omit --checkpoint-only to run the fenced demo"
            )
        if args.checkpoint_only and args.recover is not None:
            raise ValueError("--checkpoint-only is for a new live cut only")
        journal = args.recover if args.recover is not None else args.journal
        if (
            journal is not None
            and args.json_path is not None
            and (Path(journal).resolve() == Path(args.json_path).resolve())
        ):
            raise ValueError("journal and JSON report must use different paths")
        if args.simulate:
            from .testing.fleet_demo import run_demo

            if args.api is not None or args.machines is not None:
                raise ValueError("--simulate creates its own target and machines")
            token = _demo_journal.set(args.journal)
            try:
                report, torn, frozen, live = run_demo(service=service, timeout=args.timeout)
            finally:
                _demo_journal.reset(token)
            backend = {"simulated": True, "build": "virtax-fake", "endpoint": "fake"}
            print(f"independent captures: {torn}; fleet cut: {frozen}; resumed: {live}")
        else:
            if args.machines:
                machines = validate_participants([mid.strip() for mid in args.machines.split(",")])
            with Client(target, timeout=args.timeout) as client:
                if _target_mismatch(client, "fleet-cut", False):
                    return 2
                backend = _backend(client, False, target)
                if args.recover is not None:
                    recovery = recover_fleet_cut(
                        client,
                        args.recover,
                        service=args.service,
                        timeout=args.timeout,
                        cleanup_points=args.cleanup_points,
                    )
                    print(recovery.format())
                    failure = _finish_result(recovery, backend, args.json_path, "")
                    return failure or (0 if recovery.status == "recovered" else 1)
                report = fleet_cut(
                    client, machines, service=service, timeout=args.timeout, journal=args.journal,
                    require_quiesce_commands=not args.checkpoint_only,
                )
        print(report.format())
        failure = _finish_result(report, backend, args.json_path, "")
        return failure or (0 if report.status == "consistent" else 1)
    except (ValueError, OSError) as error:
        print(f"fleet-cut  FAIL  {error}")
        return 2
    except VirtaxError as error:
        print(f"fleet-cut  FAIL  {error}")
        return 1


def certify_cmd(args: argparse.Namespace) -> int:
    """Run ``python -m virtax-flow certify``."""
    try:
        with ExitStack() as stack:
            point_ids = args.points
            fake = args.simulate

            if fake:
                from virtax_flow.testing import Control

                cluster = stack.enter_context(Control())
                client = stack.enter_context(Client(cluster.endpoint, "test"))
                mid = client.machine.create(
                    client.image.oci("alpine").id, args=["sleep", "3600"]
                ).id
                captured = client.machine.capture(mid, wait=True)
                point_id = captured.id
                point_ids = [point_id]
            else:
                target = args.api or os.environ.get("VIRTAX_API")
                if not target:
                    print(
                        "certify  FAIL  no target: give --api or set VIRTAX_API "
                        "(or pass --simulate to run on the fake control plane)"
                    )
                    return 2
                client = stack.enter_context(Client(target))

            from .certify import certify_points

            result = certify_points(
                client,
                point_ids=point_ids,
                service=args.service,
                timeout=args.timeout,
                fresh_write=not args.no_fresh_write,
            )
            print(f"Certify result for cut {result.cut_id}:")
            any_fail = False
            for v in result.verdicts:
                status = "PASS" if v.pass_ else "FAIL"
                reasons_str = ", ".join(v.reasons) if v.reasons else "—"
                digests_str = json.dumps(v.digests) if v.digests else "—"
                print(
                    f"  [{status}] {v.candidate_id}: {reasons_str}",
                    f"digests: {digests_str}",
                )
                if not v.pass_:
                    any_fail = True
            if any_fail:
                print("Some candidates failed certification.")
            else:
                print("All candidates certified.")
            if not result.cleanup_ok:
                print("Warning: cleanup encountered issues.")
            # Exit nonzero if any candidate failed or cleanup did not succeed
            failure = 1 if (any_fail or not result.cleanup_ok) else 0
            return failure
    except (ValueError, OSError) as error:
        print(f"certify  FAIL  {error}")
        return 2
    except Exception as error:
        print(f"certify  FAIL  {error}")
        return 1


def _simulate_diagnostic(args: argparse.Namespace) -> int:
    """Run diagnostics on an explicitly selected fake, ignoring ambient API."""
    from .testing import Control

    try:
        with ExitStack() as stack:
            endpoint = args.api
            if endpoint is None:
                endpoint = stack.enter_context(Control()).endpoint
            client = stack.enter_context(Client(endpoint, "test"))
            if _target_mismatch(client, args.command, True):
                return 2
            if args.command == "doctor":
                return doctor(endpoint=endpoint, api_key="test", timeout=args.timeout)
            return conformance(endpoint=endpoint, api_key="test", json_path=args.json_path)
    except (BadEndpoint, VirtaxError, OSError) as error:
        print(f"{args.command}  FAIL  {error}")
        return 1


def main(argv: list[str] | None = None) -> int:
    from .hooks import DEFAULT_IMAGE

    parser = argparse.ArgumentParser(
        prog="python -m virtax_flow",
        description="Check, bisect and trace point workflows for virtax.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("version", help="print the SDK version")
    fleet = commands.add_parser("fleet-cut", help="coordinate checkpoints; verify the workload separately")
    fleet.add_argument(
        "--checkpoint-only", action="store_true",
        help="permit live capture without positive quiesce command counts; barriers still run",
    )
    fleet.add_argument("--machines", help="comma-separated machine ids in fence order")
    fleet.add_argument("--simulate", action="store_true")
    fleet.add_argument(
        "--recover", metavar="JOURNAL", help="release this cut on the original cluster"
    )
    fleet.add_argument("--journal", metavar="PATH", help="durably record cut progress")
    fleet.add_argument(
        "--cleanup-points", action="store_true", help="remove recorded points during recovery"
    )
    fleet.add_argument("--api")
    fleet.add_argument("--service", help="guest service (default: journal service or virtax-flow)")
    fleet.add_argument("--timeout", type=float, default=60.0, help="seconds per RPC")
    fleet.add_argument("--json", dest="json_path")

    certify = commands.add_parser("certify", help="certify candidate restore points")
    certify.add_argument(
        "points",
        nargs="+",
        help="Point IDs to certify",
    )
    certify.add_argument(
        "--api",
        default=None,
        help="API address (or VIRTAX_API env var)",
    )
    certify.add_argument(
        "--simulate",
        action="store_true",
        help="Run on the bundled fake control plane",
    )
    certify.add_argument(
        "--service",
        default="virtax-flow",
        help="Guest service name (default: virtax-flow)",
    )
    certify.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="RPC timeout in seconds (default: 30.0)",
    )
    certify.add_argument(
        "--no-fresh-write",
        action="store_true",
        help="Skip fresh-write verification step",
    )
    gate = commands.add_parser("capacity-gate", help="check fork capacity without mutations")
    gate.add_argument(
        "manifest",
        nargs="?",
        help="capacity manifest JSON file (omit with --forks to discover ready points)",
    )
    gate.add_argument(
        "--forks",
        type=int,
        default=None,
        help="forks per discovered point (required when manifest is omitted)",
    )
    gate.add_argument(
        "--points",
        action="append",
        default=None,
        help="comma-separated or repeated point ids to include in discovery",
    )
    gate.add_argument(
        "--safety-margin-bytes",
        type=int,
        default=None,
        help="bytes kept free per worker in a discovered manifest (default 0)",
    )
    gate.add_argument(
        "--write-manifest",
        metavar="PATH",
        help="save the discovered manifest JSON for reproducibility",
    )
    gate.add_argument(
        "--apply-warm-copies",
        action="store_true",
        help="pin points to advice warm_copy_targets, wait for copies, then re-evaluate",
    )
    gate.add_argument(
        "--api", default=os.environ.get("VIRTAX_API"), help="API address or VIRTAX_API"
    )
    gate.add_argument("--timeout", type=float, default=5.0, help="seconds per call")
    check = commands.add_parser("doctor", help="check the API, the build and the leader")
    check.add_argument("--simulate", action="store_true", help="use the fake control plane")
    check.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    check.add_argument("--timeout", type=float, default=3.0, help="seconds per call")
    conform = commands.add_parser(
        "conformance", help="run every semantic check (fake or real cluster)"
    )
    conform.add_argument("--simulate", action="store_true", help="use the fake control plane")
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
        "--simulate", action="store_true", help="run on the bundled fake control plane"
    )
    split.add_argument(
        "--strategy",
        choices=["auto", "linear", "segmented", "checkpointed"],
        default=None,
        help="cost-based strategy selection (default: auto or scenario strategy)",
    )
    split.add_argument(
        "--allow-in-place",
        action="store_true",
        help="let auto consider linear search when checks are safe to run in place",
    )
    split.add_argument("--segment-size", type=int, default=None, help="segment stride")
    split.add_argument(
        "--max-points",
        type=int,
        default=None,
        help="cap live frozen memory points / point disks (storage budget)",
    )
    state_cmd = commands.add_parser(
        "state-fidelity", help="measure real guest state preserved across a memory point and fork"
    )
    state_cmd.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    state_cmd.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    state_cmd.add_argument("--paths", nargs="*", default=[], help="files to hash inside the guest")
    state_cmd.add_argument(
        "--workload",
        choices=("sleep", "server"),
        default="sleep",
        help="sleep guest (default) or a listening Python server plus a seeded state file",
    )
    hooks = commands.add_parser("guest-hooks", help="verify guest lifecycle hooks and fork state")
    hooks.add_argument("--api", help="the API address (or VIRTAX_API)")
    hooks.add_argument("--json", dest="json_path", help="save the report as JSON")
    hooks.add_argument("--simulate", action="store_true", help="use the fake control plane")
    hooks.add_argument("--optional", action="store_true", help="allow an unavailable service")
    hooks.add_argument("--image", default=DEFAULT_IMAGE, help="boot disk OCI image")
    hooks.add_argument(
        "--paths", nargs="*", default=[], help="guest files to hash; first is seeded"
    )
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
    hor.add_argument(
        "--simulate", action="store_true", help="run on the bundled fake control plane"
    )
    sched = commands.add_parser("schedules", help="model-check legal actor interleavings on forks")
    sched.add_argument(
        "scenario", help="JSON file with actors, invariant and optional requires/seed"
    )
    sched.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    sched.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    sched.add_argument("--max-forks", type=int, default=None, help="maximum schedules to execute")
    sched.add_argument("--max-points", type=int, default=None, help="cached prefix memory points")
    sched.add_argument("--replay", default=None, help="comma-separated step order to replay")
    sched.add_argument(
        "--simulate", action="store_true", help="run on the bundled fake control plane"
    )
    tree = commands.add_parser("lineage", help="reconstruct fork provenance from Cluster/Events")
    mini = commands.add_parser("minimize", help="delta-debug a failing step sequence with ddmin")
    mini.add_argument("scenario", help="JSON file with 'steps' and 'check'")
    mini.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    mini.add_argument("--json", dest="json_path", default=None, help="save the report as JSON")
    mini.add_argument(
        "--max-probes", type=int, default=None, help="probe budget including the two baselines"
    )
    mini.add_argument(
        "--simulate", action="store_true", help="run on the bundled fake control plane"
    )
    tree.add_argument("--api", default=None, help="the API address (or VIRTAX_API)")
    tree.add_argument("--json", dest="json_path", default=None, help="save the graph as JSON")
    tree.add_argument(
        "--simulate", action="store_true", help="run on the bundled fake control plane"
    )
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        if argv[:1] != ["capacity-gate"] or error.code != 2:
            raise
        sys.stdout.write(capacity.canonical_json(capacity.invalid_report()))
        return 2

    if args.command == "fleet-cut":
        return fleet_cut_cmd(args)
    if args.command == "capacity-gate":
        try:
            if not args.api or not args.api.strip():
                raise capacity.ManifestError("invalid_endpoint")
            if args.manifest:
                if (
                    args.forks is not None
                    or args.points
                    or args.write_manifest
                    or args.apply_warm_copies
                    or args.safety_margin_bytes is not None
                ):
                    raise capacity.ManifestError("invalid_invocation")
                code, report = capacity.capacity_gate(
                    args.manifest, endpoint=args.api, timeout=args.timeout
                )
            else:
                if args.forks is None:
                    raise capacity.ManifestError("missing_forks")
                names: list[str] = []
                for item in args.points or []:
                    names.extend(name for name in item.split(",") if name)
                code, report = capacity.capacity_gate_auto(
                    args.api,
                    forks=args.forks,
                    points=names or None,
                    safety_margin_bytes=(
                        0 if args.safety_margin_bytes is None else args.safety_margin_bytes
                    ),
                    timeout=args.timeout,
                    manifest_out=args.write_manifest,
                    apply_copies=args.apply_warm_copies,
                )
        except capacity.ManifestError as exc:
            code, report = 2, capacity.invalid_report(str(exc))
        except (OSError, ValueError):
            code, report = 2, capacity.invalid_report()
        sys.stdout.write(capacity.canonical_json(report))
        return code
    if args.command == "version":
        print(__version__)
        return 0
    if args.command in ("doctor", "conformance") and args.simulate:
        return _simulate_diagnostic(args)
    if args.command == "doctor":
        return doctor(endpoint=args.api, timeout=args.timeout)
    if args.command == "conformance":
        return conformance(endpoint=args.api, json_path=args.json_path)
    if args.command == "benchmark":
        return benchmark(endpoint=args.api, rounds=args.rounds, json_path=args.json_path)
    if args.command == "bisect":
        return bisect(
            args.scenario,
            endpoint=args.api,
            json_path=args.json_path,
            strategy=args.strategy,
            segment_size=args.segment_size,
            allow_in_place=args.allow_in_place,
            max_points=args.max_points,
            simulate=args.simulate,
        )
    if args.command == "state-fidelity":
        try:
            return state_fidelity_cmd(
                endpoint=args.api,
                json_path=args.json_path,
                paths=args.paths,
                workload=args.workload,
            )
        except (BadEndpoint, OSError, VirtaxError) as error:
            print(f"state-fidelity  FAIL  {error}")
            return 4 if isinstance(error, VirtaxError) and error.code == "cleanup-failed" else 2
    if args.command == "horizon":
        return horizon(
            args.scenario,
            endpoint=args.api,
            json_path=args.json_path,
            simulate=args.simulate,
        )
    if args.command == "schedules":
        return schedules(
            args.scenario,
            endpoint=args.api,
            json_path=args.json_path,
            simulate=args.simulate,
            max_forks=args.max_forks,
            max_points=args.max_points,
            replay=args.replay,
        )
    if args.command == "lineage":
        return lineage(endpoint=args.api, json_path=args.json_path, simulate=args.simulate)
    if args.command == "certify":
        return certify_cmd(args)
    if args.command == "minimize":
        return minimize(
            args.scenario,
            endpoint=args.api,
            json_path=args.json_path,
            max_probes=args.max_probes,
            simulate=args.simulate,
        )
    if args.command == "guest-hooks":
        return guest_hooks_cmd(args)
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
        try:
            data = json.loads(config) if config else {}
            if not isinstance(data, dict):
                raise ValueError("config must be a JSON object")
            if paths:
                data["paths"] = [str(path) for path in paths]
            core.configure(json.dumps(data), os.environ.get("VIRTAX_MACHINE", ""), 0)
        except (json.JSONDecodeError, ValueError) as error:
            print(f"guest-service: invalid configuration: {error}", file=sys.stderr)
            return 2
    target = socket_path or "/run/virtax/services/virtax-flow.sock"
    print(f"virtax-flow guest service listening on {target}", flush=True)
    return serve_forever(target, core)


_FIDELITY_SERVER = "/tmp/virtax_fidelity_server.py"
_FIDELITY_STATE = "/var/lib/virtax-flow-fidelity/state"
_FIDELITY_PORT = 18123
_FIDELITY_READY = "/run/virtax-fidelity.ready"
_FIDELITY_SOURCE = f"""import os, socket, time
from pathlib import Path
state = Path({_FIDELITY_STATE!r})
state.parent.mkdir(parents=True, exist_ok=True)
if not state.exists():
    state.write_text("virtax-flow state fidelity\\n", encoding="utf-8")
sock = socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("0.0.0.0", {_FIDELITY_PORT}))
sock.listen()
Path({_FIDELITY_READY!r}).write_text(str(os.getpid()), encoding="utf-8")
while True:
    time.sleep(60)
"""


def _start_fidelity_server(client: Client, machine_id: str, timeout: float):
    """Start a stable listening server and state file; keep the stream alive."""
    from .errors import VirtaxError

    client.machine.fs.write(machine_id, _FIDELITY_SERVER, _FIDELITY_SOURCE)
    process = client.machine.spawn(machine_id, ["python3", _FIDELITY_SERVER], keep=True)
    deadline = time.monotonic() + min(timeout, 60.0)
    while time.monotonic() < deadline:
        try:
            client.machine.fs.read_text(machine_id, _FIDELITY_READY)
            return process
        except (VirtaxError, FileNotFoundError):
            time.sleep(0.05)
    with suppress(Exception):
        process.cancel()
    raise VirtaxError(
        Failure("timed-out", "fidelity-workload", "fidelity server did not create its ready file")
    )


def state_fidelity_cmd(
    endpoint: str | None = None,
    *,
    paths: Sequence[str] = (),
    json_path: str | None = None,
    workload: str = "sleep",
) -> int:
    """Measure real /proc processes, sockets, memory and file hashes across a fork."""
    from .state import state_fidelity as measure

    api = endpoint or os.environ.get("VIRTAX_API")
    if not api:
        print("state-fidelity  FAIL  give --api or set VIRTAX_API")
        return 1
    api_key = os.environ.get("VIRTAX_API_KEY", "")
    if workload not in ("sleep", "server"):
        print(f"state-fidelity  FAIL  unknown workload {workload!r}")
        return 2
    if workload == "server":
        measure_paths = list(paths)
        if _FIDELITY_STATE not in measure_paths:
            measure_paths.insert(0, _FIDELITY_STATE)
    else:
        measure_paths = list(paths)
    owned = _Owned()
    process = None
    with Client(api, api_key, timeout=600) as client:
        build = client.cluster.version().build
        report = None
        try:
            boot = _create_boot_disk(client, "python:3.13-slim", 600, owned=owned)
            machine = _create_running(client, boot.id, None, owned=owned, args=["sleep", "3600"])
            if workload == "server":
                process = _start_fidelity_server(client, machine.id, 600)
            report = measure(client, machine.id, measure_paths, timeout=600)
        except VirtaxError as exc:
            if exc.code != "cleanup-failed" or not exc.failure.fields.get("report"):
                raise
            report = exc.failure.fields["report"]
            report["cleanup_errors"] = [exc.failure.message]
        finally:
            if process is not None:
                with suppress(Exception):
                    process.cancel()
            error = _cleanup_owned(client, owned.machine_id, owned.boot_id)
            if error and report is None:
                raise VirtaxError(Failure("conflict", "cleanup-failed", error))
    report["backend"] = {"simulated": build == "virtax-fake", "build": build}
    cleanup_errors = report.setdefault("cleanup_errors", [])
    if error:
        cleanup_errors.append(error)
    report["cleanup_ok"] = not cleanup_errors
    diff = report["diff"]
    print(
        f"state-fidelity  {'IDENTICAL' if diff['identical'] else 'DIFF'}  "
        f"processes={len(report['after']['processes'])} "
        f"sockets={len(report['after']['sockets'])} "
        f"rss_delta={diff['memory_delta_kb']}kB "
        f"files_changed={len(diff['files_changed'])} "
        f"hostname_changed={diff['hostnames_differ']} "
        f"boot_id_changed={diff['boot_ids_differ']} pid_changes={len(diff['pid_changes'])}"
    )
    write_error = _write_json(json_path, report) if json_path is not None else None
    if cleanup_errors:
        raise VirtaxError(Failure("conflict", "cleanup-failed", "; ".join(cleanup_errors)))
    if write_error:
        return 2
    return 0 if diff["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
