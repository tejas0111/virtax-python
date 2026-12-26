import subprocess
import sys
import time
from pathlib import Path

from virtax_flow.fleet_live import fence_commands

ROOT = Path(__file__).resolve().parents[1]


def test_atomic_writer(tmp_path):
    epoch, pid, ready = (tmp_path / name for name in ("epoch", "pid", "ready"))
    with subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "guest/fleet_writer.py"),
            "--epoch-file",
            str(epoch),
            "--pid-file",
            str(pid),
            "--ready-file",
            str(ready),
            "--ticks",
            "150",
            "--interval",
            "0.002",
        ]
    ) as proc:
        try:
            seen = set()
            last = 0
            deadline = time.monotonic() + 5
            while proc.poll() is None:
                assert time.monotonic() < deadline
                if ready.exists():
                    raw = epoch.read_text()
                    value = int(raw)
                    assert raw == f"{value}\n" and last <= value <= 150
                    last = value
                    seen.add(value)
                time.sleep(0.001)
            assert proc.returncode == 0 and len(seen) > 1
            assert int(pid.read_text()) == proc.pid and epoch.read_text() == "150\n"
        finally:
            proc.kill()


def test_invalid_pid_cannot_publish_fence(tmp_path):
    pid, epoch, fence = (tmp_path / name for name in ("pid", "epoch", "fence"))
    pid.write_text("invalid\n")
    epoch.write_text("42\n")
    for command in fence_commands(str(pid), str(epoch), str(fence)):
        assert subprocess.run(["/bin/sh", "-c", command], timeout=4).returncode == 1
    assert not fence.exists()


def test_demo_stops_advances_and_reaps_all_writers(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    output = subprocess.check_output(
        [sys.executable, "scripts/fence_workload_demo.py"], cwd=ROOT, timeout=20, text=True
    )
    assert "independent:" in output and "fenced:" in output and "resumed:" in output
    pids = output.split("reaped:")[1].split()
    assert len(set(pids)) == 3
    assert all(not Path(f"/proc/{int(pid)}").exists() for pid in pids)
