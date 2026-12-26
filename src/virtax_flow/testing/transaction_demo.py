"""Local Linux order services with real fences and fake point bookkeeping."""

from __future__ import annotations

import os
import shlex
import signal
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from ..client import Client
from ..fleet import fleet_cut
from ..guest_service import HOOK_BEFORE_CAPTURE, GuestServiceCore
from .fake import Control
from .fleet_demo import TIERS, _remove

SERVICE = "virtax-flow"
HOST = "127.0.0.1"


def parse_ledger(text: str) -> list[int]:
    if text and not text.endswith("\n"):
        raise ValueError("incomplete ledger record")
    return [int(line) for line in text.splitlines()]


def _request(directory: Path, order: int) -> int:
    web = directory.name == "web"
    port = int((directory / "ready").read_text())
    with socket.create_connection((HOST, port), timeout=3) as conn:
        conn.sendall(f"{'order' if web else 'apply'} {order}\n".encode())
        with conn.makefile("rb") as stream:
            reply = stream.readline(64)
    expected = f"{'ack' if web else 'ok'} {order}\n".encode()
    if reply != expected:
        raise RuntimeError(f"{directory.name}: expected {expected!r}, got {reply!r}")
    return order


def _serve(directory: Path) -> None:
    web = directory.name == "web"
    (directory / "pid").write_text(str(os.getpid()))
    with socket.socket() as server, (directory / "ledger").open("a") as ledger:
        server.bind((HOST, 0))
        server.listen()
        address = directory / "port"
        address.write_text(str(server.getsockname()[1]))
        address.rename(directory / "ready")
        while True:
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(3)
                verb, value = stream.readline(64).split()
                if verb != (b"order" if web else b"apply"):
                    raise ValueError("unexpected order verb")
                order = int(value)
                if web:
                    for tier in ("db", "cache"):
                        _request(directory.parent / tier, order)
                ledger.write(f"{order}\n")
                ledger.flush()
                os.fsync(ledger.fileno())
                conn.sendall(f"{'ack' if web else 'ok'} {order}\n".encode())


def _reap(process: subprocess.Popen[bytes]) -> None:
    process.send_signal(signal.SIGCONT)
    process.terminate()
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _start(stack: ExitStack, directory: Path) -> subprocess.Popen[bytes]:
    directory.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-m", "virtax_flow.testing.transaction_demo", str(directory)]
    )
    stack.callback(_reap, process)
    return process


def _config(directory: Path, pid: int) -> dict[str, list[str]]:
    # Never use a value read from disk as a signal target. The parent retains
    # the unreaped child throughout the cut, so its PID cannot be recycled.
    check = f'test "$(cat {shlex.quote(str(directory / "pid"))})" = {pid} && '
    return {
        "quiesce": [
            check + f"kill -STOP {pid} && "
            f"until grep -q '^State:[[:space:]]*T' /proc/{pid}/status; do sleep 0.01; done"
        ],
        "resume": [check + f"kill -CONT {pid}"],
    }


@dataclass
class TransactionGuestCoreState:
    directory: Path
    files: dict[bytes, bytes]
    pids: list[int]
    fenced: set[str]


class TransactionGuestCore(GuestServiceCore):
    def __init__(self, state: TransactionGuestCoreState) -> None:
        super().__init__(SERVICE)
        self.state = state

    def clone(self, *, keep_history: bool = False) -> TransactionGuestCore:
        candidate = TransactionGuestCore(self.state)
        if keep_history:
            self._copy_history(candidate)
        return candidate

    def hook(self, moment: Any, *, max_budget: float | None = None) -> bool:
        if moment == HOOK_BEFORE_CAPTURE:
            state = self.state
            if self.quiesced_at is not None:
                # Check the entire barrier at each snapshot, not just this tier.
                if not all(
                    Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0] == "T"
                    for pid in state.pids
                ):
                    raise RuntimeError("capture without a full process fence")
                state.fenced.add(state.directory.name)
            state.files[b"/ledger"] = (state.directory / "ledger").read_bytes()
        return super().hook(moment, max_budget=max_budget)


@dataclass
class TransactionResult:
    acknowledged: list[int]
    torn: dict[str, list[int]]
    missing: list[int]
    fleet: dict[str, list[int]]
    resumed: int
    fenced: set[str]
    pids: list[int]


def _restore(client: Client, points: dict[str, str]) -> dict[str, list[int]]:
    ledgers = {}
    for tier, point in points.items():
        mid = client.machine.create(point, wait=True).id
        try:
            ledgers[tier] = parse_ledger(client.machine.fs.read_text(mid, "/ledger"))
        finally:
            _remove(client, mid)
    return ledgers


def _scenario(
    root: Path, processes: dict[str, subprocess.Popen[bytes]], cluster: Control, client: Client
) -> TransactionResult:
    cluster.define_guest_service(SERVICE, hooks=[HOOK_BEFORE_CAPTURE])
    pids = [process.pid for process in processes.values()]
    fenced: set[str] = set()
    machines = {}
    for tier, process in processes.items():
        directory = root / tier
        mid = client.machine.create(
            client.image.oci("alpine").id,
            name=tier,
            services=[(SERVICE, _config(directory, process.pid))],
            wait=True,
        ).id
        machines[tier] = mid
        files = cluster.files(mid)
        files[b"/ledger"] = b""
        state = TransactionGuestCoreState(directory, files, pids, fenced)
        cluster.register_guest_service(SERVICE, TransactionGuestCore(state), machine=mid)

    acknowledged: list[int] = []
    independent = {}
    for tier, last in zip(TIERS, (3, 5, 7), strict=True):
        while len(acknowledged) < last:
            acknowledged.append(_request(root / "web", len(acknowledged) + 1))
        independent[tier] = client.machine.capture(machines[tier], wait=True).id
    torn = _restore(client, independent)
    missing = [order for order in acknowledged if any(order not in ids for ids in torn.values())]
    if torn != {"web": acknowledged[:3], "db": acknowledged[:5], "cache": acknowledged}:
        raise AssertionError(f"unexpected independent restore: {torn}")

    report = fleet_cut(client, list(machines.values()), service=SERVICE, timeout=5)
    if report.status != "consistent" or fenced != set(TIERS):
        raise AssertionError(f"cut failed: {report}, stopped at capture: {fenced}")
    resumed = _request(root / "web", acknowledged[-1] + 1)
    for tier in TIERS:
        if parse_ledger((root / tier / "ledger").read_text()) != [*acknowledged, resumed]:
            raise AssertionError(f"{tier} did not advance after resume")
    fleet = _restore(client, {tier: report.points[mid] for tier, mid in machines.items()})
    if any(ids != acknowledged for ids in fleet.values()):
        raise AssertionError(f"restored ledgers disagree with acknowledgements: {fleet}")
    return TransactionResult(acknowledged, torn, missing, fleet, resumed, fenced, pids)


def run_transaction_demo() -> TransactionResult:
    with TemporaryDirectory() as temp, ExitStack() as stack:
        root = Path(temp)
        processes = {tier: _start(stack, root / tier) for tier in TIERS}
        deadline = time.monotonic() + 5
        for tier, process in processes.items():
            while not (root / tier / "ready").exists():
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"{tier} failed to start")
                time.sleep(0.01)
        with Control() as cluster, Client(cluster.endpoint, "test") as client:
            try:
                return _scenario(root, processes, cluster, client)
            finally:
                # This private Control owns every point, even after a lost reply.
                for point in client.point.list():
                    client.point.remove(point.id)
                for machine in client.machine.list():
                    _remove(client, machine.id)
                if client.point.list() or client.machine.list():
                    raise AssertionError("demo resources remain")


if __name__ == "__main__":
    _serve(Path(sys.argv[1]))
