"""A smoke test for a real cluster.

It is skipped unless VIRTAX_API is set, so CI and the fake-based suite stay
hermetic. On a server with virtax (see docs/RUNNING_ON_A_CLUSTER.md):

    VIRTAX_API=203.0.113.10 VIRTAX_API_KEY=... pytest tests/test_cluster.py -v
"""

from __future__ import annotations

import os

import pytest

import virtax_flow

pytestmark = [
    pytest.mark.cluster,
    pytest.mark.skipif(
        not os.environ.get("VIRTAX_API"),
        reason="needs a real cluster: set VIRTAX_API and VIRTAX_API_KEY",
    ),
]


def test_conformance_on_a_cluster():
    """Every semantic claim, checked on the real cluster with a JSON report."""
    import virtax_flow.conformance

    client = virtax_flow.connect()
    try:
        report = virtax_flow.conformance.run(client, timeout=600)
    finally:
        client.close()
    print(report.format())
    assert report.ok, report.format()


def test_smoke_on_a_cluster():
    client = virtax_flow.connect()
    network = client.network.create(name="hackathon-smoke")
    machine = None
    boot = None
    try:
        boot = client.image.oci("docker.io/library/busybox:1.37", timeout=600)
        machine = client.machine.create(
            boot.id,
            args=["sleep", "300"],
            devices=[client.machine.device.net("eth0", network.id)],
            name="hackathon-smoke",
            wait=True,
            timeout=600,
        )
        answer = client.machine.exec(machine.id, ["hostname"])
        assert answer.ok
        # OCI images may choose their own hostname; require a real answer,
        # not an exact match with the control plane's machine name.
        assert answer.text.strip()

        client.machine.fs.write(machine.id, "/tmp/hello", "world\n")
        assert client.machine.fs.read_text(machine.id, "/tmp/hello") == "world\n"

        point = client.machine.capture(machine.id, name="smoke", wait=True, timeout=600)
        assert point.ready and "boot" in point.disks

        version = client.cluster.version()
        assert version.build
    finally:
        if machine is not None:
            try:
                client.machine.stop(machine.id)
                client.machine.remove(machine.id, disks="boot")
            except virtax_flow.VirtaxError:
                pass
        elif boot is not None:
            client.disk.remove(boot.id)
        client.network.remove(network.id)
        client.close()
