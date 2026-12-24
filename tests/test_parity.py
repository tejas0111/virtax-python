"""A parity check: sync and async clients expose the same namespace methods.

The two clients are hand-maintained, so this test is the guard against drift.
Every fix in one client that has a counterpart in the other must land in both,
or the gate shows exactly which method is missing.
"""

import asyncio

import virtax_flow
from virtax_flow.testing import Control


def _methods(group) -> set[str]:
    return {
        name
        for name in dir(group)
        if not name.startswith("_") and callable(getattr(group, name))
    }


async def _async_client(endpoint):
    return await virtax_flow.aconnect(endpoint, api_key="test")


def test_sync_and_async_namespaces_match():
    with Control() as cluster:
        sync = virtax_flow.connect(cluster.endpoint, api_key="test")
        async_client = asyncio.run(_async_client(cluster.endpoint))
        try:
            namespaces = [
                name
                for name in dir(sync)
                if not name.startswith("_")
                and hasattr(async_client, name)
                and not callable(getattr(sync, name))
            ]
            assert len(namespaces) >= 20
            differences = {}
            for name in namespaces:
                left, right = _methods(getattr(sync, name)), _methods(
                    getattr(async_client, name)
                )
                if left != right:
                    differences[name] = {
                        "sync only": sorted(left - right),
                        "async only": sorted(right - left),
                    }
            assert not differences, f"sync/async drift: {differences}"
        finally:
            sync.close()
            asyncio.run(async_client.close())
