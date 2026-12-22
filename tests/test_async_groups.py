"""The async forms of the newest control groups, against the fake."""



async def test_every_new_group_has_an_async_form(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    gateway = await aclient.gateway.create(
        "public", to=machine.id, keys=["ssh-ed25519 AAAADemo"], name="gw"
    )
    assert (await aclient.gateway.get(gateway.id)).id == gateway.id
    assert [each.id for each in await aclient.gateway.list()] == [gateway.id]
    assert (await aclient.gateway.update(gateway.id, name="renamed")).name == "renamed"
    key = await aclient.gateway.authorize(gateway.id, "ssh-ed25519 BBBBDemo")
    assert (await aclient.gateway.revoke(gateway.id, key.id)).revoked == key.id
    assert not (await aclient.gateway.point(gateway.id)).HasField("to")
    assert list(getattr(await aclient.gateway.allow(gateway.id, ["10.0.0.0/8"]), "from")) == [
        "10.0.0.0/8"
    ]
    await aclient.gateway.remove(gateway.id)

    zone = await aclient.zone.create("example.com")
    changed = await aclient.zone.set(zone.id, "www.example.com", "a", ["203.0.113.10"])
    assert changed.records[0].name == "www.example.com"
    assert list((await aclient.zone.unset(zone.id, "www.example.com", "a")).records) == []
    assert (await aclient.zone.get(zone.id)).id == zone.id
    assert [each.id for each in await aclient.zone.list()] == [zone.id]
    assert (await aclient.zone.update(zone.id, name="renamed")).name == "renamed"
    await aclient.zone.remove(zone.id)

    store = await aclient.secret.create_store(name="tls", secrets={"cert": "PEM", "key": "KEY"})
    given = await aclient.certificate.given(
        aclient.secret.ref(store.id, "cert"), aclient.secret.ref(store.id, "key")
    )
    assert given.id.startswith("crt_")
    issued = await aclient.certificate.issue(["app.example.com"], "default")
    assert (await aclient.certificate.get(issued.id)).id == issued.id
    assert {each.id for each in await aclient.certificate.list()} == {given.id, issued.id}
    assert (await aclient.certificate.update(issued.id, name="renamed")).name == "renamed"
    assert (await aclient.certificate.ready(issued.id)).id == issued.id
    assert (await aclient.certificate.renew(issued.id)).id == issued.id
    await aclient.certificate.remove(issued.id)
    assert (await aclient.cluster.node("worker-1")).member.node.worker.name == "worker-1"
    assert [each.name for each in await aclient.guest_service.list()] == ["echo"]
    assert (await aclient.guest_service.get("echo")).name == "echo"
    assert [each.name for each in await aclient.host_service.list()] == ["metrics"]
    assert (await aclient.issuer.list()).default == "default"
    assert (await aclient.issuer.get("default")).issuer.ca.name == "default"

    credential = await aclient.registry.create("ghcr.io", "acme", password="x")
    assert (await aclient.registry.get(credential.id)).registry == "ghcr.io"
    assert [each.id for each in await aclient.registry.list()] == [credential.id]
    assert (await aclient.registry.update(credential.id, username="other")).username == "other"
    await aclient.registry.remove(credential.id)

    assert (await aclient.license.install("DEMO")).WhichOneof("state") == "valid"
    assert (await aclient.license.get()).WhichOneof("state") == "valid"
    assert (await aclient.license.remove()).WhichOneof("state") == "none"
    assert (await aclient.usage.get()).sent is False


async def test_async_node_management(aclient):
    joined = await aclient.cluster.join("worker-3", "worker", "10.255.255.253")
    assert joined.node.worker.name == "worker-3"
    assert (await aclient.cluster.drain("worker-3")).membership == 2     # DRAINED
    assert (await aclient.cluster.undrain("worker-3")).membership == 0    # SERVING
    assert (await aclient.cluster.exclude("worker-3")).placement == 1     # EXCLUDED
    assert (await aclient.cluster.include("worker-3")).placement == 0     # INCLUDED
    assert (await aclient.cluster.leave("worker-3")).left == "worker-3"


async def test_async_host_and_secret_updates(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    host = await aclient.host.create("app.example.com", to=(machine.id, 80))
    assert (await aclient.host.update(host.id, name="renamed")).name == "renamed"
    assert (await aclient.host.point(host.id, to=(machine.id, 8080))).to.port == 8080
    assert list(getattr(await aclient.host.allow(host.id, ["10.0.0.0/8"]), "from")) == [
        "10.0.0.0/8"
    ]
    assert (await aclient.host.certify(host.id, issuer="default")).certificate
    assert (await aclient.host.proxy_protocol(host.id, True)).proxy_protocol

    store = await aclient.secret.create_store(name="s", secrets={"A": "1"})
    await aclient.secret.set_all(store.id, {"B": "2"})   # replaces
    assert {each.name for each in (await aclient.secret.list(store.id)).secrets} == {"B"}
    assert (await aclient.secret.get(store.id, "B")).name == "B"
    assert (await aclient.secret.update_store(store.id, name="renamed")).name == "renamed"
    await aclient.secret.remove(store.id, "B")
    assert (await aclient.secret.get_store(store.id)).id == store.id
    await aclient.secret.remove_store(store.id)


async def test_async_leadership_stream_names_a_leader(aclient):
    stream = aclient.cluster.leadership()
    try:
        first = await anext(stream)
    finally:
        await stream.aclose()
    assert first.leader.name
