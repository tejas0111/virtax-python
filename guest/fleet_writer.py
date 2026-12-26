"""Small continuous workload for the Fleet Cut proof (standard library only)."""

import argparse
import math
import os
import signal
import tempfile
from pathlib import Path
from threading import Event


def publish(path: Path, value: int) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(f"{value}\n".encode())
    os.replace(tmp.name, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epoch-file", type=Path, default=Path("/run/fleet.epoch"))
    parser.add_argument("--pid-file", type=Path, default=Path("/run/fleet.pid"))
    parser.add_argument("--ready-file", type=Path)
    parser.add_argument("--interval", type=float, default=0.05)
    parser.add_argument("--ticks", type=int)
    args = parser.parse_args()
    if not math.isfinite(args.interval) or args.interval <= 0:
        parser.error("interval must be finite and positive")
    if args.ticks is not None and args.ticks < 1:
        parser.error("ticks must be positive")

    done = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: done.set())
    publish(args.pid_file, os.getpid())
    epoch = 0
    while not done.is_set():
        epoch += 1
        publish(args.epoch_file, epoch)
        if epoch == 1 and args.ready_file:
            publish(args.ready_file, epoch)
        if epoch == args.ticks:
            break
        done.wait(args.interval)


if __name__ == "__main__":
    main()
