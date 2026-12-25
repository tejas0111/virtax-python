import json

import pytest

from virtax_flow.__main__ import main
from virtax_flow.client import DiskOperations, MachineOperations
from virtax_flow.errors import Failure, VirtaxError
from virtax_flow.hooks import register_simulated_service

MINIMIZE = ["minimize", "examples/bisect-scenario.json"]


@pytest.mark.parametrize(("command", "exit_code"), [(MINIMIZE, 2), (["guest-hooks"], 1)])
def test_boot_timeout_releases_disk(command, exit_code, cluster, monkeypatch, capsys):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    register_simulated_service(cluster)
    before = set(cluster._machines), set(cluster._points), set(cluster._disks)
    ready = DiskOperations.ready

    def timeout(self, disk, **kwargs):
        monkeypatch.setattr(DiskOperations, "ready", ready)
        raise VirtaxError(Failure("unavailable", "timed-out", "boot disk timeout"))

    monkeypatch.setattr(DiskOperations, "ready", timeout)
    assert main([*command, "--simulate", "--api", cluster.endpoint]) == exit_code
    assert "boot disk timeout" in capsys.readouterr().out
    assert (set(cluster._machines), set(cluster._points), set(cluster._disks)) == before


def test_disappeared_machine_releases_boot(cluster, monkeypatch, capsys):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    until = MachineOperations.until

    def disappear(self, machine, phase, timeout=None):
        monkeypatch.setattr(MachineOperations, "until", until)
        self.stop(machine)
        until(self, machine, "stopped", timeout=5)
        self.remove(machine, disks="none")
        raise VirtaxError(Failure("unavailable", "timed-out", "running timeout"))

    monkeypatch.setattr(MachineOperations, "until", disappear)
    assert main([*MINIMIZE, "--simulate", "--api", cluster.endpoint]) == 2
    output = capsys.readouterr().out
    assert "running timeout" in output and "still present" not in output
    assert not cluster._machines and not cluster._disks


@pytest.mark.parametrize("persistent", [True, False])
def test_fork_timeout_retries_removal(cluster, client, monkeypatch, tmp_path, persistent):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    register_simulated_service(cluster)
    until, remove = MachineOperations.until, MachineOperations.remove
    retained = None
    rejected = False

    def fail_fork(self, machine, phase, timeout=None):
        nonlocal retained
        if phase == "running" and len(cluster._machines) == 2:
            retained = machine
            raise VirtaxError(Failure("unavailable", "timed-out", "fork timeout"))
        return until(self, machine, phase, timeout=timeout)

    def reject(self, machine, **kwargs):
        nonlocal rejected
        if machine == retained and (persistent or not rejected):
            rejected = True
            raise VirtaxError(Failure("conflict", "busy", "cannot remove fork"))
        return remove(self, machine, **kwargs)

    path = tmp_path / "proof.json"
    with monkeypatch.context() as patch:
        patch.setattr(MachineOperations, "until", fail_fork)
        patch.setattr(MachineOperations, "remove", reject)
        code = main(["guest-hooks", "--simulate", "--api", cluster.endpoint, "--json", str(path)])
    try:
        assert code == 4
        data = json.loads(path.read_text())
        assert not data["cleanup_ok"] and data["fork"] == retained
        assert any(retained in error for error in data["cleanup_errors"])
        assert set(cluster._machines) == ({retained} if persistent else set())
        assert not cluster._points
    finally:
        if retained in cluster._machines:
            client.machine.remove(retained, disks="all")
    assert not cluster._disks
