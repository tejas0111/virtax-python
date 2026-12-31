#!/usr/bin/env python3
"""Generator for the v11 proof infographic (SVG + PNG).

Produces site/assets/v11-proof-chart.svg and renders
docs/demo/screens/v11-proof-chart.png with headless Chromium (720x1020).

Exact values come from the recorded 30 Dec 2026 concurrent SQLite v11 run
(docs/demo/concurrent-2026-12-30/REPORT.md and the proof certificate):

  Spaced independent (web/cache/db): 135 / 135 / 276
  Repair:                            276 / 276 / 276 (+141 each, 0 conflicts, 4/154 unrecovered)
  Immediate trials (web/cache vs db): 921/1,091; 8,938/9,138; 17,151/17,296;
                                      25,152/25,315; 33,537/33,774
  Fleet Cut:                         41,984 pre-cut + 128 window -> 42,112 equal per tier (27 busy)
  Fresh writes:                      +64 -> 42,176 equal per tier

Layout: horizontal grouped bars with explicit axes, units, value labels and
row gaps, readable 10.5-24 px type, site palette (#f4f1ea paper, #151412 ink,
#566653 sage, #a83a12 signal), citation and disclaimer.
"""

import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[3]
OUT_SVG = BASE / "site" / "assets" / "v11-proof-chart.svg"
OUT_PNG = BASE / "docs" / "demo" / "screens" / "v11-proof-chart.png"

# Site palette (site/style.css)
PAPER = "#f4f1ea"
INK = "#151412"
MUTED = "#5f584d"
RULE = "#d6cfbf"
SAGE = "#566653"
SIGNAL = "#a83a12"

WIDTH, HEIGHT = 720, 1044
LEFT, RIGHT = 36, 684  # content column

SERIF = '"Newsreader", "Iowan Old Style", Georgia, "DejaVu Serif", serif'
MONO = '"IBM Plex Mono", ui-monospace, "DejaVu Sans Mono", monospace'

TRIALS = [
    ("Trial 1", 921, 1091),
    ("Trial 2", 8938, 9138),
    ("Trial 3", 17151, 17296),
    ("Trial 4", 25152, 25315),
    ("Trial 5", 33537, 33774),
]


def num(n: int) -> str:
    return f"{n:,}"


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, value, *, size=12, fill=INK, weight=400, anchor="start", family=MONO):
    return (
        f'  <text x="{x}" y="{y}" font-family=\'{family}\' font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def rect(x, y, w, h, fill, *, rx=2):
    return f'  <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{rx}" fill="{fill}"/>'


def line(x1, y1, x2, y2, stroke=RULE, width=1):
    return f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"/>'


def svg() -> str:
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="chart-title chart-desc">',
        '  <title id="chart-title">v11 proof — concurrent SQLite restores (30 Dec 2026)</title>',
        '  <desc id="chart-desc">Spaced independent checkpoints restored 135/135/276 rows. '
        'Db-log repair reached 276/276/276. All five immediate trials diverged: 921 vs 1,091; '
        '8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774. Fleet Cut restored '
        '42,112 equal rows per tier; fresh writes reached 42,176.</desc>',
        f'  <rect width="{WIDTH}" height="{HEIGHT}" fill="{PAPER}"/>',
    ]

    # ── Header ────────────────────────────────────────────────────────────
    out.append(text(LEFT, 40, "v11 proof — concurrent SQLite restores", size=24, family=SERIF))
    out.append(text(LEFT, 62, "Recorded 30 Dec 2026 · 8 concurrent clients · 3 SQLite WAL tiers · virtax 0.1.25",
                    size=11.5, fill=MUTED))
    out.append(line(LEFT, 76, RIGHT, 76))

    # ── Section 1: immediate trials (horizontal grouped bars) ────────────
    out.append(text(LEFT, 106, "Independent checkpoints diverged in all 5 immediate trials",
                    size=19, family=SERIF))
    out.append(text(LEFT, 124, "Rows restored per file · linear scale 0–33,774", size=11, fill=MUTED))

    # Legend
    out.append(rect(534, 113, 11, 11, SAGE))
    out.append(text(551, 123, "web / cache", size=11.5, fill=MUTED))
    out.append(rect(640, 113, 11, 11, SIGNAL))
    out.append(text(657, 123, "db", size=11.5, fill=MUTED))

    # Column headers
    out.append(text(LEFT, 140, "TRIAL", size=10, fill=MUTED, weight=600))
    out.append(text(444, 140, "ROWS RESTORED", size=10, fill=MUTED, weight=600))
    out.append(text(RIGHT, 140, "GAP", size=10, fill=MUTED, weight=600, anchor="end"))

    px0, px1 = 100, 436
    plot_w = px1 - px0
    max_val = max(db for _, _, db in TRIALS)
    scale = plot_w / max_val
    group_top, pitch, bar_h = 150, 48, 18
    for tick in (0, 10000, 20000, 30000):
        x = px0 + tick * scale
        out.append(line(x, 146, x, group_top + len(TRIALS) * pitch - 10, stroke=RULE, width=0.7))

    for i, (name, web, db) in enumerate(TRIALS):
        top = group_top + i * pitch
        out.append(text(LEFT, top + 14, name, size=12.5, weight=600))
        out.append(rect(px0, top, web * scale, bar_h, SAGE))
        out.append(rect(px0, top + bar_h + 4, db * scale, bar_h, SIGNAL))
        out.append(text(444, top + 14, f"{num(web)} / {num(db)}", size=12.5))
        out.append(text(RIGHT, top + 14, f"{num(db - web)} rows", size=12.5, fill=SIGNAL, weight=600, anchor="end"))

    axis_y = group_top + len(TRIALS) * pitch - 6
    out.append(line(px0, axis_y, px1, axis_y, stroke=INK, width=1.2))
    for tick in (0, 10000, 20000, 30000):
        x = px0 + tick * scale
        out.append(line(x, axis_y, x, axis_y + 5, stroke=INK, width=1))
        out.append(text(x, axis_y + 18, num(tick), size=11, fill=MUTED, anchor="middle"))
    out.append(text(px0, axis_y + 35, "rows restored (linear scale)", size=11, fill=MUTED))
    out.append(text(RIGHT, axis_y + 35, "top bar = web/cache · bottom bar = db", size=10.5, fill=MUTED, anchor="end"))

    # ── Section 2: spaced checkpoints and repair (zoomed bars) ────────────
    sec2 = axis_y + 64
    out.append(line(LEFT, sec2 - 20, RIGHT, sec2 - 20))
    out.append(text(LEFT, sec2, "Spaced checkpoints, then db-log repair", size=19, family=SERIF))
    out.append(text(LEFT, sec2 + 18, "Rows restored per tier · zoomed linear scale 0–300", size=11, fill=MUTED))

    zx0, zscale = 168, 0.82  # 300 rows -> 246 px
    tiers = ("web", "cache", "db")
    stages = [
        ("Spaced", "independent", (135, 135, 276),
         ["web missing 145/154 window acks", "db missing 4"]),
        ("After db-log", "repair", (276, 276, 276),
         ["web/cache +141 rows each, 0 conflicts", "4 of 154 window acks unrecovered", "Equal rows, 4 orders stay lost"]),
    ]
    stage_top, stage_pitch = sec2 + 32, 84
    for s_idx, (l1, l2, values, notes) in enumerate(stages):
        top = stage_top + s_idx * stage_pitch
        out.append(text(LEFT, top + 18, l1, size=12, weight=600))
        out.append(text(LEFT, top + 34, l2, size=11.5, fill=MUTED))
        for t_idx, (tier, value) in enumerate(zip(tiers, values)):
            by = top + t_idx * 19
            color = SIGNAL if tier == "db" else SAGE
            out.append(text(zx0 - 8, by + 12, tier, size=10.5, fill=MUTED, anchor="end"))
            out.append(rect(zx0, by, value * zscale, 15, color))
            out.append(text(zx0 + value * zscale + 8, by + 12, num(value), size=12, weight=600))
        for n_idx, note in enumerate(notes):
            color = SIGNAL if (s_idx == 1 and n_idx == 2) else MUTED
            weight = 600 if (s_idx == 1 and n_idx == 2) else 400
            out.append(text(436, top + 13 + n_idx * 17, note, size=10.5, fill=color, weight=weight))

    zaxis_y = stage_top + len(stages) * stage_pitch - 14
    out.append(line(zx0, zaxis_y, zx0 + 300 * zscale, zaxis_y, stroke=INK, width=1.2))
    for tick in (0, 100, 200, 300):
        x = zx0 + tick * zscale
        out.append(line(x, zaxis_y, x, zaxis_y + 5, stroke=INK, width=1))
        out.append(text(x, zaxis_y + 18, num(tick), size=11, fill=MUTED, anchor="middle"))
    out.append(text(zx0, zaxis_y + 35, "rows restored (0–300 zoom)", size=11, fill=MUTED))

    # ── Section 3: Fleet Cut + fresh writes ───────────────────────────────
    sec3 = zaxis_y + 64
    out.append(line(LEFT, sec3 - 20, RIGHT, sec3 - 20))
    out.append(text(LEFT, sec3, "Fleet Cut coordinated the cut; fresh servers kept all three tiers equal",
                    size=18.5, family=SERIF))
    out.append(text(LEFT, sec3 + 18, "Rows per tier · linear scale 0–45,000 · one bar = web, cache and db all equal",
                    size=11, fill=MUTED))

    fx0, fplot_w = 168, 320  # 0..45,000
    fscale = fplot_w / 45000
    fleet_rows = [
        ("Fleet Cut", 42112, "41,984 pre-cut + 128/128 window acks restored; 27 busy refusals.", SIGNAL),
        ("Fresh +64", 42176, "Fresh servers accepted 64 orders over the restored network; 0 errors.", SAGE),
    ]
    f_top = sec3 + 36
    for idx, (label, value, note, color) in enumerate(fleet_rows):
        top = f_top + idx * 66
        out.append(text(LEFT, top + 14, label, size=12, weight=600))
        out.append(rect(fx0, top, value * fscale, 18, color))
        out.append(text(fx0 + value * fscale + 10, top + 14,
                        f"{num(value)} / {num(value)} / {num(value)}", size=12, weight=600))
        out.append(text(fx0, top + 36, note, size=10.5, fill=MUTED))

    faxis_y = f_top + len(fleet_rows) * 66 + 6
    out.append(line(fx0, faxis_y, fx0 + fplot_w, faxis_y, stroke=INK, width=1.2))
    for tick in (0, 15000, 30000, 45000):
        x = fx0 + tick * fscale
        out.append(line(x, faxis_y, x, faxis_y + 5, stroke=INK, width=1))
        out.append(text(x, faxis_y + 18, num(tick), size=11, fill=MUTED, anchor="middle"))
    out.append(text(fx0, faxis_y + 35, "rows per tier (linear scale)", size=11, fill=MUTED))

    # ── Citation / disclaimer ────────────────────────────────────────────
    foot = faxis_y + 64
    out.append(line(LEFT, foot - 20, RIGHT, foot - 20))
    out.append(text(LEFT, foot, "Source: recorded v11 run · 30 Dec 2026 · virtax 0.1.25, rules 13, build 14b855de77d891b0", size=10.5, fill=MUTED))
    out.append(text(LEFT, foot + 17, "Operator-captured · not external attestation · visualization of recorded evidence, not live telemetry.", size=10.5, fill=MUTED))
    out.append(text(LEFT, foot + 34, "Verify offline: python3 -B scripts/verify_evidence.py --concurrent --explain", size=10.5, fill=INK))

    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    OUT_SVG.write_text(svg())
    print(f"SVG written to {OUT_SVG}")

    if OUT_PNG.exists():
        OUT_PNG.unlink()
    chrome = ["chromium", "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
              f"--screenshot={OUT_PNG}", f"--window-size={WIDTH},{HEIGHT}", OUT_SVG.as_uri()]
    result = subprocess.run(chrome, capture_output=True, text=True, timeout=60)
    if result.returncode != 0 or not OUT_PNG.is_file():
        print(f"Chromium render failed (exit {result.returncode}): {result.stderr[:400]}", file=sys.stderr)
        return 1
    print(f"PNG written to {OUT_PNG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
