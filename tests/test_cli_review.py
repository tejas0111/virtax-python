import json
from dataclasses import replace

import pytest

from virtax_flow import __main__ as cli
from virtax_flow.capacity import canonical_json
from virtax_flow.client import MachineOperations
from virtax_flow.errors import Failure, VirtaxError

SCENARIOS = {
    "minimize": "examples/bisect-scenario.json",
    "schedules": "examples/schedules-lost-update.json",
    "horizon": "examples/horizon-rollback.json",
}


@pytest.mark.parametrize(("options", "issue"), [
    ([], "invalid_endpoint"),
    (["--api", "external"], "invalid_json"),
    (["--timeout", "bad"], "invalid_invocation"),
    (["--simulate"], "invalid_invocation"),
    (["--api", "external", "--apply-warm-copies"], "invalid_invocation"),
    (["--api", "external", "--safety-margin-bytes", "5"], "invalid_invocation"),
])
def test_capacity_invalid_json(options, issue, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("VIRTAX_API", raising=False)
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{")
    assert cli.main(["capacity-gate", str(manifest), *options]) == 2
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["decision"] == "invalid"
    assert report["issues"][0]["code"] == issue
    assert output == canonical_json(report)


def test_capacity_unreadable_manifest_is_invalid(tmp_path, monkeypatch, capsys) -> None:
    missing = tmp_path / "missing.json"
    for path in (missing, tmp_path):
        with pytest.raises(cli.capacity.ManifestError, match="manifest_unreadable"):
            cli.capacity.load_manifest(path)
    monkeypatch.setenv("VIRTAX_API", "configured")
    assert cli.main(["capacity-gate", str(missing)]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["decision"] == "invalid"
    assert report["issues"][0]["code"] == "manifest_unreadable"


def test_capacity_auto_cli_forwards_discovery_options(monkeypatch, capsys) -> None:
    monkeypatch.setenv("VIRTAX_API", "configured")
    calls: list[dict[str, object]] = []

    def gate(endpoint: str, **kwargs: object) -> tuple[int, dict[str, object]]:
        calls.append({"endpoint": endpoint, **kwargs})
        return 0, {"decision": "fit"}

    monkeypatch.setattr(cli.capacity, "capacity_gate_auto", gate)
    assert cli.main(["capacity-gate", "--forks", "3"]) == 0
    assert calls[-1] == {
        "endpoint": "configured",
        "forks": 3,
        "points": None,
        "safety_margin_bytes": 0,
        "timeout": 5.0,
        "manifest_out": None,
        "apply_copies": False,
    }
    assert (
        cli.main(
            [
                "capacity-gate",
                "--forks",
                "2",
                "--points",
                "pnt_a,pnt_b",
                "--points",
                "pnt_c",
                "--safety-margin-bytes",
                "7",
                "--write-manifest",
                "out.json",
                "--apply-warm-copies",
            ]
        )
        == 0
    )
    assert calls[-1] == {
        "endpoint": "configured",
        "forks": 2,
        "points": ["pnt_a", "pnt_b", "pnt_c"],
        "safety_margin_bytes": 7,
        "timeout": 5.0,
        "manifest_out": "out.json",
        "apply_copies": True,
    }
    assert capsys.readouterr().out.count('"decision"') == 2


def test_capacity_uses_env_and_forwards_verdict(monkeypatch, capsys):
    monkeypatch.setenv("VIRTAX_API", "configured")

    def gate(manifest, *, endpoint, timeout):
        assert (manifest, endpoint, timeout) == ("plan.json", "configured", 5.0)
        return 3, {"decision": "unknown"}

    monkeypatch.setattr(cli.capacity, "capacity_gate", gate)
    assert cli.main(["capacity-gate", "plan.json"]) == 3
    assert capsys.readouterr().out == '{"decision":"unknown"}\n'


@pytest.mark.parametrize("command", [*SCENARIOS, "state-fidelity"])
def test_running_timeout_releases_machine_and_boot(command, cluster, monkeypatch):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    before = set(cluster._machines), set(cluster._disks)
    until = MachineOperations.until

    def fail_first_wait(self, machine, phase, timeout=None):
        if phase == "running":
            monkeypatch.setattr(MachineOperations, "until", until)
            raise VirtaxError(Failure("unavailable", "timed-out", "running timeout"))
        return until(self, machine, phase, timeout=timeout)

    monkeypatch.setattr(MachineOperations, "until", fail_first_wait)
    args = [SCENARIOS[command], "--simulate"] if command in SCENARIOS else []
    assert cli.main([command, *args, "--api", cluster.endpoint]) == 2
    assert (set(cluster._machines), set(cluster._disks)) == before


@pytest.mark.parametrize("command", [*SCENARIOS, "bisect", "lineage", "replay", "guest-hooks"])
@pytest.mark.parametrize("empty", [False, True])
def test_bad_json_destination(command, empty, tmp_path, capsys):
    args = [command, SCENARIOS.get(command, SCENARIOS["minimize"])]
    if command in ("lineage", "guest-hooks"):
        args = [command]
    if command == "replay":
        args = ["schedules", SCENARIOS["schedules"], "--replay", "A.read,A.commit,B.read,B.commit"]
    path = "" if empty else str(tmp_path)
    assert cli.main([*args, "--simulate", "--json", path]) == 2
    captured = capsys.readouterr()
    assert f"FAIL could not write JSON to {path}:" in captured.out
    assert "Traceback" not in captured.out + captured.err


def test_disk_failure_takes_precedence_over_write(cluster, client, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    remove = type(client.disk).remove

    def busy(self, disk, **kwargs):
        if cluster._machines:  # Allow replay branch cleanup while the base still exists.
            return remove(self, disk, **kwargs)
        raise VirtaxError(Failure("conflict", "busy", "disk busy"))

    monkeypatch.setattr(type(client.disk), "remove", busy)
    assert cli.main([
        "schedules", SCENARIOS["schedules"], "--simulate", "--api", cluster.endpoint,
        "--replay", "A.read,A.commit,B.read,B.commit", "--json", str(tmp_path),
    ]) == 4
    out = capsys.readouterr().out
    assert not cluster._machines
    boot, = cluster._disks
    assert f"disk {boot} could not be removed:" in out
    assert "busy" in out and "still present" not in out
    assert "FAIL could not write JSON" in out


def test_minimize_probe_cleanup_failure(monkeypatch, tmp_path, capsys):
    minimize = cli.run_minimize

    def failed_cleanup(*args, **kwargs):
        return replace(minimize(*args, **kwargs), cleanup_ok=False, cleanup_errors=("probe busy",))

    monkeypatch.setattr(cli, "run_minimize", failed_cleanup)
    output = tmp_path / "result.json"
    assert cli.main(["minimize", SCENARIOS["minimize"], "--simulate", "--json", str(output)]) == 4
    assert "probe busy" in capsys.readouterr().out
    assert json.loads(output.read_text())["cleanup_errors"] == ["probe busy"]
