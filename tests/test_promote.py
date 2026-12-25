"""Blue-green canary promotion on forks."""

import pytest

import virtax_flow


def _migration(command, input_, machine):
    """A workload model: a succeeds, b fails."""
    import time

    if command[0] != "migrate":
        return {"output": b"", "code": 0}
    variant = command[-1]
    time.sleep(0.05 if variant == "a" else 0.01)
    if variant == "b":
        return {"output": b"constraint\n", "code": 1}
    return {"output": b"ok\n", "code": 0}


@pytest.fixture
def cluster():
    from virtax_flow.testing import Control

    with Control(exec_handler=_migration) as running:
        yield running


def test_a_canary_promotes_the_winner_and_commits(client, machine):
    network = client.network.create(name="canary-net")
    production = client.machine.create(
        client.image.oci("docker.io/library/busybox:1.37").id,
        args=["sleep", "infinity"],
        devices=[client.machine.device.net("eth0", network.id)],
        name="production",
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(production.id, "eth0", 8080))
    plans = {"a": ["migrate", "a"], "b": ["migrate", "b"]}
    seen = []

    with virtax_flow.canary(
        client, production.id, plans, port=port.id, probe=lambda url: seen.append(url) or True
    ) as promotion:
        assert promotion.url == port.url
        assert seen == [port.url]
        assert client.port.get(port.id).to == promotion.branch.id
        assert promotion.branch.id != production.id
        promotion.commit()

    # The old production machine is gone; the branch is the new production.
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.get(production.id)
    assert client.machine.get(promotion.branch.id).phase == "running"
    assert client.port.get(port.id).to == promotion.branch.id


def test_a_rejected_probe_rolls_back_to_production(client, machine):
    network = client.network.create(name="canary-net")
    production = client.machine.create(
        client.image.oci("docker.io/library/busybox:1.37").id,
        args=["sleep", "infinity"],
        devices=[client.machine.device.net("eth0", network.id)],
        name="production",
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(production.id, "eth0", 8080))
    before = {each.id for each in client.machine.list()}

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        virtax_flow.canary(
            client,
            production.id,
            {"a": ["migrate", "a"]},
            port=port.id,
            probe=lambda url: False,
        )
    assert caught.value.code == "canary-rejected"
    assert client.port.get(port.id).to == production.id
    assert {each.id for each in client.machine.list()} == before


def test_commit_never_rolls_back_on_a_partial_failure(client, machine, monkeypatch):
    def broken_remove(*args, **options):
        raise virtax_flow.VirtaxError(
            virtax_flow.Failure("conflict", "disk-in-use", "still held")
        )

    monkeypatch.setattr(client.machine, "remove", broken_remove)
    network = client.network.create(name="canary-net")
    production = client.machine.create(
        client.image.oci("docker.io/library/busybox:1.37").id,
        args=["sleep", "infinity"],
        devices=[client.machine.device.net("eth0", network.id)],
        name="production",
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(production.id, "eth0", 8080))
    with (
        pytest.raises(virtax_flow.VirtaxError, match="commit-incomplete") as caught,
        virtax_flow.canary(
            client,
            production.id,
            {"a": ["migrate", "a"]},
            port=port.id,
            probe=lambda url: True,
        ) as promotion,
    ):
        promotion.commit()
    assert not promotion.committed
    assert "disk-in-use" in str(caught.value)
    assert production.id in str(caught.value)
    assert promotion.branch.id in str(caught.value)
    assert client.port.get(port.id).to == promotion.branch.id
    assert client.machine.get(promotion.branch.id).phase == "running"


async def test_async_canary_promotes_and_rolls_back(aclient):
    network = await aclient.network.create(name="async-canary-net")
    production = await aclient.machine.create(
        (await aclient.image.oci("docker.io/library/busybox:1.37")).id,
        devices=[aclient.machine.device.net("eth0", network.id)],
        name="production",
        wait=True,
    )
    port = await aclient.port.allocate(
        "public", "tcp", to=(production.id, "eth0", 8080)
    )
    probes = []

    async def probe(url):
        probes.append(url)
        return True

    async with await virtax_flow.acanary(
        aclient,
        production.id,
        {"a": ["hostname"], "b": ["echo", "hi"]},
        port=port.id,
        probe=probe,
    ) as promotion:
        assert probes == [port.url]
        assert (await aclient.port.get(port.id)).to == promotion.branch.id
        await promotion.acommit()

    with pytest.raises(virtax_flow.VirtaxError):
        await aclient.machine.get(production.id)
    assert (await aclient.port.get(port.id)).to == promotion.branch.id


async def test_async_canary_rolls_back_on_rejected_probe(aclient):
    network = await aclient.network.create(name="async-canary-rollback")
    production = await aclient.machine.create(
        (await aclient.image.oci("docker.io/library/busybox:1.37")).id,
        devices=[aclient.machine.device.net("eth0", network.id)],
        name="production",
        wait=True,
    )
    port = await aclient.port.allocate(
        "public", "tcp", to=(production.id, "eth0", 8080)
    )
    with pytest.raises(virtax_flow.VirtaxError, match="canary-rejected"):
        async with await virtax_flow.acanary(
            aclient, production.id, {"a": ["hostname"]},
            port=port.id, inside=9090, probe=lambda url: False,
        ):
            pass
    restored = await aclient.port.get(port.id)
    assert (restored.to, restored.net, restored.inside) == (production.id, "eth0", 8080)
