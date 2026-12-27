"""Discovery and one-command capacity-gate workflow."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from test_capacity_gate import Stub, clock, disk, point, worker

from virtax_flow import capacity
from virtax_flow._pb.virtax.control import cluster_pb2 as control
from virtax_flow._pb.virtax.machine import model_pb2 as model_pb
from virtax_flow.capacity import (
    ManifestError,
    capacity_gate_auto,
    discover_manifest,
)
from virtax_flow.models import Disk as DiskModel
from virtax_flow.models import Point as PointModel
from virtax_flow.testing.fake import Control


def model_point(
    name: str,
    *,
    memory: int = 10,
    ready: bool = True,
    failed: str = "",
    doubtful: str = "",
    disk_id: str = "dsk_b",
) -> PointModel:
    proto = point(name)
    proto.shape.memory = memory
    proto.ready = ready
    proto.failed = failed
    proto.doubtful = doubtful
    proto.disks[0].disk = disk_id
    return PointModel.from_proto(proto)


def model_disk(disk_id: str, *, lost: str = "") -> DiskModel:
    proto = model_pb.Disk(id=disk_id, ready=True, frozen=True)
    if lost:
        proto.lost = lost
    return DiskModel.from_proto(proto)


class Listing:
    def __init__(self, points: list[PointModel], disks: list[DiskModel] | None = None) -> None:
        self.point = SimpleNamespace(list=lambda: points)
        self.disk = SimpleNamespace(list=lambda: disks or [])


def test_discovery_selects_largest_ready_memory_group_sorted() -> None:
    points = [
        model_point("pnt_c", memory=10),
        model_point("pnt_a", memory=10),
        model_point("pnt_b", memory=20),
        model_point("pnt_d", memory=10, ready=False),
        model_point("pnt_e", memory=10, failed="boom"),
        model_point("pnt_f", memory=0),
    ]
    manifest, spec = discover_manifest(Listing(points), forks=3, safety_margin_bytes=512)
    assert manifest.points == (("pnt_a", 3), ("pnt_c", 3))
    assert manifest.safety_margin_bytes == 512
    assert spec == {
        "version": 1,
        "points": [{"point": "pnt_a", "forks": 3}, {"point": "pnt_c", "forks": 3}],
        "safety_margin_bytes": 512,
    }


def test_discovery_skips_points_over_lost_disks() -> None:
    # Rules 12: the largest ready group's disk is lost; discovery skips it and
    # selects the next usable group instead.
    points = [
        model_point("pnt_lost_two", memory=20, disk_id="dsk_lost"),
        model_point("pnt_lost_one", memory=20, disk_id="dsk_lost"),
        model_point("pnt_ok_a", memory=10, disk_id="dsk_ok"),
        model_point("pnt_ok_b", memory=10, disk_id="dsk_ok"),
    ]
    disks = [model_disk("dsk_lost", lost="worker-1"), model_disk("dsk_ok")]
    manifest, spec = discover_manifest(Listing(points, disks), forks=2)
    assert manifest.points == (("pnt_ok_a", 2), ("pnt_ok_b", 2))
    assert spec["points"] == [{"point": "pnt_ok_a", "forks": 2}, {"point": "pnt_ok_b", "forks": 2}]

    only_lost = [model_point("pnt_lost_one", memory=20, disk_id="dsk_lost")]
    with pytest.raises(ManifestError, match="no_ready_points"):
        discover_manifest(Listing(only_lost, disks), forks=1)


def test_discovery_named_point_over_lost_disk_is_refused() -> None:
    points = [
        model_point("pnt_lost_one", memory=20, disk_id="dsk_lost"),
        model_point("pnt_ok", memory=20, disk_id="dsk_ok"),
    ]
    disks = [model_disk("dsk_lost", lost="worker-1"), model_disk("dsk_ok")]
    manifest, _ = discover_manifest(
        Listing(points, disks), forks=1, points=["pnt_ok"]
    )
    assert manifest.points == (("pnt_ok", 1),)
    with pytest.raises(ManifestError, match="point_disk_lost"):
        discover_manifest(Listing(points, disks), forks=1, points=["pnt_lost_one"])


def test_discovery_skips_doubtful_points_and_refuses_named_one() -> None:
    # Rules 5+: a doubtful point's disk cannot be vouched for, so it is not
    # proposed by discovery and naming it raises point_not_ready.
    points = [
        model_point("pnt_doubtful", memory=20, doubtful="layer shares a place"),
        model_point("pnt_ok", memory=10),
    ]
    manifest, _ = discover_manifest(Listing(points), forks=1)
    assert manifest.points == (("pnt_ok", 1),)
    with pytest.raises(ManifestError, match="point_not_ready"):
        discover_manifest(Listing(points), forks=1, points=["pnt_doubtful"])


def test_discovery_tie_breaks_on_smaller_memory_then_id_order() -> None:
    points = [model_point("pnt_b", memory=20), model_point("pnt_a", memory=10)]
    manifest, spec = discover_manifest(Listing(points), forks=1)
    assert manifest.points == (("pnt_a", 1),)
    assert "safety_margin_bytes" not in spec


def test_discovery_explicit_points_sorted_and_validated() -> None:
    points = [model_point("pnt_b", memory=10), model_point("pnt_a", memory=10)]
    manifest, _ = discover_manifest(Listing(points), forks=2, points=["pnt_b", "pnt_a"])
    assert manifest.points == (("pnt_a", 2), ("pnt_b", 2))


@pytest.mark.parametrize(
    ("points", "kwargs", "code"),
    [
        ([], {}, "no_ready_points"),
        ([model_point("pnt_a", memory=10)], {"points": ["pnt_missing"]}, "point_missing"),
        ([model_point("pnt_a", ready=False)], {"points": ["pnt_a"]}, "point_not_ready"),
        (
            [model_point("pnt_a"), model_point("pnt_b", memory=20)],
            {"points": ["pnt_a", "pnt_b"]},
            "mixed_memory",
        ),
        ([model_point("pnt_a")], {"points": []}, "invalid_points"),
        ([model_point("pnt_a")], {"points": "pnt_a"}, "invalid_points"),
        ([model_point("pnt_a")], {"forks": 0}, "invalid_forks"),
        ([model_point("pnt_a")], {"forks": True}, "invalid_forks"),
        ([model_point("pnt_a")], {"safety_margin_bytes": -1}, "invalid_margin"),
    ],
)
def test_discovery_rejects_bad_inputs(points, kwargs, code) -> None:
    args = {"forks": 1, **kwargs}
    with pytest.raises(ManifestError, match=code):
        discover_manifest(Listing(points), **args)


def test_capacity_gate_auto_collects_evaluates_and_writes_manifest(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = Stub()
    proto = point("pnt_a")
    stub.point = SimpleNamespace(
        get=lambda p: stub.get(p, stub.points, "point"),
        list=lambda: [PointModel.from_proto(proto)],
    )

    class Context:
        def __enter__(self):
            return stub

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: Context())
    out = tmp_path / "capacity-manifest.json"
    code, report = capacity_gate_auto(
        "https://cluster.example",
        forks=2,
        safety_margin_bytes=1,
        manifest_out=out,
        clock=clock,
    )
    assert code == 0 and report["decision"] == "fit"
    assert report["advice"]["additional_workers"] == 0
    assert report["safety_margin_bytes"] == "1"
    saved = json.loads(out.read_text())
    assert saved == {
        "version": 1,
        "points": [{"point": "pnt_a", "forks": 2}],
        "safety_margin_bytes": 1,
    }


def test_capacity_gate_auto_rejects_bad_endpoint_and_empty_endpoint() -> None:
    code, report = capacity_gate_auto("", forks=1)
    assert code == 2 and report["decision"] == "invalid"
    code, report = capacity_gate_auto("http://", forks=1)
    assert code == 2 and report["decision"] == "invalid"


def test_capacity_gate_auto_apply_copies_re_evaluates(monkeypatch: pytest.MonkeyPatch) -> None:
    proto = point("pnt_a")
    stub = Stub()
    stub.point = SimpleNamespace(
        get=lambda p: stub.get(p, stub.points, "point"),
        list=lambda: [PointModel.from_proto(proto)],
    )

    class Context:
        def __enter__(self):
            return stub

        def __exit__(self, *exc):
            return False

    first = {
        "decision": "deficit",
        "advice": {"warm_copy_targets": {"pnt_a": ["worker-0"]}},
    }
    final = {
        "decision": "fit",
        "advice": {"warm_copy_targets": {}, "additional_workers": 0},
    }
    reports = iter([first, final])
    snapshots = iter([object(), object()])
    calls: list[tuple[object, object]] = []

    def fake_collect(client, manifest, **kwargs):
        return next(snapshots)

    def fake_evaluate(manifest, snapshot):
        return next(reports)

    def fake_apply(client, targets, **kwargs):
        calls.append((client, targets))
        return {"applied": targets, "pending": [], "complete": True}

    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: Context())
    monkeypatch.setattr(capacity, "collect", fake_collect)
    monkeypatch.setattr(capacity, "evaluate", fake_evaluate)
    monkeypatch.setattr(capacity, "apply_warm_copies", fake_apply)
    code, report = capacity_gate_auto("https://cluster.example", forks=1, apply_copies=True)
    assert code == 0 and report["decision"] == "fit"
    assert calls == [(stub, {"pnt_a": ["worker-0"]})]


def test_capacity_gate_auto_apply_copies_skips_empty_target_lists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proto = point("pnt_a")
    stub = Stub()
    stub.point = SimpleNamespace(
        get=lambda p: stub.get(p, stub.points, "point"),
        list=lambda: [PointModel.from_proto(proto)],
    )

    class Context:
        def __enter__(self):
            return stub

        def __exit__(self, *exc):
            return False

    # No confirmed compatible worker: advice names the point with an empty
    # target list, so --apply-warm-copies must leave the report intact rather
    # than fail with invalid_worker.
    report_data = {"decision": "deficit", "advice": {"warm_copy_targets": {"pnt_a": []}}}
    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: Context())
    monkeypatch.setattr(capacity, "collect", lambda *a, **kw: object())
    monkeypatch.setattr(capacity, "evaluate", lambda *a, **kw: report_data)
    monkeypatch.setattr(
        capacity, "apply_warm_copies", lambda *a, **kw: pytest.fail("must not apply empty targets")
    )
    code, report = capacity_gate_auto("https://cluster.example", forks=1, apply_copies=True)
    assert code == 1 and report is report_data


def test_capacity_gate_auto_apply_copies_incomplete_keeps_pre_apply_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proto = point("pnt_a")
    stub = Stub()
    stub.point = SimpleNamespace(
        get=lambda p: stub.get(p, stub.points, "point"),
        list=lambda: [PointModel.from_proto(proto)],
    )

    class Context:
        def __enter__(self):
            return stub

        def __exit__(self, *exc):
            return False

    report_data = {"decision": "deficit", "advice": {"warm_copy_targets": {"pnt_a": ["x"]}}}
    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: Context())
    monkeypatch.setattr(capacity, "collect", lambda *a, **kw: object())
    monkeypatch.setattr(capacity, "evaluate", lambda *a, **kw: report_data)
    monkeypatch.setattr(
        capacity,
        "apply_warm_copies",
        lambda *a, **kw: {"applied": {"pnt_a": ["x"]}, "pending": ["pnt_a"], "complete": False},
    )
    code, report = capacity_gate_auto("https://cluster.example", forks=1, apply_copies=True)
    assert code == 1 and report is report_data


def test_capacity_gate_auto_apply_copies_noop_without_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proto = point("pnt_a")
    stub = Stub()
    stub.point = SimpleNamespace(
        get=lambda p: stub.get(p, stub.points, "point"),
        list=lambda: [PointModel.from_proto(proto)],
    )

    class Context:
        def __enter__(self):
            return stub

        def __exit__(self, *exc):
            return False

    report_data = {"decision": "deficit", "advice": {"warm_copy_targets": {}}}
    monkeypatch.setattr(capacity, "Client", lambda *a, **kw: Context())
    monkeypatch.setattr(capacity, "collect", lambda *a, **kw: object())
    monkeypatch.setattr(capacity, "evaluate", lambda *a, **kw: report_data)
    monkeypatch.setattr(
        capacity, "apply_warm_copies", lambda *a, **kw: pytest.fail("must not apply")
    )
    code, report = capacity_gate_auto("https://cluster.example", forks=1, apply_copies=True)
    assert code == 1 and report is report_data


def test_real_client_auto_discovery_rules_twelve(tmp_path) -> None:
    # Full stack through the real Client and the fake control plane's socket:
    # discovery lists points and disks, writes the manifest, and handles a
    # rules-12 lost disk by skipping the point entirely.
    with Control(api_key="SECRET") as fake:
        fake.seed_capacity(
            version=control.VersionAnswer(build="build", rules=12),
            members=[worker("x"), worker("y")],
            points=[point("pnt_a")],
            disks=[disk("dsk_b")],
        )
        out = tmp_path / "manifest.json"
        code, report = capacity_gate_auto(
            fake.endpoint,
            forks=2,
            api_key="SECRET",
            timeout=5.0,
            clock=clock,
            manifest_out=out,
        )
        assert code == 0 and report["decision"] == "fit" and report["rules"] == 12
        assert report["issues"] == []
        assert report["advice"]["drain_safe_workers"] == ["x", "y"]
        assert json.loads(out.read_text()) == {
            "version": 1,
            "points": [{"point": "pnt_a", "forks": 2}],
        }

    with Control(api_key="SECRET") as fake:
        lost = disk("dsk_b")
        lost.lost = "x"
        fake.seed_capacity(
            version=control.VersionAnswer(build="build", rules=12),
            members=[worker("x"), worker("y")],
            points=[point("pnt_a")],
            disks=[lost],
        )
        out = tmp_path / "lost.json"
        code, report = capacity_gate_auto(
            fake.endpoint,
            forks=2,
            api_key="SECRET",
            timeout=5.0,
            clock=clock,
            manifest_out=out,
        )
        assert code == 2 and report["decision"] == "invalid"
        assert [issue["code"] for issue in report["issues"]] == ["no_ready_points"]
        assert not out.exists()


def test_real_client_apply_warm_copies_rules_twelve_full_stack(tmp_path) -> None:
    # Full-stack remediation: an unpinned point starts as a warm deficit and
    # --apply-warm-copies pins it through the fake control plane's Point.Pin,
    # then the re-evaluated report is fit with both workers drain-safe.
    with Control(api_key="SECRET") as fake:
        p = point("pnt_a")
        p.ClearField("pinned")
        d = disk("dsk_b")
        d.ClearField("pinned")
        fake.seed_capacity(
            version=control.VersionAnswer(build="build", rules=12),
            members=[worker("x"), worker("y")],
            points=[p],
            disks=[d],
        )
        out = tmp_path / "manifest.json"
        code, report = capacity_gate_auto(
            fake.endpoint,
            forks=2,
            api_key="SECRET",
            timeout=5.0,
            clock=clock,
            manifest_out=out,
            apply_copies=True,
        )
        assert code == 0 and report["decision"] == "fit" and report["rules"] == 12
        assert report["issues"] == []
        assert report["points"] == [{"point": "pnt_a", "forks": 2, "whole_on": ["x", "y"]}]
        assert report["advice"]["copy_points_for_warm"] == []
        assert report["advice"]["warm_copy_targets"] == {}
        assert report["advice"]["drain_safe_workers"] == ["x", "y"]
        assert "SECRET" not in capacity.canonical_json(report)
