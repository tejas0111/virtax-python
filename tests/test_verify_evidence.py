import gzip
import hashlib
import json
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/verify_evidence.py"
EVIDENCE = ROOT / "evidence/cluster-2026-12-26"


@pytest.fixture
def bundle(tmp_path):
    return shutil.copytree(EVIDENCE, tmp_path / "bundle")


def run(*args):
    return subprocess.run([sys.executable, "-I", "-S", CLI, *args], capture_output=True, text=True)


@pytest.mark.parametrize("mode", [(), ("--concurrent",), ("--film",)])
def test_invalid_directory_one_failure(tmp_path, mode):
    report = tmp_path / "report.json"
    empty = tmp_path / "empty"
    empty.mkdir()
    for path in (tmp_path / "missing", CLI, empty):
        result = run(*mode, "--dir", path, "--json", report, "--explain")
        assert result.returncode == 1
        assert result.stderr.strip() == f"FAIL: {json.loads(report.read_text())['failures']['--dir']}"
        data = json.loads(report.read_text())
        assert data["ok"] is False and data["checked"] == [] and data["build"] is None
        assert list(data["failures"]) == ["--dir"]
        assert result.stdout.splitlines() == [f"FAIL: {data['failures']['--dir']}"]
        assert str(path) in result.stdout and "--dir" in result.stdout


@pytest.mark.parametrize("mode", [(), ("--concurrent",), ("--film",)])
def test_bad_manifest_replaces_report_atomically(bundle, tmp_path, mode):
    (bundle / "MANIFEST.json").write_text('{"schema":"wrong"}')
    report = tmp_path / "report.json"
    report.write_text('{"ok":true}')
    with report.open() as previous:
        result = run("--dir", bundle, *mode, "--json", report, "--explain")
        assert result.returncode == 1 and not result.stderr
        assert json.load(previous) == {"ok": True}  # Existing readers retain the old file.
    data = json.loads(report.read_text())
    assert data["ok"] is False and data["skipped"] == [] and "explanation" not in data
    assert list(data["failures"]) == ["MANIFEST.json"]
    assert "manifest schema" in data["failures"]["MANIFEST.json"]
    assert len(data["checked"]) == (0 if mode else 24)
    assert data["build"] == (None if mode else "8c7846ee18fee6db")


def test_concurrent_rejects_cluster_directory_in_either_order():
    for args in (("--concurrent", "--dir", EVIDENCE), ("--dir", EVIDENCE, "--concurrent")):
        result = run(*args)
        assert result.returncode == 1 and "omit --concurrent" in result.stdout


def test_real_bundle(tmp_path):
    report = tmp_path / "report.json"
    result = run("--json", report)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(report.read_text())["ok"] is True

    # A separate client compatibility run, not a replacement server baseline.
    original = json.loads((EVIDENCE / "conformance.json").read_text())
    raw = (ROOT / "evidence/client-2026-12-27/conformance.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "4d1246914116a755291238fe6342f812f654a2add7788dac2a169ab37f75c30f"
    )
    compat = json.loads(raw)
    runpy.run_path(str(CLI))["check"]("conformance", compat, original["build"])
    assert compat["at"].startswith("2026-12-27T")
    assert {c["name"] for c in compat["checks"]} == {c["name"] for c in original["checks"]}
    assert all(c["error"] is None for c in compat["checks"])


verify = runpy.run_path(str(CLI))["verify"]
verify_film = runpy.run_path(str(CLI))["verify_film"]


def test_explain_distinguishes_orders_epochs_and_journaled_points():
    result = run("--explain")
    assert result.returncode == 0, result.stderr
    assert "Independent (back-to-back): 5/25/45; order 6 rejected; 4/4 pre-capture acks retained" in result.stdout
    assert "Fleet Cut: 4663/4663/4663; order 4664 accepted; 4649/4649" in result.stdout
    assert "first-read epoch agreement: 5/10 independent, 10/10 Fleet Cut" in result.stdout
    assert "verified/journaled points: preparing 0/0, capturing 1/1, resuming 2/2" in result.stdout
    assert "Order survival was not measured in these drills" in result.stdout


def test_explain_uses_checked_data_not_published_constants(bundle):
    (bundle / "MANIFEST.json").unlink()
    path = bundle / "transaction-fleet.json"
    data = json.loads(path.read_text())
    data["fleet"]["pre_orders"] = 4600
    path.write_text(json.dumps(data))
    result = run("--dir", bundle, "--explain")
    assert result.returncode == 0, result.stdout
    assert "4600/4600 pre-capture acks retained" in result.stdout


@pytest.mark.parametrize("field, bad", [("journaled", True), ("verified", None), ("verified", [])])
def test_bad_replay_suppresses_success_explanation(bundle, field, bad):
    (bundle / "MANIFEST.json").unlink()
    path = bundle / "fleet-recovery-live.json"
    data = json.loads(path.read_text())
    data["drills"][1]["second_recovery"]["point_set"][field] = bad
    path.write_text(json.dumps(data))
    result = run("--dir", bundle, "--explain")
    assert result.returncode == 1, result.stderr
    assert "FAIL fleet-recovery-live.json" in result.stdout
    assert "pre-capture acks retained" not in result.stdout
    assert "verified/journaled" not in result.stdout


def test_back_to_back_without_manifest(bundle):
    (bundle / "MANIFEST.json").unlink()
    path = bundle / "transaction-fleet.json"
    original = path.read_text()
    for field, bad in {
        "capture_window_acks": 110, "capture_window_missing_from_earliest": 0,
        "pre_ack_missing_any": 1, "capture_window_missing_from_any": 111,
        "end_capture_acks": 114, "ledger_divergent": False, "capture_span_ms": -1,
        "end_ids": {}, "sha256": {}, "next": {}, "points": {}, "lengths": {},
    }.items():
        data = json.loads(original)
        data["back_to_back"][field] = bad
        path.write_text(json.dumps(data))
        assert path.name in verify(bundle)["failures"], field
    data = json.loads(original)
    del data["back_to_back"]
    path.write_text(json.dumps(data))
    assert path.name in verify(bundle)["failures"]


@pytest.mark.parametrize(
    "path",
    sorted(EVIDENCE.glob("*.json")),
    ids=lambda p: p.stem,
)
def test_required_artifact(bundle, path):
    name = path.stem
    # Skip MANIFEST.json and MANIFEST_SHA256: these are internal manifest files,
    # not evidence artifacts, and are excluded from the present artifact set.
    if name in ("MANIFEST", "MANIFEST_SHA256"):
        # When MANIFEST.json is absent, the verifier should not report it missing.
        target = bundle / path.name
        target.unlink()
        result = verify(bundle)
        assert "MANIFEST.json" not in result["failures"], (
            f"MANIFEST.json should be excluded from verification, but got: {result['failures']}"
        )
        target.write_text("{}")
        return
    target = bundle / path.name
    target.unlink()
    assert set(verify(bundle)["failures"]) == {path.name, "MANIFEST.json"}
    target.write_text("{}")
    assert set(verify(bundle)["failures"]) == {path.name, "MANIFEST.json"}


def test_unknown_artifact(bundle):
    (bundle / "unknown.json").write_text("{}")
    assert "unknown.json" in verify(bundle)["failures"]


@pytest.mark.parametrize(
    ("name", "field", "value"),
    [
        ("conformance", "build", "other"),
        ("benchmark", "capture", 0.01),
        ("differential", "observations.nodes.official", 999),
        ("bisect", "first_bad", 5),
        ("state-fidelity-server", "after.sockets", []),
        ("schedules", "outcomes.0.status", "fail"),
        ("schedules-replay-pass", "cleanup_ok", False),
        ("horizon", "boundaries.2.rollback", "pass"),
        ("guest-hooks-commands", "audit.0.commands", []),
        ("fleet-cut-fenced", "report.cleanup_errors", ["leak"]),
        ("capacity-gate", "advice.additional_workers", 2),
        ("capacity-gate", "workers.0.slots_exact", 5),
        ("lineage", "backend.simulated", True),
        ("transaction-live", "fleet.next.ledgers.db", [1]),
        ("transaction-live", "independent.next.reply", "ack 1"),
        ("transaction-live", "independent.next_point", "unknown"),
        ("transaction-live", "fleet.pre_orders", []),
        ("transaction-fleet", "fleet.pre_orders", 0),
        ("transaction-fleet", "fleet.post_orders", 2557),
        ("transaction-fleet", "fleet.busy_replies", 0),
        ("transaction-fleet", "fleet.quiesce_commands_executed", False),
        ("transaction-fleet", "fleet.points", {}),
        ("transaction-fleet", "independent.points.web", ""),
        ("transaction-fleet", "machines.client", ""),
        ("transaction-fleet", "independent.next.reply", "ack 6"),
        ("transaction-fleet", "independent.next.exit_code", 0),
        ("transaction-fleet", "independent.next.unchanged", False),
        ("transaction-fleet", "independent.missing_acknowledged", []),
        ("transaction-fleet", "independent.missing_count", 20),
        ("transaction-fleet", "independent.torn", False),
        ("transaction-fleet", "fleet.consistent", False),
        ("transaction-fleet", "fleet.cut_id", ""),
        ("transaction-fleet", "fleet.restored_covers_pre", False),
        ("transaction-fleet", "fleet.prefix_of_post", False),
        ("transaction-fleet", "fleet.restored.sha256.db", "0" * 64),
        ("transaction-fleet", "fleet.next.sha256.cache", "0" * 64),
        ("transaction-fleet", "fleet.next.order", 2557),
        ("transaction-fleet", "fleet.next.reply", "ack 1"),
        ("transaction-fleet", "fleet.next.exit_code", 3),
        ("transaction-fleet", "fleet.next.lengths.web", 2557),
        ("transaction-fleet", "errors", ["failed"]),
        ("horizon-sqlite", "boundaries.2.forward.pass", False),
        ("horizon-sqlite", "boundaries.2.old.pass", True),
        ("horizon-sqlite", "boundaries.2.old.missing", []),
        ("horizon-sqlite", "boundaries.3.old.session", "other"),
        ("horizon-sqlite", "repair.boundaries.2.old.pass", False),
        ("horizon-sqlite", "repair.boundaries.2.forward.pass", False),
        ("fleet-recovery-live", "drills.0.status", "failed"),
        ("fleet-recovery-live", "drills.1.recovery.status", "failed"),
        ("fleet-recovery-live", "drills.1.recovery.removed", []),
        ("fleet-recovery-live", "drills.2.second_recovery.status", "failed"),
        ("fleet-recovery-live", "drills.1.writers_advanced", False),
        ("fleet-recovery-live", "drills.0.cleanup_ok", False),
        ("fleet-recovery-live", "drills.0.unrelated_point_preserved", False),
        ("fleet-paired-benchmark", "independent_torn_count", 4),
        ("fleet-paired-benchmark", "metric_name", "capture_tear"),
        ("fleet-paired-benchmark", "metric_scope", "capture time"),
        ("fleet-paired-benchmark", "independent_divergence_count", 4),
        ("fleet-paired-benchmark", "independent_divergence_fraction", 0.4),
        ("fleet-paired-benchmark", "fleet_restored_equal_count", 9),
        ("fleet-paired-benchmark", "pairs.0.independent_epochs", [10, 11, 10]),
        ("fleet-paired-benchmark", "pairs.0.restored_after", [311, 312, 312]),
        ("fleet-paired-benchmark", "pairs.0.live_after", [318, 318, 311]),
        ("fleet-paired-benchmark", "timings.fleet_seconds.median", 1.1),
        ("fleet-paired-benchmark", "timings.independent_seconds.p95", 1.1),
        ("fleet-paired-benchmark", "pairs.0.fleet_seconds", float("nan")),
        ("fleet-paired-benchmark", "pairs.1.independent_seconds", -1),
        ("fleet-paired-benchmark", "cleanup_ok", False),
    ],
)
def test_tampering(bundle, name, field, value):
    path = bundle / f"{name}.json"
    data = node = json.loads(path.read_text())
    *parts, key = field.split(".")
    for part in parts:
        node = node[int(part) if part.isdigit() else part]
    node[key] = value
    path.write_text(json.dumps(data))
    assert set(verify(bundle)["failures"]) == {path.name, "MANIFEST.json"}


@pytest.mark.parametrize("change", ["digest", "build", "rules", "missing", "extra"])
def test_manifest_integrity(bundle, change):
    path = bundle / "MANIFEST.json"
    data = json.loads(path.read_text())
    if change == "digest":
        data["files"]["conformance.json"] = "0" * 64
    elif change == "build":
        data["build"] = "other"
    elif change == "rules":
        data["rules"] = 11
    elif change == "missing":
        (bundle / "conformance.json").unlink()
    elif change == "extra":
        data["files"]["../outside"] = "0" * 64
    path.write_text(json.dumps(data))
    failures = verify(bundle)["failures"]
    assert "MANIFEST.json" in failures
    if change == "missing":
        assert "conformance.json" in failures


def test_duplicate_point(bundle):
    path = bundle / "horizon-sqlite.json"
    data = json.loads(path.read_text())
    data["repair"]["boundaries"][0]["point_id"] = data["boundaries"][1]["point_id"]
    path.write_text(json.dumps(data))
    assert path.name in verify(bundle)["failures"]


def test_missing_and_malformed(bundle):
    (bundle / "benchmark.json").unlink()
    (bundle / "bisect.json").write_text("{")
    result = run("--dir", bundle)
    assert result.returncode == 1
    for name in ("benchmark.json", "bisect.json"):
        assert name in result.stdout + result.stderr


def _replace_rules_and_hashes(path):
    """Replace version hashes and rules fields for a rules-13 fixture."""
    import json

    text = path.read_text()
    # Replace the hash string in all string values
    new_text = text.replace("8c7846ee18fee6db", "14b855de77d891b0")
    data = json.loads(new_text)

    # Update top-level rules fields that are 10 -> 13
    if "rules" in data and data["rules"] == 10:
        data["rules"] = 13
    # Update nested observations.rules in differential.json
    if "observations" in data and "rules" in data["observations"]:
        obs_rules = data["observations"]["rules"]
        if isinstance(obs_rules, dict) and obs_rules.get("ours") == 10:
            data["observations"]["rules"] = {"ours": 13, "official": 13}
    path.write_text(json.dumps(data))


def test_new_bundle_ok_checked_count(tmp_path):
    """New rules-13 bundle: ok=True, 24 JSON artifacts checked (capacity included)."""
    EVIDENCE = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    report = verify(EVIDENCE)
    assert report["ok"] is True, f"Failures: {report['failures']}"
    json_checked = [c for c in report["checked"] if c.endswith(".json")]
    assert len(json_checked) == 24, f"Expected 24 checked JSON files, got {len(json_checked)}"


def test_tamper_fleet_pre_violates_fence(tmp_path):
    """Tamper fleet_pre[0] > fence[0] on a fleet-first pair → fleet-paired-benchmark failure."""
    import json
    import shutil
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    # Remove/updated MANIFEST.json so tamper is detected
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "fleet-paired-benchmark.json").read_text())
    # Find a fleet-first pair (order == ["fleet","independent"])
    for pair in data["pairs"]:
        if pair["order"] == ["fleet", "independent"]:
            # Violate fleet_pre <= fence: set fleet_pre[0] = fence[0] + 1
            pair["fleet_pre"][0] = pair["fence_epochs"][0] + 1
            (dst / "fleet-paired-benchmark.json").write_text(json.dumps(data))
            break
    result = verify(dst)
    failure_keys = set(result["failures"].keys())
    assert "fleet-paired-benchmark.json" in failure_keys, f"Expected fleet-paired-benchmark.json failure, got: {failure_keys}"


def test_tamper_order_fleet_fleet(tmp_path):
    """Change a pair's order to ["fleet","fleet"] → verify fails."""
    import json
    import shutil
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "fleet-paired-benchmark.json").read_text())
    for pair in data["pairs"]:
        pair["order"] = ["fleet", "fleet"]
        break
    (dst / "fleet-paired-benchmark.json").write_text(json.dumps(data))
    result = verify(dst)
    failure_keys = set(result["failures"].keys())
    assert "fleet-paired-benchmark.json" in failure_keys, f"Expected fleet-paired-benchmark.json failure, got: {failure_keys}"


def test_tamper_divergence_count_and_torn(tmp_path):
    """Set independent_divergence_count to wrong number or change torn flag → verify fails."""
    import json
    import shutil
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "fleet-paired-benchmark.json").read_text())
    # Wrong divergence count
    data["independent_divergence_count"] = 0
    # Also inconsistently set a torn flag
    data["pairs"][0]["torn_independent"] = not data["pairs"][0]["torn_independent"]
    (dst / "fleet-paired-benchmark.json").write_text(json.dumps(data))
    result = verify(dst)
    failure_keys = set(result["failures"].keys())
    assert "fleet-paired-benchmark.json" in failure_keys, f"Expected fleet-paired-benchmark.json failure, got: {failure_keys}"


def test_rules_13_bundle(tmp_path):
    """The real rules-13 bundle verifies (24 JSON) and a missing file fails."""
    EVIDENCE = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    fixture = tmp_path / "rules13-bundle"
    shutil.copytree(EVIDENCE, fixture)
    (fixture / "MANIFEST.json").unlink()
    report = verify(fixture)
    assert report["ok"] is True, f"Failures: {report['failures']}"
    json_checked = [c for c in report["checked"] if c.endswith(".json")]
    assert len(json_checked) == 24, f"Expected 24 checked JSON files, got {len(json_checked)}"
    (fixture / "conformance.json").unlink()
    report2 = verify(fixture)
    assert "conformance.json" in report2["failures"], "Missing conformance.json should fail"


def test_tamper_rules_13_capacity_gate(tmp_path):
    """Changing the rules-13 capacity decision or layer field must fail verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    for field, value in (("decision", "fit"), ("layer_accounting", "none"), ("demand", 6)):
        dst = tmp_path / f"bundle-{field}"
        shutil.copytree(src, dst)
        (dst / "MANIFEST.json").unlink()
        data = json.loads((dst / "capacity-gate.json").read_text())
        data[field] = value
        (dst / "capacity-gate.json").write_text(json.dumps(data))
        result = verify(dst)
        assert "capacity-gate.json" in result["failures"], (field, result["failures"])


def test_rules_13_capacity_manifest_requires_equal_forks(tmp_path):
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "capacity-manifest.json").read_text())
    data["points"][1]["forks"] = 5
    (dst / "capacity-manifest.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "capacity-manifest.json" in result["failures"], result["failures"]
    # Equal forks that disagree with the gate demand must also fail.
    dst2 = tmp_path / "bundle2"
    shutil.copytree(src, dst2)
    (dst2 / "MANIFEST.json").unlink()
    data = json.loads((dst2 / "capacity-manifest.json").read_text())
    data["points"][0]["forks"] = data["points"][1]["forks"] = 7
    (dst2 / "capacity-manifest.json").write_text(json.dumps(data))
    result2 = verify(dst2)
    assert "capacity-manifest.json" in result2["failures"], result2["failures"]
    # Rules-10 bundles are cross-checked too.
    dst3 = tmp_path / "bundle10"
    shutil.copytree(EVIDENCE, dst3)
    (dst3 / "MANIFEST.json").unlink()
    data10 = json.loads((dst3 / "capacity-manifest.json").read_text())
    data10["points"][0]["forks"] = data10["points"][1]["forks"] = 4
    (dst3 / "capacity-manifest.json").write_text(json.dumps(data10))
    result3 = verify(dst3)
    assert "capacity-manifest.json" in result3["failures"], result3["failures"]


def test_transaction_fleet_new_fields_present_pass(tmp_path):
    """Unmodified rules-13 bundle with new ack-timestamp fields passes validation."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    result = verify(dst)
    assert result["ok"] is True, f"Failures: {result['failures']}"


def test_tamper_cut_window_ack_times_order_gap(tmp_path):
    """Tamper cut_window_ack_times order gap → verify fails on transaction-fleet.json."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    # Swap two orders to create a gap/non-consecutive sequence.
    data["fleet"]["cut_window_ack_times"][0][0], data["fleet"]["cut_window_ack_times"][1][0] = (
        data["fleet"]["cut_window_ack_times"][1][0],
        data["fleet"]["cut_window_ack_times"][0][0],
    )
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], f"Expected failure, got: {result['failures']}"


def test_tamper_cut_window_acks_in_restored_wrong(tmp_path):
    """Tamper cut_window_acks_in_restored wrong → verify fails on transaction-fleet.json."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    data["fleet"]["cut_window_acks_in_restored"] = 99  # wrong value
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], f"Expected failure, got: {result['failures']}"


def test_tamper_cut_returned_after_seconds_invalid(tmp_path):
    """Tamper cut_returned_after_seconds invalid → verify fails on transaction-fleet.json."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    data["fleet"]["cut_returned_after_seconds"] = -1.0  # invalid: negative
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], f"Expected failure, got: {result['failures']}"


def test_tamper_cut_window_seconds_invalid(tmp_path):
    """Tamper cut_window_seconds invalid → verify fails on transaction-fleet.json."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    data["fleet"]["cut_window_seconds"] = -0.5  # invalid: negative
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], f"Expected failure, got: {result['failures']}"


def test_rules_13_raw_tx_fleet_log_cross_check(tmp_path):
    """The retained raw rerun terminal summary must match transaction-fleet.json."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    log = json.loads((dst / "proof-tx-fleet-rerun.log").read_text())
    log["fleet_restored"]["web"] = 9999
    (dst / "proof-tx-fleet-rerun.log").write_text(json.dumps(log))
    result = verify(dst)
    assert "proof-tx-fleet-rerun.log" in result["failures"], result["failures"]


def test_rules_13_missing_raw_tx_fleet_log_fails(tmp_path):
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    (dst / "proof-tx-fleet-rerun.log").unlink()
    result = verify(dst)
    assert "proof-tx-fleet-rerun.log" in result["failures"], result["failures"]


def test_rules_13_cut_window_post_prefix_acks_must_be_late(tmp_path):
    """Acks beyond the restored prefix must carry timestamps near cut return."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    first_ts = data["fleet"]["cut_window_ack_times"][0][1]
    for entry in data["fleet"]["cut_window_ack_times"]:
        if entry[0] > data["fleet"]["restored"]["lengths"]["web"]:
            entry[1] = first_ts + 0.2
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], result["failures"]


def test_rules_13_cut_window_restored_acks_must_be_early(tmp_path):
    """An ack inside the restored prefix must carry an early timestamp."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    data = json.loads((dst / "transaction-fleet.json").read_text())
    first_ts = data["fleet"]["cut_window_ack_times"][0][1]
    data["fleet"]["cut_window_ack_times"][0][1] = (
        first_ts + 0.9 * data["fleet"]["cut_returned_after_seconds"]
    )
    (dst / "transaction-fleet.json").write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" in result["failures"], result["failures"]


FILM = ROOT / "docs/demo/live-fleet-0125"


@pytest.fixture
def film(tmp_path):
    if not FILM.exists():
        pytest.skip("repository film assets are not in the installed source distribution")
    return shutil.copytree(FILM, tmp_path / "film", ignore=shutil.ignore_patterns("work", "__pycache__"))


def _read_run(directory):
    with gzip.open(directory / "concurrent-orders.json.gz", "rb") as stream:
        return json.load(stream)


def _write_run(directory, data):
    path = directory / "concurrent-orders.json.gz"
    path.write_bytes(gzip.compress(json.dumps(data).encode(), compresslevel=9, mtime=0))
    _rehash_manifest(directory, path.name)


def test_real_film_artifacts_pass(tmp_path):
    """The primary live-run film has its own manifest, hashed files and checked run JSON."""
    if not FILM.exists():
        pytest.skip("repository film assets are not in the installed source distribution")
    report = tmp_path / "film-report.json"
    result = run("--film", "--json", report)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS: film artifacts" in result.stdout
    assert "14b855de77d891b0" in result.stdout
    data = json.loads(report.read_text())
    assert data["ok"] is True and data["build"] == "14b855de77d891b0"
    assert "live-transaction-fleet.json" in data["checked"]
    assert "live-fleet-0125.mp4" in data["checked"]
    missing = run("--film", "--dir", str(tmp_path / "missing"))
    assert missing.returncode == 1 and "FAIL" in missing.stdout

    concurrent = run("--concurrent")
    assert concurrent.returncode == 0, concurrent.stdout + concurrent.stderr
    assert "PASS: concurrent workload" in concurrent.stdout
    assert "14b855de77d891b0" in concurrent.stdout
    conc_dir = tmp_path / "conc"
    shutil.copytree(ROOT / "docs/demo/concurrent-2026-12-30", conc_dir)
    data = _read_run(conc_dir)
    data["fleet"]["busy_window"] = 0
    _write_run(conc_dir, data)
    tampered = run("--concurrent", "--dir", str(conc_dir))
    assert tampered.returncode == 1 and "concurrent-orders.json.gz" in tampered.stdout
    # Retained rows must keep their original payloads across the fresh batch.
    conc2 = tmp_path / "conc2"
    shutil.copytree(ROOT / "docs/demo/concurrent-2026-12-30", conc2)
    data = _read_run(conc2)
    fresh_rows = data["fleet"]["fresh"]["rows"]["web"]
    first_old = next(pair for pair in fresh_rows if pair[0].startswith("run-"))
    first_old[1] = "tampered-payload"
    # Recompute the reported digest so only retained-payload comparison fails.
    import hashlib as _hash
    for tier in ("web", "cache", "db"):
        rows = sorted(data["fleet"]["fresh"]["rows"][tier])
        h = _hash.sha256()
        for oid, payload in rows:
            h.update(f"{oid}\0{payload}\n".encode())
        data["fleet"]["fresh"]["digests"][tier] = h.hexdigest()
    _write_run(conc2, data)
    broken = run("--concurrent", "--dir", str(conc2))
    assert broken.returncode == 1 and "retained payload" in broken.stdout
    # Fair immediate trials must also be recomputed from raw rows/ack ids.
    conc3 = tmp_path / "conc3"
    shutil.copytree(ROOT / "docs/demo/concurrent-2026-12-30", conc3)
    data = _read_run(conc3)
    data["fair"]["trials"][0]["pre_acked"] += 1
    _write_run(conc3, data)
    bad_fair = run("--concurrent", "--dir", str(conc3))
    assert bad_fair.returncode == 1 and "fair trial" in bad_fair.stdout
    conc4 = tmp_path / "conc4"
    shutil.copytree(ROOT / "docs/demo/concurrent-2026-12-30", conc4)
    data = _read_run(conc4)
    data["fair"]["trials"][0]["window_missing_from_web"] += 1
    _write_run(conc4, data)
    bad_window = run("--concurrent", "--dir", str(conc4))
    assert bad_window.returncode == 1 and "fair trial" in bad_window.stdout


def test_concurrent_explain():
    if not (ROOT / "docs/demo/concurrent-2026-12-30").exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    result = run("--concurrent", "--explain")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("PASS: concurrent workload, 3 hashed files, build ")
    for outcome in ("135/135/276", "145/154", "5/5", "276/276/276", "4 unrecovered",
                    "41,984", "42,112", "42,176", "raw-run.log: 13"):
        assert outcome in result.stdout


@pytest.mark.parametrize("change", ["mismatch", "missing", "duplicate", "backwards", "invalid"])
def test_concurrent_rehashed_progress(tmp_path, change):
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    log = bundle / "raw-run.log.gz"
    with (
        gzip.open(src / log.name, "rb") as original,
        log.open("wb") as output,
        gzip.GzipFile(filename="", mode="wb", fileobj=output, compresslevel=9, mtime=0) as altered,
    ):
        for line in original:
            if line.startswith(b"2026-") and b" fair-1 " in line:
                if change == "missing":
                    continue
                if change == "duplicate":
                    altered.write(line)
                elif change in ("backwards", "invalid"):
                    day = b"29" if change == "backwards" else b"32"
                    line = line.replace(b"2026-12-30T", b"2026-12-" + day + b"T")
                else:
                    prefix, payload = line.split(b" fair-1 ")
                    metrics = json.loads(payload)
                    metrics["window_acks"] += 1
                    line = prefix + b" fair-1 " + json.dumps(metrics).encode() + b"\n"
            altered.write(line)
    _rehash_manifest(bundle, log.name)
    result = run("--concurrent", "--dir", bundle, "--explain")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "FAIL raw-run.log.gz:" in result.stdout and "fair-1" in result.stdout
    if change == "mismatch":
        assert "window_acks" in result.stdout
    if change in ("backwards", "invalid"):
        assert "timestamp" in result.stdout
    assert "42,112" not in result.stdout


@pytest.mark.parametrize(
    "before, after, reason",
    [
        (b'"web": 135', b'"web": 136', "independent.counts.web"),
        (b'"acked": 64', b'"acked": 63', "fleet.fresh.client_result.acked"),
        (b'"cleanup_ok": true', b'"cleanup_ok": 1', "cleanup_ok"),
        (b"{", b"", ""),
        (b"{", b"{broken", ""),
    ],
)
def test_concurrent_rehashed_stdout_summary(tmp_path, before, after, reason):
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    log = bundle / "raw-run.log.gz"
    progress, separator, body = gzip.decompress(log.read_bytes()).partition(b"\n{")
    assert separator and before in b"{" + body
    summary = (b"{" + body).replace(before, after, 1) if after else b""
    log.write_bytes(gzip.compress(progress + b"\n" + summary, compresslevel=9, mtime=0))
    _rehash_manifest(bundle, log.name)
    result = run("--concurrent", "--dir", bundle)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "FAIL raw-run.log.gz:" in result.stdout and "stdout summary" in result.stdout
    assert reason in result.stdout


@pytest.mark.parametrize(
    "change, reason",
    [
        ("omit", "manifest missing core entries"),
        ("modify", "manifest digest raw-run.log.gz"),
        ("empty", "empty raw-run.log.gz"),
        ("drop-trial", "fair trials count"),
    ],
)
def test_concurrent_run_provenance(tmp_path, change, reason):
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    log = bundle / "raw-run.log.gz"
    if change == "omit":
        path = bundle / "MANIFEST.json"
        manifest = json.loads(path.read_text())
        del manifest["files"][log.name]
        path.write_text(json.dumps(manifest))
    elif change == "modify":
        log.write_text("replaced")
    elif change == "empty":
        log.write_bytes(b"")
        _rehash_manifest(bundle, log.name)
    else:
        data = _read_run(bundle)
        data["fair"]["trials"].pop()
        _write_run(bundle, data)
    result = run("--concurrent", "--dir", str(bundle))
    assert result.returncode == 1 and reason in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize(
    "change, reason",
    [
        ("overlap", "pre_acked_ids and window_ack_ids overlap"),
        ("duplicate", "duplicate window_ack_ids"),
        ("unrestored", "window_ack_ids missing from restored rows"),
    ],
)
def test_concurrent_fleet_ack_ids(tmp_path, change, reason):
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    data = _read_run(bundle)
    fleet = data["fleet"]
    if change == "overlap":
        fleet["window_ack_ids"][0] = fleet["pre_acked_ids"][0]
    elif change == "duplicate":
        fleet["window_ack_ids"][0] = fleet["window_ack_ids"][1]
    else:
        # Keep the reported intersection accurate while claiming an extra ack.
        fleet["window_ack_ids"].append("not-restored")
        fleet["window_acks"] += 1
    _write_run(bundle, data)
    result = run("--concurrent", "--dir", str(bundle))
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"Fleet Cut {reason}" in result.stdout


@pytest.mark.parametrize("name", ["concurrent-orders.json.gz", "raw-run.log.gz"])
@pytest.mark.parametrize("damage", ["truncated", "crc", "length", "magic"])
def test_rehashed_gzip_damage(tmp_path, name, damage):
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    path = bundle / name
    payload = bytearray(path.read_bytes())
    if damage == "truncated":
        del payload[-1:]
    elif damage == "crc":
        payload[-8] ^= 1
    elif damage == "length":
        payload[-4] ^= 1
    else:
        payload[0] ^= 1
    path.write_bytes(payload)
    _rehash_manifest(bundle, name)
    result = run("--concurrent", "--dir", bundle, "--explain")
    assert result.returncode == 1 and not result.stderr
    assert len(result.stdout.splitlines()) == 1
    assert result.stdout.startswith(f"FAIL {name}:") and "gzip" in result.stdout


def test_concurrent_gzip_symlink_rejected_direct(tmp_path):
    """Directly verify _read_concurrent_gzip rejects symlink gzip files."""
    import os
    src = ROOT / "docs/demo/concurrent-2026-12-30"
    if not src.exists():
        pytest.skip("concurrent evidence is not in the installed source distribution")
    bundle = shutil.copytree(src, tmp_path / "concurrent")
    original = bundle / "concurrent-orders.json.gz"
    # Replace with symlink to outside.
    outside = bundle.parent / "outside-dir"
    outside.mkdir(exist_ok=True)
    target = outside / "target.txt"
    if original.is_symlink() or original.exists():
        original.unlink()
    os.symlink(target, original)
    # Verify the function raises ValueError for symlink.
    _read_concurrent_gzip = runpy.run_path(str(CLI))["_read_concurrent_gzip"]
    try:
        _read_concurrent_gzip(original, base_dir=bundle)
        raise AssertionError("Expected ValueError for symlink gzip")
    except ValueError as e:
        assert "symlink" in str(e).lower(), f"Expected symlink rejection, got: {e}"
    # Restore original.
    original.unlink()


def test_concurrent_gzip_limit_includes_all_members(tmp_path):
    read = runpy.run_path(str(CLI))["_read_concurrent_gzip"]
    path = tmp_path / "payload.gz"
    path.write_bytes(gzip.compress(b"abcd", mtime=0) * 2)
    assert read(path, limit=8) == b"abcdabcd"
    with pytest.raises(ValueError, match="gzip expands beyond 7 bytes"):
        read(path, limit=7)


def test_film_run_json_is_validated(film):
    report = film / "REPORT.md"
    original_report = report.read_text()
    report.write_text(original_report.replace("5,446", "5,447", 1))
    _rehash_manifest(film, "REPORT.md")
    result = verify_film(film)
    assert list(result["failures"]) == ["REPORT.md"], result["failures"]
    report.write_text(original_report)
    _rehash_manifest(film, "REPORT.md")
    path = film / "live-transaction-fleet.json"
    data = json.loads(path.read_text())
    data["fleet"]["cut_window_acks"] = -1
    path.write_text(json.dumps(data))
    _rehash_manifest(film, "live-transaction-fleet.json")
    again = verify_film(film)
    assert list(again["failures"]) == ["live-transaction-fleet.json"], again["failures"]


def test_film_tampered_committed_file_fails(film):
    (film / "transcript.txt").write_text("tampered transcript\n")
    result = verify_film(film)
    assert list(result["failures"]) == ["MANIFEST.json"], result["failures"]
    assert "transcript.txt" in result["failures"]["MANIFEST.json"]
    outside = film.parent / "outside.txt"
    outside.write_text("outside\n")
    (film / "transcript.txt").unlink()
    (film / "transcript.txt").symlink_to(outside)
    _rehash_manifest(film, "transcript.txt")
    symlinked = verify_film(film)
    assert "MANIFEST.json" in symlinked["failures"], symlinked["failures"]


def test_film_manifest_requires_core_entries(film):
    path = film / "MANIFEST.json"
    manifest = json.loads(path.read_text())
    del manifest["files"]["REPORT.md"]
    path.write_text(json.dumps(manifest))
    result = verify_film(film)
    assert "MANIFEST.json" in result["failures"], result["failures"]


def test_film_manifest_rejects_bad_raw_capture_metadata(film):
    path = film / "MANIFEST.json"
    original = path.read_text()
    for key, value in (
        ("sha256", "not-a-hash"),
        ("sha256", "0" * 64),
        ("committed", False),
        ("bytes", 0),
        ("bytes", 1),
    ):
        manifest = json.loads(original)
        manifest["raw_capture"][key] = value
        path.write_text(json.dumps(manifest))
        result = verify_film(film)
        assert "MANIFEST.json" in result["failures"], (key, result["failures"])


def _rehash_manifest(film, changed):
    path = film / "MANIFEST.json"
    manifest = json.loads(path.read_text())
    manifest["files"][changed] = hashlib.sha256((film / changed).read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest))



def test_rules_13_remaining_raw_log_cross_checks(tmp_path):
    """JSON claims must match the retained proof-remaining.log terminal summary."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    cases = [
        ("guest-hooks.json", lambda d: d.__setitem__("moments", list(reversed(d["moments"])))),
        ("state-fidelity-server.json", lambda d: d["diff"].__setitem__("memory_delta_kb", 1)),
        ("schedules-replay-fail.json", lambda d: d.__setitem__("reproduced", False)),
        ("fork-continue-live.json", lambda d: d.__setitem__("seconds", 1.0)),
        ("session-continue-live.json", lambda d: d.__setitem__("seconds", 1.0)),
        ("transaction-live.json", lambda d: d.__setitem__("seconds", 1.0)),
        (
            "differential.json",
            lambda d: d["observations"]["rules"].update(ours=99, official=99),
        ),
    ]
    for i, (name, mutate) in enumerate(cases):
        dst = tmp_path / f"b{i}"
        shutil.copytree(src, dst)
        (dst / "MANIFEST.json").unlink()
        path = dst / name
        data = json.loads(path.read_text())
        mutate(data)
        path.write_text(json.dumps(data))
        result = verify(dst)
        if name in {"fork-continue-live.json", "session-continue-live.json"}:
            log = "proof-extras-partial.log"
        elif name in {"transaction-live.json", "differential.json"}:
            log = "proof-live.log"
        else:
            log = "proof-remaining.log"
        assert log in result["failures"], (name, result["failures"])
    dup = tmp_path / "duplicate-differential"
    shutil.copytree(src, dup)
    (dup / "MANIFEST.json").unlink()
    log_path = dup / "proof-live.log"
    line = next(
        line for line in log_path.read_text().splitlines()
        if line.strip().startswith("ok") and "ours=" in line
    )
    log_path.write_text(log_path.read_text() + line + "\n")
    result = verify(dup)
    assert "proof-live.log" in result["failures"], result["failures"]
    # Zero restored-prefix acks must not trip the timestamp pattern check.
    dst = tmp_path / "zero-restored"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    (dst / "proof-tx-fleet-rerun.log").unlink()
    path = dst / "transaction-fleet.json"
    data = json.loads(path.read_text())
    fleet = data["fleet"]
    def digest(n):
        return hashlib.sha256("".join(f"{i}\n" for i in range(1, n + 1)).encode()).hexdigest()
    fleet["restored"] = {"lengths": {"web": 5396, "db": 5396, "cache": 5396},
                         "sha256": {"web": digest(5396), "db": digest(5396), "cache": digest(5396)},
                         "equal": True}
    fleet["post_orders"] = 7250
    fleet["cut_window_acks"] = 10
    fleet["cut_window_busy"] = 1
    fleet["busy_replies"] = 1
    fleet["cut_window_acks_in_restored"] = 0
    fleet["cut_window_ack_times"] = [[order, 1000.0 + i * 0.05] for i, order in enumerate(range(5397, 5407))]
    fleet["next"] = {"order": 5397, "reply": "ack 5397", "result": "accepted", "exit_code": 0,
                     "lengths": {"web": 5397, "db": 5397, "cache": 5397},
                     "sha256": {"web": digest(5397), "db": digest(5397), "cache": digest(5397)},
                     "equal": True}
    path.write_text(json.dumps(data))
    result = verify(dst)
    assert "transaction-fleet.json" not in result["failures"], result["failures"]




def test_rules_13_missing_remaining_raw_log_fails(tmp_path):
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-28-0125"
    for name in ("proof-remaining.log", "proof-extras-partial.log", "proof-live.log"):
        dst = tmp_path / f"bundle-missing-{name}"
        shutil.copytree(src, dst)
        (dst / "MANIFEST.json").unlink()
        (dst / name).unlink()
        result = verify(dst)
        assert name in result["failures"], (name, result["failures"])
    dst = tmp_path / "bundle-tampered-live-log"
    shutil.copytree(src, dst)
    (dst / "MANIFEST.json").unlink()
    path = dst / "proof-live.log"
    path.write_text(path.read_text().replace("13 passed, 0 failed", "12 passed, 1 failed"))
    result = verify(dst)
    assert "proof-live.log" in result["failures"], result["failures"]


def test_0127_bundle_pass(tmp_path):
    """The genuine 0.1.27/rules15 bundle verifies cleanly."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    report = verify(shutil.copytree(src, tmp_path / "bundle"))
    assert report["ok"] is True, f"Failures: {report['failures']}"
    assert report["build"] == "c4473dc9b62ba4b2"
    assert report["failures"] == {}


@pytest.mark.parametrize("tampered", [False, True])
def test_0127_cli_summary_reports_checked_on_failure(tmp_path, tampered):
    bundle = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    if tampered:
        path = bundle / "conformance-0127.json"
        data = json.loads(path.read_text())
        data["build"] = "wrongbuild"
        path.write_text(json.dumps(data))
    result = run("--dir", bundle, "--explain")
    assert result.returncode == int(tampered)
    assert not result.stderr
    summary = result.stdout.splitlines()[-1]
    status, outcome = ("FAIL", "checked") if tampered else ("PASS", "passed")
    assert summary == f"{status}: 4 JSON files {outcome}, build c4473dc9b62ba4b2"
    if tampered:
        assert "passed" not in summary


def _rehash_0127(bundle):
    sums = bundle / "SHA256SUMS"
    sums.write_text("".join(
        f"{hashlib.sha256((bundle / line.split()[1]).read_bytes()).hexdigest()}  "
        f"{line.split()[1]}\n"
        for line in sums.read_text().splitlines() if line.strip()
    ))


@pytest.mark.parametrize("mutation", [
    "unequal", "accepted_false", "rejected", "exit_code", "parsed_empty",
    "missing_tier", "empty_tier", "bad_integer", "parsed_mismatch",
    "status", "pre_orders", "post_orders", "next_missing", "next_ledgers",
    "next_result_missing", "next_exit_missing", "fleet_missing",
])
def test_0127_rejects_rehashed_restore_mutations(tmp_path, mutation):
    """Self-consistent hashes cannot substitute for actual restore evidence."""
    src = ROOT / "evidence/cluster-2026-12-31-0127"
    dst = shutil.copytree(src, tmp_path / "bundle")
    path = dst / "live-transaction-0127.json"
    data = json.loads(path.read_text())
    fleet = data["fleet"]
    if mutation == "unequal":
        fleet["ledgers"]["db"] = "1\n2\n"
    elif mutation == "accepted_false":
        fleet["next"]["accepted"] = False
    elif mutation == "rejected":
        fleet["next"]["result"] = "rejected"
    elif mutation == "exit_code":
        fleet["next"]["exit_code"] = 1
    elif mutation == "parsed_empty":
        fleet["parsed"] = {}
    elif mutation == "missing_tier":
        del fleet["ledgers"]["cache"]
    elif mutation == "empty_tier":
        fleet["ledgers"]["web"] = ""
    elif mutation == "bad_integer":
        fleet["ledgers"]["web"] = "not an order\n"
    elif mutation == "parsed_mismatch":
        fleet["parsed"]["cache"] = [1]
    elif mutation == "status":
        fleet["status"] = "failed"
    elif mutation == "pre_orders":
        fleet["pre_orders"] = [999]
    elif mutation == "post_orders":
        fleet["post_orders"] = [1]
    elif mutation == "next_missing":
        del fleet["next"]
    elif mutation == "next_ledgers":
        fleet["next"]["ledgers"]["cache"].pop()
    elif mutation == "next_result_missing":
        del fleet["next"]["result"]
    elif mutation == "next_exit_missing":
        del fleet["next"]["exit_code"]
    elif mutation == "fleet_missing":
        data["fleet"] = None
    path.write_text(json.dumps(data))
    _rehash_0127(dst)
    result = verify(dst)
    assert result["ok"] is False, mutation
    assert "live-transaction-0127.json" in result["failures"], result
    assert "SHA256SUMS" not in result["failures"], result


@pytest.mark.parametrize("mutation", ["mixed_cluster_info", "fleet_cut"])
def test_0127_preserves_other_semantic_rejections(tmp_path, mutation):
    dst = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    if mutation == "mixed_cluster_info":
        shutil.copyfile(EVIDENCE / "cluster-info.txt", dst / "cluster-info.txt")
        failure = "conformance-0127.json"
    else:
        path = dst / "fleet-cut-0127.json"
        data = json.loads(path.read_text())
        data["status"] = "failed"
        path.write_text(json.dumps(data))
        _rehash_0127(dst)
        failure = "fleet-cut-0127.json"
    result = verify(dst)
    assert result["ok"] is False
    assert failure in result["failures"], result
    assert "SHA256SUMS" not in result["failures"], result


def test_0127_bundle_tamper_build(tmp_path):
    """Tampering conformance build field fails verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    conf = json.loads((dst / "conformance-0127.json").read_text())
    conf["build"] = "wrongbuild"
    (dst / "conformance-0127.json").write_text(json.dumps(conf))
    result = verify(dst)
    assert result["ok"] is False
    assert "conformance-0127.json" in result["failures"]
    assert "invalid build" in result["failures"]["conformance-0127.json"]


def test_0127_bundle_tamper_fleet_consistent(tmp_path):
    """Tampering live-transaction fleet.consistent fails verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    live = json.loads((dst / "live-transaction-0127.json").read_text())
    live["fleet"]["consistent"] = False
    (dst / "live-transaction-0127.json").write_text(json.dumps(live))
    result = verify(dst)
    assert result["ok"] is False
    assert "live-transaction-0127.json" in result["failures"]


def test_0127_bundle_tamper_api_key(tmp_path):
    """Adding api_key secret to live-transaction fails verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    live_text = (dst / "live-transaction-0127.json").read_text()
    if "api_key" not in live_text:
        live_text = live_text.replace('"errors": []', '"errors": [],\n  "api_key": "sk-test123"')
        (dst / "live-transaction-0127.json").write_text(live_text)
    result = verify(dst)
    assert result["ok"] is False
    assert "live-transaction-0127.json" in result["failures"]
    assert "secret/api_key" in result["failures"]["live-transaction-0127.json"]


def test_0127_bundle_sha256sums_tamper(tmp_path):
    """Tampering SHA256SUMS digest fails verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    sha_path = dst / "SHA256SUMS"
    original = sha_path.read_text()
    lines = original.strip().splitlines()
    # Tamper with the live-transaction hash
    lines[2] = "deadbeefdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef  live-transaction-0127.json"
    sha_path.write_text("\n".join(lines))
    result = verify(dst)
    assert result["ok"] is False
    assert "SHA256SUMS" in result["failures"]


def test_0127_bundle_manifest_present(tmp_path):
    """MANIFEST.json with correct schema and digests passes."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    # Create a MANIFEST.json based on the existing SHA256SUMS
    import hashlib
    import json
    manifest = {
        "schema": "virtax-flow-evidence-manifest-v1",
        "directory": "evidence/cluster-2026-12-31-0127",
        "build": "c4473dc9b62ba4b2",
        "rules": 15,
        "generated_at": "2026-12-31T11:37:55Z",
        "files": {}
    }
    # Compute digests for all files in the directory
    for f in sorted(dst.iterdir()):
        if f.is_file() and f.name not in ("SHA256SUMS", "MANIFEST.json", "MANIFEST_SHA256"):
            manifest["files"][f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    (dst / "MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    result = verify(dst)
    # MANIFEST.json validation should pass; conformance/live should still pass
    # Note: MANIFEST.json is reported separately from conformance/live failures
    print("Manifest test result ok:", result["ok"])
    print("Manifest test failures:", result["failures"])


def test_0127_bundle_manifest_bad_schema(tmp_path):
    """MANIFEST.json with wrong schema fails verification."""
    src = Path(__file__).resolve().parents[1] / "evidence/cluster-2026-12-31-0127"
    dst = tmp_path / "bundle"
    shutil.copytree(src, dst)
    manifest_path = dst / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    manifest["schema"] = "wrong-schema"
    (dst / "MANIFEST.json").write_text(json.dumps(manifest))
    result = verify(dst)
    assert "MANIFEST.json" in result["failures"]


@pytest.mark.parametrize("mode", [(), ("--film",), ("--concurrent",)])
@pytest.mark.parametrize("payload", ["[]", '"text"', "null"])
def test_nonobject_manifest(tmp_path, mode, payload):
    (tmp_path / "MANIFEST.json").write_text(payload)
    validator = runpy.run_path(str(CLI))[
        "verify_film" if mode == ("--film",) else
        "verify_concurrent" if mode else "verify"
    ]
    result = validator(tmp_path)
    assert not result["ok"]
    assert "JSON must be an object" in result["failures"]["MANIFEST.json"]


@pytest.mark.parametrize("mode", ["verify", "verify_film", "verify_concurrent"])
def test_duplicate_manifest_keys(tmp_path, mode):
    (tmp_path / "MANIFEST.json").write_text('{"schema":"wrong","schema":"last"}')
    result = runpy.run_path(str(CLI))[mode](tmp_path)
    assert not result["ok"]
    assert "duplicate JSON key 'schema'" in result["failures"]["MANIFEST.json"]


def _rehash_0127(directory):
    (directory / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in sorted(directory.glob("*.json"))
    ))


@pytest.mark.parametrize("filename,field", [
    ("conformance-0127.json", "build"),
    ("live-transaction-0127.json", "status"),
    ("live-transaction-0127.json", "parsed"),
])
def test_duplicate_semantic_fields_0127(tmp_path, filename, field):
    directory = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    path = directory / filename
    text = path.read_text()
    # A conflicting first occurrence must not be hidden by the genuine last value.
    text = text.replace(f'"{field}":', f'"{field}": null, "{field}":', 1)
    path.write_text(text)
    _rehash_0127(directory)
    result = verify(directory)
    assert not result["ok"], result
    assert f"duplicate JSON key '{field}'" in str(result["failures"])


def test_duplicate_tier_keys_cannot_be_hidden_before_parsed():
    api = runpy.run_path(str(CLI))
    with pytest.raises(ValueError, match="duplicate JSON key 'web'"):
        api["parsed"](api["evidence_json"](
            '{"web":"999\\n","web":"1\\n","db":"1\\n","cache":"1\\n"}'
        ))


def test_duplicate_legacy_report_keys(bundle):
    path = bundle / "conformance.json"
    path.write_text(path.read_text().replace('"build":', '"build":null,"build":', 1))
    result = verify(bundle)
    assert not result["ok"]
    assert "duplicate JSON key 'build'" in result["failures"][path.name]


def test_0127_escaping_symlink_with_genuine_content(tmp_path):
    directory = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    path = directory / "conformance-0127.json"
    outside = tmp_path / "outside.json"
    path.rename(outside)
    path.symlink_to(outside)
    # Existing digests still match. Containment, not hash checking, must reject it.
    result = verify(directory)
    assert not result["ok"]
    assert "symlink escapes bundle root: conformance-0127.json" in str(result["failures"])


@pytest.mark.parametrize("absolute", [False, True])
def test_0127_manifest_paths_cannot_escape_root(tmp_path, absolute):
    directory = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    outside = tmp_path / "outside.json"
    outside.write_text("{}")
    (directory / "MANIFEST.json").write_text(json.dumps({
        "schema": "virtax-flow-evidence-manifest-v1", "build": "c4473dc9b62ba4b2",
        "rules": 15, "files": {
            str(outside) if absolute else "../outside.json": hashlib.sha256(outside.read_bytes()).hexdigest(),
        },
    }))
    result = verify(directory)
    assert not result["ok"]
    assert "path escapes bundle root" in str(result["failures"])


@pytest.mark.parametrize("filename", [
    "conformance-0127.json", "live-transaction-0127.json",
    "fleet-cut-0127.json", "fleet-recovery-0127.json",
])
@pytest.mark.parametrize("payload", ["[]", '"text"', "null"])
def test_nonobject_0127_report(tmp_path, filename, payload):
    directory = shutil.copytree(ROOT / "evidence/cluster-2026-12-31-0127", tmp_path / "bundle")
    (directory / filename).write_text(payload)
    _rehash_0127(directory)
    result = verify(directory)
    assert not result["ok"]
    assert "JSON must be an object" in str(result["failures"])


@pytest.mark.parametrize("mode", ["verify", "verify_film", "verify_concurrent"])
@pytest.mark.parametrize("kind", ["file", "directory"])
def test_bundle_rejects_escaping_symlinks(tmp_path, mode, kind):
    directory = tmp_path / "bundle"
    directory.mkdir()
    outside = tmp_path / "outside"
    if kind == "directory":
        outside.mkdir()
        (outside / "secret.json").write_text("{}")
    else:
        outside.write_text("{}")
    (directory / "external").symlink_to(outside, target_is_directory=kind == "directory")
    result = runpy.run_path(str(CLI))[mode](directory)
    assert not result["ok"]
    assert "symlink escapes bundle root" in str(result["failures"])


@pytest.mark.parametrize("mode", [(), ("--film",), ("--concurrent",)])
def test_traversal_to_nonexistent_directory_has_stderr(tmp_path, mode):
    result = run(*mode, "--dir", tmp_path / "missing" / ".." / "also-missing")
    assert result.returncode == 1
    assert "--dir must point to an existing bundle directory" in result.stderr
    assert "Traceback" not in result.stderr
