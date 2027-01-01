"""The fake must not certify dead or over-budget execution as successful."""

import asyncio
import time

import pytest

from virtax_flow import AsyncClient, connect
from virtax_flow.errors import VirtaxError
from virtax_flow.testing import Control


class Abort(BaseException):
    pass


@pytest.mark.parametrize("error", [Abort, asyncio.CancelledError, SystemExit])
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("timeout", [None, 1])
def test_abnormal_exec_worker_fails_rpc(error, streaming, timeout):
    def handler(*args):
        raise error("exec aborted")

    kwargs = {"stream_handler" if streaming else "exec_handler": handler}
    with Control(**kwargs) as plane, connect(plane.endpoint, api_key="test") as client:
        machine = client.machine.create(client.image.oci("alpine").id, wait=True)
        with pytest.raises(VirtaxError, match="exec aborted"):
            client.machine.exec(machine.id, ["abort"], timeout=timeout)


@pytest.mark.parametrize("asynchronous", [False, True])
async def test_stream_exec_enforces_wire_timeout(asynchronous):
    def handler(*args):
        yield {"output": b"started\n"}
        time.sleep(1.2)
        yield {"output": b"late success\n", "code": 0}

    with Control(stream_handler=handler) as plane:
        if asynchronous:
            async with AsyncClient(plane.endpoint, api_key="test") as client:
                disk = await client.image.oci("alpine")
                machine = await client.machine.create(disk.id, wait=True)
                began = time.monotonic()
                with pytest.raises(VirtaxError, match="ran too long"):
                    await client.machine.exec(machine.id, ["slow"], timeout=0.01)
        else:
            with connect(plane.endpoint, api_key="test") as client:
                machine = client.machine.create(client.image.oci("alpine").id, wait=True)
                began = time.monotonic()
                with pytest.raises(VirtaxError, match="ran too long"):
                    client.machine.exec(machine.id, ["slow"], timeout=0.01)
        # The client rounds its command budget up to one wire second.
        assert 0.9 <= time.monotonic() - began < 2.0
