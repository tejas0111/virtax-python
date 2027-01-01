"""The release gate checks the retained films, not deleted legacy exports."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATE = (ROOT / "scripts/check.sh").read_text()
MEDIA = GATE.split("python - <<'PY'", 1)[1].split("\nPY", 1)[0]


def test_launch_delivery_captions_and_retired_assets():
    source = ROOT / "docs/demo/launch-film/captions.vtt"
    delivery = ROOT / "site/assets/launch-film.vtt"
    assert hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(delivery.read_bytes()).digest()
    assert (ROOT / "site/assets/launch-film-poster.jpg").stat().st_size > 1000
    retired = "launch-film" + "-3d"
    assert not (ROOT / "docs/demo" / retired).exists()
    assert not list((ROOT / "site/assets").glob(f"{retired}*"))
    for path in [ROOT / "README.md", ROOT / "SUBMISSION.md", *(ROOT / "docs").glob("*.md"),
                 ROOT / "site/index.html", ROOT / "site/docs.html"]:
        assert retired not in path.read_text(), path


def test_launch_hash_matches_finished_file_report_when_available():
    # The film has one canonical MP4 in site/assets (no second 16 MB copy).
    report = ROOT / "docs/demo/launch-film/verified.txt"
    if not report.exists():
        pytest.skip("media worker has not finalized the finished-file report")
    digest = hashlib.sha256((ROOT / "site/assets/launch-film.mp4").read_bytes()).hexdigest()
    assert digest in report.read_text()


def test_launch_footer_scene_numbers_do_not_clamp_at_nine():
    source = (ROOT / "docs/demo/launch-film/film.js").read_text()
    assert "String(n+1).padStart(2,'0')" in source
    assert "Math.min(n+1,9)" not in source


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="media gate needs ffprobe")
def test_release_media_gate_accepts_current_deliverables():
    result = subprocess.run(
        [sys.executable, "-c", MEDIA], cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "live-fleet-0125:" in result.stdout
    assert "launch-film:" in result.stdout


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="media gate needs ffprobe")
@pytest.mark.parametrize("damage", ["missing-film", "caption-drift"])
def test_release_media_gate_rejects_missing_or_drifted_delivery(tmp_path, damage):
    # Link the large, immutable media; only the damaged caption is a new file.
    for folder in ("docs/demo/live-fleet-0125", "docs/demo/launch-film", "site/assets"):
        target = tmp_path / folder
        target.mkdir(parents=True)
        for source in (ROOT / folder).iterdir():
            if source.is_file():
                (target / source.name).symlink_to(source.resolve())
    if damage == "missing-film":
        (tmp_path / "site/assets/launch-film.mp4").unlink()
    else:
        caption = tmp_path / "site/assets/launch-film.vtt"
        caption.unlink()
        caption.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nChanged delivery caption\n")
    result = subprocess.run(
        [sys.executable, "-c", MEDIA], cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert ("MISSING" if damage == "missing-film" else "docs/site copies differ") in result.stderr


def test_release_gate_keeps_integrity_checks():
    for command in (
        "ruff check src tests examples scripts guest", "mypy src/virtax_flow", "pytest -q",
        "scripts/record_trace.py --verify", "scripts/verify_evidence.py --concurrent",
        "scripts/verify_evidence.py --film", "== the site's local links ==",
        "== transcript-corruption scan ==", "== secret scan ==",
    ):
        assert command in GATE
    for legacy in ("virtax-python-film.mp4", "virtax-python-film-short.mp4", "film-58s.mp4"):
        assert legacy not in GATE


@pytest.mark.parametrize("credential", [
    prefix + "a" * 40 for prefix in ("gh" + "p_", "github_" + "pat_", "s" + "k-")
] + ["AK" + "IA" + "A" * 16])
@pytest.mark.parametrize("folder", [".", "src", "tests"])
def test_release_secret_scan_rejects_credential_values_without_printing_them(
    tmp_path, credential, folder,
):
    scan = GATE.split('echo "== secret scan =="', 1)[1]
    directory = tmp_path / folder
    directory.mkdir(exist_ok=True)
    (directory / "leaked.txt").write_text(credential)
    result = subprocess.run(["bash", "-c", scan], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "leaked.txt" in result.stdout
    assert credential not in result.stdout + result.stderr


def test_release_secret_scan_ignores_private_research_but_not_public_files(tmp_path):
    scan = GATE.split('echo "== secret scan =="', 1)[1]
    private = tmp_path / "priv" / "research"
    private.mkdir(parents=True)
    credential = "AK" + "IA" + "A" * 16
    (private / "competitor.json").write_text(credential)
    result = subprocess.run(["bash", "-c", scan], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "no secrets found" in result.stdout
    assert credential not in result.stdout + result.stderr

    # Identical bytes in a normal, untracked public file must still fail.
    (tmp_path / "public-temp.txt").write_text(credential)
    result = subprocess.run(["bash", "-c", scan], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 1
    assert "public-temp.txt" in result.stdout
    assert "competitor.json" not in result.stdout
    assert credential not in result.stdout + result.stderr


def test_release_secret_scan_accepts_documented_prefixes_and_ignores_caches(tmp_path):
    scan = GATE.split('echo "== secret scan =="', 1)[1]
    (tmp_path / "scanner.py").write_text('prefix = "gh' + 'p_"\n')
    cache = tmp_path / ".hypothesis"
    cache.mkdir()
    (cache / "generated-fixture").write_text("gh" + "p_" + "a" * 40)
    result = subprocess.run(["bash", "-c", scan], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "no secrets found" in result.stdout
