"""Pytest fixtures for code built on Virtax.

Registered automatically (the package declares the ``pytest11`` entry
point), so a test needs no setup:

    def test_my_tool(virtax_client):
        boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
        machine = virtax_client.machine.create(boot.id, wait=True)
        assert virtax_client.machine.exec(machine.id, ["hostname"]).ok

The cluster is one per test session, like a real cluster. ``virtax_golden``
is a machine prepared once, and ``virtax_sandbox`` is a fork of it per test:
the expensive setup runs once, and every test still starts from a clean,
warm machine. Override ``virtax_golden`` in your ``conftest.py`` (keep
``scope="session"``) to install what your tests need:

    @pytest.fixture(scope="session")
    def virtax_golden(virtax_client):
        boot = virtax_client.image.oci("my-registry/my-app:test", timeout=600)
        machine = virtax_client.machine.create(boot.id, wait=True)
        run_migrations(virtax_client, machine)
        yield machine

To use the warm-VM fixtures against a real cluster, override ``virtax_client``
in your ``conftest.py`` (keep ``scope="session"``); the fake cluster fixture is
then unused:

    @pytest.fixture(scope="session")
    def virtax_client():
        with virtax_flow.connect() as client:   # VIRTAX_API and VIRTAX_API_KEY
            yield client
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import suppress

import pytest

from ..errors import VirtaxError
from .fake import Control

_SANDBOX = pytest.StashKey[tuple]()


def pytest_addoption(parser) -> None:
    parser.addoption(
        "--virtax-keep-failed",
        action="store_true",
        default=False,
        help="keep a point of a failed virtax_sandbox test and print its id",
    )


def keep_failed(client, machine, name: str):
    """Capture a point of a failed sandbox, so the failure can be restarted.

    Works for both the sync and async sandbox fixtures.
    """
    import asyncio
    import concurrent.futures
    import inspect

    def call():
        return client.machine.capture(machine.id, name=f"failed {name}"[:60], wait=True)

    if inspect.iscoroutinefunction(client.machine.capture):
        # pytest's hook is synchronous even for async tests; a dedicated
        # thread gets its own event loop instead of nesting asyncio.run().
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(call())).result(timeout=60)
    return call()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    if not item.config.getoption("--virtax-keep-failed"):
        return
    found = item.stash.get(_SANDBOX, None)
    if found is None:
        return
    client, machine = found
    try:
        point = keep_failed(client, machine, item.name)
    except VirtaxError as error:
        report.sections.append(("virtax", f"could not keep the sandbox: {error}"))
        return
    report.sections.append(
        (
            "virtax",
            f"kept point {point.id} from {machine.id}; start a machine from it "
            "with client.image.point(point) and client.machine.create(...)",
        )
    )


@pytest.fixture(scope="session")
def virtax_cluster() -> Iterator[Control]:
    """An in-memory Virtax control plane for the session, over real gRPC."""
    with Control() as cluster:
        yield cluster


@pytest.fixture(scope="session")
def virtax_client(virtax_cluster: Control):
    """A client for the ``virtax_cluster`` fixture."""
    from .. import connect

    client = connect(virtax_cluster.endpoint, api_key="test")
    try:
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def virtax_golden(virtax_client):
    """A prepared machine to fork from, made once for the session.

    Override it to prepare your own; keep ``scope="session"``.
    """
    boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
    machine = virtax_client.machine.create(boot.id, args=["sleep", "3600"], wait=True)
    try:
        yield machine
    finally:
        virtax_client.machine.stop(machine.id)
        with suppress(VirtaxError):
            virtax_client.machine.until(machine.id, "stopped", timeout=30)
        # Points hold the machine's disks; remove them before the disks go.
        for point in virtax_client.point.list(of=machine.id):
            virtax_client.point.remove(point.id)
        virtax_client.machine.remove(machine.id, disks="all")


@pytest.fixture
def virtax_sandbox(request, virtax_client, virtax_golden):
    """A fresh fork of ``virtax_golden`` for this test, removed after it.

    It resumes from the golden machine's running memory, so a test starts
    with a warm VM instead of booting one. With ``--virtax-keep-failed``, a
    failed test's sandbox is captured as a point before it is removed.
    """
    with virtax_client.machine.branches(virtax_golden.id, count=1) as made:
        request.node.stash[_SANDBOX] = (virtax_client, made[0])
        yield made[0]


@pytest.fixture
async def avirtax_client(virtax_cluster):
    """An async client for the session's cluster, per test; override for a real cluster."""
    from .. import aconnect

    client = await aconnect(virtax_cluster.endpoint, api_key="test")
    try:
        yield client
    finally:
        await client.close()


@pytest.fixture
async def avirtax_sandbox(request, avirtax_client, virtax_client, virtax_golden):
    """The async form of ``virtax_sandbox``: a warm fork, removed after the test.

    ``virtax_golden`` is session-scoped on ``virtax_client`` so its cleanup is
    reliable at session teardown. To run async warm forks against a real
    cluster, override both ``virtax_client`` (session scope) and
    ``avirtax_client`` with the same endpoint; a mismatch raises instead of
    silently forking the fake's golden.
    """
    if str(avirtax_client.endpoint) != str(virtax_client.endpoint):
        raise RuntimeError(
            "avirtax_client and virtax_client point at different clusters; "
            "override both with the same endpoint for async warm forks"
        )
    async with avirtax_client.machine.branches(virtax_golden.id, count=1) as made:
        request.node.stash[_SANDBOX] = (avirtax_client, made[0])
        yield made[0]
