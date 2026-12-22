import logging

import pytest

import virtax
from virtax.testing import Control

# The C-core logs GOAWAY at info level when a test cancels a stream.
logging.getLogger("grpc").setLevel(logging.ERROR)


@pytest.fixture
def cluster():
    with Control() as running:
        yield running


@pytest.fixture
def client(cluster):
    connected = virtax.connect(cluster.endpoint, api_key="test")
    try:
        yield connected
    finally:
        connected.close()


@pytest.fixture
def machine(client):
    disk = client.image.oci("docker.io/library/busybox:1.37")
    network = client.network.create(name="machine-net")
    return client.machine.create(
        disk.id,
        args=["sleep", "infinity"],
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )


@pytest.fixture
async def aclient(cluster):
    connected = virtax.AsyncClient(cluster.endpoint, api_key="test")
    try:
        yield connected
    finally:
        await connected.close()
