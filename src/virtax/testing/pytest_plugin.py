"""Pytest fixtures for code built on Virtax.

Registered automatically (the package declares the ``pytest11`` entry
point), so a test needs no setup:

    def test_my_tool(virtax_client):
        boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
        machine = virtax_client.machine.create(boot.id, wait=True)
        assert virtax_client.machine.exec(machine.id, ["hostname"]).ok

``virtax_cluster`` is the fake control plane; ``virtax_client`` is a client
pointed at it. Each test gets a fresh, empty cluster.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from .fake import Control


@pytest.fixture
def virtax_cluster() -> Iterator[Control]:
    """A fresh in-memory Virtax control plane, over real gRPC."""
    with Control() as cluster:
        yield cluster


@pytest.fixture
def virtax_client(virtax_cluster: Control):
    """A client for the ``virtax_cluster`` fixture."""
    from .. import connect

    client = connect(virtax_cluster.endpoint, api_key="test")
    try:
        yield client
    finally:
        client.close()
