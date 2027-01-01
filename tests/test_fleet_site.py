import json
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


def test_fleet_recording():
    subprocess.run(
        [sys.executable, "scripts/record_fleet_demo.py", "--verify"], cwd=ROOT, check=True
    )
    data = json.loads((SITE / "assets/fleet-demo.json").read_text())
    assert data["tiers"] == ["web", "db", "cache"]
    independent, fleet = data["independent"], data["fleet"]
    assert independent["restored"] == [1, 2, 3]
    assert fleet["restored"] == [3, 3, 3]
    assert fleet["live"] == [4, 4, 4]
    machines = fleet["machines"]
    assert fleet["prepared"] == fleet["resumed"] == machines
    assert fleet["status"] == "consistent"
    events = fleet["events"]
    assert fleet["refused"] == sum(e["kind"] == "write-refused" for e in events) >= 1
    kinds = [e["kind"] for e in events]
    for kind in ("quiesce-ack", "capture", "ready", "resume-ack"):
        assert [e["machine"] for e in events if e["kind"] == kind] == machines
    assert kinds.index("capture") > max(i for i, k in enumerate(kinds) if k == "quiesce-ack")
    assert kinds.index("resume") > max(i for i, k in enumerate(kinds) if k == "ready")
    failure = data["failure"]
    assert failure["status"] == "prepare-failed" and not failure["points"]
    assert failure["prepared"] == machines[:1] and failure["resumed"] == machines[:2]
    rollback = data["rollback"]
    assert rollback["status"] == "capture-failed" and rollback["resumed"] == machines
    assert rollback["removed"] == list(rollback["points"].values()) != []
    for run in (independent, fleet, failure, rollback):
        assert run["cleanup_ok"]
        assert all(pid.startswith("pnt_") for pid in run["points"].values())
    for run in (independent, fleet):
        assert list(run["points"]) == machines
        assert [e["epoch"] for e in run["events"] if e["kind"] == "capture"] == run["restored"]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_fleet_page():
    html = (SITE / "fleet.html").read_text()
    page = Page()
    page.feed(html)
    for tag, attrs in page.tags:
        for key in ("src", "href", "poster"):
            url = urlsplit(attrs.get(key, ""))
            if tag != "a":
                # Allow HTTPS on link and meta tags (canonical, OG/twitter meta, stylesheets)
                if (tag == "link" and url.scheme == "https") or \
                   (tag == "meta" and url.scheme == "https"):
                    continue
                assert not url.scheme and not url.netloc
            if url.path and not url.netloc:
                assert (SITE / url.path).is_file()
    assert any(a.get("aria-live") == "polite" for _, a in page.tags)
    assert {"play", "back", "forward", "restart", "speed"} <= {
        a.get("id") for tag, a in page.tags if tag == "button"
    }
    for text in (
        "Skip to content",
        "Playback controls",
        "Step back",
        "Step forward",
        "Separate checkpoints",
        "Coordinated checkpoint",
        "Quiesce failure",
        "Capture failure",
        "Recorded simulation · no live cluster",
        "docs/FLEET_CUT.md",
        "assets/fleet-demo.json",
        "assets/fonts/fonts.css",
    ):
        assert text in html
    assert {"independent", "fleet", "failure", "rollback"} == {
        attrs["data-mode"]
        for tag, attrs in page.tags
        if tag == "button" and "data-mode" in attrs
    }


@pytest.mark.skipif(not shutil.which("node"), reason="Node unavailable")
def test_fleet_script():
    subprocess.run(["node", "--check", SITE / "fleet.js"], check=True)
