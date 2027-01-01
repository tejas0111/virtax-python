import json
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from virtax_flow import __main__ as cli
from virtax_flow import state


def snapshot(*processes):
    return state.StateSnapshot(1, "guest", "boot", processes, memory={"rss_kb": 0})


def test_process_identity_is_a_multiset():
    before = snapshot({"comm": "worker", "pid": 100}, {"comm": "worker", "pid": 101})
    assert state.compare_states(before, before).identical
    assert state.compare_states(before, snapshot(*reversed(before.processes))).identical
    after = snapshot({"comm": "worker", "pid": 200}, before.processes[1])
    diff = state.compare_states(before, after)
    assert not diff.identical and diff.pid_changes
    assert diff.to_dict()["pid_changes"] == list(diff.pid_changes)
    assert not diff.processes_added and not diff.processes_lost


def test_boot_identity_and_missing_pids():
    before = snapshot({"comm": "worker"})
    assert not state.compare_states(before, replace(before, boot_id="new")).identical
    assert state.compare_states(before, replace(before, hostname="fork")).identical
    assert state.compare_states(before, snapshot({"comm": "worker", "pid": 0})).identical
    assert not state.compare_states(before, snapshot({"comm": "worker", "pid": 1})).identical


def test_kernel_pid_churn_is_ignored():
    worker = {"comm": "kworker", "kernel": True}
    diff = state.compare_states(snapshot(dict(worker, pid=10)), snapshot(dict(worker, pid=11)))
    assert diff.identical and not diff.pid_changes


def test_exec_excludes_only_the_short_lived_observer(tmp_path):
    def execute(machine, command, timeout):
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as proc:
            text, _ = proc.communicate()
            assert proc.returncode == 0
            raw = json.loads(text.splitlines()[-1])
            assert any(p["pid"] == proc.pid for p in raw["processes"])
            observed.extend(p for p in raw["processes"] if p["pid"] != proc.pid)
            return SimpleNamespace(ok=True, text=text)

    observed = []
    fs = SimpleNamespace(write=lambda machine, path, source: Path(path).write_text(source))
    client = SimpleNamespace(machine=SimpleNamespace(fs=fs, exec=execute))
    snap = state.inspect_state(client, "guest", transport="exec", agent_path=str(tmp_path / "agent"))
    assert snap.processes == tuple(observed)
    assert snap.memory["rss_kb"] == sum(p["rss_kb"] for p in observed)


@pytest.mark.parametrize("cleanup_error, expected", [("", 1), ("disk retained", 4)])
def test_cli_diff_and_cleanup_exit_priority(cluster, tmp_path, monkeypatch, cleanup_error, expected):
    monkeypatch.setenv("VIRTAX_API_KEY", "test")
    before = snapshot({"comm": "worker", "pid": 1})
    snapshots = iter([before, replace(before, boot_id="new")])
    monkeypatch.setattr(state, "inspect_state", lambda *a, **kw: next(snapshots))
    if cleanup_error:
        monkeypatch.setattr(cli, "_cleanup_owned", lambda *a: cleanup_error)
    path = tmp_path / "report.json"
    assert cli.main(["state-fidelity", "--api", cluster.endpoint, "--json", str(path)]) == expected
    report = json.loads(path.read_text())
    assert report["diff"]["identical"] is False
    assert report["cleanup_ok"] is (not cleanup_error)
    assert report["cleanup_errors"] == ([cleanup_error] if cleanup_error else [])


def test_fidelity_server_workload_source_is_valid_and_unknown_rejected():
    from virtax_flow import __main__ as cli
    compile(cli._FIDELITY_SOURCE, "fidelity_server.py", "exec")
    assert str(cli._FIDELITY_PORT) in cli._FIDELITY_SOURCE
    assert cli._FIDELITY_STATE in cli._FIDELITY_SOURCE
    assert cli.state_fidelity_cmd("127.0.0.1:1", workload="bogus") == 2
