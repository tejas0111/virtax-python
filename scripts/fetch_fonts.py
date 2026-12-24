#!/usr/bin/env python3
"""Vendor the Latin subsets of the site's webfonts (no runtime CDN calls).

    python scripts/fetch_fonts.py
"""

from __future__ import annotations

import re
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "assets" / "fonts"
URL = (
    "https://fonts.googleapis.com/css2?"
    "family=IBM+Plex+Mono:wght@400;500;600"
    "&family=Inter:wght@400;500;600"
    "&family=Newsreader:opsz,wght@6..72,400;6..72,500"
    "&display=swap"
)
AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    css = requests.get(URL, headers={"User-Agent": AGENT}, timeout=30).text
    blocks = re.findall(r"/\* latin \*/\s*(@font-face\s*\{[^}]+\})", css)
    if not blocks:
        raise SystemExit("no latin font blocks found")
    out: list[str] = []
    for index, block in enumerate(blocks):
        family = re.search(r"font-family: '([^']+)'", block).group(1)
        weight = re.search(r"font-weight: (\d+)", block).group(1)
        source = re.search(r"url\((https://[^)]+)\)", block).group(1)
        name = f"{family.lower().replace(' ', '-')}-{weight}-{index}.woff2"
        data = requests.get(source, headers={"User-Agent": AGENT}, timeout=30).content
        (OUT / name).write_bytes(data)
        local = block.replace(source, name)
        out.append(local)
        print(f"{name}  {len(data)} bytes")
    (OUT / "fonts.css").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
