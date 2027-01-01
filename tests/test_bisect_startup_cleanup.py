"""Ownership starts at disk allocation, not at successful startup."""

import asyncio
from unittest.mock import patch

import grpc
import pytest

from virtax_flow import connect
from virtax_flow.aio import connect as aconnect
from virtax_flow.bisect import abisect, bisect
from virtax_flow.errors import Failure, VirtaxError
from virtax_flow.testing import Control


@pytest.mark.parametrize("option,value", [
    ("max_points", "2"), ("max_points", {}), ("max_points", True),
    ("segment_size", "2"), ("segment_size", 0), ("image", []),
    ("name", []), ("strategy", []),
])
def test_invalid_options_are_rejected_before_allocation(client, option, value):
    options = {"image": "busybox", option: value}
    with pytest.raises(ValueError):
        bisect(client, [["true"]], ["true"], **options)
    assert client.machine.list() == []
    assert client.disk.list() == []


@pytest.mark.parametrize("option,value", [
    ("max_points", "2"), ("segment_size", {}), ("image", []), ("strategy", []),
])
async def test_async_invalid_options_are_rejected_before_allocation(aclient, option, value):
    options = {"image": "busybox", option: value}
    with pytest.raises(ValueError):
        await abisect(aclient, [["true"]], ["true"], **options)
    assert await aclient.machine.list() == []
    assert await aclient.disk.list() == []


@pytest.mark.parametrize("strategy", ["checkpointed", "auto"])
@pytest.mark.parametrize("stage", ["create", "startup", "disk-ready"])
def test_sync_startup_failure_cleans_resources(strategy, stage):
    with Control() as plane, connect(plane.endpoint, "test") as client:
        error = VirtaxError(Failure("unavailable", "timed-out", "startup timed out"))
        if stage == "create":
            plane.fail_next("Machine.Create", grpc.StatusCode.INVALID_ARGUMENT)
            target, attribute = client.machine, "create"
            effect = client.machine.create
        else:
            target, attribute = (client.disk, "ready") if stage == "disk-ready" else (client.machine, "until")
            effect = error
        with patch.object(target, attribute, side_effect=effect), pytest.raises(VirtaxError):
            bisect(client, [["true"]], ["true"], image="busybox", strategy=strategy)
        assert client.machine.list() == []
        assert client.disk.list() == []
        assert client.point.list() == []


@pytest.mark.parametrize("strategy", ["checkpointed", "auto"])
@pytest.mark.parametrize("stage", ["create", "startup", "disk-ready", "cancel"])
async def test_async_startup_failure_cleans_resources(strategy, stage):
    with Control() as plane:
        async with await aconnect(plane.endpoint, "test") as client:
            error = VirtaxError(Failure("unavailable", "timed-out", "startup timed out"))
            entered = asyncio.Event()

            async def stalled(*args, **kwargs):
                entered.set()
                await asyncio.Event().wait()

            if stage == "create":
                plane.fail_next("Machine.Create", grpc.StatusCode.INVALID_ARGUMENT)
                target, attribute = client.machine, "create"
                effect = client.machine.create
            else:
                target, attribute = (client.disk, "ready") if stage == "disk-ready" else (client.machine, "until")
                effect = stalled if stage == "cancel" else error
            with patch.object(target, attribute, side_effect=effect):
                if stage == "cancel":
                    task = asyncio.create_task(abisect(client, [["true"]], ["true"], image="busybox", strategy=strategy))
                    await asyncio.wait_for(entered.wait(), 2)
                    task.cancel()
                    with patch.object(client.machine, "until", side_effect=error), pytest.raises(asyncio.CancelledError):
                        await task
                else:
                    with pytest.raises(VirtaxError):
                        await abisect(client, [["true"]], ["true"], image="busybox", strategy=strategy)
            assert await client.machine.list() == []
            assert await client.disk.list() == []
            assert await client.point.list() == []
