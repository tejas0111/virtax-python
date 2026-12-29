import logging

import pytest

import virtax_flow
from virtax_flow.testing import Control

# The C-core logs GOAWAY at info level when a test cancels a stream.
logging.getLogger("grpc").setLevel(logging.ERROR)


@pytest.fixture
def cluster():
    with Control() as running:
        yield running


@pytest.fixture
def client(cluster):
    # Generous default deadline for hermetic in-memory RPCs under shared-host load;
    # tests that check deadlines pass their own timeout explicitly.
    connected = virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300)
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
    connected = virtax_flow.AsyncClient(cluster.endpoint, api_key="test")
    try:
        yield connected
    finally:
        await connected.close()
