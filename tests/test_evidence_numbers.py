"""Guard docs and film against drifting from the pinned 28 Dec 0.1.25 JSON.

See: transaction-fleet.json, fleet-paired-benchmark.json, fork-continue-live.json,
capacity-gate.json, scenes.json, README.md, site/index.html.

Run: .venv/bin/pytest -q tests/test_evidence_numbers.py
"""
import json
from pathlib import Path

import pytest


def _load_json(path: str) -> dict:
    with open(Path(".") / path) as f:
        return json.load(f)


README = (Path(".") / "README.md").read_text()
SITE_INDEX = (Path(".") / "site" / "index.html").read_text()

# ── JSON sources ──────────────────────────────────────────────────────
tx = _load_json("evidence/cluster-2026-12-28-0125/transaction-fleet.json")
fleet_paired = _load_json("evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json")
fork_cont = _load_json("evidence/cluster-2026-12-28-0125/fork-continue-live.json")
cap = _load_json("evidence/cluster-2026-12-28-0125/capacity-gate.json")
_SCENES = Path(".") / "docs" / "demo" / "winning-proof-0125" / "scenes.json"
sc = _load_json(str(_SCENES)) if _SCENES.exists() else None


def _need_scenes():
    if sc is None:
        pytest.skip("repository demo scenes are not in the installed source distribution")


def test_back_to_back_lengths():
    """Back-to-back restored lengths: 6 / 34 / 42."""
    ledger_ends = tx["back_to_back"]["lengths"]
    got = " / ".join(str(ledger_ends[k]) for k in ("web", "db", "cache"))
    assert got == "6 / 34 / 42", f"Expected '6 / 34 / 42', got '{got}'"
    assert "6 / 34 / 42" in README, "6 / 34 / 42 missing from README.md"


def test_back_to_back_43_of_43():
    """43 of 43 capture-window acks missing from earliest tier."""
    missing = tx["back_to_back"]["capture_window_missing_from_earliest"]
    assert missing == 43, f"Expected 43, got {missing}"
    assert "43 of 43" in README, "43 of 43 missing from README.md"


def test_staggered_ledger_ends():
    _need_scenes()
    """Staggered ledger ends: 2,672 / 3,347 / 4,011."""
    lens = sc["lengths"]
    got = f"{lens[0]:,d} / {lens[1]:,d} / {lens[2]:,d}"
    assert got == "2,672 / 3,347 / 4,011", f"Expected '2,672 / 3,347 / 4,011', got '{got}'"
    assert "2,672 / 3,347 / 4,011" in README, "staggered ledger ends missing from README.md"


def test_missing_count():
    _need_scenes()
    """missing_count: 1,337."""
    assert sc["missing"] == 1337, f"Expected 1337, got {sc['missing']}"
    assert "1,337" in README, "1,337 missing from README.md"


def test_missing_range():
    _need_scenes()
    """range: 2,673-4,009."""
    got = f"{sc['missing_range'][0]:d}-{sc['missing_range'][1]:d}"
    assert got == "2673-4009", f"Expected '2673-4009', got '{got}'"
    assert "2,673" in README and "4,009" in README, "missing range missing from README.md"


def test_fleet_cut_pre_restored_next_post():
    """Fleet Cut: pre_orders 5,396, restored 5,404, next 5,405, post_orders 7,258."""
    got_pre = f"{tx['fleet']['pre_orders']:,d}"
    got_restored = f"{tx['fleet']['restored']['lengths']['web']:,d}"
    got_next = f"{tx['fleet']['next']['order']:,d}"
    got_post = f"{tx['fleet']['post_orders']:,d}"
    assert got_pre == "5,396", f"Expected 5,396, got {got_pre}"
    assert got_restored == "5,404", f"Expected 5,404, got {got_restored}"
    assert got_next == "5,405", f"Expected 5,405, got {got_next}"
    assert got_post == "7,258", f"Expected 7,258, got {got_post}"
    assert "5,396" in README, "5,396 missing from README.md"
    assert "5,404" in README, "5,404 missing from README.md"
    assert "5,405" in README, "5,405 missing from README.md"
    assert "7,258" in README, "7,258 missing from README.md"


def test_cut_window():
    """cut_window: 1.914 s; cut_window_acks 10 / busy 1 / in_restored 8."""
    cws = f"{tx['fleet']['cut_window_seconds']:.3f} s"
    assert cws == "1.914 s", f"Expected '1.914 s', got '{cws}'"
    assert "1.914 s" in README, "1.914 s missing from README.md"
    assert "10" in README, "10 acks missing from README.md"
    assert "busy" in README, "busy refusal missing from README.md"
    assert "8" in README, "8 in_restored missing from README.md"
    assert "Guarantee boundary" in README and "post-cut writes" in README
    verification = (Path(__file__).resolve().parents[1] / "docs/VERIFICATION.md").read_text()
    assert "Guarantee boundary" in verification and "post-cut writes" in verification
    site = (Path(__file__).resolve().parents[1] / "site/index.html").read_text()
    # Test the guarantee's substance, not the editorial heading used to introduce it.
    assert "Your application must enforce the fence" in site
    assert "admission closing at Quiesce" in site
    assert "Writes accepted after Resume can be rolled back on restore" in site


def test_fork_208_to_209_present():
    """fork 208→209 present in fork-continue-live.json."""
    assert fork_cont["order"] == 209, f"Expected order 209, got {fork_cont['order']}"
    assert "208 → 209" in README, "208 → 209 missing from README.md"


def test_paired_divergence():
    """paired divergence count 4 and '4/10'/'10/10'."""
    div_count = fleet_paired["independent_divergence_count"]
    torn = fleet_paired["independent_torn_count"]
    assert div_count == 4, f"Expected 4 divergences, got {div_count}"
    assert torn == 4, f"Expected 4 torn, got {torn}"
    assert "4/10" in README, "4/10 missing from README.md"
    assert "10/10" in README, "10/10 missing from README.md"


def test_capacity_slots():
    """capacity slots_exact 42 & known 12."""
    exact = cap["workers"][0]["slots_exact"]
    known = cap["workers"][0]["slots_known"]
    assert exact == 42, f"Expected slots_exact 42, got {exact}"
    assert known == 12, f"Expected slots_known 12, got {known}"
    assert "42" in README, "42 missing from README.md"
    assert "12" in README, "12 missing from README.md"


def test_film_scenes_json():
    _need_scenes()
    """Film scenes.json: lengths==staggered ledger ends, missing==missing_count, etc."""
    assert sc["lengths"] == [2672, 3347, 4011], "scenes lengths mismatch"
    assert sc["missing"] == 1337, "scenes missing mismatch"
    assert sc["pre"] == 5396, f"scenes pre mismatch: {sc['pre']}"
    assert sc["restored"] == 5404, f"scenes restored mismatch: {sc['restored']}"
    assert sc["next"] == 5405, f"scenes next mismatch: {sc['next']}"
    assert sc["b2b_lengths"] == {"web": 6, "db": 34, "cache": 42}, "b2b_lengths mismatch"
    assert sc["b2b_missing"] == 43, f"b2b_missing mismatch: {sc['b2b_missing']}"
    assert sc["b2b_lengths"] == {"web": 6, "db": 34, "cache": 42}, "b2b_lengths should match back_to_back lengths"
    assert sc["b2b_missing"] == tx["back_to_back"]["capture_window_missing_from_earliest"], \
        "b2b_missing should match missing-from-earliest"


def test_no_stale_figures():
    """README.md should NOT contain stale earlier figures."""
    stale = ["5,559", "5,569", "6 / 40 / 47"]
    for s in stale:
        assert s not in README, f"Stale figure '{s}' found in README.md — doc drift!"

def test_public_session_claims_match_latest_json():
    root = Path(__file__).resolve().parents[1]
    d = json.loads((root / "evidence/cluster-2026-12-28-0125/session-continue-live.json").read_text())
    assert d["restored"]["lengths"] == {"web": 171, "db": 171, "cache": 171}
    assert d["final"]["lengths"] == {"web": 183, "db": 183, "cache": 183}
    assert d["original"]["lengths"] == {"web": 251, "db": 251, "cache": 251}
    for name in ("docs/BENCHMARKS.md", "docs/UPGRADE_NOTES.md"):
        text = (root / name).read_text()
        assert "171" in text and "183" in text and "251" in text
        assert "2\u2013251" not in text and "2-251" not in text


def test_public_benchmark_medians_match_latest_json():
    from statistics import median

    root = Path(__file__).resolve().parents[1]
    d = json.loads((root / "evidence/cluster-2026-12-28-0125/fleet-paired-benchmark.json").read_text())
    ind = [p["independent_total_seconds"] for p in d["pairs"]]
    fleet = [p["fleet_total_seconds"] for p in d["pairs"]]
    assert round(median(ind), 3) == 1.423
    assert round(median(fleet), 3) == 2.220
    for name in ("README.md", "docs/BENCHMARKS.md"):
        text = (root / name).read_text()
        assert "1.423" in text and "2.220" in text
        assert "+0.797" in text
    bench = (root / "docs/BENCHMARKS.md").read_text()
    assert "4/10" in bench and "0/10" in bench and "Overhead disclosure" in bench


def test_rules15_transaction_narrative_matches_hashed_json():
    """The 31 Dec loopback run must not inherit a previous run's numbers."""
    import hashlib

    root = Path(__file__).resolve().parents[1]
    bundle = root / "evidence/cluster-2026-12-31-0127"
    raw = (bundle / "live-transaction-0127.json").read_bytes()
    run = json.loads(raw)
    fleet = run["fleet"]
    narrative = (bundle / "README").read_text()
    assert f"Duration: {run['seconds']:.3f} seconds (JSON seconds: {run['seconds']})" in narrative
    assert "Max active: not recorded" in narrative and "max_active" not in run
    assert f"Independent points: {', '.join(run['independent']['points'])}" in narrative
    assert f"Pre-orders: 1-{len(fleet['pre_orders'])}, Post-orders: 1-{len(fleet['post_orders'])}" in narrative
    assert f"Fleet cut_id: {fleet['cut_id']}" in narrative
    restored = len(fleet["parsed"]["web"])
    assert all(len(rows) == restored for rows in fleet["parsed"].values())
    assert f"Restored ledgers: web/db/cache orders 1-{restored} ({restored} rows each)" in narrative
    assert f"Fleet next order: {fleet['next']['order']} accepted" in narrative
    assert hashlib.sha256(raw).hexdigest() in narrative
    for name in ("README.md", "docs/VERIFICATION.md", "SUBMISSION.md"):
        text = (root / name).read_text()
        assert f"{run['seconds']:.3f} s" in text
        assert f"{restored} restored rows" in text
        assert "54.35 s" not in text
