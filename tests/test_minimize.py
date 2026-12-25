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
        sys, "argv", ["virtax_flow", "minimize", "examples/bisect-scenario.json"]
    )
    assert main() == 0
    out = capsys.readouterr().out
    assert "minimal failing subset" in out
    assert "virtax minimize" in out
