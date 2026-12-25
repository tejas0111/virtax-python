"""Safety checks for public-port cutover and recovery."""

import pytest

import virtax_flow


def test_rejection_restores_original_target(client, machine):
    original = (machine.id, "eth0", 8080)
    port = client.port.allocate("public", "tcp", to=original)
    before = {m.id for m in client.machine.list()}
    seen = []

    def reject(url):
        seen.append(client.port.get(port.id).inside)
        return False

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        virtax_flow.canary(
            client, machine.id, {"a": ["hostname"]}, port=port.id, inside=9090, probe=reject
        )
    assert seen == [9090]
    restored = client.port.get(port.id)
    assert (restored.to, restored.net, restored.inside) == original
    assert caught.value.code == "canary-rejected"
    assert caught.value.failure.fields["restored_target"] == original
    assert {m.id for m in client.machine.list()} == before


@pytest.mark.parametrize("silent", [False, True])
def test_failed_restore_preserves_both_machines(client, machine, monkeypatch, silent):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    point = client.port.point

    def fail_restore(port, *, to):
        if to[0] == machine.id:
            if silent:
                return client.port.get(port)
            raise RuntimeError("restore unavailable")
        return point(port, to=to)

    def probe(url):
        raise RuntimeError("health check failed")

    monkeypatch.setattr(client.port, "point", fail_restore)
    with pytest.raises(virtax_flow.VirtaxError, match="rollback-incomplete") as caught:
        virtax_flow.canary(
            client, machine.id, {"a": ["hostname"]}, port=port.id, inside=9090, probe=probe
        )
    current = client.port.get(port.id)
    assert current.to != machine.id and current.inside == 9090
    for mid in (machine.id, current.to):
        assert client.machine.get(mid).phase == "running"
        assert mid in str(caught.value)
    assert client.point.list(of=machine.id)
    assert "health check failed" in str(caught.value)
    if not silent:
        assert "restore unavailable" in str(caught.value)


def test_commit_keeps_candidate_target(client, machine):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    with virtax_flow.canary(
        client, machine.id, {"a": ["hostname"]}, port=port.id, inside=9090, probe=lambda url: True
    ) as promotion:
        promotion.commit()
    current = client.port.get(port.id)
    assert (current.to, current.net, current.inside) == (promotion.branch.id, "eth0", 9090)
    assert client.machine.get(current.to).phase == "running"
    assert machine.id not in {m.id for m in client.machine.list()}
    assert not client.point.list(of=machine.id)
