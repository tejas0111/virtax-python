"""Blue-green canary promotion on forks."""

import pytest

import virtax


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
    from virtax.testing import Control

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

    with virtax.canary(
        client, production.id, plans, port=port.id, probe=lambda url: seen.append(url) or True
    ) as promotion:
        assert promotion.url == port.url
        assert seen == [port.url]
        assert client.port.get(port.id).to == promotion.branch.id
        assert promotion.branch.id != production.id
        promotion.commit()

    # The old production machine is gone; the branch is the new production.
    with pytest.raises(virtax.VirtaxError):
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

    with pytest.raises(virtax.VirtaxError) as caught:
        virtax.canary(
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
        raise virtax.VirtaxError(
            virtax.Failure("conflict", "disk-in-use", "still held")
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
        pytest.raises(virtax.VirtaxError),
        virtax.canary(
            client,
            production.id,
            {"a": ["migrate", "a"]},
            port=port.id,
            probe=lambda url: True,
        ) as promotion,
    ):
        promotion.commit()
    assert client.port.get(port.id).to == promotion.branch.id
    assert client.machine.get(promotion.branch.id).phase == "running"
