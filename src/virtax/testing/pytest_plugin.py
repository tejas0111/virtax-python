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


@pytest.fixture
def virtax_golden(virtax_client):
    """A prepared machine to fork from: override it to prepare your own.

    It is made once for a test and removed after it. A test that only reads
    from it can share it; ``virtax_sandbox`` forks it per test.
    """
    boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
    machine = virtax_client.machine.create(boot.id, wait=True)
    try:
        yield machine
    finally:
        virtax_client.machine.stop(machine.id)
        virtax_client.machine.remove(machine.id, disks="all")


@pytest.fixture
def virtax_sandbox(virtax_client, virtax_golden):
    """A fresh fork of ``virtax_golden`` for this test, removed after it.

    It resumes from the golden machine's running memory, so a test starts with
    a warm VM instead of booting one. Override ``virtax_golden`` to give it the
    services and data your tests need.
    """
    with virtax_client.machine.branches(virtax_golden.id, count=1) as made:
        yield made[0]
