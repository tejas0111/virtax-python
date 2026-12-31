"""Reviewed generations: rules-15 inventory, not a live placement test."""

from pathlib import Path

import pytest
from test_capacity_gate import Stub, clock, codes, disk, document, entry, point, worker

from virtax_flow._pb.virtax.cluster import cluster_pb2 as cluster
from virtax_flow._pb.virtax.control import cluster_pb2 as control
from virtax_flow.capacity import capacity_gate, capacity_gate_auto
from virtax_flow.testing.fake import Control


@pytest.mark.parametrize("rules", [0, 14, 16, 100, 2**32 - 1])
def test_unreviewed_rules_fail_closed(rules: int) -> None:
    s = Stub()
    s.v.rules = rules
    r = s.run()
    assert r["decision"] == "unknown" and r["rules"] == rules
    assert r["scenarios"] == [] and r["advice"] is None
    assert codes(r) == {"unsupported_version"}
    assert r["issues"][0]["field"] == "build_nonblank_and_rules_1_to_13_or_15"


@pytest.mark.parametrize("build", ["", " \t"])
def test_rules_fifteen_still_requires_build(build: str) -> None:
    s = Stub()
    s.v.rules, s.v.build = 15, build
    assert codes(s.run()) == {"unsupported_version"}


@pytest.mark.parametrize("rules", [10, 13, 15])
@pytest.mark.parametrize("room", [0, 1000])
def test_put_away_mode_fails_closed_only_for_new_rules(rules: int, room: int) -> None:
    s = Stub()
    s.v.rules = rules
    s.members[0].put_away_room = room
    r = s.run()
    if rules == 15:
        assert r["decision"] == "unknown"
        assert codes(r) == {"put_away_accounting_unavailable"}
        assert r["scenarios"] == [] and r["advice"] is None
    else:
        assert r["decision"] == "fit" and r["issues"] == []


def test_rules_fifteen_ignores_excluded_put_away_worker() -> None:
    s = Stub()
    s.v.rules = 15
    spare = worker("z")
    spare.placement = cluster.PLACEMENT_EXCLUDED
    spare.put_away_room = 0
    s.members.append(spare)
    for p in s.points.values():
        p.pinned.to.extend(["x", "y"])
    r = s.run()
    assert r["decision"] == "fit" and codes(r) == {"excluded"}


def test_rules_fifteen_put_away_mode_change_is_drift() -> None:
    s = Stub()
    s.v.rules = 15
    s.change = lambda: setattr(s.members[0], "put_away_room", 0)
    assert codes(s.run()) == {"snapshot_drift"}


@pytest.mark.parametrize("auto", [False, True], ids=["manifest", "discovery"])
@pytest.mark.parametrize(("forks", "decision", "exit_code"), [(3, "fit", 0), (4, "deficit", 1)])
def test_rules_fifteen_cluster_info_over_socket(
    tmp_path: Path, auto: bool, forks: int, decision: str, exit_code: int
) -> None:
    path = tmp_path / "manifest.json"
    path.write_text(document(points=[entry(n=forks)]))
    with Control(api_key="SECRET") as fake:
        fake.seed_capacity(
            version=control.VersionAnswer(build="virtax-0.1.27-test", rules=15),
            members=[worker("x"), worker("y")],
            points=[point("pnt_a")],
            disks=[disk("dsk_b")],
        )
        options = dict(endpoint=fake.endpoint, api_key="SECRET", clock=clock)
        if auto:
            code, r = capacity_gate_auto(forks=forks, **options)
        else:
            code, r = capacity_gate(path, **options)
    assert code == exit_code and r["decision"] == decision
    assert r["build"] == "virtax-0.1.27-test" and r["rules"] == 15
    assert r["issues"] == []
    assert r["layer_accounting"] == "conservative_shared_layers"
    assert [w["slots_exact"] for w in r["workers"]] == [3, 3]
    assert [w["slots_known"] for w in r["workers"]] == [min(3, forks)] * 2
    assert r["advice"]["additional_workers"] == (0 if decision == "fit" else 1)


def test_rules_fifteen_lost_disk_is_still_blocked() -> None:
    s = Stub()
    s.v.rules = 15
    s.disks["dsk_b"].lost = "x"
    r = s.run()
    assert r["decision"] == "deficit" and "disk_lost" in codes(r)
    assert r["advice"]["warm_copies_for_added_workers"] == []


@pytest.mark.parametrize("rules", [0, 14, 16])
def test_unsupported_cluster_info_over_socket(tmp_path: Path, rules: int) -> None:
    path = tmp_path / "manifest.json"
    path.write_text(document())
    with Control(api_key="SECRET") as fake:
        fake.seed_capacity(
            version=control.VersionAnswer(build="unreviewed", rules=rules),
            members=[worker("x"), worker("y")],
            points=[point("pnt_a")],
            disks=[disk("dsk_b")],
        )
        code, r = capacity_gate(path, endpoint=fake.endpoint, api_key="SECRET", clock=clock)
    assert code == 3 and r["decision"] == "unknown"
    assert codes(r) == {"unsupported_version"}
    assert r["rules"] == rules and r["scenarios"] == [] and r["advice"] is None
