"""Tests for the transactional admission fence adapter."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

from virtax_flow.fence import (
    AdmissionFence,
    QuiesceResult,
)


def test_admission_refused_while_fenced() -> None:
    fence = AdmissionFence(participants=["a", "b"])
    assert fence.admit().allowed is True
    result = fence.quiesce(cut="cut-1", drained_seq=42, timeout=1.0)
    assert result.ok is True
    assert result.token is not None
    assert result.drained_seq == 42
    decision = fence.admit()
    assert decision.allowed is False
    assert decision.response in {"busy", "refused"}
    assert fence.fenced is True
    assert fence.drained_seq == 42


def test_inflight_drained_before_ack() -> None:
    fence = AdmissionFence()
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    def worker() -> None:
        with fence.operation():
            started.set()
            release.wait(timeout=2)
        finished.set()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    started.wait(timeout=2)

    # Quiesce should not complete while an operation is in flight.
    result_box: dict[str, QuiesceResult] = {}

    def run_quiesce() -> None:
        result_box["r"] = fence.quiesce(cut="cut-2", drained_seq=7, timeout=1.0)

    qthread = threading.Thread(target=run_quiesce, daemon=True)
    qthread.start()
    time.sleep(0.2)
    assert not finished.is_set()
    # Release in-flight work; quiesce should then succeed.
    release.set()
    qthread.join(timeout=2)
    assert finished.is_set()
    assert result_box["r"].ok is True
    assert result_box["r"].active == 0


def test_timeout_returns_failure() -> None:
    fence = AdmissionFence()
    started = threading.Event()
    release = threading.Event()

    def worker() -> None:
        with fence.operation():
            started.set()
            release.wait(timeout=5)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    started.wait(timeout=2)

    result = fence.quiesce(cut="cut-timeout", drained_seq=1, timeout=0.1)
    assert result.ok is False
    assert result.timed_out is True
    assert result.token is None
    # Leaves fenced/closed, not resumed.
    assert fence.fenced is True or not fence.admit().allowed
    release.set()
    thread.join(timeout=2)


def test_durable_sequence_flush() -> None:
    flushed: list[int] = []

    def flush() -> bool:
        flushed.append(1)
        return True

    fence = AdmissionFence(flush_callback=flush)
    result = fence.quiesce(cut="cut-flush", drained_seq=99, timeout=1.0, flush=flush)
    assert result.ok is True
    assert result.flushed is True
    assert flushed == [1]
    assert fence.drained_seq == 99

    # Flush failure blocks success.
    fence2 = AdmissionFence()

    def bad_flush() -> bool:
        raise RuntimeError("boom")

    r2 = fence2.quiesce(cut="cut-bad", drained_seq=1, timeout=1.0, flush=bad_flush)
    assert r2.ok is False
    assert r2.token is None


def test_resume_mismatch_blocks() -> None:
    fence = AdmissionFence(participants=["a", "b"])
    q = fence.quiesce(cut="cut-m", drained_seq=5, timeout=1.0)
    assert q.ok is True
    token = q.token
    # Mismatched seqs -> reject.
    r = fence.resume(
        cut="cut-m",
        participants=["a", "b"],
        tokens=[token, token],
        seqs=[5, 6],
    )
    assert r.ok is False
    assert "mismatch" in (r.error or "").lower()
    assert fence.fenced is True

    # Matching -> success.
    r2 = fence.resume(
        cut="cut-m",
        participants=["a", "b"],
        tokens=[token, token],
        seqs=[5, 5],
    )
    assert r2.ok is True
    assert fence.fenced is False
    assert fence.admit().allowed is True


def test_idempotent_quiesce_and_resume() -> None:
    fence = AdmissionFence()
    r1 = fence.quiesce(cut="cut-id", drained_seq=3, timeout=1.0)
    assert r1.ok is True
    token1 = r1.token
    r2 = fence.quiesce(cut="cut-id", drained_seq=3, timeout=1.0)
    assert r2.ok is True
    assert r2.idempotent is True
    assert r2.token == token1

    rr1 = fence.resume(cut="cut-id", tokens=[token1], seqs=[3])
    assert rr1.ok is True
    rr2 = fence.resume(cut="cut-id", tokens=[token1], seqs=[3])
    assert rr2.ok is True
    assert rr2.idempotent is True


def test_file_persistence_reopen_recovery(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    fence = AdmissionFence(participants=["x"], state_dir=state_dir)
    r = fence.quiesce(cut="cut-p", drained_seq=11, timeout=1.0)
    assert r.ok is True
    token = r.token

    # Reopen from disk.
    fence2 = AdmissionFence(state_dir=state_dir)
    assert fence2.fenced is True
    assert fence2.cut == "cut-p"
    assert fence2.token == token
    assert fence2.drained_seq == 11
    assert fence2.participants == ("x",)

    # Resume via state dir.
    r2 = fence2.resume(cut="cut-p", state_dirs=[state_dir], quorum=1)
    # Single state has token+seq; need participant list empty ok. But local check passes.
    assert r2.ok is True
    assert fence2.fenced is False

    # Reopen again reflects resumed.
    fence3 = AdmissionFence(state_dir=state_dir)
    assert fence3.fenced is False


def test_state_dirs_mismatch_resume(tmp_path: Path) -> None:
    d1 = tmp_path / "s1"
    d2 = tmp_path / "s2"
    f1 = AdmissionFence(participants=["a"], state_dir=d1)
    f2 = AdmissionFence(participants=["b"], state_dir=d2)
    r1 = f1.quiesce(cut="cut-s", drained_seq=5, timeout=1.0)
    r2 = f2.quiesce(cut="cut-s", drained_seq=6, timeout=1.0)
    assert r1.ok and r2.ok

    # Resume on a fence reading both state dirs: mismatched seqs -> reject.
    reader = AdmissionFence(state_dir=tmp_path / "reader")
    # make reader fenced with one of tokens? Instead use tokens from r1 and mismatched seqs.
    reader.quiesce(cut="cut-s", drained_seq=5, timeout=1.0)
    res = reader.resume(
        cut="cut-s",
        state_dirs=[d1, d2],
        quorum=2,
    )
    assert res.ok is False


def test_cli_exit_codes(tmp_path: Path) -> None:
    state_dir = tmp_path / "cli_state"
    state_dir.mkdir()
    python = sys.executable
    mod = "virtax_flow.fence"

    # quiesce success
    proc = subprocess.run(
        [python, "-m", mod, "quiesce", "--state", str(state_dir), "--cut", "cut-cli", "--participants", "2", "--drained-seq", "7", "--timeout", "2"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["drained_seq"] == 7

    # status
    proc = subprocess.run(
        [python, "-m", mod, "status", "--state", str(state_dir)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr

    # resume mismatch -> nonzero
    proc = subprocess.run(
        [python, "-m", mod, "resume", "--state", str(state_dir), "--cut", "cut-cli", "--participant-tokens", "1,2", "--participant-seqs", "7,8"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0

    # resume match -> success
    token = data["token"]
    proc = subprocess.run(
        [python, "-m", mod, "resume", "--state", str(state_dir), "--cut", "cut-cli", "--participant-tokens", f"{token},{token}", "--participant-seqs", "7,7"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr


def test_thread_safety_concurrent_admission(tmp_path: Path) -> None:
    fence = AdmissionFence()
    errors: list[Exception] = []
    accepted = {"n": 0}
    refused = {"n": 0}

    def worker() -> None:
        try:
            for _ in range(50):
                d = fence.admit()
                if d.allowed:
                    with fence.operation():
                        accepted["n"] += 1
                        time.sleep(0.001)
                else:
                    refused["n"] += 1
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(4)]
    for t in threads:
        t.start()
    time.sleep(0.05)
    fence.quiesce(cut="cut-ts", drained_seq=1, timeout=2.0)
    for t in threads:
        t.join(timeout=2)
    assert not errors
    # After fenced, admission refused.
    assert fence.admit().allowed is False


def test_cli_script_invocation(tmp_path: Path) -> None:
    state_dir = tmp_path / "script_state"
    state_dir.mkdir()
    fence_py = Path("src/virtax_flow/fence.py").resolve()
    proc = subprocess.run(
        [sys.executable, str(fence_py), "quiesce", "--state", str(state_dir), "--cut", "c", "--drained-seq", "1"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
