#!/usr/bin/env python3
"""Pillow renderer for the launch film (deterministic, 24 fps, 1920×1080).

A pure-Python motion renderer of the same storyboard as docs/demo/film/:
self-hosted Newsreader / IBM Plex Mono / Inter, smooth cubic easing, animated
branch races, checkpointed bisect ruler, canary route flip, and burned-in
captions. No browser or GPU required, so it is reproducible on any sandbox.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 24
ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "docs" / "demo" / "film" / "fonts"

PAPER = (244, 241, 234)
INK = (22, 21, 19)
MUTED = (110, 103, 92)
RULE = (216, 210, 197)
SIGNAL = (217, 76, 28)
SAGE = (94, 111, 91)
PANEL = (22, 21, 19)
PANEL_INK = (244, 241, 234)
DIM = (146, 138, 126)
CARD = (250, 248, 243)
PANEL_BOX = (31, 29, 26)
PANEL_RULE = (56, 52, 47)
PEACH = (255, 134, 88)
GREEN = (162, 196, 156)
CREAM = (236, 231, 220)


def serif(size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Newsreader.ttf"), size)
    f.set_variation_by_axes([weight, 48])
    return f


def mono(size: int, weight: str = "Regular") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"IBMPlexMono-{weight}.ttf"), size)


def sans(size: int, weight: int = 500) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Inter.ttf"), size)
    f.set_variation_by_axes([weight, 14])
    return f


F = {
    "kicker": mono(16, "Medium"),
    "big": serif(84),
    "h3": serif(34),
    "body": sans(21),
    "small": sans(18),
    "mono": mono(22),
    "mono16": mono(16),
    "mono14": mono(14),
    "mono12": mono(12),
    "term": mono(23),
    "caption": sans(22, 500),
}


def clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease(x: float) -> float:
    return 1.0 - (1.0 - clamp(x)) ** 3


def reveal(s: float, at: float, dur: float = 0.45) -> float:
    return ease((s - at) / dur)


def mix(a: tuple[int, int, int], b: tuple[int, int, int], p: float) -> tuple[int, int, int]:
    p = clamp(p)
    return tuple(int(round(x + (y - x) * p)) for x, y in zip(a, b))


def wrap(draw: ImageDraw.ImageDraw, text: str, face, width: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        attempt = f"{line} {word}".strip()
        if draw.textlength(attempt, font=face) <= width:
            line = attempt
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


class Frame:
    def __init__(self, bg: tuple[int, int, int]) -> None:
        self.image = Image.new("RGB", (W, H), bg)
        self.draw = ImageDraw.Draw(self.image)
        self.bg = bg

    def text(self, x: float, y: float, value: str, face, color, alpha: float = 1.0,
             rise: float = 0.0) -> None:
        if alpha <= 0.01:
            return
        self.draw.text((x, y + rise * (1 - alpha)), value,
                       font=face, fill=mix(self.bg, color, alpha))

    def rect(self, box, fill=None, outline=None, width: int = 1, alpha: float = 1.0,
             radius: int = 0) -> None:
        f = mix(self.bg, fill, alpha) if fill is not None else None
        o = mix(self.bg, outline, alpha) if outline is not None else None
        if radius:
            self.draw.rounded_rectangle(box, radius=radius, fill=f, outline=o, width=width)
        else:
            self.draw.rectangle(box, fill=f, outline=o, width=width)

    def line(self, points, fill, width: int = 1, alpha: float = 1.0) -> None:
        self.draw.line(points, fill=mix(self.bg, fill, alpha), width=width)

    def ellipse(self, box, fill=None, outline=None, width: int = 1, alpha: float = 1.0) -> None:
        f = mix(self.bg, fill, alpha) if fill is not None else None
        o = mix(self.bg, outline, alpha) if outline is not None else None
        self.draw.ellipse(box, fill=f, outline=o, width=width)


def chrome(frame: Frame, index: int, count: int, t: float, total: float, dark: bool) -> None:
    fg = PAPER if dark else INK
    muted = DIM if dark else MUTED
    frame.line([(0, 61), (W, 61)], (51, 47, 42) if dark else RULE, 1)
    # tiny point-rail brand mark
    frame.rect((96, 23, 118, 45), fill=INK if dark else PAPER, outline=fg, radius=5)
    frame.line([(101, 35), (113, 35)], fg, 2)
    frame.line([(106, 35), (106, 41), (113, 41)], SIGNAL, 2)
    frame.ellipse((104, 33, 108, 37), fill=INK if dark else PAPER, outline=fg, width=1)
    frame.ellipse((111, 39, 115, 43), fill=SIGNAL)
    frame.text(128, 24, "virtax", mono(16, "SemiBold"), fg)
    frame.text(196, 24, "-python", mono(16, "SemiBold"), SIGNAL)
    right = f"0{index + 1} / 0{count}   ·   VIRTAX HOLIDAY HACKATHON"
    w = frame.draw.textlength(right, font=F["mono12"])
    frame.text(W - 96 - w - 244, 25, right, F["mono12"], muted)
    frame.rect((W - 316, 30, W - 96, 32), fill=(70, 65, 58) if dark else RULE)
    frame.rect((W - 316, 30, W - 316 + (220 * clamp(t / total)), 32), fill=SIGNAL)


def kicker(frame: Frame, text: str, y: int = 116, alpha: float = 1.0) -> None:
    frame.text(112, y, text.upper(), F["kicker"], SIGNAL, alpha)


def foot(frame: Frame, text: str, dark: bool, alpha: float = 1.0) -> None:
    rule = (58, 54, 48) if dark else RULE
    frame.line([(112, 892), (W - 112, 892)], rule, 1, alpha)
    frame.text(112, 910, text, F["mono16"], DIM if dark else MUTED, alpha)


def big(frame: Frame, line1: str, line2: str, dark: bool, s: float) -> None:
    a = reveal(s, 0.2, 0.6)
    main = PAPER if dark else INK
    accent = PEACH if dark else SIGNAL
    frame.text(112, 154, line1, F["big"], main, a, 14)
    frame.text(112, 248, line2, F["big"], accent, a, 14)


def caption(frame: Frame, text: str, dark: bool, s: float, d: float) -> None:
    a = clamp(s / 0.25) * clamp((d - s) / 0.35)
    if a < 0.02:
        return
    face = F["caption"]
    lines = wrap(frame.draw, text, face, 1560)
    if len(lines) > 2:
        lines = lines[:2]
    box_h = 18 + len(lines) * 32
    y0 = H - 22 - box_h
    frame.rect((140, y0, W - 140, y0 + box_h), fill=INK, radius=4, alpha=a * 0.9)
    for i, line in enumerate(lines):
        w = frame.draw.textlength(line, font=face)
        frame.text((W - w) / 2, y0 + 9 + i * 32, line, face, PAPER, a)


def _load_trace() -> dict:
    return json.loads((ROOT / "site" / "assets" / "trace.json").read_text(encoding="utf-8"))


TRACE = _load_trace()


def _trace_lines(step_id: str) -> list[str]:
    return next(step["output"] for step in TRACE["steps"] if step["id"] == step_id)


def _short_ids(text: str) -> str:
    return re.sub(r"((?:mch|dsk|pnt|net|prt)_[0-9a-f]{6})[0-9a-f]+", r"\1…", text)


# Terminal lines come from the same recorded trace as the replay, with ids
# shortened for the screen. No transcript is invented for the film.
TERMINAL: list[tuple[str, str]] = [("$ python -m virtax_flow trace-run  # recorded workflow", "prompt")]
for _line in (
    _trace_lines("01-boot")
    + _trace_lines("02-explore") + _trace_lines("03-compare")
    + _trace_lines("05-canary")[:3]
):
    _styled = "signal" if _line.strip().startswith(("winner", "canary", "rollback")) else (
        "dim" if _line.startswith(" ") else ""
    )
    TERMINAL.append((_short_ids(_line), _styled))

# Exact checkpoint probe order recorded in site/assets/trace.json.
_bisect = next(step["detail"] for step in TRACE["steps"] if step["id"] == "04-bisect")
PROBES: dict[int, tuple[int, str]] = {}
PROBE_RANKS: dict[int, list[int]] = {}
for _rank, _probe in enumerate(_bisect["probes"], 1):
    PROBES.setdefault(_probe["at"], (_rank, "PASS" if _probe["ok"] else "FAIL"))
    PROBE_RANKS.setdefault(_probe["at"], []).append(_rank)
CHECKS_RUN = len(_bisect["probes"])


def scene_open(f: Frame, s: float, d: float) -> None:
    kicker(f, "speculative execution on memory points", 116, reveal(s, 0.1))
    f.rect((112, 170, 1292, 404), fill=PANEL_BOX, outline=PANEL_RULE, radius=6, alpha=reveal(s, 0.2))
    code = [
        ("with ", "kw"), ("explore", "fn"), ("(client, machine.id, plans) as run:", "txt"),
    ]
    y = 200
    for i, parts in enumerate([
        [("with ", PEACH), ("explore", GREEN), ("(client, machine.id, plans) as run:", PANEL_INK)],
        [("    winner = run.", PANEL_INK), ("best", GREEN), ("()", PANEL_INK)],
        [("    client.port.", PANEL_INK), ("point", GREEN),
         ('(port.id, to=(winner.branch.id, "eth0", 8080))', PANEL_INK)],
    ]):
        a = reveal(s, 0.3 + i * 0.55)
        x = 152
        for text, color in parts:
            f.text(x, y, text, mono(30), color, a)
            x += f.draw.textlength(text, font=mono(30))
        y += 58
    branches = [("a", 96, 1.9, "OK", GREEN), ("b", 34, 1.1, "FAILED", PEACH), ("c", 72, 1.9, "OK", GREEN)]
    for i, (label, target, speed, verdict, color) in enumerate(branches):
        at = 2.0 + i * 0.3
        a = reveal(s, at, 0.3)
        y = 456 + i * 68
        f.rect((112, y, 164, y + 42), fill=(33, 31, 28), outline=(71, 65, 57), radius=4, alpha=a)
        f.text(130, y + 6, label, mono(20), PANEL_INK, a)
        f.rect((186, y + 14, 1182, y + 28), fill=(38, 35, 31), radius=7, alpha=a)
        pct = ease((s - at) / speed) * target
        if pct > 0.5:
            f.rect((186, y + 14, 186 + 996 * pct / 100, y + 28), fill=color, radius=7, alpha=a)
        va = reveal(s, at + 1.1, 0.35)
        f.text(1200, y + 10, verdict, F["mono16"], color, va)
    f.text(112, 910, "recorded against the fake control plane · no real-cluster run claimed",
           F["mono14"], DIM, reveal(s, 3.8))


def scene_position(f: Frame, s: float, d: float) -> None:
    kicker(f, "where this entry fits")
    a = reveal(s, 0.2, 0.6)
    f.text(112, 154, "The official Python SDK exists.", F["big"], INK, a, 14)
    f.text(112, 248, "This is what runs on top of it.", F["big"], SIGNAL, a, 14)
    cards = [
        ("01 / CLIENT", "The protocol floor", [
            "37 official protos, generated stubs",
            "21 control services, sync + async",
            "Typed failures from grpc-status-details-bin",
            "Event-driven waits, streaming exec and fs",
        ]),
        ("02 / WORKFLOW LAYER", "Decisions over points", [
            "explore / race — many futures, one winner",
            "bisect — find the broken step in log₂(N) checks",
            "compare / canary — diff, promote, roll back",
            "Warm-VM pytest fixtures + hermetic fake plane",
        ]),
    ]
    for i, (num, title, items) in enumerate(cards):
        x = 112 + i * 872
        ca = reveal(s, 1.1 + i * 0.9, 0.6)
        f.rect((x, 384, x + 824, 768), fill=CARD,
               outline=SIGNAL if i else RULE, width=2 if i else 1, alpha=ca)
        if i:
            f.rect((x, 384, x + 824, 390), fill=SIGNAL, alpha=ca)
        f.text(x + 40, 416, num, F["mono14"], SIGNAL if i else MUTED, ca)
        f.text(x + 40, 452, title, F["h3"], INK, ca)
        for j, item in enumerate(items):
            f.text(x + 40, 530 + j * 50, "•  " + item, F["body"], (58, 54, 49), ca)


def scene_terminal(f: Frame, s: float, d: float) -> None:
    kicker(f, "real gRPC calls, one session")
    f.rect((112, 170, W - 112, 878), fill=PANEL_BOX, outline=PANEL_RULE, radius=8)
    for i in range(3):
        f.ellipse((138 + i * 21, 188, 149 + i * 21, 199), fill=(80, 74, 66))
    f.text(212, 186, "examples/demo.py  ·  against the fake control plane", F["mono14"], DIM)
    f.line([(112, 224), (W - 112, 224)], PANEL_RULE, 1)
    step = (d - 1.6) / len(TERMINAL)
    for i, (text, style) in enumerate(TERMINAL):
        at = 0.5 + i * step
        a = reveal(s, at, 0.3)
        y = 254 + i * 42
        if at <= s < at + step:
            f.rect((130, y - 4, W - 130, y + 38), fill=(44, 41, 36))
        color = {"prompt": PANEL_INK, "signal": PEACH, "ok": GREEN, "dim": DIM, "": PANEL_INK}[style]
        f.text(150, y, text, F["term"], color, a)
    foot(f, "Every line is from an actual run. Ids shortened. No SSH server inside the guest.", True)


def scene_fork(f: Frame, s: float, d: float) -> None:
    kicker(f, "the virtax primitive")
    big(f, "A fork is four steps", "you can change.", False, s)
    steps = [
        ("1", "Capture", "machine.capture(m)", "Running memory, devices, disks — at one instant."),
        ("2", "Copy", "disk.copy(point.disks['boot'])", "Copy-on-write: no full disk clone up front."),
        ("3", "Start", "machine.create(point=p, point_disk=d)", "New machine resumes with processes intact."),
        ("4", "Route", "port.point(p, to=(fork, 'eth0', 8080))", "Send live traffic to the fork, or back."),
    ]
    for i, (num, title, code, note) in enumerate(steps):
        x = 112 + i * 430
        a = reveal(s, 0.9 + i * 1.0, 0.6)
        f.rect((x, 470, x + 400, 474), fill=SIGNAL if i == 3 else INK, alpha=a)
        f.text(x, 492, num, F["mono16"], SIGNAL, a)
        f.text(x, 532, title, serif(40), INK, a)
        for row, line in enumerate(wrap(f.draw, code, F["mono16"], 390)):
            f.text(x, 600 + row * 26, line, F["mono16"], SIGNAL, a)
        for row, line in enumerate(wrap(f.draw, note, F["small"], 390)):
            f.text(x, 676 + row * 28, line, F["small"], MUTED, a)
    foot(f, "machine.fork() does all four and returns the running fork.", False)


def scene_speculate(f: Frame, s: float, d: float) -> None:
    kicker(f, "virtax_flow.speculate")
    big(f, "One running machine.", "Three futures. One winner.", False, s)
    oa = reveal(s, 0.8, 0.6)
    f.ellipse((190, 400, 340, 550), fill=CREAM, outline=INK, width=2, alpha=oa)
    f.ellipse((240, 450, 290, 500), fill=SIGNAL, alpha=oa)
    f.text(190, 572, "running machine", F["mono22"] if "mono22" in F else mono(22), INK, oa)
    f.text(190, 606, "one memory point", F["mono16"], MUTED, oa)
    branches = [("a", 100, 2.5, "ok", SAGE, False),
                ("b", 42, 1.2, "failed", SIGNAL, True),
                ("c", 78, 2.5, "ok", SAGE, False)]
    for i, (label, target, speed, verdict, color, strike) in enumerate(branches):
        at = 1.6 + i * 0.25
        a = reveal(s, at, 0.35)
        y = 434 + i * 90
        f.text(430, y - 2, f"plan {label}", mono(18), INK, a)
        f.rect((550, y, 1260, y + 20), fill=(230, 224, 212), radius=10, alpha=a)
        pct = ease((s - at) / speed) * target
        if pct > 0.4:
            f.rect((550, y, 550 + 710 * pct / 100, y + 20), fill=color, radius=10, alpha=a)
        va = reveal(s, at + 1.3, 0.3)
        f.text(1280, y - 2, verdict, F["mono16"], color, va)
        if strike and va > 0.4:
            w = f.draw.textlength(f"plan {label}", font=mono(18))
            f.line([(430, y + 10), (430 + w, y + 10)], SIGNAL, 2, va)
    wa = reveal(s, 5.0, 0.6)
    f.line([(1380, 410), (1380, 620)], SIGNAL, 2, wa)
    f.text(1410, 412, "RUN.BEST()", F["mono14"], SIGNAL, wa)
    f.rect((1410, 452, 1780, 514), fill=INK, alpha=wa)
    f.text(1440, 470, "plan a → public port", F["mono18"] if "mono18" in F else mono(18), PAPER, wa)
    f.text(1410, 536, "losers + point cleaned up", F["mono14"], MUTED, wa)
    foot(f, "Copy-on-write disks, not three cold boots.", False)


def scene_bisect(f: Frame, s: float, d: float) -> None:
    kicker(f, "virtax_flow.bisect · checkpointed delta debugging")
    big(f, "Find the broken step", "without replaying the prefix.", True, s)
    for i in range(9):
        x = 112 + i * 193
        a = reveal(s, 0.7 + i * 0.22, 0.3)
        f.rect((x, 378, x + 180, 390), fill=SIGNAL if i == 6 else (53, 49, 44), radius=3, alpha=a)
        f.text(x + 4, 406, "start" if i == 0 else f"step {i}", F["mono12"],
               PEACH if i == 6 else DIM, a)
    for i in range(9):
        x = 112 + i * 193
        p = PROBES.get(i)
        a = reveal(s, 3.0 + (p[0] * 1.05 if p else 0), 0.35)
        fill = (43, 29, 25) if p and p[1] == "FAIL" else (31, 29, 26)
        f.rect((x, 448, x + 180, 548), fill=fill,
               outline=SIGNAL if i == 6 else (58, 54, 48), width=2 if i == 6 else 1, alpha=a)
        f.rect((x, 448, x + 180, 452), fill=SIGNAL if p and p[1] == "FAIL" else
               (SAGE if p else (58, 54, 48)), alpha=a)
        ranks = ",".join(f"#{r}" for r in PROBE_RANKS.get(i, [])) or "·"
        f.text(x + 60, 462, ranks, F["mono12"], PEACH, a)
        f.text(x + 82, 486, str(i), mono(22), PAPER, a)
        if p:
            f.text(x + 68, 520, p[1], F["mono12"], PEACH if p[1] == "FAIL" else GREEN, a)
    stats = [("8", "steps executed once", PAPER), (str(CHECKS_RUN), "health checks (incl. confirmation)", PAPER),
             ("36", "steps if replayed from cold", PAPER)]
    for i, (num, label, color) in enumerate(stats):
        x = 112 + i * 430
        a = reveal(s, 3.4 + i * 0.55)
        f.line([(x, 600), (x + 396, 600)], (58, 54, 48), 1, a)
        f.text(x, 616, num, serif(60), color, a)
        f.text(x, 692, label, F["mono14"], DIM, a)
    x = 112 + 3 * 430
    a = reveal(s, 3.4 + 3 * 0.55)
    f.line([(x, 600), (x + 690, 600)], SIGNAL, 1, a)
    f.text(x, 616, "6", serif(60), PEACH, a)
    f.text(x, 692, "first bad step", F["mono14"], DIM, a)
    f.text(x + 120, 622, "migrate 6 bad", F["mono16"], PAPER, a)
    foot(f, "Recorded run: python -m virtax_flow bisect examples/bisect-scenario.json", True)


def scene_canary(f: Frame, s: float, d: float) -> None:
    kicker(f, "compare + canary")
    big(f, "Diff the states.", "Route, probe, roll back.", False, s)
    f.rect((112, 420, 930, 838), fill=CARD, outline=RULE, radius=4, alpha=reveal(s, 0.7))
    f.text(148, 450, "virtax_flow.compare(left, right)", F["mono14"], MUTED, reveal(s, 0.8))
    diff = [
        ("/etc/app.conf", None),
        ("- migration=5 status=ok", (247, 227, 220)),
        ("+ migration=6 status=BAD", (228, 236, 226)),
        ("/etc/migrate/step-6", None),
        ("+ BAD", (228, 236, 226)),
    ]
    for i, (line, bg) in enumerate(diff):
        a = reveal(s, 0.9 + i * 0.55, 0.35)
        y = 502 + i * 58
        if bg:
            f.rect((148, y - 6, 894, y + 38), fill=bg, radius=3, alpha=a)
        color = (155, 53, 16) if line.startswith("-") else ((63, 91, 61) if line.startswith("+") else INK)
        f.text(166, y, line, mono(20), color, a)
    f.rect((990, 420, W - 112, 838), fill=CARD, outline=RULE, radius=4, alpha=reveal(s, 1.6))
    f.text(1026, 450, "Port/Point", F["mono14"], MUTED, reveal(s, 1.7))
    route_to_fork = 4.4 <= s < 6.2
    for i, (label, live) in enumerate([("prod", not route_to_fork and s > 2.8),
                                       ("canary fork", route_to_fork)]):
        a = reveal(s, 2.4 + i * 1.0)
        y = 520 + i * 120
        f.rect((1026, y, 1210, y + 54), outline=INK, alpha=a)
        f.text(1050, y + 14, label, F["mono16"], INK, a)
        f.line([(1230, y + 27), (1440, y + 27)], RULE, 2, a)
        f.text(1410, y, "→", mono(24), SIGNAL, a)
        f.rect((1460, y, 1760, y + 54), fill=SIGNAL if live else CARD,
               outline=SIGNAL, alpha=a if live else a * 0.45)
        f.text(1484, y + 14, "198.51.100.0:2000", F["mono16"], PAPER if live else SIGNAL, a)
    f.text(1026, 764, "probe 200 → route to fork   ·   probe 500 → flip back to prod",
           F["mono14"], MUTED, reveal(s, 4.0))


def scene_tests(f: Frame, s: float, d: float) -> None:
    kicker(f, "the pytest kit")
    big(f, "One boot.", "A warm fork per test.", True, s)
    ga = reveal(s, 1.0, 0.5)
    f.rect((140, 440, 560, 570), outline=SAGE, width=2, alpha=ga)
    f.text(210, 478, "virtax_golden", mono(24), PAPER, ga)
    f.text(210, 518, "session scope", F["mono14"], DIM, ga)
    names = ["test_checkout", "test_migrate", "test_rollback", "test_port"]
    for i, name in enumerate(names):
        a = reveal(s, 1.8 + i * 0.45, 0.4)
        x = 720 + (i % 2) * 500
        y = 430 + (i // 2) * 110
        f.rect((x, y, x + 460, y + 86), fill=PANEL_BOX, outline=(71, 65, 57), alpha=a)
        f.text(x + 26, y + 24, "↳ " + name, mono(19), PAPER, a)
    sa = reveal(s, 4.0, 0.5)
    f.rect((112, 690, 1320, 750), fill=PANEL_BOX, outline=PANEL_RULE, alpha=sa)
    f.text(140, 708, "$ pytest -q   →   352 passed, 2 skipped", mono(21), GREEN, sa)
    f.text(112, 782, "virtax's published medians: capture 0.118 s · disk copy 0.052 s · start from point 0.087 s · cold boot 0.685 s",
           F["mono14"], DIM, sa)
    f.text(112, 812, "(sponsor's measurements on their hardware, not ours)", F["mono14"], MUTED, sa)


def scene_oracle(f: Frame, s: float, d: float) -> None:
    kicker(f, "independent verification")
    big(f, "Not self-certifying.", "Checked against the official SDK.", False, s)
    boxes = ["this SDK", "real gRPC socket", "same fake", "official virtax 0.1.19"]
    x = 112
    for i, label in enumerate(boxes):
        a = reveal(s, 0.9 + i * 0.35, 0.4)
        w = int(f.draw.textlength(label, font=mono(19))) + 52
        f.rect((x, 432, x + w, 506), fill=CARD, outline=INK, alpha=a)
        f.text(x + 26, 454, label, mono(19), INK, a)
        x += w
        if i < 3:
            mid_y = 469
            start, end = x + 18, x + 58
            if i < 2:
                f.line([(start, mid_y), (end, mid_y)], SIGNAL, 2, a)
                f.line([(end - 10, mid_y - 7), (end, mid_y), (end - 10, mid_y + 7)], SIGNAL, 2, a)
            else:
                f.line([(end, mid_y), (start, mid_y)], SIGNAL, 2, a)
                f.line([(start + 10, mid_y - 7), (start, mid_y), (start + 10, mid_y + 7)], SIGNAL, 2, a)
            x = end + 12
    a = reveal(s, 3.0, 0.6)
    f.line([(112, 570), (W - 112, 570)], RULE, 1, a)
    f.text(112, 610, "17 / 17", serif(116), SIGNAL, a)
    f.text(520, 626, "semantic checks agree", serif(38), INK, a)
    f.text(520, 690, "Caught a real wire defect: initial metadata on bidi streams.", F["body"], MUTED, a)
    f.text(520, 726, "Fixed in both paths.", F["body"], MUTED, a)
    foot(f, f"Also: python -m virtax_flow conformance (13 checks, --json) · interactive replay of {TRACE['counts']['events']} real events",
         False, reveal(s, 4.6))


def scene_close(f: Frame, s: float, d: float) -> None:
    kicker(f, "honest limits · one command to prove it on hardware")
    big(f, "No /dev/kvm here.", "No real-cluster run claimed.", True, s)
    a = reveal(s, 1.6, 0.5)
    f.rect((112, 432, 1292, 510), fill=PANEL_BOX, outline=PANEL_RULE, alpha=a)
    f.text(146, 454, "$ python -m virtax_flow conformance --json report.json", mono(22), GREEN, a)
    for i, (label, value) in enumerate([
        ("REPOSITORY", "github.com/tejas0111/virtax-python"),
        ("INTERACTIVE REPLAY", "tejas0111.github.io/virtax-python/replay.html"),
    ]):
        ba = reveal(s, 2.8 + i * 0.6, 0.5)
        x = 112 + i * 840
        f.line([(x, 576), (x + 780, 576)], (58, 54, 48), 1, ba)
        f.text(x, 600, label, F["mono14"], SIGNAL, ba)
        f.text(x, 636, value, mono(19), PAPER, ba)
    f.text(112, 910, "Apache-2.0 · built for the virtax holiday hackathon · not an official virtax release",
           F["mono14"], DIM, reveal(s, 3.8))


SCENE_FNS: dict[str, Callable[[Frame, float, float], None]] = {
    "open": scene_open,
    "position": scene_position,
    "terminal": scene_terminal,
    "fork": scene_fork,
    "speculate": scene_speculate,
    "bisect": scene_bisect,
    "canary": scene_canary,
    "tests": scene_tests,
    "oracle": scene_oracle,
    "close": scene_close,
}
DARK = {"open", "terminal", "bisect", "tests", "close"}
FADE = 0.45


def render_frame(t: float, timings: list[dict]) -> Image.Image:
    starts = []
    acc = 0.0
    for item in timings:
        starts.append(acc)
        acc += item["duration"]
    total = acc
    index = 0
    for i, start in enumerate(starts):
        if t >= start:
            index = i
    s = t - starts[index]
    d = timings[index]["duration"]
    scene_id = timings[index]["id"]
    dark = scene_id in DARK
    frame = Frame(PANEL if dark else PAPER)
    SCENE_FNS[scene_id](frame, s, d)
    chrome(frame, index, len(timings), t, total, dark)
    caption(frame, timings[index]["text"], dark, s, d)
    # Crossfade with the outgoing scene in the first FADE seconds.
    if index > 0 and s < FADE:
        prev_id = timings[index - 1]["id"]
        prev_dark = prev_id in DARK
        prev = Frame(PANEL if prev_dark else PAPER)
        SCENE_FNS[prev_id](prev, timings[index - 1]["duration"], timings[index - 1]["duration"])
        chrome(prev, index - 1, len(timings), starts[index], total, prev_dark)
        blend = ease(s / FADE)
        return Image.blend(prev.image, frame.image, blend)
    return frame.image


def render_pillow(timings: list[dict], output: Path, cover: Path | None = None) -> None:
    import subprocess

    total = sum(item["duration"] for item in timings)
    count = round(total * FPS)
    starts = starts_of(timings)
    cover_at = starts[5] + 6.2 if len(starts) > 5 else -1
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-threads", "3",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        assert encoder.stdin is not None
        for frame in range(count):
            t = frame / FPS
            image = render_frame(t, timings)
            if cover is not None and abs(t - cover_at) < 0.5 / FPS:
                image.save(cover, quality=94)
            encoder.stdin.write(image.tobytes())
            if frame and frame % 240 == 0:
                print(f"  frames {frame}/{count} ({t:.1f}s / {total:.1f}s)", flush=True)
        encoder.stdin.close()
        code = encoder.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed with {code}")
    print(f"silent -> {output}  ({total:.1f}s, {W}×{H}, {FPS} fps)")


def starts_of(timings: list[dict]) -> list[float]:
    out, acc = [], 0.0
    for item in timings:
        out.append(acc)
        acc += item["duration"]
    return out
