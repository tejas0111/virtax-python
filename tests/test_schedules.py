"""Schedule Explorer: enumerate legal actor interleavings over warm forks."""

from __future__ import annotations

import json

import pytest

from virtax_flow import connect
from virtax_flow.schedules import (
    _count_orders,
    _enumerate_orders,
    explore_schedules,
    replay_schedule,
)
from virtax_flow.testing import Control


def actors():
    return {
        "A": [
            {"id": "A.read", "copy": ["/count", "/tmp/A.read"]},
            {"id": "A.commit", "increment": ["/tmp/A.read", "/count"]},
        ],
        "B": [
            {"id": "B.read", "copy": ["/count", "/tmp/B.read"]},
            {"id": "B.commit", "increment": ["/tmp/B.read", "/count"]},
        ],
    }


@pytest.fixture
def seeded():
    with Control() as cluster, connect(cluster.endpoint, api_key="test") as client:
        boot = client.image.oci("python:3.13-slim")
        machine = client.machine.create(boot.id, wait=True)
        client.machine.fs.write(machine.id, "/count", "0")
        yield client, machine, cluster


@pytest.mark.parametrize("key", ["max_forks", "max_points"])
@pytest.mark.parametrize("value", [True, 1.25, None, "1", -1])
def test_rejects_invalid_budgets(key, value):
    with pytest.raises(ValueError, match=key):
        explore_schedules(None, actors(), {"fs_exists": "/count"}, from_="base", **{key: value})


def test_deep_order_graph():
    ids = [str(i) for i in range(1001)]
    before = {step: {ids[i - 1]} if i else set() for i, step in enumerate(ids)}
    for chains in ({"A": ids}, {"A": ids[:-1], "B": ids[-1:]}):
        assert _count_orders(before, chains) == 1
        assert _enumerate_orders(before, chains, 2) == [tuple(ids)]


@pytest.mark.parametrize("limit", [5, 6, 7])
def test_exhaustive_enumeration_after_count_cap(seeded, monkeypatch, limit):
    client, machine, _ = seeded
    monkeypatch.setattr("virtax_flow.schedules._count_orders", lambda *_: None)
    report = explore_schedules(
        client, actors(), {"fs_exists": "/count"}, from_=machine.id, max_forks=limit
    )
    assert report.complete == (limit >= 6)
    assert report.total_legal == (6 if limit >= 6 else None)
    assert report.checked == min(limit, 6)


def test_checkpoint_failure_preserves_borrowed_inventory(seeded):
    client, machine, cluster = seeded
    point = client.machine.capture(machine.id, wait=True)
    before = set(cluster._machines), set(cluster._disks), set(cluster._points)
    cluster.fail_next_point("cp")
    report = explore_schedules(
        client, actors(), {"equals": ["/count", "2"]}, from_=point.id, max_points=1,
    )
    assert report.complete and report.pass_count == 2 and report.fail_count == 4
    assert report.cleanup_ok and report.checkpoint_errors and not report.cleanup_errors
    assert (set(cluster._machines), set(cluster._disks), set(cluster._points)) == before


def test_missing_ledger_invalidates_exploration_and_replay(seeded):
    client, machine, _ = seeded
    invariant = {"lines_present": {"list": "/ack/typo", "in": "/db"}}
    report = explore_schedules(client, actors(), invariant, from_=machine.id, max_forks=1)
    assert report.outcomes[0].status == "invalid"
    replay = replay_schedule(client, actors(), invariant, report.outcomes[0].order, from_=machine.id)
    assert replay.status == "invalid" and not replay.reproduced


def test_replay_legality_and_unavailable_invariant(seeded, monkeypatch):
    client, machine, _ = seeded
    invariant = {"fs_exists": "/count"}
    with pytest.raises(ValueError, match="not legal"):
        replay_schedule(client, actors(), invariant, ["A.commit", "A.read", "B.read", "B.commit"],
                        from_=machine.id)

    def unavailable(*args):
        raise ValueError("reader unavailable")

    monkeypatch.setattr("virtax_flow.schedules.evaluate_invariant", unavailable)
    report = explore_schedules(client, actors(), invariant, from_=machine.id, max_forks=1)
    assert report.outcomes[0].status == "invalid"
    replay = replay_schedule(client, actors(), invariant, report.outcomes[0].order, from_=machine.id)
    assert replay.status == "invalid" and not replay.reproduced


def test_schedule_explorer_finds_lost_updates_and_swap_witness(seeded):
    client, machine, cluster = seeded
    report = explore_schedules(
        client, actors(), {"equals": ["/count", "2"]},
        from_=machine.id, max_forks=16,
    )
    assert report.total_legal == 6
    assert report.checked == 6
    assert report.complete is True
    assert report.pass_count == 2
    assert report.fail_count == 4
    assert report.status == "violation"
    passing = {
        tuple(o.order) for o in report.outcomes if o.status == "pass"
    }
    assert passing == {
        ("A.read", "A.commit", "B.read", "B.commit"),
        ("B.read", "B.commit", "A.read", "A.commit"),
    }
    assert report.witness is not None
    assert report.witness["order"] in [
        list(o.order) for o in report.outcomes if o.status == "fail"
    ]
    assert report.swap is not None
    p, f = report.swap["pass_order"], report.swap["fail_order"]
    diff = [i for i, (x, y) in enumerate(zip(p, f, strict=True)) if x != y]
    assert len(diff) == 2 and diff[1] == diff[0] + 1
    assert [*p[: diff[0]], p[diff[1]], p[diff[0]], *p[diff[1] + 1 :]] == f
    assert "violation" in report.format()
    # Everything the explorer created is gone.
    assert cluster._points == {}
    assert list(cluster._machines) == [machine.id]
    assert len(cluster._disks) == 1  # only the machine's boot disk survives


def test_schedule_explorer_requires_edge_eliminates_the_race(seeded):
    client, machine, _ = seeded
    report = explore_schedules(
        client, actors(), {"equals": ["/count", "2"]},
        requires=[["A.commit", "B.read"]],
        from_=machine.id, max_forks=16,
    )
    assert report.total_legal == 1
    assert report.checked == 1
    assert report.status == "all-pass"
    assert report.fail_count == 0 and report.pass_count == 1
    assert report.witness is None and report.swap is None
    assert report.outcomes[0].order == ("A.read", "A.commit", "B.read", "B.commit")


def test_cached_witness_replays_from_borrowed_root(seeded):
    client, machine, _ = seeded
    root = client.machine.capture(machine.id, wait=True)
    invariant = {"equals": ["/count", "2"]}
    report = explore_schedules(client, actors(), invariant, from_=root.id, max_points=3)
    assert report.cache_hits and "before-capture" in report.as_dict()["warnings"][0]
    assert report.swap and report.witness
    for order, expected in [(report.witness["order"], "fail"), (report.swap["pass_order"], "pass")]:
        replay = replay_schedule(client, actors(), invariant, order, from_=root.id)
        assert replay.status == expected and replay.cleanup_ok
    assert [p.id for p in client.point.list()] == [root.id]


def test_schedule_explorer_prefix_checkpoints_reduce_work(seeded):
    client, machine, cluster = seeded
    plain = explore_schedules(
        client, actors(), {"equals": ["/count", "2"]},
        from_=machine.id, max_forks=16, max_points=0,
    )
    cached = explore_schedules(
        client, actors(), {"equals": ["/count", "2"]},
        from_=machine.id, max_forks=16, max_points=3,
    )
    assert plain.steps_executed == 24
    assert plain.cache_hits == 0
    assert cached.steps_executed < plain.steps_executed
    assert cached.cache_hits > 0
    assert 1 <= len(cached.checkpoints) <= 3
    assert cached.fail_count == 4
    assert cluster._points == {}


def test_schedule_explorer_budget_marks_incomplete(seeded):
    client, machine, _ = seeded
    noop = {"A": [{"id": "A.one", "write": ["/one", "1"]}, {"id": "A.two", "write": ["/two", "1"]}],
            "B": [{"id": "B.one", "write": ["/three", "1"]}]}
    report = explore_schedules(
        client, noop, {"equals": ["/one", "1"]},
        from_=machine.id, max_forks=2,
    )
    assert report.total_legal == 3
    assert report.checked == 2
    assert report.complete is False
    assert report.unknown == 1
    assert report.status == "incomplete"
    assert report.fail_count == 0


def test_schedule_explorer_rejects_cycles_and_unknown_steps(seeded):
    client, machine, _ = seeded
    with pytest.raises(ValueError, match="cycle"):
        explore_schedules(
            client, {"A": [{"id": "a", "write": ["/x", "1"]}]},
            {"equals": ["/x", "1"]}, requires=[["a", "a"]], from_=machine.id,
        )
    with pytest.raises(ValueError, match="after"):
        explore_schedules(
            client, {"A": [{"id": "a", "action": {"cmd": ["true"]}, "after": ["missing"]}]},
            {"equals": ["/x", "1"]}, from_=machine.id,
        )
    with pytest.raises(ValueError, match="unique"):
        explore_schedules(
            client,
            {"A": [{"id": "a", "write": ["/x", "1"]}], "B": [{"id": "a", "write": ["/y", "1"]}]},
            {"equals": ["/x", "1"]}, from_=machine.id,
        )


def test_schedule_cli_on_bundled_lost_update_scenario(capsys, tmp_path):
    from virtax_flow.__main__ import main

    out = tmp_path / "schedules.json"
    status = main([
        "schedules", "examples/schedules-lost-update.json",
        "--simulate", "--json", str(out),
    ])
    printed = capsys.readouterr().out
    assert status == 1
    assert "violation" in printed
    data = json.loads(out.read_text())
    assert data["total_legal"] == 6 and data["fail_count"] == 4
    assert data["backend"]["simulated"] is True
    assert data["witness"] is not None and data["swap"] is not None
    # Replaying the witnessed failing order reproduces the violation.
    order = ",".join(data["witness"]["order"])
    status = main([
        "schedules", "examples/schedules-lost-update.json", "--simulate",
        "--replay", order,
    ])
    assert status == 1
    assert "reproduced" in capsys.readouterr().out


def test_schedule_cli_requires_target_or_simulate(monkeypatch, capsys):
    from virtax_flow.__main__ import main

    monkeypatch.delenv("VIRTAX_API", raising=False)
    assert main(["schedules", "examples/schedules-lost-update.json"]) == 2
    assert "no target" in capsys.readouterr().out
