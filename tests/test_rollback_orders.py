import json
import runpy
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUEST = ROOT / "guest/rollback_orders.py"


@pytest.mark.parametrize("repair", [False, True])
def test_ack_visibility_and_session(tmp_path, repair):
    def call(mode):
        return json.loads(subprocess.check_output([sys.executable, GUEST, mode], cwd=tmp_path))

    with subprocess.Popen([sys.executable, GUEST, "serve"], cwd=tmp_path) as server:
        try:
            sessions = set()
            for i, action in enumerate(["init", "expand", "write-v2", "backfill-v1"]):
                result = call(action)
                if repair and i == 1:
                    call("repair-dual-write")
                expected = ["order-41"] if i < 2 else ["order-41", "order-42"]
                assert result["acknowledged"] == expected
                forward, old = call("check-forward"), call("check-old")
                sessions.update(r["session"] for r in (result, forward, old))
                assert forward["visible"] == expected
                assert forward["pass"]
                if i == 2 and not repair:
                    assert old["visible"] == ["order-41"]
                    assert old["missing"] == ["order-42"]
                    assert not old["pass"]
                else:
                    assert old["pass"] and old["visible"] == expected
            assert len(sessions) == 1
            with sqlite3.connect(tmp_path / "orders.db") as db:
                db.execute('DELETE FROM orders WHERE id="order-41"')
            assert call("check-forward")["missing"] == ["order-41"]
        finally:
            server.terminate()


def test_report_rejects_wrong_fork_or_wrong_missing_id():
    boundary = runpy.run_path(str(ROOT / "scripts/live_rollback_orders.py"))["boundary"]
    ack = ["order-41", "order-42"]
    parent = {"session": "abc", "acknowledged": ack}
    forward = {**parent, "visible": ack, "pass": True, "missing": [], "reason": ""}
    old = {
        **parent,
        "visible": ack[:1],
        "pass": False,
        "missing": ack[1:],
        "reason": "missing acknowledged order-42",
    }
    row = boundary(2, parent, forward, old, False)
    assert row["expected"] and row["acknowledged"] == ack
    assert row["forward"]["pass"] and "order-42" in row["old"]["reason"]
    assert not boundary(2, parent, forward, old, True)["expected"]
    for bad in [{"session": "other"}, {"missing": ["order-41"]}, {"acknowledged": []}]:
        assert not boundary(2, parent, forward, {**old, **bad}, False)["expected"]
