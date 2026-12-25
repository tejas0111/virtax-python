import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from virtax_flow.client import Client
from virtax_flow.fleet_live import run_fleet_cut_proof
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.testing import Control


@pytest.fixture
def client():
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service("virtax-flow", hooks=[])
        cluster.register_guest_service("virtax-flow", GuestServiceCore())
        yield client


def assert_clean(client, result):
    assert result["cleanup_ok"] and result["cleanup_errors"] == []
    assert not client.machine.list()
    assert not client.point.list()
    assert not client.disk.list()


def test_consistent_cut_has_guest_evidence(client):
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["status"] == "consistent", result
    assert result["backend"]["simulated"] is True
    assert result["cut_id"] == result["report"]["cut_id"]
    assert len(set(result["points"].values())) == 3
    assert [h["machine"] for h in result["hooks"]] == result["machines"] == list(result["points"])
    assert all(h["quiesce_ok"] and h["resume_ok"] for h in result["hooks"])
    assert_clean(client, result)


def test_unregistered_service_skips_boot(monkeypatch):
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        monkeypatch.setattr(client.disk, "from_image", lambda image: pytest.fail("unexpected boot"))
        result = run_fleet_cut_proof(client)
        assert result["status"] == "unavailable" and "virtax-flow" in result["note"]
        assert not result["machines"] and not result["points"] and not result["hooks"]
        assert result["report"] is None
        assert_clean(client, result)


def test_partial_create_releases_disks_and_machines(client, monkeypatch):
    create = client.machine.create

    def fail_second(*args, **kwargs):
        if kwargs["name"] == "fleet-b":
            raise RuntimeError("placement failed")
        return create(*args, **kwargs)

    monkeypatch.setattr(client.machine, "create", fail_second)
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["status"] == "failed" and "placement failed" in str(result["errors"])
    assert len(result["machines"]) == 1
    assert_clean(client, result)


def test_wrong_cut_audit_invalidates_success(client, monkeypatch):
    call = client.machine.call

    def stale(mid, service, method, *args, **kwargs):
        reply = call(mid, service, method, *args, **kwargs)
        if method.endswith("/Hooks"):
            data = json.loads(reply)
            for entry in data["audit"]:
                entry["cut"] = "other"
            return json.dumps(data).encode()
        return reply

    monkeypatch.setattr(client.machine, "call", stale)
    result = run_fleet_cut_proof(client, image="alpine", timeout=5)
    assert result["report"]["status"] == "consistent"
    assert result["status"] == "failed" and result["errors"]
    assert len(result["hooks"]) == 3 and not any(h["resume_ok"] for h in result["hooks"])
    assert_clean(client, result)


def test_capture_rollback_preserves_existing_resources():
    with Control() as cluster, Client(cluster.endpoint, "test") as client:
        cluster.define_guest_service("virtax-flow", hooks=[])
        cluster.register_guest_service("virtax-flow", GuestServiceCore())
        disk = client.image.oci("alpine")
        machine = client.machine.create(disk.id, wait=True)
        point = client.machine.capture(machine.id, wait=True)
        cluster.fail_next_point("broken")
        result = run_fleet_cut_proof(client, image="alpine", timeout=5)
        assert result["status"] == "failed" and "broken" in str(result["errors"])
        assert result["report"]["status"] == "capture-failed" and result["cleanup_ok"]
        assert [m.id for m in client.machine.list()] == [machine.id]
        assert [p.id for p in client.point.list()] == [point.id]
        assert [d.id for d in client.disk.list()] == [disk.id]


def test_script_rejects_fake_endpoint(tmp_path, client):
    path = tmp_path / "fleet-cut.json"
    result = subprocess.run(
        [
            sys.executable,
            "scripts/live_fleet_cut.py",
            "--json",
            str(path),
            "--api",
            client.endpoint.target,
            "--api-key",
            "test",
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2 and "real cluster" in result.stderr
    assert not path.exists()


def test_script_requires_api(tmp_path):
    path = tmp_path / "fleet-cut.json"
    result = subprocess.run(
        [sys.executable, "scripts/live_fleet_cut.py", "--json", str(path)],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k not in ("VIRTAX_API", "VIRTAX_API_KEY")},
    )
    assert result.returncode == 2 and "VIRTAX_API" in result.stderr
    assert not path.exists()
