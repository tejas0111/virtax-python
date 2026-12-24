"""Fork provenance reconstructed from the cluster's event stream."""

import json

from virtax_flow.lineage import Lineage, kind_of


def test_lineage_reads_real_events_and_computes_a_causal_cut(cluster, client, machine):
    point = client.machine.capture(machine.id, name="checkpoint", wait=True)
    fork = client.machine.fork(machine.id, name="branch")
    graph = Lineage.from_client(client)

    assert graph.events == len(cluster._events)
    assert machine.id in graph.nodes
    assert point.id in graph.nodes
    assert fork.id in graph.nodes
    # PointCaptured.of is a confirmed edge, not an inferred one.
    assert graph.nodes[point.id].parent == machine.id
    assert graph.nodes[point.id].inferred is False
    # Fork's boot disk copy and machine creation are inferred from event order.
    assert graph.nodes[fork.id].inferred is True
    # fork() takes its own point of the source machine; the causal chain is
    # source machine -> copied boot disk -> fork machine.
    cut = graph.cut(fork.id)
    assert machine.id in cut and fork.id in cut
    assert {machine.id, point.id} <= graph.cut(point.id)
    assert any(kind_of(item) == "disk" for item in graph.cut(point.id))
    assert machine.id in graph.ancestors(point.id)
    assert point.id not in graph.ancestors(point.id)
    assert fork.id in graph.descendants(machine.id)
    mermaid = graph.to_mermaid()
    assert "flowchart LR" in mermaid and "--> " in mermaid and "-.->" in mermaid
    data = graph.as_dict()
    assert data["events"] == graph.events
    assert data["graph"][point.id]["of"] == machine.id


def test_lineage_reads_the_recorded_trace():
    graph = Lineage.from_trace("site/assets/trace.json")
    assert graph.events == 204
    assert graph.nodes
    bisect_points = [
        node for node in graph.nodes.values()
        if node.labels.get("virtax_flow.bisect.run") == "migration"
    ]
    assert len(bisect_points) >= 9
    assert {node.labels["virtax_flow.bisect.step"] for node in bisect_points} >= {"0", "6", "8"}


def test_lineage_export_is_json_serializable(cluster, client, machine):
    client.machine.capture(machine.id, wait=True)
    graph = Lineage.from_client(client)
    assert json.loads(json.dumps(graph.as_dict()))["nodes"] == len(graph.nodes)
    assert kind_of("pnt_123") == "point"
    assert kind_of("mch_123") == "machine"
    assert kind_of("nope") is None


async def test_async_lineage(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    await aclient.machine.capture(machine.id, wait=True)
    graph = await Lineage.afrom_client(aclient)
    assert machine.id in graph.nodes
