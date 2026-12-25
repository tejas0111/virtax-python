"""The remaining control API groups, against the fake: gateways, zones,
certificates and issuers, registry credentials, licenses and usage reports."""

import pytest

import virtax_flow
from virtax_flow._pb.virtax.cluster import ingress_pb2 as ingress_model


def test_gateways(client, machine):
    key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoOnlyForTheFake"
    gateway = client.gateway.create("public", to=machine.id, keys=[key], name="gw")
    assert gateway.id.startswith("gtw_")
    assert gateway.to == machine.id
    assert [each.key for each in gateway.keys] == [key]
    assert client.gateway.get(gateway.id).id == gateway.id
    assert [each.id for each in client.gateway.list(machine=machine.id)] == [gateway.id]

    authorized = client.gateway.authorize(
        gateway.id, "ssh-ed25519 AAAAC3NzaSecond", users=["root"], name="ada"
    )
    assert authorized.users == ["root"]
    assert client.gateway.revoke(gateway.id, authorized.id).revoked == authorized.id

    pointed = client.gateway.point(gateway.id)
    assert not pointed.HasField("to")
    allowed = client.gateway.allow(gateway.id, ["203.0.113.0/24"])
    assert list(getattr(allowed, "from")) == ["203.0.113.0/24"]
    assert client.gateway.update(gateway.id, name="renamed").name == "renamed"

    client.gateway.remove(gateway.id)
    with pytest.raises(virtax_flow.VirtaxError):
        client.gateway.get(gateway.id)


def test_zones(client):
    zone = client.zone.create("example.com")
    assert zone.domain == "example.com"
    assert zone.name_servers

    changed = client.zone.set(
        zone.id, "www.example.com", "a", ["203.0.113.10"], ttl=300
    )
    record = changed.records[0]
    assert record.name == "www.example.com"
    assert record.kind == ingress_model.RecordKind.RECORD_KIND_A
    assert list(record.values) == ["203.0.113.10"]
    assert record.ttl == 300

    cleared = client.zone.unset(zone.id, "www.example.com", "a")
    assert list(cleared.records) == []
    assert [each.id for each in client.zone.list()] == [zone.id]
    assert client.zone.update(zone.id, name="renamed").name == "renamed"
    client.zone.remove(zone.id)
    with pytest.raises(virtax_flow.VirtaxError):
        client.zone.get(zone.id)


def test_certificates_and_issuers(client):
    store = client.secret.create_store(name="tls", secrets={"cert": "PEM", "key": "KEY"})
    given = client.certificate.given(
        client.secret.ref(store.id, "cert"), client.secret.ref(store.id, "key"), name="given"
    )
    assert given.state == ingress_model.Certificate.State.STATE_ISSUED

    issued = client.certificate.issue(["app.example.com"], "default", name="issued")
    assert list(issued.hostnames) == ["app.example.com"]
    assert issued.issuer.issuer == "default"
    assert [each.id for each in client.certificate.list(issuer="default")] == [issued.id]
    assert client.certificate.update(issued.id, name="renamed").name == "renamed"
    assert client.certificate.ready(issued.id).id == issued.id
    assert client.certificate.renew(issued.id).id == issued.id
    client.certificate.remove(issued.id)

    assert client.issuer.list().default == "default"
    assert client.issuer.get("default").issuer.ca.name == "default"


def test_registry_credentials(client):
    made = client.registry.create("ghcr.io", "acme", password="s3cret", name="ghcr")
    assert made.registry == "ghcr.io"
    assert made.username == "acme"
    assert client.registry.get(made.id).id == made.id
    assert [each.id for each in client.registry.list(registry="ghcr.io")] == [made.id]
    updated = client.registry.update(made.id, username="other", password="new", name="renamed")
    assert updated.username == "other"
    assert updated.name == "renamed"
    assert client.registry.list(registry="docker.io") == []
    client.registry.remove(made.id)
    with pytest.raises(virtax_flow.VirtaxError):
        client.registry.get(made.id)


def test_license_and_usage(client):
    assert client.license.get().WhichOneof("state") == "none"
    installed = client.license.install("LICENSE-TEXT-DEMO")
    assert installed.WhichOneof("state") == "valid"
    assert client.license.get().valid.license.id == "lic_demo"
    assert client.license.remove().WhichOneof("state") == "none"

    report = client.usage.get()
    assert report.sent is False


def test_cluster_totals_and_pool_track_state(client, machine):
    totals = client.cluster.totals()
    assert totals.workers == 2
    assert totals.machines >= 1
    assert totals.cpus >= 1
    assert totals.memory > 0
    assert totals.pool > 0
    client.machine.capture(machine.id, wait=True)
    with_totals = client.cluster.totals()
    assert with_totals.pool_used > totals.pool_used
    pool = client.cluster.pool()
    assert pool.reserve > 0
    assert any(volume.volume for volume in pool.volumes)
