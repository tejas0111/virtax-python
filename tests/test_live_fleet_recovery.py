import runpy
from pathlib import Path

import pytest

proof = runpy.run_path(str(Path(__file__).parents[1] / "scripts/live_fleet_recovery.py"))


@pytest.mark.parametrize(
    "field,value", [("cut", "other"), ("quiesced", True), ("epoch", 9), ("pid", 99)]
)
def test_idle_and_original_writer_are_both_required(field, value):
    guest = dict(cut=None, quiesced=False, epoch=10, pid=42, fence=8, before=9)
    assert proof["writer_ok"](guest, 42)
    guest[field] = value
    assert not proof["writer_ok"](guest, 42)


def test_checkpoint_requires_written_ack_and_no_pending_rpc():
    data = dict(phase="capturing", prepared=["a", "b"], points={}, resumed=[], pending="a")
    assert not proof["checkpoint"](data, "capturing")
    data.update(points={"a": "p"}, pending=None)
    assert proof["checkpoint"](data, "capturing")
    data.update(pending="b")
    assert not proof["checkpoint"](data, "capturing")


def test_incomplete_or_dirty_run_cannot_pass():
    drills = [dict(name=name, status="recovered", cleanup_ok=True) for name in proof["DRILLS"]]
    passed = proof["passed"]
    assert passed(drills, [], [])
    assert not passed(drills[:-1], [], [])
    assert not passed(drills, [], ["disk remains"])
    drills[1]["cleanup_ok"] = False
    assert not passed(drills, [], [])
