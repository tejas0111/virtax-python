"""Edge cases for fence recovery and token ordering."""

from __future__ import annotations

import threading

import pytest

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


def test_corrupt_state_file_recovers_as_open(tmp_path) -> None:
    state_dir = tmp_path / "fence"
    fence = AdmissionFence(state_dir=state_dir)
    assert fence.quiesce("cut", drained_seq=3).ok
    (state_dir / "state.json").write_text('{"fenced":')

    reopened = AdmissionFence(state_dir=state_dir)
    assert reopened.status().admission_open
    assert not reopened.fenced


@pytest.mark.xfail(strict=True, reason="quiesce accepts a supplied token below its persisted counter")
def test_supplied_token_must_not_regress_monotonic_counter() -> None:
    fence = AdmissionFence()
    first = fence.quiesce("first", drained_seq=1, token=8)
    assert first.ok
    assert fence.resume("first", tokens=[8], seqs=[1]).ok

    second = fence.quiesce("second", drained_seq=2, token=7)
    assert not second.ok
    assert second.token is None or second.token >= 8


def test_resume_rejects_missing_partner_values() -> None:
    fence = AdmissionFence(participants=["a", "b"])
    quiesced = fence.quiesce("partners", drained_seq=9)
    assert quiesced.ok

    result = fence.resume("partners", tokens={"a": quiesced.token}, seqs={"a": 9})
    assert not result.ok
    assert fence.fenced
