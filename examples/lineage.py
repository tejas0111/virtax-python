"""Reconstruct fork provenance from Cluster/Events, no cluster needed.

    python examples/lineage.py
    python -m virtax_flow lineage --simulate   # the same graph via the CLI on the fake

The output distinguishes confirmed edges (PointCaptured.of) from inferred
edges (disk copy and machine creation inferred from event order).
"""

from __future__ import annotations

import virtax_flow
from virtax_flow.lineage import Lineage
from virtax_flow.testing import control

with control() as cluster, virtax_flow.connect(cluster.endpoint, api_key="test") as client:
    boot = client.image.oci("docker.io/library/busybox:1.37")
    golden = client.machine.create(boot.id, name="golden", wait=True)
    point = client.machine.capture(
        golden.id, name="golden-checkpoint", labels={"stage": "golden"}, wait=True
    )
    with client.machine.branches(golden.id, count=2, name="future") as (a, b):
        client.machine.exec(a.id, ["hostname"])
        client.machine.exec(b.id, ["whoami"])
    graph = Lineage.from_client(client)
    print(f"{graph.events} events, {len(graph.nodes)} control-plane objects")
    print(f"cut of {a.id[:14]}… = {len(graph.cut(a.id))} ancestors")
    print()
    print(graph.to_mermaid())
