#!/usr/bin/env python3
"""Render the demo video: Pillow scenes, then ffmpeg crossfades.

    python scripts/make_video.py            # docs/demo/virtax-python.mp4
    python scripts/make_video.py --short    # the 60-second cut

Every line shown is from a real run of examples/demo.py or pytest against the
fake control plane; ids are shortened, and nothing claims a real cluster.
"""

from __future__ import annotations

import argparse
import subprocess
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
PAPER = (244, 241, 234)
INK = (22, 21, 19)
MUTED = (110, 103, 92)
RULE = (216, 210, 197)
SIGNAL = (217, 72, 28)
SAGE = (94, 111, 91)
PANEL = (22, 21, 19)
PANEL_INK = (244, 241, 234)
DIM = (140, 133, 122)

FONTS = Path("/usr/share/fonts/truetype/dejavu")
SERIF = FONTS / "DejaVuSerif.ttf"
SERIF_BOLD = FONTS / "DejaVuSerif-Bold.ttf"
MONO = FONTS / "DejaVuSansMono.ttf"
MONO_BOLD = FONTS / "DejaVuSansMono-Bold.ttf"

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo"


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (W, H), PAPER)
    return image, ImageDraw.Draw(image)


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


def caption(draw: ImageDraw.ImageDraw, text: str) -> None:
    draw.line([(140, 980), (W - 140, 980)], fill=RULE, width=1)
    draw.text((140, 1000), text, font=font(MONO, 24), fill=MUTED)


def kicker(draw: ImageDraw.ImageDraw, text: str, y: int = 150) -> None:
    draw.text((140, y), text.upper(), font=font(MONO, 22), fill=SIGNAL)


def terminal(
    draw: ImageDraw.ImageDraw,
    lines: list[tuple[str, str]],
    title: str = "examples/demo.py  ·  against the fake control plane",
) -> None:
    x0, y0, x1, y1 = 100, 130, W - 100, 900
    draw.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=PANEL)
    for index, color in enumerate([(74, 69, 62)] * 3):
        draw.ellipse([x0 + 28 + index * 24, y0 + 26, x0 + 40 + index * 24, y0 + 38], fill=color)
    draw.text((x0 + 120, y0 + 22), title, font=font(MONO, 20), fill=DIM)
    draw.line([(x0, y0 + 64), (x1, y0 + 64)], fill=(43, 40, 36), width=1)
    y = y0 + 100
    for text, style in lines:
        face = font(MONO_BOLD if style == "prompt" else MONO, 29)
        color = {
            "prompt": PANEL_INK,
            "normal": PANEL_INK,
            "dim": DIM,
            "signal": (255, 138, 96),
            "ok": (150, 190, 150),
        }[style]
        draw.text((x0 + 44, y), text, font=face, fill=color)
        y += 44


# -- scenes -----------------------------------------------------------------


def scene_title(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "virtax holiday hackathon  ·  a Python SDK", 220)
    draw.text((132, 280), "virtax-python", font=font(SERIF, 150), fill=INK)
    draw.text((140, 500), "The Python SDK for virtax.", font=font(SERIF, 56), fill=MUTED)
    y = 720
    draw.line([(140, y), (W - 140, y)], fill=INK, width=2)
    for index, label in enumerate(["boot", "deploy", "checkout", "today"]):
        x = 240 + index * 380
        draw.ellipse([x - 8, y - 8, x + 8, y + 8], fill=PAPER, outline=INK, width=2)
        draw.text((x - 24, y - 48), label, font=font(MONO, 22), fill=MUTED)
    draw.line([(620, y), (620, y + 90), (1100, y + 90)], fill=SIGNAL, width=3)
    draw.ellipse([1092, y + 82, 1108, y + 98], fill=PAPER, outline=SIGNAL, width=3)
    draw.text((1120, y + 72), "fork", font=font(MONO, 22), fill=SIGNAL)
    caption(draw, "A typed, streaming client - and a cluster for your tests.")


def scene_problem(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "the gap")
    draw.text((140, 220), "Python had", font=font(SERIF, 100), fill=INK)
    draw.text((140, 330), "no client.", font=font(SERIF, 100), fill=SIGNAL)
    rows = [
        ("vx", "a CLI: subprocess and JSON parsing"),
        ("TS + Rust", "SDKs in two other languages"),
        ("Python", "hand-written gRPC from the protos"),
    ]
    y = 560
    for left, right in rows:
        draw.text((140, y), left, font=font(MONO_BOLD, 34), fill=INK)
        draw.text((460, y), right, font=font(MONO, 34), fill=MUTED)
        draw.line([(140, y + 56), (W - 140, y + 56)], fill=RULE, width=1)
        y += 100
    draw.text(
        (140, y + 30),
        "The virtax roadmap lists a Python SDK as the next client.",
        font=font(SERIF, 40),
        fill=INK,
    )
    caption(draw, "So the entry is that client: typed, streaming, event-driven.")


TERMINAL_LINES: list[tuple[str, str]] = [
    ("$ python examples/demo.py", "prompt"),
    ("network   net_b5545f…  checkout", "normal"),
    ("boot disk dsk_29444b…  ready=True", "normal"),
    ("machine   mch_656c54…  checkout-1  running", "normal"),
    ("exec      hostname -> checkout-1", "normal"),
    ("file      /srv/index.html -> 'checkout v1'", "normal"),
    ("point     pnt_eda868…  ready=True", "normal"),
    ("          (memory, devices and disks at one instant)", "dim"),
    ("fork      mch_854299…  checkout-canary  running", "normal"),
    ("          capture -> copy boot disk -> start", "dim"),
    ("compare   original='checkout v1'  fork='checkout v2'", "normal"),
    ("port      198.51.100.0:2000 -> fork:eth0:8080", "normal"),
    ("typed     missing: no-such-machine", "signal"),
]


def terminal_scene(first: int, last: int, caption_text: str) -> Callable[[ImageDraw.ImageDraw], None]:
    def draw_scene(draw: ImageDraw.ImageDraw) -> None:
        terminal(draw, TERMINAL_LINES[:last])
        caption(draw, caption_text)

    return draw_scene


def scene_fork(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "the primitive")
    draw.text((140, 200), "A fork is four steps.", font=font(SERIF, 84), fill=INK)
    draw.text(
        (140, 300),
        "Not a magic call: each step is yours to change.",
        font=font(SERIF, 40),
        fill=MUTED,
    )
    y = 470
    draw.line([(200, y), (W - 200, y)], fill=INK, width=2)
    steps = [
        ("1", "Capture", "machine.capture(m)"),
        ("2", "Copy", "disk.copy(point.disks['boot'])"),
        ("3", "Start", "machine.create(point=p, disk=d)"),
        ("4", "Route", "port.allocate(..., to=fork)"),
    ]
    for index, (number, title, code) in enumerate(steps):
        x = 200 + index * 430
        draw.ellipse([x - 10, y - 10, x + 10, y + 10], fill=PAPER, outline=SIGNAL, width=3)
        draw.text((x - 10, y + 34), number, font=font(MONO_BOLD, 26), fill=SIGNAL)
        draw.text((x - 10, y + 80), title, font=font(SERIF, 44), fill=INK)
        lines = wrap(draw, code, font(MONO, 20), 380)
        for row, line in enumerate(lines):
            draw.text((x - 10, y + 140 + row * 30), line, font=font(MONO, 20), fill=MUTED)
    draw.text(
        (140, 790),
        "Same memory. Same processes. A machine of its own, on any worker.",
        font=font(MONO, 26),
        fill=INK,
    )
    caption(draw, "machine.fork() does all four, and returns the running fork.")


def scene_nocluster(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "the test double")
    draw.text((140, 200), "No KVM. No root.", font=font(SERIF, 84), fill=INK)
    draw.text((140, 300), "No server.", font=font(SERIF, 84), fill=SAGE)
    code = [
        "from virtax.testing import control",
        "import virtax",
        "",
        "with control() as cluster:",
        "    client = virtax.connect(cluster.endpoint)",
        "    machine = client.machine.create(",
        "        client.image.oci('busybox').id, wait=True)",
        "    print(client.machine.exec(",
        "        machine.id, ['hostname']).text)",
    ]
    draw.rounded_rectangle([140, 460, 1180, 830], radius=6, fill=PANEL)
    for index, line in enumerate(code):
        draw.text((180, 490 + index * 36), line, font=font(MONO, 24), fill=PANEL_INK)
    draw.text((1240, 470), "Real gRPC.", font=font(SERIF, 44), fill=INK)
    draw.text((1240, 530), "Real protos.", font=font(SERIF, 44), fill=INK)
    draw.text((1240, 590), "Real events.", font=font(SERIF, 44), fill=INK)
    draw.text((1240, 650), "Real errors.", font=font(SERIF, 44), fill=SIGNAL)
    caption(draw, "An in-memory control plane over a real socket: tests need no virtualization.")


def scene_tests(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "proven")
    draw.text((140, 220), "$ pytest -q", font=font(MONO_BOLD, 46), fill=INK)
    draw.text((140, 340), "all green", font=font(SERIF, 150), fill=SAGE)
    rows = [
        "unit: ids, endpoints, failures with their fields",
        "end-to-end: machines, exec, files, points, forks, ports",
        "async: the same fake, through grpc.aio",
    ]
    for index, row in enumerate(rows):
        draw.text((140, 600 + index * 70), "- " + row, font=font(MONO, 28), fill=MUTED)
    draw.text((140, 860), "ruff clean  ·  mypy clean", font=font(MONO, 26), fill=INK)
    caption(draw, "Every test runs the real client against the fake, over a real socket.")


def scene_close(draw: ImageDraw.ImageDraw) -> None:
    draw.text((132, 300), "virtax-python", font=font(SERIF, 120), fill=INK)
    draw.text((140, 480), "The Python SDK for virtax.", font=font(SERIF, 52), fill=MUTED)
    draw.line([(140, 620), (W - 140, 620)], fill=RULE, width=1)
    draw.text(
        (140, 660),
        "Apache-2.0   ·   github.com/your-org/virtax-python",
        font=font(MONO, 30),
        fill=INK,
    )
    draw.text(
        (140, 730),
        "Built for the virtax holiday hackathon. Not an official virtax release.",
        font=font(MONO, 24),
        fill=MUTED,
    )
    caption(draw, "Points, forks, streams and failures - from Python.")


def scene_warmtest(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "the test kit")
    draw.text((140, 200), "One boot.", font=font(SERIF, 84), fill=INK)
    draw.text((140, 300), "A fork per test.", font=font(SERIF, 84), fill=SIGNAL)
    draw.text(
        (140, 400),
        "The golden machine is prepared once; every test resumes from it.",
        font=font(SERIF, 38),
        fill=MUTED,
    )
    # the golden point and its branches
    y = 600
    draw.ellipse([130, y - 10, 150, y + 10], fill=PAPER, outline=INK, width=3)
    draw.text((170, y - 16), "golden (session)", font=font(MONO, 24), fill=INK)
    draw.line([(140, y), (140, y + 260)], fill=INK, width=2)
    for index in range(3):
        branch_y = y + 60 + index * 90
        draw.line([(140, branch_y), (420, branch_y)], fill=SIGNAL, width=2)
        draw.ellipse([412, branch_y - 8, 428, branch_y + 8], fill=PAPER, outline=SIGNAL, width=3)
        draw.text((450, branch_y - 16), f"test {index + 1}", font=font(MONO, 24), fill=INK)
    draw.text((140, y + 300), "…", font=font(MONO, 30), fill=MUTED)
    # the code
    draw.rounded_rectangle([900, 540, 1780, 780], radius=6, fill=PANEL)
    code = [
        "def test_checkout(virtax_sandbox):",
        "    run(virtax_sandbox, \"pytest -q\")",
        "",
        "# virtax_golden: one machine, session scope",
        "# virtax_sandbox: its fork, per test",
    ]
    for index, line in enumerate(code):
        draw.text(
            (940, 580 + index * 38),
            line,
            font=font(MONO, 22),
            fill=PANEL_INK if index < 3 else DIM,
        )
    caption(draw, "Points make a warm VM cheap enough to give every test its own.")


def scene_speculate(draw: ImageDraw.ImageDraw) -> None:
    kicker(draw, "the engine")
    draw.text((140, 190), "Three futures.", font=font(SERIF, 84), fill=INK)
    draw.text((140, 285), "One winner.", font=font(SERIF, 84), fill=SIGNAL)
    draw.text(
        (140, 390),
        "Fork the running machine, run a plan in each, keep the best.",
        font=font(SERIF, 36),
        fill=MUTED,
    )
    y = 560
    draw.ellipse([130, y - 10, 150, y + 10], fill=PAPER, outline=INK, width=3)
    draw.text((170, y - 16), "running machine", font=font(MONO, 24), fill=INK)
    draw.line([(140, y), (140, y + 250)], fill=INK, width=2)
    rows = [("a", "ok  ·  0.16 s", SAGE), ("b", "failed", SIGNAL), ("c", "ok  ·  0.30 s", MUTED)]
    for index, (label, note, color) in enumerate(rows):
        row_y = y + 60 + index * 80
        draw.line([(140, row_y), (400, row_y)], fill=color, width=2)
        draw.ellipse([392, row_y - 8, 408, row_y + 8], fill=PAPER, outline=color, width=3)
        draw.text((430, row_y - 16), f"branch {label}", font=font(MONO, 24), fill=INK)
        draw.text((640, row_y - 16), note, font=font(MONO, 24), fill=color)
    draw.text((140, y + 300), "winner: a", font=font(MONO_BOLD, 26), fill=SAGE)
    # code
    draw.rounded_rectangle([980, 520, 1790, 800], radius=6, fill=PANEL)
    code = [
        "with explore(client, vm.id, plans) as run:",
        "    winner = run.best()",
        "",
        "port.point(port.id, to=winner.branch)",
        "",
        "# branches are removed; the point stays",
    ]
    for index, line in enumerate(code):
        draw.text(
            (1020, 560 + index * 38),
            line,
            font=font(MONO, 22),
            fill=PANEL_INK if index < 4 else DIM,
        )
    caption(draw, "Same memory. Three branches. Keep the one that wins.")


SCENES: list[tuple[str, Callable[[ImageDraw.ImageDraw], None], float]] = [
    ("title", scene_title, 5.0),
    ("problem", scene_problem, 9.0),
    ("terminal-1", terminal_scene(0, 4, "Connect, make a network, a boot disk and a machine."), 7.0),
    ("terminal-2", terminal_scene(0, 7, "Run a command and write a file - no SSH server inside."), 7.0),
    ("terminal-3", terminal_scene(0, 11, "Capture a point of the running machine, fork it."), 7.0),
    ("terminal-4", terminal_scene(0, 13, "Compare both, route a public port, and read a typed error."), 7.0),
    ("warmtest", scene_warmtest, 8.0),
    ("speculate", scene_speculate, 8.0),
    ("fork", scene_fork, 10.0),
    ("nocluster", scene_nocluster, 8.0),
    ("tests", scene_tests, 6.0),
    ("close", scene_close, 5.0),
]

SHORT = {"title", "problem", "terminal-2", "terminal-3", "terminal-4", "fork", "tests", "close"}


def render(short: bool = False) -> Path:
    """Render scenes, then stream frames to ffmpeg one at a time.

    Ten 1080p inputs in one xfade graph is gigabytes of decoded frames, and it
    was killed for memory. Streaming blended frames keeps it to one frame.
    """
    OUT.mkdir(parents=True, exist_ok=True)
    scenes_dir = OUT / "scenes"
    scenes_dir.mkdir(exist_ok=True)
    chosen = [scene for scene in SCENES if not short or scene[0] in SHORT]
    rendered: list[tuple[Image.Image, float]] = []
    for index, (name, draw_scene, duration) in enumerate(chosen):
        image, draw = canvas()
        draw_scene(draw)
        image.save(scenes_dir / f"{index:02d}-{name}.png")
        rendered.append((image, duration))

    fps = 12
    fade = 0.8
    name = "virtax-python-short.mp4" if short else "virtax-python.mp4"
    target = OUT / name
    total = sum(duration for _, duration in rendered)
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-threads", "2",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        assert encoder.stdin is not None
        previous: Image.Image | None = None
        for index, (image, duration) in enumerate(rendered):
            count = round(duration * fps)
            fading = round(fade * fps) if previous is not None else 0
            for frame in range(count):
                if frame < fading and previous is not None:
                    shown = Image.blend(previous, image, (frame + 1) / fading)
                else:
                    shown = image
                encoder.stdin.write(shown.tobytes())
            previous = image
        encoder.stdin.close()
        code = encoder.wait()
    if code != 0:
        raise SystemExit(f"ffmpeg failed with {code}")
    print(f"{target}  ({total:.1f}s, {len(rendered)} scenes)")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--short", action="store_true", help="the 60-second cut")
    args = parser.parse_args()
    render(short=args.short)
