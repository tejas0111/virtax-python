import os
import signal
from pathlib import Path

import pytest

from virtax_flow.testing import transaction_demo as demo

pytestmark = pytest.mark.timeout(20)


def test_acknowledged_orders_survive_only_the_coordinated_restore():
    result = demo.run_transaction_demo()
    orders = [1, 2, 3, 4, 5, 6, 7]
    assert result.acknowledged == orders
    assert result.torn == {"web": orders[:3], "db": orders[:5], "cache": orders}
    assert result.missing == [4, 5, 6, 7]
    assert result.fleet == {"web": orders, "db": orders, "cache": orders}
    assert result.resumed == 8
    assert result.fenced == {"web", "db", "cache"}
    assert len(set(result.pids)) == 3
    assert all(not Path(f"/proc/{pid}").exists() for pid in result.pids)


def test_parse_ledger_preserves_order_and_duplicates():
    assert demo.parse_ledger("3\n1\n1\n") == [3, 1, 1]
    with pytest.raises(ValueError):
        demo.parse_ledger("1\n2")  # incomplete record


def test_failure_reaps_even_stopped_children(monkeypatch):
    pids = []
    start = demo._start

    def track(*args, **kwargs):
        process = start(*args, **kwargs)
        pids.append(process.pid)
        return process

    def fail(*args, **kwargs):
        for pid in pids:
            os.kill(pid, signal.SIGSTOP)
        raise RuntimeError("injected cut failure")

    monkeypatch.setattr(demo, "_start", track)
    monkeypatch.setattr(demo, "fleet_cut", fail)
    with pytest.raises(RuntimeError, match="injected cut failure"):
        demo.run_transaction_demo()
    assert len(pids) == 3
    assert all(not Path(f"/proc/{pid}").exists() for pid in pids)
