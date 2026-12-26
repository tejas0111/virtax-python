"""Exercise the Fleet Cut shell fence on three real Linux processes, without a VM."""

import signal
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from virtax_flow.fleet_live import fence_commands

WRITER = Path(__file__).resolve().parents[1] / "guest/fleet_writer.py"


def reap(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.send_signal(signal.SIGCONT)
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)


def advanced(path: Path, previous: int) -> int:
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if path.exists() and (epoch := int(path.read_text())) > previous:
            return epoch
        time.sleep(0.01)
    raise AssertionError(f"{path} failed to advance beyond {previous}")


def demo(root: Path) -> None:
    writers = []
    with ExitStack() as stack:
        for i in range(3):
            directory = root / f"writer {i}"
            directory.mkdir()
            pid, epoch, fence = (directory / name for name in ("pid", "epoch", "fence"))
            proc = subprocess.Popen(
                [
                    sys.executable,
                    str(WRITER),
                    "--pid-file",
                    str(pid),
                    "--epoch-file",
                    str(epoch),
                    "--interval",
                    "0.02",
                ]
            )
            stack.callback(reap, proc)
            stop, resume = fence_commands(str(pid), str(epoch), str(fence))
            writers.append((proc, epoch, fence, stop, resume))

        # Wait for observed progress instead of assuming equal scheduling across writers.
        independent = []
        for proc, epoch, _, _, _ in writers:
            value = advanced(epoch, independent[-1] if independent else 1)
            assert int((epoch.parent / "pid").read_text()) == proc.pid
            independent.append(value)
        print(f"independent: sequential samples {independent}")

        for _, _, _, stop, _ in writers:
            subprocess.run(["/bin/sh", "-c", stop], check=True, timeout=4)
        frozen = [int(f.read_text()) for _, _, f, _, _ in writers]
        time.sleep(0.25)
        for (proc, epoch, _, _, _), value in zip(writers, frozen, strict=True):
            status = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
            assert any(line.split()[:2] == ["State:", "T"] for line in status), proc.pid
            assert int(epoch.read_text()) == value, "writer advanced while fenced"
        for _, _, _, _, resume in writers:
            subprocess.run(["/bin/sh", "-c", resume], check=True, timeout=4)
        after = [advanced(w[1], v) for w, v in zip(writers, frozen, strict=True)]
        print(f"fenced: stable for 250 ms {frozen}; resumed: {after}")
    assert all(w[0].returncode == 0 for w in writers)
    print("reaped:", *(w[0].pid for w in writers))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        demo(Path(directory))
