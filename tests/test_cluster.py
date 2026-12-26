"""A smoke test for a real cluster.

It is skipped unless VIRTAX_API is set, so CI and the fake-based suite stay
hermetic. On a server with virtax (see docs/RUNNING_ON_A_CLUSTER.md):

    VIRTAX_API=203.0.113.10 VIRTAX_API_KEY=... pytest tests/test_cluster.py -v
"""

from __future__ import annotations

import os
from contextlib import ExitStack

import pytest

import virtax_flow

pytestmark = [
    pytest.mark.cluster,
    pytest.mark.skipif(
        not os.environ.get("VIRTAX_API"),
        reason="needs a real cluster: set VIRTAX_API and VIRTAX_API_KEY",
    ),
    pytest.mark.timeout(1800),
]


def test_conformance_on_a_cluster():
    """Every semantic claim, checked on the real cluster with a JSON report."""
    import importlib

    conformance = importlib.import_module("virtax_flow.conformance")
    client = virtax_flow.connect()
    try:
        report = conformance.run(client, timeout=600)
    finally:
        client.close()
    print(report.format())
    assert report.ok, report.format()


def test_smoke_on_a_cluster():
    with virtax_flow.connect() as client, ExitStack() as cleanup:
        # Register each resource before waiting, so timeouts also unwind it.
        network = client.network.create(name="hackathon-smoke")
        cleanup.callback(client.network.remove, network.id)
        boot = client.disk.from_image("docker.io/library/busybox:1.37")
        cleanup.callback(client.disk.remove, boot.id)
        client.disk.ready(boot.id, timeout=600, strict=True)
        machine = client.machine.create(
            boot.id,
            args=["sleep", "300"],
            devices=[client.machine.device.net("eth0", network.id)],
            name="hackathon-smoke",
            wait=False,
        )
        cleanup.callback(client.machine.remove, machine.id)
        cleanup.callback(client.machine.until, machine.id, "stopped", timeout=600)
        cleanup.callback(client.machine.stop, machine.id)
        client.machine.until(machine.id, "running", timeout=600)
        answer = client.machine.exec(machine.id, ["hostname"])
        assert answer.ok
        # OCI images may choose their own hostname; require a real answer,
        # not an exact match with the control plane's machine name.
        assert answer.text.strip()

        client.machine.fs.write(machine.id, "/tmp/hello", "world\n")
        assert client.machine.fs.read_text(machine.id, "/tmp/hello") == "world\n"

        point = client.machine.capture(machine.id, name="smoke")
        cleanup.callback(client.point.remove, point.id)
        point = client.point.ready(point.id, timeout=600, strict=True)
        assert point.ready and "boot" in point.disks

        version = client.cluster.version()
        assert version.build
