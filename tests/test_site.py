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

import virtax_flow

ROOT = pathlib.Path(__file__).resolve().parent.parent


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
    exec(compile(block_with(DOCS, "from virtax_flow.testing import control"),
                 "site/docs.html", "exec"), namespace)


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
            block_with(DOCS, '"a": ["sh", "-c", "migrate --variant a"]'),
            block_with(DOCS, "from virtax_flow.speculate import explore, race"),
        ):
            exec(compile(source, "site", "exec"), namespace)
    finally:
        client.close()


def test_the_warm_fixture_example(virtax_client, virtax_sandbox):
    namespace: dict = {}
    exec(compile(DOCS[4], "site/docs.html", "exec"), namespace)
    namespace["test_checkout"](virtax_client, virtax_sandbox)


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
