"""Round-two counterexamples, exercised against the local simulated plane."""

import asyncio
import subprocess
import sys

import pytest
from test_capacity_gate import Stub, codes
from test_certify import _detached_point

from virtax_flow.__main__ import main
from virtax_flow.aio import AsyncClient
from virtax_flow.certify import certify_points
from virtax_flow.client import Client
from virtax_flow.promote import acanary, canary
from virtax_flow.testing import Control


@pytest.mark.parametrize("rules", [13, 15])
def test_existing_hidden_layers_cannot_prove_n_minus_one_fit(rules):
    s = Stub()
    s.v.rules = rules
    gib = 1 << 30
    for worker in s.members:
        worker.memory_total = 8 * gib
        worker.memory_in_use = worker.memory_given = 2 * gib
    s.points["pnt_a"].shape.memory = 2 * gib
    report = s.run()
    # Existing machine + its underlayer + candidate layer + two candidate
    # machines require 10 GiB on an 8 GiB survivor with this public inventory.
    assert report["decision"] == "unknown"
    assert "existing_layer_accounting_unavailable" in codes(report)
    assert all(w["slots_exact"] is None and w["slots_known"] == 0
               for w in report["workers"])
    assert all(row["warm"]["status"] == "unknown" for row in report["scenarios"])


@pytest.mark.parametrize("stage", ["disk", "machine"])
def test_certification_setup_interrupt_preserves_ownership(client, monkeypatch, stage):
    point = _detached_point(client)
    before = {disk.id for disk in client.disk.list()}
    original_until = client.machine.until
    interrupted = False

    def interrupt(*args, **kwargs):
        nonlocal interrupted
        if not interrupted:
            interrupted = True
            raise KeyboardInterrupt("injected setup interruption")
        return original_until(*args, **kwargs)

    if stage == "disk":
        monkeypatch.setattr(client.disk, "ready", interrupt)
    else:
        monkeypatch.setattr(client.machine, "until", interrupt)
    with pytest.raises(KeyboardInterrupt, match="injected setup"):
        certify_points(client, point_ids=[point.id])
    assert client.machine.list() == []
    assert {disk.id for disk in client.disk.list()} == before
    assert client.point.get(point.id).id == point.id


@pytest.mark.parametrize("interruption", [KeyboardInterrupt, SystemExit])
def test_sync_health_interrupt_restores_route_and_cleans(client, interruption):
    net = client.network.create()
    machine = client.machine.create(
        client.image.oci("alpine").id, args=["sleep", "3600"],
        devices=[client.machine.device.net("eth0", net.id)], wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    before = {disk.id for disk in client.disk.list()}

    def probe(url):
        raise interruption("injected probe interruption")

    with pytest.raises(interruption, match="injected probe"):
        canary(client, machine.id, {"a": ["hostname"]}, port=port.id, probe=probe)
    assert client.port.get(port.id).to == machine.id
    assert [m.id for m in client.machine.list()] == [machine.id]
    assert client.point.list(of=machine.id) == []
    assert {disk.id for disk in client.disk.list()} == before


@pytest.mark.parametrize("repeat", [False, True])
async def test_async_cancel_during_loser_teardown_joins_cleanup(monkeypatch, repeat):
    with Control() as plane:
        async with AsyncClient(plane.endpoint, "test") as client:
            net = await client.network.create()
            disk = await client.image.oci("alpine")
            machine = await client.machine.create(
                disk.id, args=["sleep", "3600"],
                devices=[client.machine.device.net("eth0", net.id)], wait=True,
            )
            port = await client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
            before = {d.id for d in await client.disk.list()}
            entered, release = asyncio.Event(), asyncio.Event()
            original_stop = client.machine.stop

            async def blocked_stop(mid, **kwargs):
                if not entered.is_set() and mid != machine.id:
                    entered.set()
                    await release.wait()
                return await original_stop(mid, **kwargs)

            monkeypatch.setattr(client.machine, "stop", blocked_stop)
            task = asyncio.create_task(acanary(
                client, machine.id, {"a": ["hostname"], "b": ["hostname"]},
                port=port.id, probe=lambda _: True,
            ))
            await asyncio.wait_for(entered.wait(), 10)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()  # cancellation waits for owned teardown
            if repeat:
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 10)
            assert [m.id for m in await client.machine.list()] == [machine.id]
            assert await client.point.list(of=machine.id) == []
            assert {d.id for d in await client.disk.list()} == before
            assert (await client.port.get(port.id)).to == machine.id


def test_certify_cli_honors_environment_key_and_closes(monkeypatch, capsys):
    import virtax_flow.__main__ as cli

    with Control(api_key="fixture-only-secret") as plane:
        with Client(plane.endpoint, "fixture-only-secret") as seed:
            point = _detached_point(seed)
        monkeypatch.setenv("VIRTAX_API_KEY", "fixture-only-secret")
        closed = []

        class TrackedClient(Client):
            def close(self):
                closed.append(True)
                super().close()

        monkeypatch.setattr(cli, "Client", TrackedClient)
        assert main(["certify", point.id, "--api", plane.endpoint, "--no-fresh-write"]) == 1
        output = capsys.readouterr().out
        assert "invariant_failed" in output  # authenticated setup succeeded
        assert "Forbidden" not in output
        assert closed == [True]


def test_alternate_certify_entrypoint_exits_nonzero():
    result = subprocess.run(
        [sys.executable, "-B", "-m", "virtax_flow.certify", "pnt_missing"],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert "[FAIL] pnt_missing: setup_failed" in result.stdout


@pytest.mark.parametrize("command", ["doctor", "conformance"])
def test_diagnostic_simulation_ignores_ambient_target(command, monkeypatch, capsys):
    monkeypatch.setenv("VIRTAX_API", "invalid://ambient")
    assert main([command, "--simulate"]) == 0
    assert "FAIL" not in capsys.readouterr().out


@pytest.mark.parametrize("command", ["doctor", "conformance"])
def test_diagnostic_simulation_reports_invalid_endpoint(command, capsys):
    assert main([command, "--simulate", "--api", "invalid://explicit"]) == 1
    assert "FAIL" in capsys.readouterr().out
