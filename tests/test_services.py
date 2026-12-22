"""Hosts, secrets and live migration, against the fake."""

import pytest

import virtax


def test_hosts(client, machine):
    host = client.host.create("app.example.com", to=(machine.id, 8080), name="app")
    assert host.hostname == "app.example.com"
    assert host.to.machine == machine.id
    assert client.host.get(host.id).id == host.id
    assert [each.id for each in client.host.list(machine=machine.id)] == [host.id]
    assert client.host.ready(host.id).ready

    assert client.host.update(host.id, name="renamed").name == "renamed"
    assert client.host.point(host.id, to=(machine.id, 9090)).to.port == 9090
    assert list(getattr(client.host.allow(host.id, ["203.0.113.0/24"]), "from")) == [
        "203.0.113.0/24"
    ]
    assert client.host.certify(host.id, issuer="letsencrypt").certificate
    assert client.host.proxy_protocol(host.id, True).proxy_protocol

    client.host.remove(host.id)
    with pytest.raises(virtax.VirtaxError):
        client.host.get(host.id)


def test_secrets_go_in_and_never_come_back(client):
    store = client.secret.create_store(name="api", secrets={"DB": "postgres://db/app"})
    assert store.id.startswith("sto_")
    client.secret.set(store.id, "TOKEN", "s3cret")
    client.secret.set_all(store.id, {"A": "1", "B": "2"})
    names = {each.name for each in client.secret.list(store.id).secrets}
    assert names == {"DB", "TOKEN", "A", "B"}

    seen = client.secret.get(store.id, "TOKEN")
    assert seen.name == "TOKEN"
    assert not hasattr(seen, "value"), "a secret's value never comes back out"

    client.secret.remove(store.id, "A")
    assert {each.name for each in client.secret.list(store.id).secrets} == {"DB", "TOKEN", "B"}
    assert client.secret.get_store(store.id).id == store.id
    assert client.secret.list_stores().stores

    client.secret.remove_store(store.id)
    with pytest.raises(virtax.VirtaxError) as caught:
        client.secret.get_store(store.id)
    assert caught.value.failure.class_ == "missing"


def test_move_and_bring_back(client, machine):
    moved = client.machine.move(machine.id)
    assert moved.on != machine.on
    back = client.machine.back(machine.id)
    assert back.on == machine.on
