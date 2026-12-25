import runpy
import subprocess
import sys
from pathlib import Path

import virtax_flow
from virtax_flow.testing import Control, StatefulGuest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "examples/memory_live_state.py"


def test_only_warm_forks_reveal_worker_loss():
    run = runpy.run_path(str(ROOT / SCRIPT))["run"]
    guest = StatefulGuest()
    with (
        Control(exec_handler=guest.handler) as cluster,
        virtax_flow.connect(cluster.endpoint, api_key="test") as client,
    ):
        guest.bind(cluster)
        report = run(client, guest)
        assert not client.machine.list()
        assert not client.point.list()
        assert not client.disk.list()

    assert report["base_files"] == report["warm_files"] == report["cold_files"] == {}
    assert "worker" not in report["cold"].process_names
    assert 8080 not in report["cold"].listening_ports
    for snap in (report["warm"], report["before"]):
        assert "worker" in snap.process_names
        assert {"proto": "tcp", "port": 8080, "state": "LISTEN"} in snap.sockets
    assert "worker" not in report["after"].process_names
    assert 8080 in report["after"].listening_ports
    assert report["before"].files == report["after"].files
    assert len(report["before"].files) == 3
    assert "MISSING" not in report["before"].files.values()
    result = report["result"]
    assert result.first_bad == 3
    assert result.culprit == ["kill", "worker"]
    assert result.confirmed


def test_live_state_script():
    output = subprocess.check_output([sys.executable, SCRIPT], cwd=ROOT, text=True)
    assert "fake-plane" in output
    assert "disk-only: worker=absent tcp:8080=closed" in output
    assert "warm fork: worker=running tcp:8080=LISTEN" in output
    assert "first_bad=3 culprit=kill worker" in output
