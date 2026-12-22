"""The five defects an independent reviewer found in the fake."""

import threading
import time

import pytest

import virtax


def test_an_open_event_stream_does_not_block_other_calls(client, machine):
    stream = client.cluster.events(machine=machine.id, after=0, follow=True)
    next(stream)                     # the stream is left open, mid-iteration
    answered = {}

    def ask():
        answered["machine"] = client.machine.get(machine.id)

    thread = threading.Thread(target=ask)
    thread.start()
    try:
        thread.join(2)
        assert not thread.is_alive(), "an open event stream blocked another call"
        assert answered["machine"].id == machine.id
    finally:
        stream.close()


def test_a_failed_disk_never_becomes_ready(client, cluster):
    cluster.ready_delay = 0.1
    cluster.fail_next_disk("the image is not there")
    with pytest.raises(virtax.VirtaxError):
        client.image.oci("docker.io/library/nope:1")
    time.sleep(0.25)                  # past the delay: it must still not be ready
    disk = client.disk.list()[0]
    assert not disk.ready
    assert disk.failed == "the image is not there"


def test_machine_list_filters(client):
    net = client.network.create(name="tenant")
    with_net = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", net.id)],
        name="a",
        wait=True,
    )
    plain = client.machine.create(client.image.oci("busybox").id, name="b", wait=True)
    client.machine.update(with_net.id, labels={"team": "x"}, tags=["prod"])

    assert [each.id for each in client.machine.list(network=net.id)] == [with_net.id]
    assert [each.id for each in client.machine.list(labels={"team": "x"})] == [with_net.id]
    assert [each.id for each in client.machine.list(tags=["prod"])] == [with_net.id]
    boot = client.machine.capture(with_net.id, wait=True).disks["boot"]
    assert [each.id for each in client.machine.list(disk=boot)] == [with_net.id]
    assert plain.id not in [each.id for each in client.machine.list(network=net.id)]


def test_a_failed_plug_leaves_no_phantom(client):
    net = client.network.create(name="tenant")
    with pytest.raises(virtax.VirtaxError):
        client.machine.plug(
            "mch_0000000000000000000", client.machine.device.net("eth0", net.id)
        )
    client.network.remove(net.id)     # nothing holds it


def test_a_point_freezes_its_disk(client, machine):
    point = client.machine.capture(machine.id, wait=True)
    boot = point.disks["boot"]
    assert client.disk.get(boot).frozen
    assert [each.id for each in client.disk.list(frozen=True)] == [boot]

    client.point.remove(point.id)
    assert not client.disk.get(boot).frozen
