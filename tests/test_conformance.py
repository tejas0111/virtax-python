"""The conformance suite runs against any client: here, against the fake."""
import json

import virtax_flow
from virtax_flow.conformance import run


def test_conformance_passes_against_the_fake(client):
    report = run(client)
    assert report.ok, report.format()
    assert report.build == "virtax-fake"
    assert len(report.checks) >= 12
    assert {each.name for each in report.checks} == {
        "cluster.version",
        "cluster.leader",
        "cluster.nodes",
        "cluster.events",
        "network lifecycle",
        "image.oci",
        "disk lifecycle",
        "machine create/exec/fs",
        "machine.until",
        "point and fork",
        "port lifecycle",
        "typed failure",
        "secret store",
    }


def test_conformance_works_with_a_cluster_hostname_and_range_name(client, cluster, monkeypatch):
    from virtax_flow import models

    cluster._ranges[0].name = "cluster-ports"
    original_exec = client.machine.exec

    def custom_hostname(machine, command, **kwargs):
        if list(command) == ["hostname"]:
            return models.ExecResult(b"oci-image-host\n", b"", 0, None)
        return original_exec(machine, command, **kwargs)

    monkeypatch.setattr(client.machine, "exec", custom_hostname)
    report = run(client)
    assert report.ok, report.format()


def test_a_failed_check_does_not_hide_the_rest(client, monkeypatch):
    def broken(timeout=None):
        raise virtax_flow.VirtaxError(
            virtax_flow.Failure("unavailable", "no-leader", "no control node leads")
        )

    monkeypatch.setattr(client.cluster, "leader", broken)
    report = run(client)
    assert not report.ok
    leader = next(each for each in report.checks if each.name == "cluster.leader")
    assert not leader.ok and "no-leader" in (leader.error or "")
    version = next(each for each in report.checks if each.name == "cluster.version")
    assert version.ok
    assert json.loads(report.to_json())["checks"][0]["name"] == "cluster.version"
    assert "1 failed" in report.format()


def test_the_conformance_cli_saves_json(client, capsys, tmp_path):
    import virtax_flow.__main__ as cli

    path = tmp_path / "report.json"
    assert cli.conformance(endpoint=client.endpoint.target, api_key="test", json_path=str(path)) == 0
    data = json.loads(path.read_text())
    assert data["build"] == "virtax-fake"
    assert all(each["ok"] for each in data["checks"])
    assert "conformance" in capsys.readouterr().out


def test_benchmark_refuses_to_report_fake_timings(client, capsys, tmp_path):
    import virtax_flow.__main__ as cli

    path = tmp_path / "benchmark.json"
    assert (
        cli.benchmark(endpoint=client.endpoint.target, api_key="test", json_path=str(path))
        == 0
    )
    data = json.loads(path.read_text())
    assert data["simulated"] is True
    assert data["cold_boot"] is None and data["capture"] is None
    assert "no timings" in capsys.readouterr().out


def test_conformance_cli_runs_against_the_fake_by_default(capsys, monkeypatch):
    import sys

    import virtax_flow.__main__ as cli

    monkeypatch.delenv("VIRTAX_API", raising=False)
    monkeypatch.setattr(sys, "argv", ["virtax_flow", "conformance"])
    assert cli.main() == 0
    assert "13 passed, 0 failed" in capsys.readouterr().out
