import os
import signal
import threading
from pathlib import Path

import pytest

from virtax_flow.testing import transaction_demo as demo

pytestmark = pytest.mark.timeout(20)


def test_fleet_cut_preserves_an_acknowledged_prefix_under_load():
    result = demo.run_transaction_demo()
    orders = result.acknowledged
    assert orders == list(range(1, len(orders) + 1))
    web, db, cache = (result.torn[tier] for tier in ("web", "db", "cache"))
    assert 3 <= max(web) < max(db) < max(cache)
    assert result.missing and set(result.missing) == set(result.window) - set(web)
    assert set(result.window) <= set(cache)
    restored = result.fleet["web"]
    assert restored == result.fleet["db"] == result.fleet["cache"]
    assert result.pre_cut == restored[: len(result.pre_cut)]
    assert restored == orders[: len(restored)]
    assert result.resumed == orders[-1] >= restored[-1] + 2
    assert result.busy > 0
    assert result.fenced == {"web", "db", "cache"}
    assert not any(t.name == "transaction-client" for t in threading.enumerate())
    assert not result.torn_next_accepted
    assert result.fleet_next_accepted
    assert result.fleet_next_order == restored[-1] + 1
    assert result.fleet_after == {
        tier: [*ids, result.fleet_next_order] for tier, ids in result.fleet.items()
    }
    assert len(set(result.pids)) == 9
    assert all(not Path(f"/proc/{pid}").exists() for pid in result.pids)


def test_parse_ledger_preserves_order_and_duplicates():
    assert demo.parse_ledger("3\n1\n1\n") == [3, 1, 1]
    with pytest.raises(ValueError):
        demo.parse_ledger("1\n2")  # incomplete record


def test_lost_ack_retries_without_duplicate_writes(monkeypatch):
    request = demo._request
    attempts: list[int] = []

    def lose_first_reply(directory, order):
        attempts.append(order)
        accepted = request(directory, order)
        if len(attempts) == 1:
            assert accepted
            raise TimeoutError("reply lost after web committed")
        return accepted

    monkeypatch.setattr(demo, "_request", lose_first_reply)
    result = demo.run_transaction_demo()
    assert attempts[:2] == [1, 1]
    assert all(ids.count(1) == 1 for ids in result.fleet.values())


@pytest.mark.parametrize("stage", ["cut", "restored_fleet"])
def test_failure_reaps_even_stopped_children(monkeypatch, stage):
    pids: list[int] = []
    start = demo._start

    def track(*args, **kwargs):
        process = start(*args, **kwargs)
        pids.append(process.pid)
        return process

    def fail(*args, **kwargs):
        if stage == "cut":
            assert any(t.name == "transaction-client" for t in threading.enumerate())
        for pid in pids[-3:]:
            os.kill(pid, signal.SIGSTOP)
        raise RuntimeError("injected failure")

    request = demo._request

    def fail_on_restart(directory, order):
        if directory.parent.name == "restored_fleet":
            fail()
        return request(directory, order)

    monkeypatch.setattr(demo, "_start", track)
    if stage == "cut":
        monkeypatch.setattr(demo, "fleet_cut", fail)
    else:
        monkeypatch.setattr(demo, "_request", fail_on_restart)
    with pytest.raises(RuntimeError, match="injected failure"):
        demo.run_transaction_demo()
    assert len(pids) == (3 if stage == "cut" else 9)
    assert not any(t.name == "transaction-client" for t in threading.enumerate())
    assert all(not Path(f"/proc/{pid}").exists() for pid in pids)
