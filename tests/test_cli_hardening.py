import importlib
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import grpc
import pytest

from virtax_flow.__main__ import main
from virtax_flow.client import MachineOperations

SCENARIOS = {
    "minimize": "examples/bisect-scenario.json",
    "schedules": "examples/schedules-lost-update.json",
    "horizon": "examples/horizon-rollback.json",
}
ORDER = "A.read,A.commit,B.read,B.commit"


def test_fleet_cut_missing_machines_explains_usage_before_connect(monkeypatch, capsys):
    monkeypatch.delenv("VIRTAX_API", raising=False)
    with patch("virtax_flow.__main__.Client") as factory:
        for options in ([], ["--api", "external"]):
            assert main(["fleet-cut", *options]) == 2
            output = capsys.readouterr().out
            assert "--machines" in output and "--simulate" in output
            assert "Traceback" not in output
        factory.assert_not_called()


def test_fleet_cut_checkpoint_only_simulation_explains_alternative(capsys):
    with patch("virtax_flow.__main__.Client") as factory:
        assert main(["fleet-cut", "--checkpoint-only", "--simulate"]) == 2
        output = capsys.readouterr().out
        assert "omit --checkpoint-only" in output
        assert "fenced demo" in output
        factory.assert_not_called()


def test_certify_invalid_id_is_graceful_and_nonzero(capsys):
    with patch("virtax_flow.__main__.Client") as factory:
        assert main(["certify", "bad", "--api", "external"]) == 2
        output = capsys.readouterr().out
        assert "certify  FAIL" in output and "not a point id" in output
        assert "Traceback" not in output
        assert not factory.return_value.point.mock_calls
        assert not factory.return_value.disk.mock_calls
        assert not factory.return_value.machine.mock_calls


def test_certify_module_rejects_invalid_id_without_traceback():
    result = subprocess.run(
        [sys.executable, "-m", "virtax_flow.certify", "bad"],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "invalid point value" in result.stderr
    assert "Traceback" not in result.stdout + result.stderr


def test_simulate_ignores_inherited_endpoint(monkeypatch):
    monkeypatch.setenv("VIRTAX_API", "127.0.0.1:1")
    assert main(["schedules", SCENARIOS["schedules"], "--simulate", "--replay", ORDER]) == 0


@pytest.mark.parametrize("command", ["bisect", *SCENARIOS])
def test_unverified_target_is_rejected(command, capsys):
    with patch("virtax_flow.__main__.Client") as factory:
        client = factory.return_value
        client.cluster.version.side_effect = RuntimeError("unavailable")
        path = SCENARIOS.get(command, SCENARIOS["minimize"])
        assert main([command, path, "--api", "external", "--simulate"]) == 2
        assert "FAIL" in capsys.readouterr().out
        client.image.oci.assert_not_called()
        client.disk.from_image.assert_not_called()
        assert not client.machine.mock_calls
        client.close.assert_called_once()


def test_bisect_closes_mismatched_target():
    with patch("virtax_flow.__main__.Client") as factory:
        client = factory.return_value
        client.cluster.version.return_value.build = "virtax-fake"
        assert main(["bisect", SCENARIOS["minimize"], "--api", "external"]) == 2
        client.close.assert_called_once()


@pytest.mark.parametrize("command", SCENARIOS)
def test_create_failure_removes_boot_disk(command, cluster, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    before = set(cluster._disks), set(cluster._machines)
    cluster.fail_next("Machine.Create", grpc.StatusCode.INVALID_ARGUMENT)
    assert main([command, SCENARIOS[command], "--api", cluster.endpoint, "--simulate"]) == 2
    assert (set(cluster._disks), set(cluster._machines)) == before


def test_checkpoint_failure_keeps_violation_exit_code(tmp_path, cluster, client, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    machines = type(client.machine)
    capture = machines.capture

    def capture_then_fail_next(self, *args, **kwargs):
        point = capture(self, *args, **kwargs)
        if kwargs.get("name") == "schedules-root":
            cluster.fail_next_point("cp")
        return point

    monkeypatch.setattr(machines, "capture", capture_then_fail_next)
    output = tmp_path / "result.json"
    assert main([
        "schedules", SCENARIOS["schedules"], "--api", cluster.endpoint, "--simulate",
        "--max-points", "1", "--json", str(output),
    ]) == 1
    data = json.loads(output.read_text())
    assert data["checkpoint_errors"] and data["cleanup_ok"]
    assert not cluster._machines and not cluster._disks and not cluster._points


def test_replay_reports_base_cleanup_failure(tmp_path, cluster, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    output = tmp_path / "result.json"
    remove = MachineOperations.remove

    def reject_base(self, machine, **kwargs):
        if self.get(machine).name == "schedules-base":
            raise OSError("base busy")
        return remove(self, machine, **kwargs)

    monkeypatch.setattr(MachineOperations, "remove", reject_base)
    assert main([
        "schedules", SCENARIOS["schedules"], "--api", cluster.endpoint, "--simulate",
        "--replay", ORDER, "--json", str(output),
    ]) == 4
    data = json.loads(output.read_text())
    assert data["status"] == "pass" and not data["cleanup_ok"]
    assert f"machine {next(iter(cluster._machines))} is still present" in data["cleanup_errors"]
    assert cluster._machines and cluster._disks


@pytest.mark.parametrize("command", SCENARIOS)
def test_disk_cleanup_failure_overrides_create_error(command, cluster, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    cluster.fail_next("Machine.Create", grpc.StatusCode.INVALID_ARGUMENT)
    module = importlib.import_module("virtax_flow.bisect")
    with patch.object(module, "_remove_disk_quietly", side_effect=OSError("busy")):
        assert main([command, SCENARIOS[command], "--api", cluster.endpoint, "--simulate"]) == 4
    assert cluster._disks and not cluster._machines


@pytest.mark.parametrize("command", ["bisect", "minimize"])
@pytest.mark.parametrize("contents", [None, "{", "{}", '{"steps":null,"check":"true"}'])
def test_invalid_scenario_file(command, contents, tmp_path):
    path = tmp_path / "scenario.json"
    if contents is not None:
        path.write_text(contents)
    with patch("virtax_flow.__main__.Client") as factory:
        assert main([command, str(path), "--simulate", "--api", "external"]) == 2
        factory.assert_not_called()


@pytest.mark.parametrize(("command", "changes"), [
    ("schedules", {"requires": [["A.commit", "A.read"]]}),
    ("schedules", {"requires": None}),
    ("schedules", {"actors": {"A": None}}),
    ("schedules", {"seed": None}),
    ("schedules", {"invariant": {}}),
    ("horizon", {"steps": None}),
    ("horizon", {"steps": [None]}),
    ("horizon", {"steps": [{"do": [None]}]}),
    ("horizon", {"downgrade": None}),
    ("horizon", {"new_reader": {}}),
    ("horizon", {"old_reader": None}),
    ("horizon", {"seed": []}),
    ("minimize", {"max_probes": 1}),
    ("minimize", {"steps": [None]}),
    *[("schedules", {key: value}) for key in ("max_forks", "max_points")
      for value in (None, True, 1.5, "2", -1)],
    ("schedules", {"max_forks": 0}),
])
def test_preflight_before_connect(command, changes, tmp_path):
    spec = json.loads(Path(SCENARIOS[command]).read_text())
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(spec | changes))
    with patch("virtax_flow.__main__.Client") as factory:
        assert main([command, str(path), "--simulate", "--api", "external"]) == 2
        factory.assert_not_called()


@pytest.mark.parametrize("order", ["A.read", "A.commit,A.read,B.read,B.commit", ORDER + ","])
def test_bad_replay_before_connect(order):
    with patch("virtax_flow.__main__.Client") as factory:
        assert main(["schedules", SCENARIOS["schedules"], "--api", "external",
                     "--simulate", "--replay", order]) == 2
        factory.assert_not_called()
