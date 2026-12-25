"""Read-only dual-SDK conformance on the same endpoint (fake here, cluster in live.yml)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import differential

pytest.importorskip("virtax")


def test_cluster_differential_agrees_on_the_same_endpoint(cluster):
    from virtax._dial import dialing

    import virtax_flow

    with virtax_flow.connect(cluster.endpoint, api_key="test") as setup:
        setup.network.create(name="diff-cluster-net")
        boot = setup.image.oci("docker.io/library/busybox:1.37")
        machine = setup.machine.create(boot.id, wait=True)
        setup.machine.capture(machine.id, wait=True)
    port = int(cluster.endpoint.rsplit(":", 1)[1])
    original = dialing.port
    dialing.port = port
    try:
        report = differential.cluster_differential(
            cluster.endpoint, "test", official_api="127.0.0.1"
        )
    finally:
        dialing.port = original
    assert not report["differences"], report["differences"]
    assert report["mode"] == "cluster"
    assert report["observations"]["build"]["ours"] == "virtax-fake"
    assert report["observations"]["nodes"]["ours"] == report["observations"]["nodes"]["official"]
