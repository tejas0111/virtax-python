"""Real in-guest state inspection, diffing and state-predicate bisect."""

from __future__ import annotations

import hashlib
import socket
from pathlib import Path

import pytest

import virtax_flow
from virtax_flow.errors import VirtaxError
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.state import (
    AGENT_PATH,
    StateSnapshot,
    bisect_state,
    compare_states,
    inspect_state,
    state_fidelity,
)
from virtax_flow.testing import Control, StatefulGuest


@pytest.fixture
def cluster():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as running:
        guest.bind(running)
        yield running


@pytest.fixture
def client(cluster):
    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("python:3.13-slim")
    return client.machine.create(boot.id, wait=True)


def test_auto_uses_exec_when_offered_service_is_not_attached(cluster, client, machine):
    cluster.define_guest_service("virtax-flow", hooks=[])
    cluster.register_guest_service("virtax-flow", GuestServiceCore())
    client.machine.exec(machine.id, ["spawn", "fixture-worker"])
    assert "fixture-worker" in inspect_state(client, machine.id).process_names


def test_guest_inspection_defaults_to_configured_paths(cluster, client, machine, tmp_path):
    cluster.define_guest_service("virtax-flow", hooks=[])
    cluster.register_guest_service("virtax-flow", GuestServiceCore())
    path = tmp_path / "state"
    path.write_bytes(b"configured")
    client.machine.services(machine.id, [("virtax-flow", {"paths": [str(path)]})])
    assert inspect_state(client, machine.id).files == {
        str(path): hashlib.sha256(b"configured").hexdigest()
    }
    assert set(inspect_state(client, machine.id, ["/etc/hostname"]).files) == {"/etc/hostname"}


def test_inspect_state_reads_files_and_reports_processes(client, machine):
    client.machine.fs.write(machine.id, "/etc/app.conf", "hello\n")
    client.machine.exec(machine.id, ["spawn", "worker"])
    client.machine.exec(machine.id, ["listen", "8080"])
    snap = inspect_state(client, machine.id, paths=["/etc/app.conf"])
    assert snap.hostname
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


def test_memory_delta_tolerance_handles_real_proc_jitter():
    base = StateSnapshot.from_dict({
        "schema": 1, "hostname": "h", "boot_id": "b",
        "processes": [{"pid": 1, "comm": "worker", "state": "S", "rss_kb": 100000}],
        "sockets": [{"proto": "tcp", "port": 8080, "state": "LISTEN"}],
        "memory": {"mem_total_kb": 1000000, "rss_kb": 100000},
        "files": {"/etc/app.conf": "aaa"},
    })
    jitter = StateSnapshot.from_dict({
        "schema": 1, "hostname": "h", "boot_id": "b",
        "processes": [{"pid": 1, "comm": "worker", "state": "S", "rss_kb": 100512}],
        "sockets": [{"proto": "tcp", "port": 8080, "state": "LISTEN"}],
        "memory": {"mem_total_kb": 1000000, "rss_kb": 100512},
        "files": {"/etc/app.conf": "aaa"},
    })
    diff = compare_states(base, jitter)
    assert diff.memory_delta_kb == 512
    assert diff.identical, "small /proc RSS jitter must not fail real-cluster fidelity"
    assert diff.to_dict()["memory_tolerance_kb"] == 4096
    assert not compare_states(base, jitter, memory_tolerance_kb=0).identical
    leak = StateSnapshot.from_dict({
        **jitter.to_dict(),
        "memory": {"mem_total_kb": 1000000, "rss_kb": 110000},
    })
    assert not compare_states(base, leak).identical


def test_state_fidelity_measures_resumed_state(client, machine, cluster):
    client.machine.exec(machine.id, ["spawn", "worker"])
    client.machine.exec(machine.id, ["listen", "8080"])
    client.machine.fs.write(machine.id, "/etc/app.conf", "ok\n")
    report = state_fidelity(client, machine.id, paths=["/etc/app.conf"])
    assert report["diff"]["identical"], report["diff"]
    assert not cluster._points
    assert list(cluster._machines) == [machine.id]


def test_state_agent_is_packaged_and_matches_deployable_copy():
    from importlib import resources

    packaged = (
        resources.files("virtax_flow").joinpath("_agent/state_agent.py").read_text(encoding="utf-8")
    )
    deployable = (
        Path(__file__).resolve().parents[1] / "guest" / "state_agent.py"
    ).read_text(encoding="utf-8")
    assert packaged == deployable


def test_state_fidelity_captures_only_one_point(client, machine, cluster, monkeypatch):
    from virtax_flow import state

    captures = []
    original = client.machine.capture

    def counting(*args, **kwargs):
        captures.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(client.machine, "capture", counting)
    client.machine.exec(machine.id, ["spawn", "worker"])
    report = state.state_fidelity(client, machine.id, paths=["/etc/app.conf"])
    assert len(captures) == 1
    assert report["diff"]["identical"]
    assert not cluster._points


def test_state_fidelity_cli_writes_report(cluster, tmp_path, monkeypatch):
    import json

    from virtax_flow.__main__ import state_fidelity_cmd

    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    report = tmp_path / "state-fidelity.json"
    assert state_fidelity_cmd(
        endpoint=cluster.endpoint, paths=["/etc/hostname"], json_path=str(report)
    ) == 1  # The fake sleep guest has no observed processes: fail closed.
    data = json.loads(report.read_text(encoding="utf-8"))
    assert not data["diff"]["identical"]
    assert data["diff"]["evidence_errors"]
    assert data["backend"] == {"simulated": True, "build": "virtax-fake"}
    assert data["cleanup_ok"] is True and data["cleanup_errors"] == []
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


def test_deployable_agent_runs_on_real_proc_and_serve_protocol():
    import json
    import subprocess
    import sys

    agent = Path(__file__).resolve().parents[1] / "guest" / "state_agent.py"
    out = subprocess.run(
        [sys.executable, str(agent), "inspect", "--paths", "/etc/hostname"],
        capture_output=True, text=True, check=True,
    )
    snap = StateSnapshot.from_dict(json.loads(out.stdout.strip().splitlines()[-1]))
    assert snap.schema == 1
    assert snap.processes
    assert snap.memory["mem_total_kb"] > 0
    assert snap.memory["rss_kb"] == sum(int(p["rss_kb"]) for p in snap.processes)
    assert "/etc/hostname" in snap.files

    served = subprocess.run(
        [sys.executable, str(agent), "--serve"],
        input=json.dumps({"op": "inspect", "paths": ["/etc/hostname"]}) + "\n",
        capture_output=True, text=True, check=True,
    )
    answer = json.loads(served.stdout.strip().splitlines()[-1])
    assert answer["ok"] is True
    assert StateSnapshot.from_dict(answer["state"]).files["/etc/hostname"] == snap.files["/etc/hostname"]


def test_custom_agent_path_is_honored(client, machine, tmp_path):
    snap = inspect_state(client, machine.id, paths=["/etc/hostname"], agent_path="/opt/custom_agent.py")
    assert "/etc/hostname" in snap.files



def test_state_fidelity_cleans_up_when_one_copy_remove_fails(client, machine, cluster, monkeypatch):

    from virtax_flow.errors import Failure
    from virtax_flow.state import state_fidelity as measure

    remove = client.disk.remove
    initial = set(cluster._disks)
    failed = False

    def once(disk_id, *args, **kwargs):
        nonlocal failed
        if not failed and disk_id not in initial:
            failed = True
            raise VirtaxError(Failure("conflict", "disk-in-use", "transient"))
        return remove(disk_id, *args, **kwargs)

    monkeypatch.setattr(client.disk, "remove", once)
    measure(client, machine.id)
    assert failed
    assert not cluster._points
    assert set(cluster._disks) == initial


def test_state_fidelity_cli_propagates_cleanup_failure_without_masking(tmp_path, monkeypatch):
    import pytest

    from virtax_flow.__main__ import state_fidelity_cmd
    from virtax_flow.errors import Failure

    with Control() as cluster, virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as c:
        boot = c.image.oci("python:3.13-slim")
        c.machine.create(boot.id, wait=True)

        def fail_remove(machine_id, *args, **kwargs):
            raise VirtaxError(Failure("failed-precondition", "wrong-phase", "still running"))

        monkeypatch.setattr(c.machine, "remove", fail_remove)
        monkeypatch.setattr("virtax_flow.__main__.Client", lambda *a, **kw: c)
        report = tmp_path / "state-fidelity.json"
        with pytest.raises(VirtaxError) as caught:
            state_fidelity_cmd(endpoint=cluster.endpoint, json_path=str(report))
        assert caught.value.code == "cleanup-failed"
        import json

        data = json.loads(report.read_text())
        assert data["cleanup_ok"] is False
        assert any("fork" in error for error in data["cleanup_errors"])
        assert boot.id in cluster._disks


def test_state_fidelity_rejects_point_without_boot_disk(client, machine, monkeypatch):
    import pytest

    from virtax_flow import models, state

    point = models.Point(
        id="pnt_no_boot_0000000000000001", of=machine.id, name="p-no-boot", ready=True,
        disks={"data": "d-data"},
    )
    monkeypatch.setattr(client.machine, "capture", lambda *a, **kw: point)
    with pytest.raises(VirtaxError) as caught:
        state.state_fidelity(client, machine.id)
    assert caught.value.code == "no-boot-disk"


def test_fake_agent_recognition_is_per_machine_and_content_checked(client, machine):
    from virtax_flow.state import inspect_state as inspect

    other = client.machine.create(client.image.oci("python:3.13-slim").id, wait=True)
    assert "/etc/hostname" in inspect(client, machine.id, paths=["/etc/hostname"]).files
    # `other` has no agent uploaded: exec must not synthesise a snapshot.
    command = ["python3", AGENT_PATH, "inspect"]
    answer = client.machine.exec(other.id, command)
    assert not answer.ok
    client.machine.fs.write(machine.id, AGENT_PATH, "print('garbage')\n")
    answer = client.machine.exec(machine.id, command)
    assert not answer.ok or "schema" not in answer.text


def test_real_agent_reports_only_tcp_listening_sockets():
    import json
    import subprocess
    import sys

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    try:
        agent = Path(__file__).resolve().parents[1] / "guest" / "state_agent.py"
        out = subprocess.run(
            [sys.executable, str(agent), "inspect"],
            capture_output=True, text=True, check=True,
        )
        snap = StateSnapshot.from_dict(json.loads(out.stdout.strip().splitlines()[-1]))
        assert port not in snap.listening_ports
    finally:
        sock.close()


def test_kernel_worker_churn_is_reported_without_failing_user_state_fidelity():
    def snap(procs, rss=100000):
        return StateSnapshot.from_dict({
            "schema": 1, "hostname": "h", "boot_id": "b",
            "processes": procs,
            "sockets": [{"proto": "tcp", "port": 8080, "state": "LISTEN"}],
            "memory": {"mem_total_kb": 1000000, "rss_kb": rss},
            "files": {"/etc/app.conf": "aaa"},
        })

    before = snap([
        {"pid": 1, "comm": "init", "state": "S", "ppid": 0, "rss_kb": 2000},
        {"pid": 2, "comm": "worker", "state": "S", "ppid": 1, "rss_kb": 98000},
        {"pid": 3, "comm": "kworker/0:1", "state": "S", "ppid": 2, "rss_kb": 0, "kernel": True},
    ])
    after = snap([
        {"pid": 1, "comm": "init", "state": "S", "ppid": 0, "rss_kb": 2000},
        {"pid": 2, "comm": "worker", "state": "S", "ppid": 1, "rss_kb": 98000},
        {"pid": 4, "comm": "kworker/0:2", "state": "S", "ppid": 2, "rss_kb": 0, "kernel": True},
    ], rss=99592)
    diff = compare_states(before, after)
    assert diff.processes_added == () and diff.processes_lost == ()
    assert diff.kernel_threads_changed == 2
    assert diff.sockets_lost == () and diff.files_changed == ()
    assert diff.identical
    assert diff.to_dict()["kernel_threads_changed"] == 2
    # Killing a user-space daemon is still a real failure.
    killed = snap([{"pid": 1, "comm": "init", "state": "S", "ppid": 0, "rss_kb": 100000}])
    assert compare_states(before, killed).processes_lost == ("worker",)


def test_real_agent_marks_kernel_threads_and_user_processes():
    import json
    import subprocess
    import sys

    agent = Path(__file__).resolve().parents[1] / "guest" / "state_agent.py"
    out = subprocess.run(
        [sys.executable, str(agent), "inspect"],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(out.stdout.strip().splitlines()[-1])
    procs = data["processes"]
    assert any(p.get("kernel") is True for p in procs)
    assert any(p.get("kernel") is False for p in procs)
