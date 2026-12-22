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

import virtax

ROOT = pathlib.Path(__file__).resolve().parent.parent


def blocks(name: str) -> list[str]:
    page = (ROOT / "site" / name).read_text()
    found = re.findall(r"<pre[^>]*><code>(.*?)</code></pre>", page, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", each)).strip() for each in found]


INDEX = blocks("index.html")
DOCS = blocks("docs.html")


def test_the_self_contained_site_examples_run():
    namespace: dict = {}
    # index 4: the fake control plane snippet
    exec(compile(INDEX[4], "site/index.html", "exec"), namespace)
    # docs 6: the tutorial as one program
    exec(compile(DOCS[6], "site/docs.html", "exec"), namespace)


def test_the_docs_fragments_run_with_the_context_the_page_implies(cluster):
    client = virtax.connect(cluster.endpoint, api_key="test")
    network = client.network.create(name="fragment-net")
    machine = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    namespace = {
        "virtax": virtax,
        "client": client,
        "machine": machine,
        "port": port,
        "plans": {"a": ["hostname"], "b": ["whoami"]},
    }
    try:
        # docs 2: the first machine; docs 3: the typed error;
        # index 1 and docs 7: the speculative snippets; docs 5: explore and race
        for source in (DOCS[2], DOCS[3], INDEX[1], DOCS[7], DOCS[5]):
            exec(compile(source, "site", "exec"), namespace)
    finally:
        client.close()


def test_the_warm_fixture_example(virtax_client, virtax_sandbox):
    namespace: dict = {}
    exec(compile(DOCS[4], "site/docs.html", "exec"), namespace)
    namespace["test_checkout"](virtax_client, virtax_sandbox)
