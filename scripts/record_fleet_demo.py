"""Record ordered SDK and guest events, or replay and verify the published trace."""

import argparse
import json
from pathlib import Path
from threading import Event
from unittest.mock import patch

from virtax_flow._pb.virtax.cluster import services_pb2
from virtax_flow.client import Client
from virtax_flow.fleet import fleet_cut
from virtax_flow.guest_service import QUIESCE, RESUME
from virtax_flow.testing.fake import Control
from virtax_flow.testing.fleet_demo import TICK, TIERS, FleetDemoCore, _remove, _restore

OUTPUT = Path(__file__).resolve().parents[1] / "site/assets/fleet-demo.json"
SERVICE = "virtax-flow"


def record():
    data = {"mode": "fake control plane", "tiers": list(TIERS)}
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service(SERVICE, hooks=[services_pb2.HOOK_BEFORE_CAPTURE])
        race = Event()
        machines = []
        for tier in TIERS:
            boot = client.image.oci("alpine")
            mid = client.machine.create(boot.id, name=tier, services=[(SERVICE, {"quiesce": ["true"], "resume": ["true"]})], wait=True).id
            machines.append(mid)
            core = FleetDemoCore(SERVICE, cluster.files(mid), race)
            cluster.register_guest_service(SERVICE, core, machine=mid)

        def epochs():
            return [int(cluster.files(mid)[b"/epoch"]) for mid in machines]

        def advance():
            values = [int(client.machine.call(mid, SERVICE, TICK)) for mid in machines]
            events.append({"kind": "advance", "epochs": values})
            return values

        def emit(kind, mid, **fields):
            events.append(
                {
                    "kind": kind,
                    "machine": mid,
                    "epoch": int(cluster.files(mid)[b"/epoch"]),
                    **fields,
                }
            )

        # fleet_cut makes a shallow copy of the machine API for bounded calls.
        machine_api = type(client.machine)
        capture = machine_api.capture
        call, ready, tick = client.machine.call, client.point.ready, FleetDemoCore.tick
        owners = {}

        def on_capture(api, mid, **kwargs):
            emit("capture", mid)
            if scenario == "rollback" and mid == machines[1]:
                emit("capture-error", mid)
                raise RuntimeError("injected capture rejection")
            point = capture(api, mid, **kwargs)
            owners[point.id] = mid
            return point

        def on_ready(pid, **kwargs):
            point = ready(pid, **kwargs)
            # Restoring also checks readiness; record only the first wait per point.
            if pid in owners:
                emit("ready", owners.pop(pid), point=pid)
            return point

        def on_call(mid, service, method, *args, **kwargs):
            if method not in (QUIESCE, RESUME):
                return call(mid, service, method, *args, **kwargs)
            phase = "quiesce" if method == QUIESCE else "resume"
            emit(phase, mid)
            reply = call(mid, service, method, *args, **kwargs)
            if scenario == "failure" and method == QUIESCE and mid == machines[1]:
                emit("reply-lost", mid)
                raise TimeoutError("injected lost quiesce reply")
            if json.loads(reply)["ok"]:
                emit(phase + "-ack", mid)
            return reply

        def on_tick(core):
            try:
                return tick(core)
            except RuntimeError as exc:
                if str(exc) == "writer fenced":
                    emit("write-refused", core.machine)
                raise

        scenario = "independent"
        events = []
        points = {}
        initial = epochs()
        with (
            patch.object(machine_api, "capture", on_capture),
            patch.object(client.point, "ready", on_ready),
            patch.object(client.machine, "call", on_call),
            patch.object(FleetDemoCore, "tick", on_tick),
        ):
            for mid in machines:
                advance()
                pid = client.machine.capture(mid, wait=False).id
                points[mid] = pid
                client.point.ready(pid, strict=True)
            torn = _restore(client, list(points.values()))
            events.append({"kind": "restore", "epochs": torn})
            for pid in points.values():
                client.point.remove(pid)
            data[scenario] = dict(
                initial=initial,
                machines=machines,
                events=events,
                points=points,
                restored=torn,
                cleanup_ok=True,
                status="inconsistent" if len(set(torn)) > 1 else "consistent",
            )
            race.set()
            for scenario in ("fleet", "failure", "rollback"):
                events = []
                initial = epochs()
                report = fleet_cut(client, machines)
                run = report.as_dict()
                del run["seconds"]  # Array positions are steps, not wall-clock timings.
                run.update(
                    initial=initial,
                    events=events,
                    refused=sum(e["kind"] == "write-refused" for e in events),
                )
                data[scenario] = run
                if scenario == "fleet":
                    run["live"] = advance()
                    run["restored"] = _restore(client, list(report.points.values()))
                    events.append({"kind": "restore", "epochs": run["restored"]})
                    for pid in report.points.values():
                        client.point.remove(pid)
        for mid in machines:
            _remove(client, mid)
    return data


def normalized(data):
    # Replace each generated ID everywhere (including errors), preserving identity.
    encoded = json.dumps(data)
    ids = list(data["fleet"]["machines"])
    for name in ("independent", "fleet", "failure", "rollback"):
        run = data[name]
        if "cut_id" in run:
            ids.append(run["cut_id"])
        ids.extend(run["points"].values())
    for index, value in enumerate(ids):
        encoded = encoded.replace(value, f"<id:{index}>")
    return encoded


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    trace = record()
    if args.verify:
        if normalized(trace) != normalized(json.loads(OUTPUT.read_text())):
            raise SystemExit("Fleet recording differs from the current run")
        print("Verified Fleet Cut recording (all scenarios, ignoring generated IDs)")
    else:
        OUTPUT.write_text(json.dumps(trace, indent=2) + "\n")
        print(OUTPUT)
