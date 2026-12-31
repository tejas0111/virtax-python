#!/usr/bin/env python3
"""Submission integrity checker for judges/maintainers.

Runs standalone with stdlib only. Prints a clear PASS/FAIL checklist.
Nonzero exit code on any failure.

Checks (fast, <10s total):
  1. Required deliverables exist
  2. No tracked internal/local/goal junk
  3. No obvious secret patterns tracked
  4. Local link/fragment integrity
  5. References to current v11 data/gzip artifacts exist
  6. Forbidden stale current claims
  7. Media sanity via ffprobe if available
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SITE = ROOT / "site"
DOCS = ROOT / "docs"
EVIDENCE = ROOT / "evidence"

# Current v11 artifact paths (30 Dec concurrent SQLite run)
_CONCURRENT_GZ = ROOT / "docs/demo/concurrent-2026-12-30" / "concurrent-orders.json.gz"
_RAW_GZ = ROOT / "docs/demo/concurrent-2026-12-30" / "raw-run.log.gz"
_MANIFEST = ROOT / "docs/demo/concurrent-2026-12-30" / "MANIFEST.json"


# ── helpers ────────────────────────────────────────────────────────────────

def git_ls_files(root: Path) -> set[Path]:
    """Return set of tracked paths via `git ls-files`, empty if git unavailable."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=root,
            capture_output=True, text=True, timeout=10,
        )
        return {Path(line) for line in result.stdout.splitlines() if line}
    except Exception:
        return set()


def _is_fragment_only(href: str) -> bool:
    """True if href is a same-page fragment with no path component (e.g. '#section')."""
    return href.startswith("#") and "/" not in href[len("#"):]


# ── 1. required deliverables ────────────────────────────────────────────────

REQUIRED_FILES = {
    "README.md": ROOT / "README.md",
    "SUBMISSION.md": ROOT / "SUBMISSION.md",
    "docs/VERIFICATION.md": DOCS / "VERIFICATION.md",
    "license": ROOT / "LICENSE",
    "pyproject.toml": ROOT / "pyproject.toml",
    "docs/ARCHITECTURE.md": DOCS / "ARCHITECTURE.md",
    "docs/architecture.svg": DOCS / "architecture.svg",
    "tests": ROOT / "tests",
}

FILM_REQUIRED = {
    "live-fleet-0125.mp4": DOCS / "demo" / "live-fleet-0125" / "live-fleet-0125.mp4",
    "captions.srt": DOCS / "demo" / "live-fleet-0125" / "captions.srt",
    "captions.vtt": DOCS / "demo" / "live-fleet-0125" / "captions.vtt",
    "MANIFEST.json": DOCS / "demo" / "live-fleet-0125" / "MANIFEST.json",
    "launch-film.mp4": SITE / "assets" / "launch-film.mp4",
    "launch-film-poster.jpg": SITE / "assets" / "launch-film-poster.jpg",
    "launch-film.vtt": SITE / "assets" / "launch-film.vtt",
    "launch-film source captions": DOCS / "demo" / "launch-film" / "captions.vtt",
    "launch-film REPORT.md": DOCS / "demo" / "launch-film" / "REPORT.md",
}

SITE_PAGES = {
    "index.html": SITE / "index.html",
    "proof-lab.html": SITE / "proof-lab.html",
}


def check_required_deliverables() -> list[str]:
    failures: list[str] = []
    for name, path in REQUIRED_FILES.items():
        if not path.exists():
            failures.append(f"MISSING: {name} ({path})")
    for name, path in FILM_REQUIRED.items():
        if not path.exists():
            failures.append(f"MISSING: {name} ({path})")
    for name, path in SITE_PAGES.items():
        if not path.exists():
            failures.append(f"MISSING: {name} ({path})")
    # Evidence gz + manifest
    if not _CONCURRENT_GZ.exists():
        failures.append("MISSING: .json.gz artifact (docs/demo/concurrent-2026-12-30/concurrent-orders.json.gz)")
    if not _RAW_GZ.exists():
        failures.append("MISSING: .log.gz artifact (docs/demo/concurrent-2026-12-30/raw-run.log.gz)")
    if not _MANIFEST.exists():
        failures.append("MISSING: MANIFEST.json (docs/demo/concurrent-2026-12-30/MANIFEST.json)")
    return failures


# ── 2. no tracked junk ────────────────────────────────────────────────────

def check_no_tracked_junk() -> list[str]:
    tracked = git_ls_files(ROOT)
    failures: list[str] = []
    junk_keys = {
        "STATE.md", "PROGRESS.md", "FINAL_REPORT.md", "brief.md",
        "audit_notes.md", "verify_report.json", "__pycache__",
        ".coverage", "node_modules", ".pytest_cache",
    }
    junk_prefixes = ("checkpoint-", "docs/archive/")
    for t in tracked:
        s = str(t)
        basename = __import__("os").path.basename(s)
        if basename in junk_keys:
            failures.append(f"TRACKED JUNK: {t}")
            continue
        if any(s.startswith(p) for p in junk_prefixes):
            failures.append(f"TRACKED JUNK: {t}")
            continue
        if re.fullmatch(r"checkpoint-.*\.md", basename or ""):
            failures.append(f"TRACKED JUNK: {t}")
            continue
        if "/archive/" in s:
            failures.append(f"TRACKED JUNK: {t}")
            continue
        if s.endswith(".pyc"):
            failures.append(f"TRACKED JUNK: {t}")
            continue
    return failures


# ── 3. no secret patterns tracked ──────────────────────────────────────────

def check_no_secrets() -> list[str]:
    tracked = git_ls_files(ROOT)
    failures: list[str] = []
    secret_regexes = [
        (r"ghp_[A-Za-z0-9]{36,}", "GitHub PAT ghp_"),
        (r"sk-[A-Za-z0-9]{20,}", "GitHub secret sk_"),
        (r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY", "Private key BEGIN"),
        (r"AKIA[A-Z0-9]{16}", "AWS Access Key ID AKIA"),
    ]
    for t in tracked:
        # Skip test directories for secret scanning (fixtures may have test data)
        if "/tests/" in str(t) or t.name.startswith("test_"):
            continue
        try:
            text = t.read_text(errors="replace")
        except Exception:
            continue
        for pattern, label in secret_regexes:
            if re.search(pattern, text):
                failures.append(f"SECRET PATTERN: {t} appears to contain {label}")
                break  # one hit per file is enough
    return failures


# ── 4. local link/fragment integrity ────────────────────────────────────────

def check_local_links() -> list[str]:
    failures: list[str] = []
    markdown_pages = [ROOT / "README.md", ROOT / "SUBMISSION.md"]
    html_pages = list(SITE.glob("*.html"))

    for html_p in markdown_pages + html_pages:
        if not html_p.exists():
            continue
        text = html_p.read_text()
        # Extract href attributes from HTML and markdown link URLs
        hrefs = re.findall(r'(?:href|src)="([^"]+)"', text)
        md_links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', text)
        all_links = set(hrefs) | {u for _, u in md_links}

        for href in all_links:
            # Skip external/absolute URLs
            if href.startswith("http://") or href.startswith("https://"):
                continue
            if _is_fragment_only(href):
                if html_p.suffix == ".html" and not re.search(
                    rf'\bid=["\x27]{re.escape(href[1:])}["\x27]', text,
                ):
                    failures.append(f"BROKEN LOCAL FRAGMENT: {html_p.name} -> {href}")
                continue
            # Strip fragment for path checking; keep path part only
            path_part = href.split("#")[0]
            if not path_part or path_part == "/":
                continue
            target = (html_p.parent / path_part.lstrip("/")).resolve()
            if not target.exists():
                failures.append(
                    f"BROKEN LOCAL LINK: {html_p.name} -> {href} "
                    f"(resolved path {target} missing)"
                )
            elif target.suffix == ".html" and "#" in href:
                fragment = href.split("#", 1)[1]
                if fragment and not re.search(
                    rf'\bid=["\x27]{re.escape(fragment)}["\x27]', target.read_text(),
                ):
                    failures.append(f"BROKEN LOCAL FRAGMENT: {html_p.name} -> {href}")
    return failures


# ── 5. v11 data/gzip artifacts ─────────────────────────────────────────────

def check_v11_artifacts() -> list[str]:
    failures: list[str] = []

    # Check artifact existence
    if not _CONCURRENT_GZ.exists():
        failures.append("MISSING: .json.gz artifact (concurrent-orders.json.gz)")
    if not _RAW_GZ.exists():
        failures.append("MISSING: .log.gz artifact (raw-run.log.gz)")
    if not _MANIFEST.exists():
        failures.append("MISSING: MANIFEST.json")

    # Run verifier subprocess (concurrent check, 1-2s)
    try:
        result = subprocess.run(
            ["python3", "-B", str(SCRIPTS / "verify_evidence.py"), "--concurrent"],
            cwd=ROOT,
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            failures.append(
                f"VERIFIER FAIL (concurrent): {result.stdout[:200]} {result.stderr[:200]}"
            )
        elif "PASS" not in result.stdout:
            failures.append(
                f"VERIFIER NO PASS in output: {result.stdout[:200]}"
            )
    except Exception as e:
        failures.append(f"VERIFIER ERROR: {e}")

    return failures


# ── 6. forbidden stale current claims ───────────────────────────────────────

def check_stale_claims() -> list[str]:
    failures: list[str] = []
    for page_name in ["SUBMISSION.md", "README.md"]:
        p = ROOT / page_name
        if not p.exists():
            continue
        text = p.read_text()
        # Look for "number of N" patterns that could be stale current claims
        matches = re.findall(r'[\d,]+ \+? of [\d,]+', text)
        for m in matches:
            context_start = max(0, text.find(m) - 150)
            context_end = min(len(text), text.find(m) + 150)
            context = text[context_start:context_end]
            # Skip if clearly labelled historical/earlier runs
            if re.search(
                r"Earlier|earlier|historical|archive|26 Dec|27 Dec|28 Dec|"
                r"29 Dec|2026 earlier|prior run|previous edition",
                context,
            ):
                continue
            # In SUBMISSION.md, earlier-run numbers are explicitly historical;
            # only flag if claimed as current without historical label
            if page_name == "SUBMISSION.md":
                if not re.search(
                    r"30 Dec|30 Dec 2026|v11|v11 gate|1,423 passed|1423 passed",
                    context,
                ):
                    failures.append(f"POTENTIAL STALE CLAIM: {m} in {page_name}")
            else:
                # README.md similar conservatism
                if not re.search(
                    r"30 Dec|30 Dec 2026|v11|v11 gate|1,423 passed|1423 passed",
                    context,
                ):
                    failures.append(f"POTENTIAL STALE CLAIM: {m} in {page_name}")
    return failures


# ── 7. media sanity via ffprobe ─────────────────────────────────────────────

def check_media_sanity() -> list[str]:
    """Check media file sanity via ffprobe if available.

    Verifies ffprobe can inspect the files and codecs are h264/aac.
    Skips gracefully if ffprobe is missing or files cannot be inspected.
    Returns list of failure strings (empty if check passes/skips).
    """
    failures: list[str] = []
    film_mp4 = DOCS / "demo" / "live-fleet-0125" / "live-fleet-0125.mp4"
    launch_mp4 = SITE / "assets" / "launch-film.mp4"

    # Check that ffprobe is available
    try:
        result = subprocess.run(
            ["ffprobe", "-version"],
            capture_output=True, text=True, timeout=5,
        )
        ffprobe_available = result.returncode == 0
    except Exception:
        ffprobe_available = False

    if not ffprobe_available:
        # ffprobe not available - skip gracefully
        failures.append(
            "MEDIA SKIP: ffprobe not available; media sanity check skipped"
        )
        return failures

    # Verify each media file with ffprobe; skip gracefully on failure
    for name, path in [("live-fleet-0125.mp4", film_mp4), ("launch-film.mp4", launch_mp4)]:
        if not path.exists():
            failures.append(
                f"MEDIA SKIP: {name} - file missing"
            )
            continue
        try:
            result = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "stream=codec_type,codec_name",
                    "-of", "default=noprint_wrappers=1", str(path),
                ],
                capture_output=True, text=True, timeout=15,
            )
            if result.returncode != 0:
                failures.append(
                    f"MEDIA SKIP: {name} - ffprobe inspection failed"
                )
                continue
            # Parse simple codec output
            codecs = set()
            for line in result.stdout.strip().splitlines():
                # Format: codec_type=video codec_name=h264
                if "codec_name=" in line:
                    codecs.add(line.split("codec_name=")[1].strip())
            video_ok = "h264" in codecs
            audio_ok = "aac" in codecs
            if not video_ok:
                failures.append(
                    f"MEDIA WARN: {name} video codec is not h264"
                )
            if not audio_ok:
                failures.append(
                    f"MEDIA WARN: {name} audio codec is not aac"
                )
        except Exception:
            failures.append(
                f"MEDIA SKIP: {name} - ffprobe inspection error"
            )
    return failures


# ── main ────────────────────────────────────────────────────────────────────

def main() -> int:
    failures: list[str] = []

    failures.extend(check_required_deliverables())
    failures.extend(check_no_tracked_junk())
    failures.extend(check_no_secrets())
    failures.extend(check_local_links())
    failures.extend(check_v11_artifacts())
    failures.extend(check_stale_claims())
    failures.extend(check_media_sanity())

    all_pass = len(failures) == 0

    print("=" * 60)
    print("SUBMISSION INTEGRITY CHECKLIST")
    print("=" * 60)

    grouped = {
        "Required deliverables exist": [],
        "No tracked junk": [],
        "No secret patterns tracked": [],
        "Local link/fragment integrity": [],
        "v11 data/gzip artifacts exist": [],
        "Forbidden stale current claims": [],
        "Media sanity": [],
    }

    for f in failures:
        if f.startswith("MISSING:"):
            if "deliverable" in f.lower() or "required" in f.lower():
                grouped["Required deliverables exist"].append(f)
            elif "evidence" in f.lower() or ".gz" in f:
                grouped["v11 data/gzip artifacts exist"].append(f)
            else:
                grouped["Required deliverables exist"].append(f)
        elif f.startswith("TRACKED JUNK"):
            grouped["No tracked junk"].append(f)
        elif f.startswith("SECRET"):
            grouped["No secret patterns tracked"].append(f)
        elif f.startswith("BROKEN"):
            grouped["Local link/fragment integrity"].append(f)
        elif f.startswith("VERIFIER"):
            grouped["v11 data/gzip artifacts exist"].append(f)
        elif f.startswith("MEDIA WARN") or f.startswith("MEDIA SKIP"):
            grouped["Media sanity"].append(f)
        elif f.startswith("POTENTIAL STALE"):
            grouped["Forbidden stale current claims"].append(f)
        else:
            grouped["Required deliverables exist"].append(f)

    overall = "PASS" if all_pass else "FAIL"
    print(f"\nOVERALL: {overall}")
    print()

    for category, items in grouped.items():
        if not items:
            print(f"  ✓ {category}")
        else:
            print(f"  ✗ {category}")
            for item in items:
                print(f"    - {item}")

    print()
    print("=" * 60)
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
