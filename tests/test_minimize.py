"""Delta debugging (ddmin) over failing step sequences, including non-monotonic ones."""

from virtax_flow import connect, minimize
from virtax_flow.testing import Control, StatefulGuest


def _interaction_handler(command, input_, machine, cluster):
    """A step fails only when both /a and /b were written (non-monotonic)."""
    files = cluster._files.setdefault(machine.id, {})
    if command[:1] == ["write"] and len(command) == 2:
        files[command[1].encode()] = b"1"
        return {"output": b"", "code": 0}
    if command == ["interaction-check"]:
        return {"output": b"", "code": 1 if b"/a" in files and b"/b" in files else 0}
    return {"output": b"", "errors": b"not found\n", "code": 127}


def test_minimize_finds_a_non_monotonic_interaction():
    holder = {}

    def handler(command, input_, machine):
        return _interaction_handler(command, input_, machine, holder["cluster"])

    with Control(exec_handler=handler) as cluster:
        holder["cluster"] = cluster
        with connect(cluster.endpoint, api_key="test") as client:
            boot = client.image.oci("docker.io/library/busybox:1.37")
            base = client.machine.create(boot.id, wait=True)
            steps = [
                ["write", "/a"],
                ["write", "/noise1"],
                ["write", "/noise2"],
                ["write", "/b"],
                ["write", "/noise3"],
            ]
            result = minimize(
                client, steps, ["interaction-check"], from_=base.id, max_probes=60
            )
            assert result.reproduced is True
            assert result.subset == (1, 4)
            assert result.probes > 0
            assert result.as_dict()["subset"] == [1, 4]
            assert "minimal failing subset" in result.format()
            assert not cluster._points
            assert set(cluster._machines) == {base.id}


def test_minimize_reports_no_reproduction_when_full_sequence_passes():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        with connect(cluster.endpoint, api_key="test") as client:
            boot = client.image.oci("docker.io/library/busybox:1.37")
            base = client.machine.create(boot.id, wait=True)
            result = minimize(
                client,
                [["set", "/a", "ok"], ["set", "/b", "ok"]],
                ["healthy"],
                from_=base.id,
            )
            assert result.reproduced is False
            assert result.subset == ()
            assert "did not reproduce" in result.format()


def test_minimize_cli_on_the_bundled_scenario(capsys, monkeypatch):
    import sys

    from virtax_flow.__main__ import main

    monkeypatch.setattr(
        sys, "argv", ["virtax_flow", "minimize", "examples/bisect-scenario.json", "--simulate"]
    )
    assert main() == 0
    out = capsys.readouterr().out
    assert "minimal failing subset" in out
    assert "virtax minimize" in out


def test_minimize_invalid_baseline_is_not_a_reproduction():
    from virtax_flow.testing import Control

    def handler(command, input_, machine):
        if command[:1] == ["write"]:
            return {"output": b"", "code": 0}
        if command == ["broken"]:
            return {"output": b"", "errors": b"setup failed\n", "code": 2}
        if command == ["healthy"]:
            return {"output": b"", "code": 0}
        return {"output": b"", "errors": b"not found\n", "code": 127}

    with Control(exec_handler=handler) as cluster, connect(cluster.endpoint, api_key="test") as client:
        boot = client.image.oci("docker.io/library/busybox:1.37")
        base = client.machine.create(boot.id, wait=True)
        result = minimize(
            client, [["write", "/a"], ["broken"]], ["healthy"],
            from_=base.id, max_probes=10,
        )
        assert result.reproduced is False
        assert result.status == "invalid-baseline"
        assert result.probes == 1
        assert "invalid baseline" in result.reason
        assert "failed before the check" in result.format()
        assert result.history[-1].kind == "invalid"


def test_minimize_requires_two_baseline_probes_and_counts_budget():
    import pytest

    from virtax_flow.testing import Control, StatefulGuest

    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        with connect(cluster.endpoint, api_key="test") as client:
            boot = client.image.oci("docker.io/library/busybox:1.37")
            base = client.machine.create(boot.id, wait=True)
            with pytest.raises(ValueError, match="at least 2"):
                minimize(
                    client, [["set", "/a", "ok"]], ["healthy"],
                    from_=base.id, max_probes=1,
                )
            # With exactly two probes only the baselines run; result is marked
            # budget-exhausted instead of claiming minimality.
            result = minimize(
                client, [["migrate", "1", "bad"], ["migrate", "2", "ok"]],
                ["health"], from_=base.id, max_probes=2,
            )
            assert result.probes == 2
            assert result.budget_exhausted is True
            assert result.status == "budget-exhausted"


def test_minimize_cli_cleans_up_owned_machine_and_disk_on_live_fake(tmp_path, capsys, monkeypatch):
    """The CLI must leave an independently running control plane unchanged."""
    import json

    from virtax_flow.__main__ import main
    from virtax_flow.testing import Control, StatefulGuest

    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        monkeypatch.setenv("VIRTAX_API_KEY", "test")
        report = tmp_path / "m.json"
        status = main([
            "minimize", "examples/bisect-scenario.json",
            "--api", cluster.endpoint, "--simulate", "--json", str(report),
        ])
        capsys.readouterr()
        assert status == 0
        assert cluster._machines == {}
        assert cluster._disks == {}
        assert cluster._points == {}
        data = json.loads(report.read_text())
        assert data["backend"]["simulated"] is True
        assert data["status"] == "minimized"
