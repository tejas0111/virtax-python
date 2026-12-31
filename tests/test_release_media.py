"""The release gate checks the retained films, not deleted legacy exports."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATE = (ROOT / "scripts/check.sh").read_text()
MEDIA = GATE.split("python - <<'PY'", 1)[1].split("\nPY", 1)[0]


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="media gate needs ffprobe")
def test_release_media_gate_accepts_current_deliverables():
    result = subprocess.run(
        [sys.executable, "-c", MEDIA], cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "live-fleet-0125:" in result.stdout
    assert "launch-film-3d:" in result.stdout


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="media gate needs ffprobe")
@pytest.mark.parametrize("damage", ["missing-film", "caption-drift"])
def test_release_media_gate_rejects_missing_or_drifted_delivery(tmp_path, damage):
    # Link the large, immutable media; only the damaged caption is a new file.
    for folder in ("docs/demo/live-fleet-0125", "docs/demo/launch-film-3d", "site/assets"):
        target = tmp_path / folder
        target.mkdir(parents=True)
        for source in (ROOT / folder).iterdir():
            if source.is_file():
                (target / source.name).symlink_to(source.resolve())
    if damage == "missing-film":
        (tmp_path / "site/assets/launch-film-3d.mp4").unlink()
    else:
        caption = tmp_path / "site/assets/launch-film-3d.vtt"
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


@pytest.mark.parametrize("prefix", ["gh" + "p_", "github_" + "pat_", "s" + "k-"])
def test_release_secret_scan_rejects_credential_values_without_printing_them(tmp_path, prefix):
    scan = GATE.split('echo "== secret scan =="', 1)[1]
    credential = prefix + "a" * 40
    (tmp_path / "leaked.txt").write_text(credential)
    result = subprocess.run(["bash", "-c", scan], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "leaked.txt" in result.stdout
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
