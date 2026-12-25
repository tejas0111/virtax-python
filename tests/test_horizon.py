"""Rollback Horizon: old-reader compatibility at every forward boundary."""

from __future__ import annotations

import json

import pytest

from virtax_flow import connect
from virtax_flow.errors import Failure, VirtaxError
from virtax_flow.horizon import rollback_horizon
from virtax_flow.testing import Control

STEPS = [
    {"id": "expand", "do": [{"write": ["/schema", "v2"]}]},
    {
        "id": "write-v2",
        "do": [
            {"write": ["/db/v2/order-42", "ok"]},
            {"append": ["/ack/ids", "order-42\n"]},
        ],
    },
    {"id": "backfill-v1", "do": [{"copy": ["/db/v2/order-42", "/db/v1/order-42"]}]},
]
NEW_READER = {
    "all": [
        {"lines_present": {"list": "/ack/ids", "in": ["/db/v1", "/db/v2"]}},
        {"fs_exists": "/db/v1/order-41"},
    ]
}
OLD_READER = {
    "all": [
        {"lines_present": {"list": "/ack/ids", "in": "/db/v1"}},
        {"fs_exists": "/db/v1/order-41"},
    ]
}


@pytest.fixture
def seeded():
    with Control() as cluster, connect(cluster.endpoint, api_key="test") as client:
        boot = client.image.oci("python:3.13-slim")
        machine = client.machine.create(boot.id, wait=True)
        client.machine.fs.write(machine.id, "/db/v1/order-41", "ok")
        client.machine.fs.write(machine.id, "/ack/ids", "")
        yield client, machine, cluster


def test_unavailable_old_reader_is_inconclusive(seeded, monkeypatch):
    client, machine, _ = seeded

    def evaluate(client, branch, reader, timeout):
        if reader != NEW_READER:
            raise VirtaxError(Failure("unavailable", "unavailable", "busy"))
        return True, "ok"

    monkeypatch.setattr("virtax_flow.horizon.evaluate_invariant", evaluate)
    report = rollback_horizon(
        client, STEPS[:1], new_reader=NEW_READER, old_reader=OLD_READER, from_=machine.id,
    )
    assert report.status == "inconclusive" and report.first_rollback_failure is None
    for boundary in report.boundaries:
        assert boundary.control == "pass" and boundary.rollback == "invalid"
        assert boundary.as_dict()["rollback_error_kind"] == "unavailable"


def test_unavailable_readers_are_invalid(seeded, monkeypatch):
    client, machine, _ = seeded

    def unavailable(*args):
        raise ValueError("reader unavailable")

    monkeypatch.setattr("virtax_flow.horizon.evaluate_invariant", unavailable)
    report = rollback_horizon(
        client, STEPS[:1], new_reader=NEW_READER, old_reader=OLD_READER, from_=machine.id,
    )
    assert report.boundaries[0].control == report.boundaries[0].rollback == "invalid"


def test_rollback_horizon_finds_window_and_recovery(seeded):
    client, machine, cluster = seeded
    report = rollback_horizon(
        client, STEPS, new_reader=NEW_READER, old_reader=OLD_READER,
        from_=machine.id, downgrade=[{"write": ["/schema", "v1"]}],
    )
    assert report.status == "rollback-window"
    assert len(report.boundaries) == 4
    assert [b.rollback for b in report.boundaries] == ["pass", "pass", "fail", "pass"]
    assert [b.control for b in report.boundaries] == ["pass"] * 4
    assert report.guaranteed_prefix == 1
    assert report.first_rollback_failure == 2
    assert report.recovery_boundary == 3
    assert report.passing_islands == (3,)
    assert "order-42" in (report.boundaries[2].rollback_text or "")
    assert "rollback-window" in report.format()
    assert report.cleanup_ok is True
    # The seed machine is untouched and nothing is left behind.
    assert "/schema" not in cluster._files[machine.id]
    assert cluster._points == {}
    assert list(cluster._machines) == [machine.id]
    assert len(cluster._disks) == 1


def test_rollback_horizon_all_safe_when_old_reader_keeps_up(seeded):
    client, machine, _ = seeded
    compatible_steps = [
        {
            "id": "write-v1",
            "do": [
                {"write": ["/db/v1/order-42", "ok"]},
                {"append": ["/ack/ids", "order-42\n"]},
            ],
        }
    ]
    report = rollback_horizon(
        client, compatible_steps, new_reader=NEW_READER, old_reader=OLD_READER,
        from_=machine.id,
    )
    assert report.status == "safe"
    assert report.guaranteed_prefix == 1
    assert report.first_rollback_failure is None
    assert report.passing_islands == ()


def test_rollback_horizon_control_failure_is_inconclusive(seeded):
    client, machine, _ = seeded
    report = rollback_horizon(
        client, STEPS, new_reader={"fs_exists": "/never"},
        old_reader=OLD_READER, from_=machine.id,
    )
    assert report.status == "inconclusive"
    assert all(b.control == "fail" for b in report.boundaries)
    assert report.first_rollback_failure is None


def test_rollback_horizon_forward_failure_stops_the_scan(seeded):
    client, machine, _ = seeded
    broken = [
        {"id": "expand", "do": [{"write": ["/schema", "v2"]}]},
        {"id": "broken", "do": [{"copy": ["/missing/source", "/x"]}]},
        {"id": "never", "do": [{"write": ["/schema", "v3"]}]},
    ]
    report = rollback_horizon(
        client, broken, new_reader=NEW_READER, old_reader=OLD_READER,
        from_=machine.id,
    )
    assert report.status == "forward-failure"
    assert report.forward_failure is not None
    assert report.forward_failure["index"] == 1
    assert report.forward_failure["step"] == "broken"
    assert len(report.boundaries) == 2  # boundaries 0 and 1 were checked


def test_rollback_horizon_downgrade_failure_is_classified(seeded):
    client, machine, _ = seeded
    report = rollback_horizon(
        client, STEPS[:1], new_reader=NEW_READER, old_reader=OLD_READER,
        from_=machine.id, downgrade=[{"copy": ["/missing", "/x"]}],
    )
    assert report.status == "rollback-failure"
    assert all(b.rollback == "invalid" for b in report.boundaries)


def test_rollback_horizon_rejects_bad_input(seeded):
    client, machine, _ = seeded
    with pytest.raises(ValueError, match="do"):
        rollback_horizon(
            client, [{"id": "x"}], new_reader=NEW_READER, old_reader=OLD_READER,
            from_=machine.id,
        )
    with pytest.raises(ValueError, match="invariant"):
        rollback_horizon(
            client, STEPS[:1], new_reader={"nope": 1}, old_reader=OLD_READER,
            from_=machine.id,
        )


@pytest.mark.parametrize("clear_ledger", [False, True])
def test_rollback_horizon_cli_on_bundled_scenario(capsys, tmp_path, clear_ledger):
    from pathlib import Path

    from virtax_flow.__main__ import main

    scenario = Path("examples/horizon-rollback.json")
    if clear_ledger:
        spec = json.loads(scenario.read_text())
        spec["downgrade"].append({"write": ["/ack/ids", ""]})
        scenario = tmp_path / "clear-ledger.json"
        scenario.write_text(json.dumps(spec))
    out = tmp_path / "horizon.json"
    status = main([
        "horizon", str(scenario), "--simulate", "--json", str(out)
    ])
    printed = capsys.readouterr().out
    assert status == 1
    assert "rollback-window" in printed
    data = json.loads(out.read_text())
    assert [b["rollback"] for b in data["boundaries"]] == ["pass", "pass", "fail", "pass"]
    assert "order-42" in data["boundaries"][2]["rollback_text"]
    assert data["first_rollback_failure"] == 2
    assert data["recovery_boundary"] == 3
    assert data["backend"]["simulated"] is True
    assert data["status"] == "rollback-window"


def test_rollback_horizon_cli_requires_target_or_simulate(monkeypatch, capsys):
    from virtax_flow.__main__ import main

    monkeypatch.delenv("VIRTAX_API", raising=False)
    assert main(["horizon", "examples/horizon-rollback.json"]) == 2
    assert "no target" in capsys.readouterr().out
