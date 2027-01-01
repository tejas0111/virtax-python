"""Edge cases for fence recovery and token ordering."""

from __future__ import annotations

import threading
import time

from virtax_flow.fence import AdmissionFence


def test_timed_out_quiesce_can_finish_after_late_drain() -> None:
    fence = AdmissionFence()
    entered = threading.Event()
    release = threading.Event()

    def operation() -> None:
        with fence.operation():
            entered.set()
            release.wait(2)

    worker = threading.Thread(target=operation)
    worker.start()
    assert entered.wait(1)
    timed_out = fence.quiesce("late", drained_seq=4, timeout=0.01)
    assert not timed_out.ok and timed_out.timed_out
    assert not fence.admit().allowed

    release.set()
    worker.join(1)
    retried = fence.quiesce("late", drained_seq=4, timeout=1)
    assert retried.ok
    assert retried.drained_seq == 4
    expired = AdmissionFence().quiesce(
        "expired", drained_seq=1, deadline=time.monotonic() - 1
    )
    assert not expired.ok and expired.timed_out and expired.token is None


def test_corrupt_state_file_fails_closed(tmp_path) -> None:
    state_dir = tmp_path / "fence"
    fence = AdmissionFence(state_dir=state_dir)
    assert fence.quiesce("cut", drained_seq=3).ok
    (state_dir / "state.json").write_text('{"fenced":')

    reopened = AdmissionFence(state_dir=state_dir)
    assert reopened.status().admission_open is False
    assert reopened.fenced
    assert not reopened.admit().allowed
    assert not reopened.resume("cut", tokens=[1], seqs=[3]).ok
    # An empty-but-present state file is also corrupt, not a fresh store.
    (state_dir / "state.json").write_text("{}")
    empty = AdmissionFence(state_dir=state_dir)
    assert empty.fenced and not empty.admit().allowed
    # An operator can still start a fresh, explicitly named cut to recover.
    assert reopened.quiesce("recovered", drained_seq=3).ok


def test_supplied_token_must_not_regress_monotonic_counter() -> None:
    fence = AdmissionFence()
    first = fence.quiesce("first", drained_seq=1, token=8)
    assert first.ok
    assert fence.resume("first", tokens=[8], seqs=[1]).ok

    second = fence.quiesce("second", drained_seq=2, token=7)
    assert not second.ok
    assert second.token is None or second.token >= 8


def test_supplied_token_must_exceed_counter_after_restart(tmp_path) -> None:
    fence = AdmissionFence(state_dir=tmp_path)
    assert fence.quiesce("first", drained_seq=1, token=8).ok
    assert fence.resume("first", tokens=[8], seqs=[1]).ok
    reopened = AdmissionFence(state_dir=tmp_path)
    for token in (7, 8):
        stale = reopened.quiesce("second", drained_seq=2, token=token)
        assert not stale.ok and "counter" in (stale.error or "")
        assert reopened.admit().allowed
    fresh = reopened.quiesce("second", drained_seq=2)
    assert fresh.ok and fresh.token == 9


def test_resume_rejects_missing_partner_values() -> None:
    fence = AdmissionFence(participants=["a", "b"])
    quiesced = fence.quiesce("partners", drained_seq=9)
    assert quiesced.ok

    result = fence.resume("partners", tokens={"a": quiesced.token}, seqs={"a": 9})
    assert not result.ok
    assert fence.fenced


def test_drain_timeout_cannot_be_resumed_without_certified_token() -> None:
    fence = AdmissionFence()
    entered = threading.Event()
    release = threading.Event()

    def operation() -> None:
        with fence.operation():
            entered.set()
            release.wait(5)

    worker = threading.Thread(target=operation)
    worker.start()
    assert entered.wait(1)
    try:
        timed_out = fence.quiesce("late", drained_seq=4, timeout=0.01)
        assert not timed_out.ok and timed_out.timed_out and timed_out.token is None
        result = fence.resume("late", tokens=[99], seqs=[4])
        assert not result.ok and "not certified" in (result.error or "")
        assert fence.fenced
    finally:
        release.set()
        worker.join(1)


def test_replayed_quiesce_after_resume_is_rejected() -> None:
    fence = AdmissionFence()
    quiesced = fence.quiesce("cut-repeat", drained_seq=1)
    assert quiesced.ok
    assert fence.resume("cut-repeat", tokens=[quiesced.token], seqs=[1]).ok
    replay = fence.quiesce("cut-repeat", drained_seq=2)
    assert not replay.ok and "released" in (replay.error or "")
    assert fence.admit().allowed


def test_resume_cannot_shrink_participant_membership() -> None:
    fence = AdmissionFence(participants=["a", "b"])
    quiesced = fence.quiesce("cut-members", drained_seq=5)
    assert quiesced.ok
    shrunk = fence.resume(
        "cut-members", participants=["a"], tokens=[quiesced.token], seqs=[5]
    )
    assert not shrunk.ok and "membership" in (shrunk.error or "")
    assert fence.fenced
    full = fence.resume(
        "cut-members", participants=["a", "b"],
        tokens=[quiesced.token, quiesced.token], seqs=[5, 5],
    )
    assert full.ok


def test_concurrent_second_cut_is_rejected() -> None:
    fence = AdmissionFence()
    entered = threading.Event()
    release = threading.Event()

    def operation() -> None:
        with fence.operation():
            entered.set()
            release.wait(5)

    worker = threading.Thread(target=operation)
    worker.start()
    assert entered.wait(1)
    first: dict[str, object] = {}

    def run_first() -> None:
        first["result"] = fence.quiesce("cut-a", drained_seq=1, timeout=2.0)

    thread = threading.Thread(target=run_first)
    thread.start()
    for _ in range(100):
        if fence.status().cut == "cut-a":
            break
        time.sleep(0.01)
    second = fence.quiesce("cut-b", drained_seq=2, timeout=0.2)
    assert not second.ok and (
        "different cut" in (second.error or "") or "in progress" in (second.error or "")
    )
    release.set()
    thread.join(2)
    worker.join(2)
    assert first["result"].ok and first["result"].cut == "cut-a"  # type: ignore[union-attr]


def test_state_dir_from_different_cut_is_rejected(tmp_path) -> None:
    d1 = tmp_path / "s1"
    other = AdmissionFence(state_dir=d1)
    assert other.quiesce("cut-one", drained_seq=5).ok
    reader = AdmissionFence(state_dir=tmp_path / "reader")
    assert reader.quiesce("cut-two", drained_seq=5).ok
    result = reader.resume("cut-two", state_dirs=[d1], quorum=1)
    assert not result.ok and "belongs to cut" in (result.error or "")
    assert reader.fenced
