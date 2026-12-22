"""The sync operations the other tests reach only through the async client."""

import pytest

import virtax


def test_port_routing_and_allowlist(client, machine):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    assert port.inside == 80

    pointed = client.port.point(port.id, to=(machine.id, "eth0", 8080))
    assert pointed.inside == 8080
    dropped = client.port.point(port.id)
    assert dropped.to is None

    allowed = client.port.allow(port.id, ["203.0.113.0/24"])
    assert allowed.from_ == ("203.0.113.0/24",)
    assert client.port.allow(port.id).from_ == ()
    assert client.port.update(port.id, name="renamed").name == "renamed"
    assert client.port.get(port.id).name == "renamed"


def test_pins_and_cluster_reads(client, machine):
    disk = client.disk.create(1024**2, wait=True)
    assert client.disk.pin(disk.id).id == disk.id
    assert client.disk.unpin(disk.id).id == disk.id

    point = client.machine.capture(machine.id, wait=True)
    assert client.point.pin(point.id).id == point.id
    assert client.point.unpin(point.id).id == point.id
    assert client.point.get(point.id).id == point.id
    assert client.point.update(point.id, name="renamed").name == "renamed"
    client.point.remove(point.id)

    assert client.cluster.nodes().members
    assert client.cluster.totals() is not None
    assert client.cluster.pool() is not None


def test_resize_a_running_machine(client, machine):
    resized = client.machine.resize(machine.id, cpus=2, memory=2 * 1024**3)
    assert resized.cpus == 2
    assert resized.memory == 2 * 1024**3


def test_cluster_node(client):
    member = client.cluster.node("worker-1")
    assert member.WhichOneof("node") == "member"
    assert member.member.node.worker.name == "worker-1"
    control = client.cluster.node("ctl-0")
    assert control.control.name == "ctl-0"
    with pytest.raises(virtax.VirtaxError):
        client.cluster.node("nope")
