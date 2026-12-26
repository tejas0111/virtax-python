"""SIGKILL a real Fleet Cut coordinator and reconcile its journal twice."""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from pathlib import Path
from uuid import uuid4

import virtax_flow
from virtax_flow import fleet
from virtax_flow.errors import ConflictError, MissingError
from virtax_flow.fleet_live import (
    _CONFIG,
    _EPOCH,
    _FENCE,
    _PID,
    _configured,
    _hooks,
    _remove_disk_quietly,
    _remove_machine,
    _start_writer,
    _wait_epoch,
    fence_commands,
)

SERVICE = "virtax-flow"
DRILLS = {
    "preparing": "after first Quiesce acknowledgement",
    "capturing": "after first point journaled",
    "resuming": "after first Resume acknowledgement with all points ready",
}


def checkpoint(data, phase):
    field = {"preparing": "prepared", "capturing": "points", "resuming": "resumed"}[phase]
    return data["phase"] == phase and data["pending"] is None and len(data[field]) == 1


def writer_ok(guest, pid):
    return (
        guest["cut"] is None
        and guest["quiesced"] is False
        and guest["pid"] == pid
        and guest["epoch"] > guest["before"] >= (guest["fence"] or 2)
    )


def passed(drills, errors, cleanup):
    return (
        not errors
        and not cleanup
        and [d["name"] for d in drills] == list(DRILLS)
        and all(d["status"] == "recovered" and d["cleanup_ok"] for d in drills)
    )


@contextmanager
def _patch_write():
    """Context manager that temporarily patches fleet._write and restores it after."""
    original = fleet._write
    try:
        yield original
    finally:
        fleet._write = original


def coordinator(client, phase, path, machines, timeout):
    # Only the child instruments the journal, after the real write and directory fsync.
    with _patch_write() as write:

        def crash_after_write(path, data, stage, **changes):
            write(path, data, stage, **changes)
            if checkpoint(data, phase):
                os.kill(os.getpid(), signal.SIGKILL)

        fleet._write = crash_after_write
        report = fleet.fleet_cut(client, machines, journal=path, timeout=timeout)
        raise RuntimeError(f"checkpoint missed: {report.format()}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def absent(api, resource):
    try:
        api.get(resource)
    except MissingError:
        return True
    return False


def remove_point(client, mid, pid):
    for attempt in range(2):
        try:
            point = client.point.get(pid)
            require(point.of == mid, f"wrong source for {pid}")
            client.point.remove(pid)
            require(absent(client.point, pid), f"{pid} remains")
            return
        except MissingError:
            return
        except ConflictError:
            if attempt:
                raise
            time.sleep(1)


def drill(client, phase, path, pids, guard, timeout):
    start = time.monotonic()
    machines = list(pids)
    errors, cleanup = [], []
    result = dict(
        name=phase,
        kill_point=DRILLS[phase],
        status="failed",
        errors=errors,
        cleanup_errors=cleanup,
        guests={},
    )
    points = {}
    try:
        child = subprocess.Popen(
            [
                sys.executable,
                __file__,
                "--child",
                phase,
                str(path),
                *machines,
                "--timeout",
                str(timeout),
            ]
        )
        try:
            child.wait(timeout=timeout * 10)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
        data = json.loads(path.read_text())
        points = data["points"]
        prepared = machines[:1] if phase == "preparing" else machines
        resumed = machines[:1] if phase == "resuming" else []
        captured = machines[: list(DRILLS).index(phase)]
        fenced = [m for m in prepared if m not in resumed]
        result.update(
            child_returncode=child.returncode,
            journal_phase=data["phase"],
            cut_id=data["cut_id"],
            points=points,
            prepared=data["prepared"],
            resumed_before_kill=data["resumed"],
        )
        require(
            child.returncode == -signal.SIGKILL
            and checkpoint(data, phase)
            and data["machines"] == machines
            and data["prepared"] == prepared
            and data["resumed"] == resumed
            and list(points) == captured
            and not data["errors"],
            f"unexpected child exit or journal: {child.returncode}, {data['phase']}",
        )
        for mid in machines:
            read = client.machine.fs.read_text
            fence = int(read(mid, _FENCE)) if mid in prepared else None
            before = int(read(mid, _EPOCH))
            result["guests"][mid] = dict(fence=fence, before=before)
            require(fence is None or fence >= 2, f"{mid}: invalid fence")
            require(mid not in fenced or fence == before, f"{mid}: writer not fenced")
        for mid, pid in points.items():
            point = client.point.get(pid)
            require(
                point.of == mid and point.labels.get("virtax_flow.fleet_cut") == data["cut_id"],
                f"{pid}: ownership mismatch",
            )
        for key, expected in [("recovery", fenced), ("second_recovery", [])]:
            report = fleet.recover_fleet_cut(client, path, cleanup_points=True, timeout=timeout)
            journal = json.loads(path.read_text())
            result[key] = dict(
                status=report.status,
                journal_phase=journal["phase"],
                resumed=report.resumed,
                released=report.released,
                removed=report.removed,
                point_set=report.point_set,
                seconds=round(report.seconds, 4),
            )
            errors.extend(report.errors)
            cleanup.extend(report.cleanup_errors)
            require(
                report.status == journal["phase"] == "recovered"
                and report.resumed == expected
                and report.released == [m for m in machines if m not in expected]
                and not report.points
                and report.removed == list(points.values())
                and report.point_set.get("certified") is True
                and report.point_set.get("issues") == []
                and report.point_set.get("journaled") == len(points),
                f"{key}: unexpected reconciliation or uncertified point set",
            )
            for mid in machines:
                state = report.guest_states[mid]
                require(
                    state["quiesced"] is (mid in expected)
                    and state["cut"] == (data["cut_id"] if mid in expected else None),
                    f"{mid}: unexpected ownership before {key}",
                )
                hooks = _hooks(client, mid, SERVICE, timeout)
                guest = result["guests"][mid]
                baseline = guest.get("epoch", guest["before"])
                guest.update(
                    cut=hooks["cut"],
                    quiesced=hooks["quiesced"],
                    pid=int(read(mid, _PID)),
                    epoch=_wait_epoch(client, mid, baseline + 1, timeout),
                )
                require(writer_ok(guest, pids[mid]), f"{mid}: guest or writer not released")
            require(
                all(absent(client.point, pid) for pid in points.values()), "owned point remains"
            )
            require(client.point.get(guard).of == machines[0], "unrelated point lost")
        result.update(
            writers_advanced=True,
            guests_idle=True,
            unrelated_point_preserved=True,
            status="recovered",
        )
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        if path.exists():
            try:
                fallback = fleet.recover_fleet_cut(
                    client, path, cleanup_points=True, timeout=timeout
                )
                cleanup.extend(fallback.errors + fallback.cleanup_errors)
            except Exception as error:
                cleanup.append(str(error))
    finally:
        for mid, pid in points.items():
            try:
                remove_point(client, mid, pid)
            except Exception as error:
                cleanup.append(f"{pid}: {error}")
        result.update(cleanup_ok=not cleanup, seconds=round(time.monotonic() - start, 4))
    return result


def run(client, build, timeout):
    start = time.monotonic()
    errors, cleanup, drills = [], [], []
    disks, machines, writers, pids = [], [], [], {}
    guard = None
    try:
        require(any(s.name == SERVICE for s in client.guest_service.list()), "service missing")
        stop, resume = fence_commands()
        config = {**_CONFIG, "quiesce": [stop], "resume": [resume]}
        for _ in range(2):
            disk = client.disk.from_image("python:3.13-slim").id
            disks.append(disk)
            client.disk.ready(disk, strict=True, timeout=timeout)
            mid = client.machine.create(
                disk,
                name="recovery-" + uuid4().hex[:8],
                wait=False,
                services=[(SERVICE, config)],
                args=["sleep", "3600"],
            ).id
            machines.append(mid)
            client.machine.until(mid, "running", timeout=timeout)
            _configured(client, mid, SERVICE, timeout, config)
            pids[mid] = _start_writer(client, mid, timeout, writers)
        # An independent point on the same source must survive both recovery clicks.
        guard = client.machine.capture(
            machines[0], labels={"virtax_flow.fleet_cut": uuid4().hex}
        ).id
        client.point.ready(guard, strict=True, timeout=timeout)
        with tempfile.TemporaryDirectory() as tmp:
            for phase in DRILLS:
                item = drill(client, phase, Path(tmp) / phase, pids, guard, timeout)
                drills.append(item)
                errors.extend(item["errors"])
                cleanup.extend(item["cleanup_errors"])
                if errors or cleanup:
                    break
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
    finally:
        for writer in writers:
            with suppress(Exception):
                writer.cancel()
        if guard:
            try:
                remove_point(client, machines[0], guard)
            except Exception as error:
                cleanup.append(f"{guard}: {error}")
        for mid in machines:
            _remove_machine(client, mid, timeout, cleanup)
        for disk in disks:
            try:
                _remove_disk_quietly(client, disk)
            except Exception as error:
                cleanup.append(f"{disk}: {error}")
        for api, resources in [(client.machine, machines), (client.disk, disks)]:
            for resource in resources:
                try:
                    require(absent(api, resource), f"{resource} remains")
                except Exception as error:
                    cleanup.append(str(error))
    return dict(
        build=build,
        simulated=build == "virtax-fake",
        service=SERVICE,
        writer_pids=pids,
        disks=disks,
        unrelated_point=guard,
        drills=drills,
        errors=errors,
        cleanup_errors=cleanup,
        cleanup_ok=not cleanup,
        seconds=round(time.monotonic() - start, 4),
        status="consistent" if passed(drills, errors, cleanup) else "failed",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--child", nargs=4, help=argparse.SUPPRESS)
    args = parser.parse_args()
    api = os.getenv("VIRTAX_API")
    if not api or not (args.child or args.json):
        parser.error("set VIRTAX_API and provide --json")
    fleet.validate_options(SERVICE, args.timeout)
    with virtax_flow.connect(api, os.getenv("VIRTAX_API_KEY"), timeout=args.timeout) as client:
        build = client.cluster.version().build
        require(build and build != "virtax-fake", "expected real backend")
        if args.child:
            phase, path, *machines = args.child
            coordinator(client, phase, path, machines, args.timeout)
        result = run(client, build, args.timeout)
    args.json.write_text(json.dumps(result, indent=2) + "\n")
    print(result["status"], result["errors"], result["cleanup_errors"])
    return int(result["status"] != "consistent")


if __name__ == "__main__":
    sys.exit(main())
