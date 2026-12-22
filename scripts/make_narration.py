#!/usr/bin/env python3
"""Narrate the demo video: one text-to-speech clip per scene, mixed in sync.

    python scripts/make_video.py          # the silent video first
    python scripts/make_narration.py      # then the voiceover

The narration is keyed by scene name, so the timings come from SCENES in
make_video.py: change a scene and the voice follows it. The voice is
synthetic (gTTS); the claims are the video's own, checked by the suite.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))

from make_video import SCENES, SHORT  # noqa: E402

VOICE = ROOT / "docs" / "demo" / "voice"

NARRATION: dict[str, str] = {
    "title": "virtax python: the Python SDK for virtax.",
    "problem": "Python had no client for the control API. Only a CLI, and SDKs in two other languages.",
    "terminal-1": "So here is one. Connect, make a network, a boot disk, and a machine.",
    "terminal-2": "Run a command and write a file inside it, with no SSH server.",
    "terminal-3": "Capture a point of the running machine, memory included, and fork it.",
    "terminal-4": "Compare the two, route a public port, and read a typed error.",
    "warmtest": "The warm VM test kit: one golden machine, a fork for every test.",
    "speculate": "Speculative execution: run the same state three ways, and keep the winner.",
    "fork": "A fork is four steps you own. Capture, copy, start, route.",
    "nocluster": "No KVM, no root, no server. The package carries a control plane for tests.",
    "tests": "The whole suite runs hermetically, against the real protos.",
    "close": "virtax python. Apache two point oh.",
}


def narrate(scenes, video: Path, silent: Path, output: Path) -> None:
    from gtts import gTTS

    if not video.exists():
        raise SystemExit(f"render {video.name} first: python scripts/make_video.py")
    VOICE.mkdir(parents=True, exist_ok=True)

    starts: dict[str, float] = {}
    at = 0.0
    for name, _draw, duration in scenes:
        starts[name] = at
        at += duration

    clips: list[tuple[Path, float, float]] = []
    for name, text in NARRATION.items():
        if name not in starts:
            continue
        target = VOICE / f"{name}.mp3"
        if not target.exists():
            gTTS(text).save(str(target))
        length = float(
            subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(target)],
                capture_output=True, text=True, check=True,
            ).stdout
        )
        start = starts[name]
        scene = next(d for n, _d, d in scenes if n == name)
        if length > scene + 1.5:
            print(f"warning: {name} speaks for {length:.1f}s in a {scene:.0f}s scene")
        clips.append((target, start, length))

    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    for index, (target, start, _length) in enumerate(clips):
        inputs += ["-i", str(target)]
        delay = int(start * 1000)
        filters.append(f"[{index}:a]adelay={delay}|{delay}[a{index}]")
        labels.append(f"[a{index}]")
    mix = (
        "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0:duration=longest,volume=0.9[aout]"
    )
    if not silent.exists():
        silent.write_bytes(video.read_bytes())
    mixed = VOICE / f"{output.stem}-narration.m4a"
    # Two passes: the 12-way mix alone, then a stream copy of the video.
    # One graph that decodes the video and 12 audio inputs together ran out
    # of something and ffmpeg exited 234.
    first = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        *inputs,
        "-filter_complex", ";".join([*filters, mix]),
        "-map", "[aout]", "-c:a", "aac", "-b:a", "128k", str(mixed),
    ]
    subprocess.run(first, check=True)
    second = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(silent), "-i", str(mixed),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
        "-movflags", "+faststart", "-shortest", str(output),
    ]
    subprocess.run(second, check=True)
    print(f"{output}  ({len(clips)} narrated scenes, {at:.1f}s)")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--short", action="store_true", help="narrate the 56-second cut")
    args = parser.parse_args()
    demo = ROOT / "docs" / "demo"
    if args.short:
        scenes = [scene for scene in SCENES if scene[0] in SHORT]
        narrate(
            scenes,
            demo / "virtax-python-short.mp4",
            demo / "virtax-python-short-silent.mp4",
            demo / "virtax-python-short.mp4",
        )
    else:
        narrate(
            SCENES,
            demo / "virtax-python.mp4",
            demo / "virtax-python-silent.mp4",
            demo / "virtax-python.mp4",
        )


if __name__ == "__main__":
    main()
