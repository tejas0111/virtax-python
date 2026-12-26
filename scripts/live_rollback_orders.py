"""Probe the SQLite rollback window and its dual-write repair on real warm forks."""

import argparse
import json
import os
import time
import uuid
from contextlib import ExitStack
from pathlib import Path

import virtax_flow
from virtax_flow.bisect import _cleanup, _remove_disk_quietly, _resume

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = str(ROOT / "guest/rollback_orders.py")
TIMEOUT = 30


def boundary(index, parent, forward, old, repair):
    """Check the fork against the receipts already seen outside the guest."""
    ack = ["order-41"] if index < 2 else ["order-41", "order-42"]
    missing = ["order-42"] if index == 2 and not repair else []

    def matches(reader, lost):
        return (
            reader["acknowledged"] == ack
            and reader["session"] == parent["session"]
            and reader["pass"] == (not lost)
            and reader["missing"] == lost
            and reader["visible"] == sorted(set(ack) - set(lost))
        )

    return {
        "index": index,
        "acknowledged": parent["acknowledged"],
        "session": parent["session"],
        "forward": forward,
        "old": old,
        "expected": parent["acknowledged"] == ack
        and matches(forward, [])
        and matches(old, missing),
    }


def execute(client, mid, mode):
    result = client.machine.exec(mid, ["python3", SCRIPT, mode], cwd="/tmp", timeout=TIMEOUT)
    if not result.ok:
        raise RuntimeError(f"{mode} on {mid}: {result.error_text[:300]}")
    return json.loads(result.text)


def release(errors, resource, operation, *args):
    for attempt in range(2):
        try:
            if operation(*args) is False:
                raise RuntimeError("removal failed")
            return
        except Exception as exc:
            if attempt:
                errors.append(f"{resource}: {exc}")
            else:
                time.sleep(0.25)


def probe(client, mid, name, errors):
    with ExitStack() as stack:
        point = client.machine.capture(mid, name=name, wait=True, timeout=TIMEOUT)
        stack.callback(release, errors, point.id, client.point.remove, point.id)
        copies = []
        try:
            fork = _resume(client, point, name + "-fork", TIMEOUT, copies)
        finally:
            for disk in copies:
                stack.callback(release, errors, disk, _remove_disk_quietly, client, disk)
        stack.callback(release, errors, fork.id, _cleanup, client, fork.id, "none")
        forward = execute(client, fork.id, "check-forward")
        old = execute(client, fork.id, "check-old")
        return point.id, fork.id, forward, old


def run_path(client, scenario, report, repair):
    name = "orders-" + uuid.uuid4().hex[:8]
    errors = report["cleanup_errors"]
    path = report["repair"] if repair else report
    with ExitStack() as stack:
        disk = client.disk.from_image(scenario["image"]).id
        stack.callback(release, errors, disk, _remove_disk_quietly, client, disk)
        client.disk.ready(disk, timeout=TIMEOUT, strict=True)
        mid = client.machine.create(disk, name=name, args=["sleep", "3600"], wait=False).id
        path["machine_id"] = mid
        stack.callback(release, errors, mid, _cleanup, client, mid, "none")
        client.machine.until(mid, "running", timeout=TIMEOUT)
        client.machine.fs.write(mid, SCRIPT, (ROOT / "guest/rollback_orders.py").read_text())
        process = client.machine.spawn(mid, ["python3", SCRIPT, "serve"], cwd="/tmp", keep=True)
        process.end()  # Keep the stream alive until all four captures are done.
        for index, mode in enumerate(scenario["steps"]):
            parent = execute(client, mid, mode)
            if mode == "expand" and repair:
                parent = execute(client, mid, scenario["repair_after_expand"])
            point, fork, forward, old = probe(client, mid, f"{name}-{index}", errors)
            row = boundary(index, parent, forward, old, repair)
            row.update(step=mode, point_id=point, fork_id=fork)
            path["boundaries"].append(row)
            if not row["expected"] or row["session"] != path["boundaries"][0]["session"]:
                report["errors"].append(f"{name} boundary {index}: unexpected results")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=ROOT / "examples/horizon-sqlite.json")
    parser.add_argument("--json", type=Path, default=Path("horizon-sqlite.json"))
    args = parser.parse_args()
    scenario = json.loads(args.scenario.read_text())
    if scenario["steps"] != ["init", "expand", "write-v2", "backfill-v1"]:
        parser.error("expected the four SQLite migration boundaries")
    if not os.getenv("VIRTAX_API") or not os.getenv("VIRTAX_API_KEY"):
        parser.error("set VIRTAX_API and VIRTAX_API_KEY")
    started = time.monotonic()
    with virtax_flow.connect(
        os.environ["VIRTAX_API"], os.environ["VIRTAX_API_KEY"], timeout=TIMEOUT
    ) as client:
        build = client.cluster.version().build
        if not build or build == "virtax-fake":
            parser.error("expected a real cluster build")
        report = {
            "backend": {"build": build, "simulated": False},
            "image": scenario["image"],
            "boundaries": [],
            "repair": {"migration": scenario["repair_after_expand"], "boundaries": []},
            "cleanup_errors": [],
            "errors": [],
        }
        try:
            for repair in (False, True):
                run_path(client, scenario, report, repair)
        except Exception as exc:
            report["errors"].append(f"{type(exc).__name__}: {exc}")
    report["seconds"] = round(time.monotonic() - started, 3)
    report["cleanup_ok"] = not report["cleanup_errors"]
    ok = report["cleanup_ok"] and not report["errors"]
    report["status"] = "consistent" if ok else "failed"
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n")
    print(report["status"], report["seconds"], report["errors"], report["cleanup_errors"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
