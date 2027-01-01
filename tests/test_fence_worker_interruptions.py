"""Abnormal durable workers must never publish restartable certificates."""

import asyncio

import pytest

from virtax_flow.fence import AdmissionFence


class Abort(BaseException):
    pass


@pytest.mark.parametrize("error", [Abort, asyncio.CancelledError, SystemExit])
def test_aborted_flush_is_not_certified_after_restart(tmp_path, error):
    def flush():
        raise error("durable flush aborted")

    gate = AdmissionFence(state_dir=tmp_path, flush_callback=flush)
    result = gate.quiesce("cut", 8)
    assert not result.ok and not result.flushed and result.token is None
    assert "durable flush aborted" in result.error
    restored = AdmissionFence(state_dir=tmp_path)
    assert restored.token is None and restored.fenced
    assert restored.status().token_counter == 0
    gate._flush_callback = lambda: True
    assert gate.quiesce("cut", 8).token == 1
