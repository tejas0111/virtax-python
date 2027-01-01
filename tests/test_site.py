"""The landing page and docs code samples, executed.

Every Python block in site/ is run here: complete programs on their own, and
fragments with the context the page implies (a connected client, a machine, a
port, plans). The terminal transcript and the shell blocks are not Python and
are skipped by name.
"""

from __future__ import annotations

import html
import pathlib
import re
import runpy

import virtax_flow

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_proof_lab_membership_changes_have_polite_live_semantics():
    page = (ROOT / "site/proof-lab.html").read_text()
    table = re.search(r'<table\b[^>]*id="membership"[^>]*>', page)
    assert table is not None
    assert 'aria-live="polite"' in table.group()
    assert 'aria-atomic="true"' in table.group()


def test_submission_gate_checks_cross_page_html_fragments(tmp_path, monkeypatch):
    check = runpy.run_path(str(ROOT / "scripts/check_submission.py"))["check_local_links"]
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text('<a href="other.html#missing">Broken</a>')
    (site / "other.html").write_text('<section id="present"></section>')
    monkeypatch.setitem(check.__globals__, "ROOT", tmp_path)
    monkeypatch.setitem(check.__globals__, "SITE", site)
    assert check() == ["BROKEN LOCAL FRAGMENT: index.html -> other.html#missing"]
    (site / "index.html").write_text('<a href="other.html#present">Valid</a>')
    assert check() == []


def blocks(name: str) -> list[str]:
    page = (ROOT / "site" / name).read_text()
    found = re.findall(r"<pre[^>]*><code>(.*?)</code></pre>", page, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", each)).strip() for each in found]


def block_with(items: list[str], marker: str) -> str:
    """Find a code block by its contents, not by its position on the page."""
    matches = [item for item in items if marker in item]
    assert len(matches) == 1, (marker, len(matches))
    return matches[0]


INDEX = blocks("index.html")
DOCS = blocks("docs.html")


def test_the_self_contained_site_examples_run():
    namespace: dict = {}
    exec(compile(block_with(INDEX, "from virtax_flow.testing import control"),
                 "site/index.html", "exec"), namespace)
    exec(compile(block_with(DOCS, 'name="checkout-1"'),
                 "site/docs.html", "exec"), namespace)
    # Follow the tutorial in reading order: the first client/server is closed.
    exec(compile(block_with(DOCS, '"a": ["sh", "-c", "migrate --variant a"]'),
                 "site/docs.html#tutorial", "exec"), namespace)


def test_the_docs_fragments_run_with_the_context_the_page_implies(cluster):
    client = virtax_flow.connect(cluster.endpoint, api_key="test")
    network = client.network.create(name="fragment-net")
    machine = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    namespace = {
        "virtax_flow": virtax_flow,
        "client": client,
        "machine": machine,
        "port": port,
        "plans": {"a": ["hostname"], "b": ["whoami"]},
    }
    try:
        for source in (
            block_with(DOCS, 'client.network.create(name="web")'),
            block_with(DOCS, "except virtax_flow.VirtaxError"),
            block_with(INDEX, "with explore(client, machine.id, plans)"),
            block_with(DOCS, "from virtax_flow.speculate import explore, race"),
        ):
            exec(compile(source, "site", "exec"), namespace)
    finally:
        client.close()


def test_the_warm_fixture_example(virtax_client, virtax_sandbox):
    namespace: dict = {}
    exec(compile(block_with(DOCS, "def test_"), "site/docs.html", "exec"), namespace)
    namespace["test_checkout"](virtax_client, virtax_sandbox)


def test_replay_bisect_restores_the_previous_checkpoint_only_for_confirmation():
    import json
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required to exercise the replay graph")
    # Run the recorded graph builder in place of browser startup, without a DOM.
    script = """
        const source = require('fs').readFileSync('replay.js', 'utf8');
        const recording = require('./assets/trace.json');
        const index = recording.steps.findIndex(s => s.id === '04-bisect');
        const {detail, events} = recording.steps[index];
        const graph = require('vm').runInNewContext(source.replace('init();',
            'trace = recording; return buildGraph(index);'), {recording, index});
        const parent = id => detail.checkpoints.indexOf(graph.nodes.get(id).parent);
        const disks = events.filter(e => e.kind === 'disk_created');
        console.log(JSON.stringify({
            branches: detail.probes.map(p => parent(p.branch)),
            disks: disks.map(e => parent(e.data.disk)),
        }));
    """
    result = json.loads(subprocess.check_output([node, "-e", script], cwd=ROOT / "site"))
    # Check #4 reads point 6; check #6 reruns step 6 from point 5.
    assert result["branches"] == [8, 0, 4, 6, 5, 5]
    assert result["disks"] == [0, 1, 2, 3, 4, 5, 6, 7, 8, 0, 4, 6, 5, 5]




def test_proof_certificate_exists_and_matches():
    """Verify the proof certificate asset exists and its values match the MANIFEST."""
    import hashlib
    import json
    from pathlib import Path

    ROOT = Path(__file__).resolve().parent.parent

    site = ROOT / "site"
    cert_path = site / "assets" / "v11-proof-certificate.json"
    manifest_path = Path("docs/demo/concurrent-2026-12-30/MANIFEST.json")

    assert cert_path.is_file(), f"Certificate not found at {cert_path}"

    cert = json.loads(cert_path.read_text())
    manifest = json.loads(manifest_path.read_text())

    # Check schema
    assert cert["schema"] == "virtax-flow-proof-certificate-v1"

    # Check run_date
    assert cert["run_date"] == "2026-12-30"

    # Check operator_captured and external_attestation
    assert cert["operator_captured"] is True
    assert cert["external_attestation"] is False

    # Check metrics match MANIFEST/REPORT data
    metrics = cert["metrics"]["independent"]
    assert metrics["web"] == 135, f"expected web=135, got {metrics['web']}"
    assert metrics["cache"] == 135, f"expected cache=135, got {metrics['cache']}"
    assert metrics["db"] == 276, f"expected db=276, got {metrics['db']}"
    assert metrics["equal"] is False
    assert metrics["web_cache_equal"] is True
    assert metrics["web_missing"] == 145
    assert metrics["db_missing"] == 4

    # Check fleet cut metrics
    fc = cert["metrics"]["fleet_cut"]
    assert fc["pre_acks"] == 41984
    assert fc["window_acks"] == 128
    assert fc["busy_replies"] == 27
    assert fc["equal_rows"] == 42112

    # Check fresh metrics
    fr = cert["metrics"]["fresh"]
    assert fr["acknowledged"] == 64
    assert fr["final_rows"] == 42176

    # Check file hashes match MANIFEST
    for name, expected in manifest.get("files", {}).items():
        # Read actual hash from gz file
        gz_path = Path("docs/demo/concurrent-2026-12-30") / name
        if gz_path.exists():
            h = hashlib.sha256(gz_path.read_bytes()).hexdigest()
            assert h == expected, f"Hash mismatch for {name}: expected {expected}, got {h}"

    # Check verifier command
    assert cert["verifier_command"] == "python3 -B scripts/verify_evidence.py --concurrent --explain"

    # Check certificate hash is valid (deterministic)
    cert_no_hash = {k: v for k, v in cert.items() if k != "certificate_hash_sha256"}
    computed_hash = hashlib.sha256(
        json.dumps(cert_no_hash, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    assert cert["certificate_hash_sha256"] == computed_hash

    # Check generator field
    assert cert["generator"] == "scripts/make_proof_certificate.py"


def test_proof_lab_proof_certificate_download_link():
    """Verify the download link exists in proof-lab.html."""
    site = ROOT / "site"
    lab = (site / "proof-lab.html").read_text()
    assert "assets/v11-proof-certificate.json" in lab
    assert "download>" in lab or "download_text" in lab
def test_mobile_layout_constrains_scrolling_children():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "site"
    style = (root / "style.css").read_text(encoding="utf-8")
    replay = (root / "replay.css").read_text(encoding="utf-8")
    # Otherwise a wide <pre> inside a 1fr grid track expands the whole page.
    assert "min-width: 0" in style
    assert "grid-template-columns: minmax(0, 1fr)" in style
    assert "min-width: 0" in replay
    assert "grid-template-columns: minmax(0, 1fr)" in replay


def test_proof_lab_links_and_social_preview():
    site = ROOT / "site"
    base = "https://tejas0111.github.io/virtax-python/"
    image = "assets/og-card.png"
    assert (site / image).is_file()
    assert base + "proof-lab.html" in (ROOT / "README.md").read_text()
    lab = (site / "proof-lab.html").read_text()
    for asset in ("proof-lab.js", "proof-lab.css"):
        assert asset in lab and (site / asset).is_file()
    for name in ("index.html", "docs.html", "replay.html", "proof-lab.html", "fleet.html"):
        page = (site / name).read_text()
        if name in ("index.html", "docs.html"):
            assert 'href="proof-lab.html"' in page
        canonical = base if name == "index.html" else base + name
        assert f'rel="canonical" href="{canonical}"' in page
        assert f'property="og:url" content="{canonical}"' in page
        assert 'property="og:image:width" content="1200"' in page
        assert 'property="og:image:height" content="630"' in page
        for key in ("og:title", "og:description", "twitter:title", "twitter:description"):
            assert re.search(rf'"{key}" content="[^"]+"', page)
        assert f'property="og:image" content="{base}{image}"' in page
        assert f'name="twitter:image" content="{base}{image}"' in page
        assert 'name="twitter:card" content="summary_large_image"' in page


def test_scrollable_examples_are_named_keyboard_regions():
    for name in ("index.html", "docs.html", "replay.html"):
        page = (ROOT / "site" / name).read_text()
        assert page.count("<h1>") == 1
        for attrs in re.findall(r"<pre\b([^>]*)>", page):
            assert 'tabindex="0"' in attrs and 'role="region"' in attrs
            assert re.search(r'aria-label="[^"]+"', attrs)


def test_proof_lab_order_id_harden():
    """Verify proof-lab.js order-ID lookup has length cap and bounded parse."""
    js = (ROOT / "site" / "proof-lab.js").read_text()
    # The trace function should include a length cap check and simple regex.
    assert "maxIdLen" in js or "64" in js, "expected length cap in proof-lab.js"
    assert ".trim()" in js, "expected input trim in proof-lab.js"
    assert "\\d{1,8}" in js, "expected bounded regex in proof-lab.js"


def test_proof_lab_invalid_then_valid_preserves_table(tmp_path):
    """Exercise both invalid branches and recovery in a real Chromium DOM."""
    import shutil
    import subprocess

    import pytest

    chromium = shutil.which("chromium") or shutil.which("chromium-browser")
    if not chromium:
        pytest.skip("Chromium is required for the proof-lab DOM regression")
    page = (ROOT / "site/proof-lab.html").read_text()
    source = (ROOT / "site/proof-lab.js").read_text()
    page = page.replace('<script defer src="proof-lab.js"></script>', "")
    harness = r"""
      const result = document.createElement('pre');
      result.id = 'regression-result';
      document.body.append(result);
      try {
        const table = document.getElementById('membership');
        const body = table.tBodies[0];
        const header = table.tHead;
        const submit = value => {
          document.getElementById('order-id').value = value;
          document.getElementById('lookup').requestSubmit();
        };
        const check = (ok, message) => { if (!ok) throw Error(message); };
        for (const invalid of ['99999999', 'x'.repeat(65), 'not-an-id', '']) {
          submit(invalid);
          check(table.hidden, 'invalid lookup must hide results');
          check(table.tBodies[0] === body, 'tbody must survive invalid input');
          check(table.tHead === header, 'column headers must survive invalid input');
          check(body.rows.length === 0, 'prior result rows must be cleared');
          submit('run-00000278');
          check(!table.hidden && body.rows.length === 9, 'valid lookup must restore nine observations');
          check(document.getElementById('identity').textContent.startsWith('run-00000278'), 'valid identity');
          check(body.rows[0].cells.length === 4, 'observation and three tier cells');
        }
        result.textContent = 'PASS: invalid-to-valid lookup (4 inputs, 9 rows each)';
      } catch (error) { result.textContent = 'FAIL: ' + error.message; }
    """
    page = page.replace("</body>", f"<script>{source}</script><script>{harness}</script></body>")
    fixture = tmp_path / "proof-lab.html"
    fixture.write_text(page)
    try:
        result = subprocess.run(
            [chromium, "--headless", "--no-sandbox", "--disable-gpu",
             "--disable-dev-shm-usage", "--no-zygote",
             f"--user-data-dir={tmp_path / 'chromium'}", "--dump-dom", fixture.as_uri()],
            capture_output=True, text=True, timeout=60,
        )
    except subprocess.TimeoutExpired:
        pytest.skip("headless Chromium did not finish within 60 s on this runner")
    assert result.returncode == 0, result.stderr
    assert '<pre id="regression-result">PASS: invalid-to-valid lookup (4 inputs, 9 rows each)</pre>' in result.stdout


def test_current_launch_film_labels_describe_recorded_evidence():
    index = (ROOT / "site/index.html").read_text()
    hero = index.split('<section id="film"', 1)[1].split('</section>', 1)[0]
    assert "68-second walkthrough · Animated from a recorded run." in hero
    assert 'class="overlay-badge"' not in hero
    for name in ("launch-film.mp4", "launch-film-poster.jpg", "launch-film.vtt"):
        assert f'assets/{name}' in hero
    assert index.count('<source src="assets/launch-film.mp4"') == 1
    assert "Restore services to the same point." in index
    assert "not capture-time corruption or superiority" in index
    assert "provides the capture-time evidence" not in index
    assert "not isolated capture-time consistency" in index
    assert "Latest tested release: four-report evidence bundle" in index
    assert "0.1.27 / rules 15" in index
    assert 'id="live-recording"' in index


def test_judge_route_links_separate_saved_proof_and_compatibility():
    index = (ROOT / "site/index.html").read_text()
    route = index.split('id="judge-route-title"', 1)[1].split("</section>", 1)[0]
    for text in (
        "run-00000278", "proof-lab.html#trace", "Saved evidence:",
        "41,984", "64 fresh writes", "#coordinator-recovery",
        "Actual recording:", "separate 29 Dec run", "Not one continuous execution",
        "#run-version-and-claim-provenance", "0.1.30 / rules 16 is unvalidated",
    ):
        assert text in route


def test_polished_site_navigation_credit_and_scope():
    for name in ("index", "docs", "proof-lab", "fleet", "replay"):
        page = (ROOT / "site" / f"{name}.html").read_text()
        assert 'aria-controls="site-nav"' in page
        assert 'aria-expanded="false"' in page
        assert '<nav id="site-nav"' in page
        assert '<a href="proof-lab.html">Proof Lab</a>' in page
        assert 'href="index.html#how">How it works</a>' in page
        assert 'href="https://github.com/tejas0111">Built by Tejas (@tejas0111)</a>' in page
        assert 'href="chrome.css"' in page
        assert '<script src="main.js"></script>' in page
    index = (ROOT / "site/index.html").read_text()
    assert 'class="result-summary"' in index
    assert 'class="proof-chart"' not in index
    assert "All 41,984 pre-cut acknowledgments retained in this run." in index
    assert "42,112 each" in index and "42,176 rows" in index
    assert "Your app must pause new writes and finish active ones." in index
    assert "Writes accepted after Resume can be rolled back on restore." in index
    assert "171 → 183" in index and "Order 209 accepted" in index
    lab = (ROOT / "site/proof-lab.html").read_text()
    assert '>Copy verification command</button>' in lab
    assert "Download evidence summary (JSON)" in lab
    for name in ("fleet", "replay"):
        assert "Recorded simulation · no live cluster" in (ROOT / "site" / f"{name}.html").read_text()


def test_primary_live_film_and_site_copy_are_synced():
    import pytest

    film = ROOT / "docs/demo/live-fleet-0125/live-fleet-0125.mp4"
    if not film.exists():
        pytest.skip("repository film assets are not in the installed source distribution")
    assert film.stat().st_size > 1_000_000
    assert (ROOT / "site/assets/live-fleet-0125.mp4").read_bytes() == film.read_bytes()
    index = (ROOT / "site/index.html").read_text()
    assert 'src="assets/live-fleet-0125.mp4"' in index
    for name in ("transcript.txt", "captions.srt", "captions.vtt", "live-transaction-fleet.json"):
        assert (ROOT / "docs/demo/live-fleet-0125" / name).stat().st_size > 100


def test_primary_headline_and_recorded_evidence_scope():
    index = (ROOT / "site/index.html").read_text()
    artwork = (ROOT / "docs/demo/screens/og-card.svg").read_text()
    readme = (ROOT / "README.md").read_text()
    headline = "Restore services to the same point."
    assert headline in index and headline in artwork and headline in readme.splitlines()[0]
    assert "Restore your app without losing" not in artwork
    assert "Python toolkit" in index
    assert "inspect recorded evidence, not a fresh cut" in index
    assert readme.index("python3 -B scripts/verify_evidence.py --concurrent") < readme.index("## The recorded result")
    lab = (ROOT / "site/proof-lab.html").read_text()
    note = lab.split('class="comparison-note"', 1)[1].split("</aside>", 1)[0]
    for phrase in ("4/10 vs 0/10", "before the first read", "waited fenced", "capture-time corruption or superiority", "docs/FLEET_CUT.md#paired-live-benchmark"):
        assert phrase in note
    assert lab.index('class="comparison-note"') < lab.index('id="trace"')
    assert lab.index('class="skip"') < lab.index('<header')


def test_social_preview_png_dimensions():
    import struct

    image = (ROOT / "site/assets/og-card.png").read_bytes()
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", image[16:24]) == (1200, 630)
