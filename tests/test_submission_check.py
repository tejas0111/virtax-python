"""Tests for the submission integrity checker.

Tests verify the checker runs correctly and accepts the maintained public tree.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import runpy
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHECKER = runpy.run_path(str(ROOT / "scripts/check_submission.py"))
main = CHECKER["main"]


class TestCheckerRuns:
    """Verify the checker runs without crashing and returns appropriate exit code."""

    def test_main_returns_int(self):
        """main() should return an int exit code."""
        result = main()
        assert isinstance(result, int)

    def test_output_has_overall(self):
        """Output should contain OVERALL: PASS or OVERALL: FAIL."""
        import subprocess
        result = subprocess.run(
            [sys.executable, "scripts/check_submission.py"],
            capture_output=True, text=True, cwd=ROOT,
            timeout=90,
        )
        output = result.stdout
        assert "OVERALL: PASS" in output or "OVERALL: FAIL" in output


class TestRequiredDeliverables:
    """Verify required deliverable paths are checked."""

    def test_readme_referenced(self):
        """README.md should be one of the checked deliverables."""
        REQUIRED_FILES = CHECKER["REQUIRED_FILES"]
        assert "README.md" in REQUIRED_FILES

    def test_submission_md_referenced(self):
        """SUBMISSION.md should be one of the checked deliverables."""
        REQUIRED_FILES = CHECKER["REQUIRED_FILES"]
        assert "SUBMISSION.md" in REQUIRED_FILES

    def test_public_verification_guide_referenced(self):
        """Required docs are public reproduction guides, not private form drafts."""
        required = CHECKER["REQUIRED_FILES"]
        assert "docs/VERIFICATION.md" in required
        assert all(path.exists() for path in required.values())

    def test_license_referenced(self):
        """LICENSE should be one of the checked deliverables."""
        REQUIRED_FILES = CHECKER["REQUIRED_FILES"]
        assert "license" in REQUIRED_FILES

    def test_pyproject_referenced(self):
        """pyproject.toml should be one of the checked deliverables."""
        REQUIRED_FILES = CHECKER["REQUIRED_FILES"]
        assert "pyproject.toml" in REQUIRED_FILES


class TestV11Artifacts:
    """Verify v11 artifact detection works on this tree."""

    def test_concurrent_gz_exists(self):
        """The current v11 concurrent-orders.json.gz should exist at the checked path."""
        _CONCURRENT_GZ = CHECKER["_CONCURRENT_GZ"]
        assert _CONCURRENT_GZ.exists(), f"{_CONCURRENT_GZ} should exist"

    def test_raw_gz_exists(self):
        """The current v11 raw-run.log.gz should exist at the checked path."""
        _RAW_GZ = CHECKER["_RAW_GZ"]
        assert _RAW_GZ.exists(), f"{_RAW_GZ} should exist"

    def test_manifest_exists(self):
        """The current v11 MANIFEST.json should exist at the checked path."""
        _MANIFEST = CHECKER["_MANIFEST"]
        assert _MANIFEST.exists(), f"{_MANIFEST} should exist"

    @pytest.mark.parametrize("damage", ["crc", "duplicate", "nonobject", "symlink"])
    def test_rejects_invalid_evidence_via_real_verifier(self, tmp_path, monkeypatch, damage):
        """The submission gate inherits strict evidence parsing, not just hashes."""
        scripts = tmp_path / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/verify_evidence.py", scripts)
        relative = "docs/demo/concurrent-2026-12-30"
        bundle = shutil.copytree(ROOT / relative, tmp_path / relative)
        artifact = bundle / "concurrent-orders.json.gz"
        if damage == "symlink":
            outside = tmp_path / "outside.gz"
            artifact.rename(outside)
            artifact.symlink_to(outside)
            expected = "symlink escapes bundle root"
        else:
            payload = bytearray(artifact.read_bytes())
            if damage == "crc":
                payload[-8] ^= 1
                expected = "gzip"
            elif damage == "duplicate":
                text = gzip.decompress(payload).decode()
                payload = gzip.compress(text.replace('"status":', '"status":null,"status":', 1).encode())
                expected = "duplicate JSON key"
            else:
                payload = gzip.compress(b"null")
                expected = "JSON must be an object"
            artifact.write_bytes(payload)
        manifest_path = bundle / "MANIFEST.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"][artifact.name] = hashlib.sha256(artifact.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        check = CHECKER["check_v11_artifacts"]
        for name, value in {
            "ROOT": tmp_path, "SCRIPTS": scripts, "_CONCURRENT_GZ": artifact,
            "_RAW_GZ": bundle / "raw-run.log.gz", "_MANIFEST": manifest_path,
        }.items():
            monkeypatch.setitem(check.__globals__, name, value)
        failures = check()
        assert len(failures) == 1, failures
        assert failures[0].startswith("VERIFIER FAIL (concurrent):")
        assert expected in failures[0]


class TestMediaSanity:
    """Verify media sanity check behaves correctly."""

    def test_ffprobe_available(self):
        """ffprobe is optional on minimal CI runners; validate it when present."""
        import shutil
        import subprocess

        import pytest
        if shutil.which("ffprobe") is None:
            pytest.skip("ffprobe not installed on this runner")
        result = subprocess.run(
            ["ffprobe", "-version"],
            capture_output=True, text=True, timeout=5,
        )
        assert result.returncode == 0


class TestNoSecrets:
    """Verify secret scanning works."""

    def test_no_ghp_sk_in_source(self):
        """The checker should not flag GitHub secrets in source code."""
        check_no_secrets = CHECKER["check_no_secrets"]
        failures = check_no_secrets()
        # Should not find ghp_ or sk_ patterns in non-test files
        secret_hits = [f for f in failures if "ghp_" in f or "sk_" in f]
        assert len(secret_hits) == 0, f"Found secret patterns: {secret_hits}"


class TestMainIntegration:
    """A public-doc regression must fail the submission gate."""

    @pytest.mark.skipif(not shutil.which("ffprobe"), reason="full submission gate needs ffprobe")
    def test_main_accepts_current_deliverables(self):
        """Required files, links, evidence, media and hygiene must all pass."""
        assert main() == 0
