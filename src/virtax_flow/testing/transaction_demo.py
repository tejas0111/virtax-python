"""Local Linux order services with real fences and fake point bookkeeping."""

from __future__ import annotations

import os
import shlex
import signal
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Condition, Event, Thread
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


class _OutOfSequence(RuntimeError):
    """An explicit sequence rejection, distinct from a transport failure."""


def _request(directory: Path, order: int) -> bool:
    web = directory.name == "web"
    port = int((directory / "ready").read_text())
    with socket.create_connection((HOST, port), timeout=2) as conn:
        conn.sendall(f"{'order' if web else 'apply'} {order}\n".encode())
        with conn.makefile("rb") as stream:
            reply = stream.readline(64)
    if not reply:
        raise ConnectionError("connection closed before reply")
    if reply == f"busy {order}\n".encode():
        return False
    if reply == f"out-of-sequence {order}\n".encode():
        raise _OutOfSequence(f"{directory.name} rejected order {order}")
    expected = f"{'ack' if web else 'ok'} {order}\n".encode()
    if reply != expected:
        raise RuntimeError(f"{directory.name}: expected {expected!r}, got {reply!r}")
    return True


class _Traffic:
    """One outstanding order; only an exact acknowledgement advances the ID."""

    def __init__(self, web: Path) -> None:
        self.web = web
        self.changed = Condition()
        self.stop = Event()
        self.orders: list[int] = []
        self.busy = 0
        self.error: Exception | None = None
        self.thread = Thread(target=self._run, name="transaction-client")

    def _run(self) -> None:
        order = 1
        try:
            while not self.stop.is_set():
                try:
                    accepted = _request(self.web, order)
                except OSError:
                    self.stop.wait(0.01)
                    continue
                with self.changed:
                    if accepted:
                        self.orders.append(order)
                        order += 1
                    else:
                        self.busy += 1
                        if self.busy == 1:
                            # Quiesce waits for proof the client saw a refusal.
                            (self.web / "refused").write_text(str(order))
                    self.changed.notify_all()
                self.stop.wait(0.005 if accepted else 0.01)
        except Exception as error:
            with self.changed:
                self.error = error
                self.changed.notify_all()

    def snapshot(self, minimum: int = 0) -> list[int]:
        with self.changed:
            if not self.changed.wait_for(
                lambda: self.error is not None or len(self.orders) >= minimum, timeout=5
            ):
                raise TimeoutError(f"only {len(self.orders)} acknowledgements; wanted {minimum}")
            if self.error is not None:
                raise self.error
            return self.orders.copy()


def _serve(directory: Path) -> None:
    web = directory.name == "web"
    inflight = directory / "inflight"
    inflight.write_text("0")
    fences = [directory / "fence"]
    if web:
        # Resume visits web first. Keep admission closed until its peers resume.
        fences.extend(directory.parent / tier / "fence" for tier in ("db", "cache"))
    path = directory / "ledger"
    orders = parse_ledger(path.read_text()) if path.exists() else []
    if orders != list(range(1, len(orders) + 1)):
        raise ValueError(f"non-sequential ledger: {path}")
    last = len(orders)
    (directory / "pid").write_text(str(os.getpid()))
    with socket.socket() as server, path.open("a") as ledger:
        server.bind((HOST, 0))
        server.listen()
        address = directory / "port"
        address.write_text(str(server.getsockname()[1]))
        address.rename(directory / "ready")
        while True:
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(2)
                try:
                    line = stream.readline(64)
                    if not line:
                        continue
                    verb, value = line.split()
                    if verb != (b"order" if web else b"apply"):
                        raise ValueError("unexpected order verb")
                    order = int(value)
                    inflight.write_text("1")
                    try:
                        reply = "ack" if web else "ok"
                        if any(path.exists() for path in fences):
                            reply = "busy"
                        elif order == last + 1:
                            if web:
                                for tier in ("db", "cache"):
                                    if not _request(directory.parent / tier, order):
                                        raise ConnectionError(f"{tier} fenced during apply")
                            ledger.write(f"{order}\n")
                            ledger.flush()
                            os.fsync(ledger.fileno())
                            last = order
                        elif order != last:
                            raise _OutOfSequence(f"expected {last + 1}, got {order}")
                        # A retry after a lost reply reuses the durable last ID.
                    except _OutOfSequence:
                        reply = "out-of-sequence"  # propagate a peer's rejection to the client
                    finally:
                        inflight.write_text("0")
                    conn.sendall(f"{reply} {order}\n".encode())
                except (ConnectionError, TimeoutError, ValueError):
                    continue  # The caller retries the same ID on a fresh socket.


def _reap(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    with suppress(ProcessLookupError):
        process.send_signal(signal.SIGCONT)
        process.terminate()
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _start(stack: ExitStack, directory: Path) -> subprocess.Popen[bytes]:
    directory.mkdir(exist_ok=True)
    process = subprocess.Popen(
        [sys.executable, "-m", "virtax_flow.testing.transaction_demo", str(directory)]
    )
    stack.callback(_reap, process)
    return process


def _start_stack(stack: ExitStack, root: Path) -> dict[str, subprocess.Popen[bytes]]:
    processes = {tier: _start(stack, root / tier) for tier in TIERS}
    deadline = time.monotonic() + 5
    for tier, process in processes.items():
        while not (root / tier / "ready").exists():
            if process.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f"{root.name}/{tier} failed to start")
            time.sleep(0.01)
    return processes


def _config(directory: Path, pid: int) -> dict[str, Any]:
    # Never use a value read from disk as a signal target. The parent retains
    # the unreaped child throughout the cut, so its PID cannot be recycled.
    check = f'set -e; cd {shlex.quote(str(directory))}; test "$(cat pid)" = {pid}; '
    witness = "until test -s refused; do sleep 0.01; done; " if directory.name == "web" else ""
    return {
        "hook_timeout_seconds": 4,
        "quiesce": [
            check
            + ": > fence; "
            + witness
            + 'until test "$(cat inflight)" = 0 && sleep 0.01 && test "$(cat inflight)" = 0; '
            f"do sleep 0.01; done; kill -STOP {pid}; "
            f"until grep -q '^State:[[:space:]]*T' /proc/{pid}/status; do sleep 0.01; done"
        ],
        "resume": [check + f"rm -f fence; kill -CONT {pid}"],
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
    window: list[int]
    pre_cut: list[int]
    busy: int
    torn: dict[str, list[int]]
    missing: list[int]
    fleet: dict[str, list[int]]
    resumed: int
    fenced: set[str]
    pids: list[int]
    torn_next_accepted: bool
    fleet_next_accepted: bool
    fleet_next_order: int
    fleet_after: dict[str, list[int]]


def _restore(client: Client, points: dict[str, str], root: Path) -> dict[str, list[int]]:
    ledgers = {}
    for tier, point in points.items():
        mid = client.machine.create(point, wait=True).id
        try:
            data = b"".join(client.machine.fs.read(mid, "/ledger"))
            (root / tier).mkdir(parents=True)
            (root / tier / "ledger").write_bytes(data)
            ledgers[tier] = parse_ledger(data.decode())
        finally:
            _remove(client, mid)
    return ledgers


def _restart(root: Path, order: int, pids: list[int]) -> tuple[bool, dict[str, list[int]]]:
    with ExitStack() as stack:
        processes = _start_stack(stack, root)
        pids.extend(process.pid for process in processes.values())
        try:
            accepted = _request(root / "web", order)
        except _OutOfSequence:
            accepted = False
        else:
            if not accepted:
                raise AssertionError("unexpected busy reply from a fresh stack")
    # Check files after reaping the restarted servers, independent of their memory.
    after = {tier: parse_ledger((root / tier / "ledger").read_text()) for tier in TIERS}
    return accepted, after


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

    traffic = _Traffic(root / "web")
    independent = {}
    traffic.thread.start()
    try:
        minimum = 3
        for tier, mid in machines.items():
            # The last snapshot of acknowledgements precedes the cache capture:
            # don't count an apply still waiting for web's acknowledgement.
            window = traffic.snapshot(minimum)
            independent[tier] = client.machine.capture(mid, wait=True).id
            captured = parse_ledger(cluster.files(mid)[b"/ledger"].decode())
            minimum = captured[-1] + 2

        pre_cut = traffic.snapshot()
        report = fleet_cut(client, list(machines.values()), service=SERVICE, timeout=5)
        if report.status != "consistent" or fenced != set(TIERS):
            raise AssertionError(f"cut failed: {report}, stopped at capture: {fenced}")
        at_return = traffic.snapshot()
        traffic.snapshot(len(at_return) + 2)
    finally:
        traffic.stop.set()
        traffic.thread.join()

    acknowledged = traffic.snapshot()
    torn_root = root / "restored_torn"
    torn = _restore(client, independent, torn_root)
    missing = [order for order in window if any(order not in ids for ids in torn.values())]
    if not (
        torn["web"][-1] < torn["db"][-1] < torn["cache"][-1]
        and missing
        and set(window) <= set(torn["cache"])
        and all(ids == acknowledged[: len(ids)] for ids in torn.values())
    ):
        raise AssertionError(f"unexpected independent restore: {torn}")

    for tier in TIERS:
        if parse_ledger((root / tier / "ledger").read_text()) != acknowledged:
            raise AssertionError(f"{tier} did not advance after resume")
    fleet_root = root / "restored_fleet"
    fleet = _restore(
        client, {tier: report.points[mid] for tier, mid in machines.items()}, fleet_root
    )
    boundary = fleet["web"]
    if not (
        traffic.busy > 0
        and boundary == fleet["db"] == fleet["cache"]
        and pre_cut == boundary[: len(pre_cut)]
        and boundary == acknowledged[: len(boundary)]
        and len(acknowledged) >= len(boundary) + 2
    ):
        raise AssertionError(f"restored ledgers disagree with acknowledgements: {fleet}")
    all_pids = pids.copy()
    torn_accepted, torn_after = _restart(torn_root, torn["web"][-1] + 1, all_pids)
    if torn_accepted or torn_after != torn:
        raise AssertionError(f"torn stack failed to reject without writing: {torn_after}")
    next_order = boundary[-1] + 1
    fleet_accepted, fleet_after = _restart(fleet_root, next_order, all_pids)
    if not fleet_accepted or any(ids != [*boundary, next_order] for ids in fleet_after.values()):
        raise AssertionError(f"restarted fleet failed to commit order {next_order}: {fleet_after}")
    return TransactionResult(
        acknowledged=acknowledged,
        window=window,
        pre_cut=pre_cut,
        busy=traffic.busy,
        torn=torn,
        missing=missing,
        fleet=fleet,
        resumed=acknowledged[-1],
        fenced=fenced,
        pids=all_pids,
        torn_next_accepted=torn_accepted,
        fleet_next_accepted=fleet_accepted,
        fleet_next_order=next_order,
        fleet_after=fleet_after,
    )


def run_transaction_demo() -> TransactionResult:
    with TemporaryDirectory() as temp, ExitStack() as stack:
        root = Path(temp)
        processes = _start_stack(stack, root)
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
