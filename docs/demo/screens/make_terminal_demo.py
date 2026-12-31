#!/usr/bin/env python3
"""Generate an animated playback of the recorded v11 verifier output.

This is NOT a live terminal capture: it typesets the text of the recorded
``python3 -B scripts/verify_evidence.py --concurrent --explain`` output into
an animated GIF. The command itself is reproducible offline from the repo
root. Writes docs/demo/screens/terminal-demo.gif and the site copy at
site/assets/terminal-demo.gif.
"""

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ── Site palette ──────────────────────────────────────────────────
INK   = "#161513"    # terminal background (panel ink)
PAPER = "#F4F1EA"   # text color (warm off-white)
SIGNAL = "#A83A12"  # accent colour (point/branch/CTA)

# ── Dimensions ─────────────────────────────────────────────────────
WIDTH = 1200
HEIGHT = 680
BOTTOM_MARGIN = 80

# ── Colours ────────────────────────────────────────────────────────
bg = Image.new("RGB", (WIDTH, HEIGHT), color=(0x16, 0x15, 0x13))
fg = (0xF4, 0xF1, 0xEA)

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
try:
    font = ImageFont.truetype(FONT_PATH, 20)
    font_small = ImageFont.truetype(FONT_PATH, 14)
except Exception:
    font = ImageFont.load_default()
    font_small = font

# ── Demo content: lines of the recorded --explain output (wrapped) ─
# Design goal: 10–14s loop at 12 fps → 120–168 frames.
# We use 168 frames: 88 reveal + 80 hold, ≈ 14.0s total.

TARGET_DURATION_SEC = 14.0
FRAME_RATE = 12
TOTAL_FRAMES = round(TARGET_DURATION_SEC * FRAME_RATE)  # 168
TYPING_FRAMES = 88       # reveal phase (one line per frame)
HOLD_FRAMES = TOTAL_FRAMES - TYPING_FRAMES  # 80

ALL_LINES = [
    ("$ python3 -B scripts/verify_evidence.py --concurrent --explain", 44),
    ("", 74),
    ("PASS: concurrent workload, 3 hashed files, build 14b855de77d891b0", 104),
    ("Spaced independent (web/cache/db): 135/135/276; web missing 145/154", 134),
    ("  window acks, db missing 4", 164),
    ("Fair trials: 5/5 diverged; 921/921/1,091; 8,938/8,938/9,138;", 194),
    ("  17,151/17,151/17,296; 25,152/25,152/25,315; 33,537/33,537/33,774", 224),
    ("Recovery: 135/135/276 -> 276/276/276; 0 conflicts,", 254),
    ("  4 unrecovered window acks", 284),
    ("Fleet Cut: 41,984 pre-cut + 128/128 window acks restored;", 314),
    ("  27 busy refusals; 42,112 equal rows per tier", 344),
    ("Fresh: 64 acknowledged, 0 errors; 42,176 equal rows per tier", 374),
    ("raw-run.log: 13 progress events agree with concurrent-orders.json", 404),
    ("", 434),
    ("Animated playback of recorded v11 verifier output — not a live capture.", 464),
    ("Reproduce offline from the repository root with the command above.", 494),
]

# ── Build frames ───────────────────────────────────────────────────
# Per-frame duration in ms, same for all frames, to hit TARGET_DURATION_SEC.
per_frame_ms = int((TARGET_DURATION_SEC * 1000) / TOTAL_FRAMES)  # ≈ 83ms

frames = []

for frame_idx in range(TOTAL_FRAMES):
    canvas = bg.copy()
    draw = ImageDraw.Draw(canvas)

    # Visible lines: during the reveal phase, one more line each frame;
    # after that, show all lines held.
    if frame_idx < TYPING_FRAMES:
        visible_lines = ALL_LINES[: frame_idx + 1]
    else:
        visible_lines = ALL_LINES

    # Draw terminal panel background
    draw.rectangle([0, 0, WIDTH, HEIGHT - BOTTOM_MARGIN], fill=(0x17, 0x16, 0x14))

    # Draw status line at bottom (signal accent)
    status_y = HEIGHT - BOTTOM_MARGIN + 16
    draw.text((20, status_y - 4), " virtax  •  recorded output  •  animated playback, not live ", fill=SIGNAL, font=font_small)

    # Draw visible lines of terminal output
    for i, (text, y) in enumerate(visible_lines):
        if not text:
            continue
        draw.text((20, y), text, fill=fg, font=font)

    # Draw blinking cursor during the reveal phase (toggle every 2 frames)
    if frame_idx < TYPING_FRAMES - 1 and (frame_idx % 2) == 0:
        last_text = visible_lines[-1][0] if visible_lines else ""
        cursor_x = 20 + draw.textlength(last_text, font=font)
        cursor_y = visible_lines[-1][1] - 2
        draw.line([(cursor_x, cursor_y), (cursor_x, cursor_y + 16)], fill=fg)

    frames.append(canvas)

# ── Save as optimized GIF ──────────────────────────────────────────
here = Path(__file__).resolve().parent
output_gif = here / "terminal-demo.gif"
site_gif = here.parents[2] / "site" / "assets" / "terminal-demo.gif"

save_durations = [per_frame_ms] * TOTAL_FRAMES  # uniform duration for simplicity

frames[0].save(
    output_gif,
    save_all=True,
    append_images=frames[1:],
    duration=save_durations,
    loop=0,
    optimize=True,
    disposal=2,
)

shutil.copyfile(output_gif, site_gif)

actual_sec = (per_frame_ms * TOTAL_FRAMES) / 1000
print(f"GIF saved to {output_gif}")
print(f"Site copy: {site_gif}")
print(f"Frames: {TOTAL_FRAMES} (reveal={TYPING_FRAMES}, hold={HOLD_FRAMES})")
print(f"Target duration: {TARGET_DURATION_SEC}s, Actual: {actual_sec:.1f}s")
print(f"Dimensions: {WIDTH}x{HEIGHT}")
print(f"File size: {output_gif.stat().st_size} bytes ({output_gif.stat().st_size/1024:.1f} KB)")
