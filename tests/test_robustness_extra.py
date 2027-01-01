"""Offline failure boundaries for evidence, Fleet Cut, SQLite replay and capacity."""

import gzip
import hashlib
import json
from unittest.mock import Mock

import pytest
from test_capacity_gate import document, entry
from test_fleet_recovery import journal
from test_verify_evidence import ROOT, run

from virtax_flow.__main__ import main
from virtax_flow.capacity import MAX_BYTES, MAX_FORKS, ManifestError, load_manifest, parse_manifest
from virtax_flow.fleet import fleet_cut, recover_fleet_cut
from virtax_flow.guest_service import QUIESCE, RESUME


def _bundle(directory, run_bytes=b"{}", log=b"progress\n"):
    # Hash even malformed inputs so the verifier must reach the content checks.
    files = {
        "concurrent-orders.json.gz": gzip.compress(run_bytes, mtime=0),
        "raw-run.log.gz": gzip.compress(log, mtime=0) if log else b"",
        "REPORT.md": b"fixture",
    }
    directory.mkdir()
    for name, data in files.items():
        (directory / name).write_bytes(data)
    manifest = {
        "schema": "virtax-flow-concurrent-manifest-v1",
        "build": "abc123abc123",
        "rules": 13,
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    (directory / "MANIFEST.json").write_text(json.dumps(manifest))


def _rejected(directory, report_path, artifact):
    result = run("--concurrent", "--dir", directory, "--explain", "--json", report_path)
    assert result.returncode == 1, result.stderr
    assert "Traceback" not in result.stderr
    prefix = "FAIL: --dir" if artifact == "--dir" else f"FAIL {artifact}:"
    assert result.stdout.startswith(prefix) and "PASS:" not in result.stdout
    report = json.loads(report_path.read_text())
    assert report["ok"] is False and "explanation" not in report
    assert set(report["failures"]) == {artifact}
    return report["failures"][artifact]


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b'{"status":', "JSONDecodeError"),
        (b"\xff", "UnicodeDecodeError"),
        (b"[]", None),  # Reject non-object JSON regardless of the diagnostic wording.
        (b'{"status":"consistent","errors":[],"cleanup_errors":[],"cleanup_ok":1}', "cleanup"),
    ],
)
def test_hashed_invalid_run_never_explained(tmp_path, raw, reason):
    bundle = tmp_path / "bundle"
    _bundle(bundle, raw)
    error = _rejected(bundle, tmp_path / "report.json", "concurrent-orders.json.gz")
    assert error and (reason is None or reason in error)


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("missing", "must contain MANIFEST.json"),
        ("empty-log", "empty raw-run.log.gz"),
        ("external-link", "symlink escapes bundle root: REPORT.md"),
        ("regular-file", "must point to an existing bundle directory"),
    ],
)
def test_invalid_concurrent_bundle_stops_before_run(tmp_path, case, reason):
    bundle = tmp_path / "bundle"
    _bundle(bundle, log=b"" if case == "empty-log" else b"progress\n")
    if case == "missing":
        (bundle / "MANIFEST.json").unlink()
    elif case == "external-link":
        report = bundle / "REPORT.md"
        outside = report.rename(tmp_path / "outside.md")
        report.symlink_to(outside)  # Same bytes and digest; only location changed.
    elif case == "regular-file":
        bundle = bundle / "REPORT.md"
    artifact = "--dir" if case in ("missing", "regular-file") else "MANIFEST.json"
    assert reason in _rejected(bundle, tmp_path / "report.json", artifact)


def test_unknown_verifier_flag_does_not_replace_report(tmp_path):
    report = tmp_path / "report.json"
    report.write_text("previous")
    result = run("--json", report, "--not-an-option")
    assert result.returncode == 2 and "--not-an-option" in result.stderr
    assert "Traceback" not in result.stderr and report.read_text() == "previous"


@pytest.mark.parametrize(
    ("reply", "reason", "prepared_count"),
    [
        ({"ok": True, "commands": True}, "no positive command count", 2),
        ({"ok": True, "commands": -1}, "no positive command count", 2),
        ({"ok": True, "commands": "1"}, "no positive command count", 2),
        ({"ok": True, "commands": 1, "cut": "stale"}, "another machine or cut", 1),
        ({"ok": False, "commands": 1, "error": "drain failed"}, "drain failed", 1),
    ],
)
def test_second_guest_cannot_authorize_capture(reply, reason, prepared_count):
    client = Mock()
    machines = ["mch_a", "mch_b"]
    client.machine.call.side_effect = [
        b'{"ok":true,"commands":1}',
        json.dumps(reply).encode(),
        b'{"ok":true}',
        b'{"ok":true}',
    ]
    report = fleet_cut(client, machines, cut_id="current")
    assert report.status == "prepare-failed" and reason in report.errors[0]
    assert report.prepared == machines[:prepared_count]
    assert report.resumed == machines and report.cleanup_ok
    assert [(c.args[0], c.args[2]) for c in client.machine.call.call_args_list] == [
        (mid, method) for method in (QUIESCE, RESUME) for mid in machines
    ]
    client.machine.capture.assert_not_called()
    client.point.remove.assert_not_called()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"points": {"mch_a": "pnt_a", "mch_b": "pnt_a"}}, "duplicate journal point"),
        ({"removed_invalid": ["pnt_a"]}, "invalid journal removed_invalid"),
        ({"removed_unverified": ["pnt_a"]}, "invalid journal removed_unverified"),
    ],
)
def test_inconsistent_cleanup_journal_is_read_only(tmp_path, changes, reason):
    path = tmp_path / "cut.json"
    fields = {"points": {"mch_a": "pnt_a"}, **changes}
    journal(path, ["mch_a", "mch_b"], phase="resuming", **fields)
    original = path.read_bytes()
    client = Mock()
    with pytest.raises(ValueError, match=reason):
        recover_fleet_cut(client, path, cleanup_points=True)
    assert not client.mock_calls and path.read_bytes() == original


def test_missing_journal_never_starts_recovery(tmp_path):
    path = tmp_path / "missing.json"
    client = Mock()
    with pytest.raises(FileNotFoundError):
        recover_fleet_cut(client, path, cleanup_points=True)
    assert not client.mock_calls and not path.exists()


@pytest.fixture
def orders(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from guest import concurrent_orders

    return concurrent_orders


def test_busy_request_does_not_drain_inflight_orders(orders, tmp_path, monkeypatch):
    monkeypatch.setattr(orders, "FENCE", tmp_path / "fence")
    monkeypatch.setattr(orders, "DRAINED", tmp_path / "drained")
    state = orders.TierState(tmp_path)
    assert state.enter() and state.enter()
    orders.FENCE.touch()
    assert not state.enter()
    state.leave()
    assert not orders.DRAINED.exists()
    assert state.status() == {"active": 1, "max_active": 2, "busy": 1, "served": 0}
    state.leave()
    assert orders.DRAINED.read_text() == "0"
    orders.FENCE.unlink()
    assert state.enter()
    state.leave()
    assert state.status()["active"] == 0


@pytest.mark.parametrize("local_id", ["same-id", "local-only"])
def test_replay_preserves_divergence_without_claiming_equality(
    orders, tmp_path, monkeypatch, local_id
):
    web = tmp_path / "web.sqlite"
    orders.init_db(web)
    orders.insert_order(web, local_id, "local")
    rows = [("same-id", "authoritative")]
    monkeypatch.setattr(orders, "_read_db_rows", lambda host, port: rows)
    first = orders.recover_tiers(tmp_path, "unused", 0)
    retry = orders.recover_tiers(tmp_path, "unused", 0)
    conflict = local_id == "same-id"
    assert first["repaired"] == {"web": 0 if conflict else 1, "cache": 1}
    assert retry["repaired"] == {"web": 0, "cache": 0}
    for result in (first, retry):
        assert result["equal"] is False
        assert result["conflicts"] == (["web:same-id"] if conflict else [])
        assert result["digests"]["web"] != result["digests"]["db"] == result["digests"]["cache"]
    assert (local_id, "local") in orders.dump_db(web)
    assert orders.dump_db(tmp_path / "cache.sqlite") == rows


def test_capacity_manifest_byte_limit_includes_trailing_whitespace(tmp_path):
    path = tmp_path / "capacity.json"
    raw = document().encode().ljust(MAX_BYTES)
    path.write_bytes(raw)
    assert load_manifest(path) == parse_manifest(document())
    path.write_bytes(raw + b" ")
    with pytest.raises(ManifestError, match="manifest_too_large"):
        load_manifest(path)


def test_capacity_combined_demand_at_limit():
    points = [entry(f"pnt_{i}", 1) for i in range(127)]
    points.append(entry("pnt_last", MAX_FORKS - 127))
    manifest = parse_manifest(document(points=points))
    assert len(manifest.points) == 128
    assert sum(count for _, count in manifest.points) == MAX_FORKS
    points[0]["forks"] += 1
    with pytest.raises(ManifestError, match="too_many_forks"):
        parse_manifest(document(points=points))


def test_fleet_cli_report_alias_cannot_overwrite_journal(tmp_path, capsys):
    path = tmp_path / "cut.json"
    path.write_text("prior cut")
    alias = tmp_path / "report.json"
    alias.symlink_to(path)
    assert main(["fleet-cut", "--simulate", "--journal", str(path), "--json", str(alias)]) == 2
    assert "different paths" in capsys.readouterr().out
    assert alias.is_symlink() and path.read_text() == "prior cut"


def test_fleet_cli_nonfinite_deadline_before_journal_creation(tmp_path, capsys):
    path = tmp_path / "cut.json"
    assert main(["fleet-cut", "--simulate", "--timeout", "nan", "--journal", str(path)]) == 2
    assert "timeout must be finite and positive" in capsys.readouterr().out
    assert not path.exists()
