"""Synthetic N-1 capacity proof over a loopback gRPC fake; no real VMs.

Run after installing the package: python3 examples/capacity-fleet-demo.py
Exit 1 demonstrates a deficit; --workers 3 demonstrates a fit (exit 0).
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from virtax_flow._pb.virtax.cluster import cluster_pb2 as cluster
from virtax_flow._pb.virtax.control import cluster_pb2 as control
from virtax_flow._pb.virtax.machine import model_pb2 as model
from virtax_flow.capacity import capacity_gate, load_manifest
from virtax_flow.testing.fake import Control

GIB = 1 << 30
MANIFEST = Path(__file__).with_name("capacity-fleet.json")
READ_ONLY = {
    "/virtax.control.cluster.Cluster/Version",
    "/virtax.control.cluster.Cluster/Nodes",
    "/virtax.control.point.Point/Get",
    "/virtax.control.disk.Disk/Get",
}


def synthetic_clock() -> datetime:
    """Fixed fixture timestamp, not a measurement of a real cluster."""
    return datetime(2026, 1, 1, tzinfo=timezone.utc)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(2, 3), default=2)
    args = parser.parse_args()
    manifest = load_manifest(MANIFEST)
    names = [f"worker-{i}" for i in range(args.workers)]
    members = []
    for name in names:
        member = cluster.Member(
            membership=cluster.MEMBERSHIP_SERVING,
            health=cluster.HEALTH_ALIVE,
            placement=cluster.PLACEMENT_INCLUDED,
            cpus=4,
            # Rules 13 reserves two point layers: 6 physical - 2 = 4 slots.
            memory_total=manifest.safety_margin_bytes + 6 * GIB,
            memory_in_use=0,
            memory_given=0,
        )
        member.node.worker.name = name
        member.overcommit.times = 1.0
        members.append(member)
    points, disks = [], []
    for point_id, _ in manifest.points:
        disk_id = "dsk_" + point_id.removeprefix("pnt_")
        point = model.Point(id=point_id, ready=True)
        point.shape.memory = GIB
        point.shape.cpus = 1
        point.disks.add(name="boot", disk=disk_id)
        point.pinned.workers = len(names)
        point.pinned.to.extend(names)
        point.pinned.on.extend(names)
        points.append(point)
        disks.append(model.Disk(id=disk_id, ready=True, frozen=True))
    # Explicit endpoint and test key ignore any ambient real-cluster credentials.
    # The fake rejects every method outside the gate's read-only allowlist.
    with Control(api_key="demo-only", allowed_methods=READ_ONLY) as fake:
        fake.seed_capacity(
            version=control.VersionAnswer(build="virtax-fake-capacity-demo", rules=13),
            members=members,
            points=points,
            disks=disks,
        )
        code, report = capacity_gate(
            MANIFEST,
            endpoint=fake.endpoint,
            api_key="demo-only",
            clock=synthetic_clock,
        )
    print(
        json.dumps(
            {"simulated": True, "exit_code": code, "report": report}, sort_keys=True, indent=2
        )
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
