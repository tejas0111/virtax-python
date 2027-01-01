"""Public SDK failures must not masquerade as success or cancellation."""

import grpc
import pytest

from virtax_flow import connect, ids
from virtax_flow.aio import connect as aconnect
from virtax_flow.errors import VirtaxError
from virtax_flow.testing import Control


@pytest.mark.parametrize("timeout", [None, 1])
def test_fake_exec_handler_exception_fails(timeout):
    def broken(*args):
        raise RuntimeError("handler exploded")

    with Control(exec_handler=broken) as plane, connect(plane.endpoint, "test") as client:
        disk = client.image.oci("busybox")
        machine = client.machine.create(disk.id, wait=True)
        with pytest.raises(VirtaxError, match="handler exploded"):
            client.machine.exec(machine.id, ["anything"], timeout=timeout)


def test_sync_exec_validates_id_before_opening_stream(client):
    with pytest.raises(ids.InvalidId):
        client.machine.exec("bad", ["true"])


async def test_async_exec_validates_id_before_opening_stream(aclient):
    with pytest.raises(ids.InvalidId):
        await aclient.machine.exec("bad", ["true"])


def test_sync_failed_leader_discovery_is_typed():
    with (
        Control(allowed_methods={"/virtax.control.cluster.Cluster/Version"}) as plane,
        connect(plane.endpoint, "test", follow_leader=True, timeout=0.2) as client,
    ):
        plane.fail_next("Cluster.Version", grpc.StatusCode.UNAVAILABLE)
        with pytest.raises(VirtaxError):
            client.cluster.version()
        with pytest.raises(VirtaxError):
            client.follow_leader(timeout=0.2)


async def test_async_failed_leader_discovery_is_typed():
    with Control(allowed_methods={"/virtax.control.cluster.Cluster/Version"}) as plane:
        async with await aconnect(plane.endpoint, "test", follow_leader=True, timeout=0.2) as client:
            plane.fail_next("Cluster.Version", grpc.StatusCode.UNAVAILABLE)
            with pytest.raises(VirtaxError):
                await client.cluster.version()
            with pytest.raises(VirtaxError):
                await client.follow_leader(timeout=0.2)
