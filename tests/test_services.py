"""Hosts, secrets and live migration, against the fake."""

import pytest

import virtax_flow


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
    with pytest.raises(virtax_flow.VirtaxError):
        client.host.get(host.id)


def test_secrets_go_in_and_never_come_back(client):
    store = client.secret.create_store(name="api", secrets={"DB": "postgres://db/app"})
    assert store.id.startswith("sto_")
    client.secret.set(store.id, "TOKEN", "s3cret")
    client.secret.set_all(store.id, {"A": "1", "B": "2"})   # replaces
    names = {each.name for each in client.secret.list(store.id).secrets}
    assert names == {"A", "B"}

    seen = client.secret.get(store.id, "A")
    assert seen.name == "A"
    assert not hasattr(seen, "value"), "a secret's value never comes back out"

    client.secret.remove(store.id, "A")
    assert {each.name for each in client.secret.list(store.id).secrets} == {"B"}
    assert client.secret.get_store(store.id).id == store.id
    assert client.secret.list_stores().stores

    client.secret.remove_store(store.id)
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.secret.get_store(store.id)
    assert caught.value.failure.class_ == "missing"


def test_move_and_bring_back(client, machine):
    moved = client.machine.move(machine.id)
    assert moved.on != machine.on
    back = client.machine.back(machine.id)
    assert back.on == machine.on


def test_set_all_replaces_the_store(client):
    store = client.secret.create_store(name="s", secrets={"OLD": "1", "KEEP": "2"})
    client.secret.set_all(store.id, {"NEW": "3"})
    names = {each.name for each in client.secret.list(store.id).secrets}
    assert names == {"NEW"}, "set-all replaces, it does not add"
    with pytest.raises(virtax_flow.VirtaxError):
        client.secret.get(store.id, "OLD")


def test_a_port_address_must_be_in_the_range(client, machine):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.port.allocate(
            "public", "tcp", address="192.0.2.1", to=(machine.id, "eth0", 80)
        )
    assert caught.value.failure.class_ == "conflict"


def test_a_disk_only_grows(client):
    disk = client.disk.create(1024**3, wait=True)
    assert client.disk.grow(disk.id, 2 * 1024**3).size == 2 * 1024**3
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.disk.grow(disk.id, 1024**2)
    assert caught.value.failure.class_ == "invalid"


def test_a_secret_in_use_cannot_be_removed(client):
    store = client.secret.create_store(name="s", secrets={"pw": "x"})
    credential = client.registry.create("ghcr.io", "acme", secret=client.secret.ref(store.id, "pw"))

    seen = client.secret.get(store.id, "pw")
    assert list(seen.used_by) == [credential.id]
    assert list(client.secret.list(store.id).secrets[0].used_by) == [credential.id]

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.secret.remove(store.id, "pw")
    assert caught.value.failure.code == "secret-in-use"
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.secret.remove_store(store.id)
    assert caught.value.failure.code == "store-in-use"

    client.registry.remove(credential.id)
    client.secret.remove_store(store.id)


def test_the_guest_and_host_service_catalog(client):
    guests = client.guest_service.list()
    assert [each.name for each in guests] == ["echo"]
    assert client.guest_service.get("echo").image
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.guest_service.get("missing")
    assert caught.value.failure.class_ == "missing"

    hosts = client.host_service.list()
    assert [each.name for each in hosts] == ["metrics"]
    assert client.host_service.get("metrics").at
    with pytest.raises(virtax_flow.VirtaxError):
        client.host_service.get("missing")


def test_the_leadership_stream_names_a_leader(client):
    stream = client.cluster.leadership()
    try:
        first = next(stream)
    finally:
        stream.close()
    assert first.leader.name
