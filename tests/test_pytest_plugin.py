"""The pytest fixtures, used as a user would."""

import virtax_flow


def test_the_cluster_fixture_gives_a_running_fake(virtax_cluster):
    assert virtax_cluster.endpoint.startswith("127.0.0.1:")
    client = virtax_flow.connect(virtax_cluster.endpoint, api_key="test")
    try:
        assert client.cluster.version().build == "virtax-fake"
    finally:
        client.close()


def test_the_client_fixture_is_connected(virtax_client):
    network = virtax_client.network.create(name="from-a-fixture")
    assert network.id.startswith("net_")
    boot = virtax_client.image.oci("docker.io/library/busybox:1.37")
    machine = virtax_client.machine.create(boot.id, wait=True)
    assert machine.phase == "running"


def test_the_golden_machine_is_one_for_the_session(virtax_client, virtax_golden):
    # Session scope: the same machine for every test, not a boot per test.
    assert virtax_client.machine.get(virtax_golden.id).id == virtax_golden.id


def test_the_sandbox_is_a_warm_fork(virtax_client, virtax_golden, virtax_sandbox):
    assert virtax_sandbox.id != virtax_golden.id
    assert virtax_sandbox.phase == "running"
    virtax_client.machine.fs.write(virtax_sandbox.id, "/scratch", "mine")
    assert virtax_client.machine.fs.read_text(virtax_sandbox.id, "/scratch") == "mine"
    # The golden machine never saw the sandbox's write.
    assert [each.path for each in virtax_client.machine.fs.list(virtax_golden.id, "/")] == []


def test_a_sandbox_has_the_golden_state(virtax_client, virtax_golden, virtax_sandbox):
    virtax_client.machine.fs.write(virtax_golden.id, "/golden", "kept")
    with virtax_client.machine.branches(virtax_golden.id, count=1) as (second,):
        assert virtax_client.machine.fs.read_text(second.id, "/golden") == "kept"
    assert virtax_sandbox.id != virtax_golden.id


async def test_the_async_sandbox_is_a_warm_fork(
    avirtax_client, avirtax_golden, avirtax_sandbox
):
    assert avirtax_sandbox.id != avirtax_golden.id
    assert avirtax_sandbox.phase == "running"
    await avirtax_client.machine.fs.write(avirtax_sandbox.id, "/scratch", "mine")
    assert (
        await avirtax_client.machine.fs.read_text(avirtax_sandbox.id, "/scratch")
        == "mine"
    )
    assert b"/scratch" not in [
        each.path for each in await avirtax_client.machine.fs.list(avirtax_golden.id, "/")
    ]


async def test_async_golden_is_shared_and_follows_avirtax_client(
    request, avirtax_client, avirtax_golden, avirtax_sandbox
):
    from virtax_flow.testing.pytest_plugin import _ASYNC_GOLDEN

    cached = request.session.stash.get(_ASYNC_GOLDEN, None)
    assert cached is not None and cached[1] == avirtax_golden.id
    assert (await avirtax_client.machine.get(avirtax_golden.id)).phase == "running"
    assert avirtax_sandbox.id != avirtax_golden.id


def test_a_failed_sandbox_can_be_kept(virtax_client, virtax_sandbox):
    from virtax_flow.testing.pytest_plugin import keep_failed

    point = keep_failed(virtax_client, virtax_sandbox, "a failing test")
    try:
        assert point.of == virtax_sandbox.id
    finally:
        virtax_client.point.remove(point.id)
