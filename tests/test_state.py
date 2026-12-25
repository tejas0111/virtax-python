"""Real in-guest state inspection, diffing and state-predicate bisect."""

from __future__ import annotations

import hashlib

import pytest

import virtax_flow
from virtax_flow.state import (
    StateSnapshot,
    bisect_state,
    compare_states,
    inspect_state,
    state_fidelity,
)
from virtax_flow.testing import Control, StatefulGuest

pytest.importorskip("virtax")


@pytest.fixture
def cluster():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as running:
        guest.bind(running)
        yield running


@pytest.fixture
def client(cluster):
    with virtax_flow.connect(cluster.endpoint, api_key="test") as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    return client.machine.create(boot.id, wait=True)


def test_inspect_state_reads_files_and_reports_processes(client, machine):
    client.machine.fs.write(machine.id, "/etc/app.conf", "hello\n")
    client.machine.exec(machine.id, ["spawn", "worker"])
    client.machine.exec(machine.id, ["listen", "8080"])
    snap = inspect_state(client, machine.id, paths=["/etc/app.conf"])
    assert snap.hostname == machine.name
    assert snap.files["/etc/app.conf"] == hashlib.sha256(b"hello\n").hexdigest()
    assert "worker" in snap.process_names
    assert 8080 in snap.listening_ports
    assert snap.to_dict()["schema"] == 1


def test_compare_states_detects_process_socket_file_and_memory_changes():
    before = StateSnapshot.from_dict({
        "schema": 1, "hostname": "h", "boot_id": "b",
        "processes": [{"pid": 1, "comm": "worker", "state": "S", "rss_kb": 100}],
        "sockets": [{"proto": "tcp", "port": 8080, "state": "LISTEN"}],
        "memory": {"mem_total_kb": 1000, "rss_kb": 100},
        "files": {"/etc/app.conf": "aaa"},
    })
    after = StateSnapshot.from_dict({
        "schema": 1, "hostname": "h", "boot_id": "b",
        "processes": [],
        "sockets": [],
        "memory": {"mem_total_kb": 1000, "rss_kb": 400},
        "files": {"/etc/app.conf": "bbb"},
    })
    diff = compare_states(before, after)
    assert diff.processes_lost == ("worker",)
    assert diff.sockets_lost == ("tcp:8080",)
    assert diff.memory_delta_kb == 300
    assert diff.files_changed == ("/etc/app.conf",)
    assert not diff.identical
    assert compare_states(before, before).identical


def test_state_fidelity_measures_resumed_state(client, machine, cluster):
    client.machine.exec(machine.id, ["spawn", "worker"])
    client.machine.exec(machine.id, ["listen", "8080"])
    client.machine.fs.write(machine.id, "/etc/app.conf", "ok\n")
    report = state_fidelity(client, machine.id, paths=["/etc/app.conf"])
    assert report["diff"]["identical"], report["diff"]
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]


def test_state_fidelity_cli_writes_report(cluster, tmp_path, monkeypatch):
    import json

    from virtax_flow.__main__ import state_fidelity_cmd

    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    report = tmp_path / "state-fidelity.json"
    assert state_fidelity_cmd(
        endpoint=cluster.endpoint, paths=["/etc/hostname"], json_path=str(report)
    ) == 0
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["diff"]["identical"]
    assert "processes" in data["after"] and "sockets" in data["after"]


def test_bisect_state_finds_first_step_that_kills_a_process(client, machine):
    # The daemon is running before the checkpoint chain starts, so the
    # state predicate is true at step 0 and becomes false at step 4.
    client.machine.exec(machine.id, ["spawn", "worker"])
    steps = [
        ["set", "/etc/app.conf", "v2"],
        ["set", "/etc/app.conf", "v3"],
        ["kill", "worker"],
        ["set", "/etc/app.conf", "v5"],
    ]
    result = bisect_state(
        client,
        steps,
        lambda snap: "worker" in snap.process_names,
        from_=machine.id,
        paths=["/etc/app.conf"],
    )
    assert result.reproduced
    assert result.first_bad == 3
    assert result.culprit == ["kill", "worker"]
