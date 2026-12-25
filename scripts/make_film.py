#!/usr/bin/env python3
"""Render the launch film: deterministic Chromium motion deck + neural voice.

    python scripts/make_film.py             # docs/demo/virtax-python-film.mp4
    python scripts/make_film.py --no-audio  # silent master only (faster iteration)
    python scripts/make_film.py --short     # the 55-second cut

By default each visual is rendered from docs/demo/film/index.html by stepping
window.FILM.renderAt(t) frame by frame through headless Chromium's DevTools
protocol. --pillow runs the same display list with Node and Pillow. The voice is Microsoft Edge neural TTS, cached per scene; the score
is a quiet procedural pad. Captions are exported as .srt and .vtt.

No claim in the film is fabricated: every code line and result comes from a
real run against the fake control plane, and the film says so explicitly.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
import hashlib
import http.server
import json
import math
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import wave
from pathlib import Path

import requests
import websocket

ROOT = Path(__file__).resolve().parent.parent
FILM = ROOT / "docs" / "demo" / "film"
OUT = ROOT / "docs" / "demo"
VOICE = FILM / "voice"
W, H, FPS = 1920, 1080, 24
VOICE_NAME = "en-US-AndrewNeural"
VOICE_RATE = "+6%"


def probe_duration(path: Path) -> float:
    return float(
        subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout
    )


def generate_voice(scenes: list[dict]) -> dict[str, Path]:
    import edge_tts

    VOICE.mkdir(parents=True, exist_ok=True)
    clips: dict[str, Path] = {}
    for index, scene in enumerate(scenes):
        text = scene["narration"].replace("virtax-flow", "Vir tax flow")
        key = hashlib.sha256((VOICE_NAME + VOICE_RATE + text).encode()).hexdigest()[:12]
        target = VOICE / f"{index:02d}-{scene['id']}-{key}.mp3"
        if not target.exists() or target.stat().st_size == 0:
            async def synth(text: str, target: Path, scene: dict) -> None:
                last = None
                for attempt in range(4):
                    try:
                        communicate = edge_tts.Communicate(text, VOICE_NAME, rate=VOICE_RATE)
                        await communicate.save(str(target))
                        if target.stat().st_size > 1000:
                            return
                    except Exception as error:
                        last = error
                    await asyncio.sleep(1.0 + attempt)
                # Fallback so the film is never blocked by TTS rate limiting.
                from gtts import gTTS
                gTTS(text).save(str(target))
                print(f"  fallback gTTS for {scene['id']} ({last})")
            asyncio.run(synth(text, target, scene))
        clips[scene["id"]] = target
    return clips


def write_score(path: Path, duration: float, starts: list[float]) -> None:
    """A quiet, warm pad with soft ticks at scene changes (pure stdlib audio)."""
    rate = 22050
    frames = int(duration * rate)
    # D2, A2, F#3, A3: gentle open fifth, slow breathing LFO.
    freqs = [73.42, 110.0, 185.0, 220.0]
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        chunk = bytearray()
        for i in range(frames):
            t = i / rate
            breath = 0.72 + 0.28 * math.sin(2 * math.pi * 0.11 * t)
            fade = min(1.0, t / 2.0, (duration - t) / 2.0)
            amp = 0.052 * breath * max(0.0, fade)
            left = sum(math.sin(2 * math.pi * f * t + k * 0.4) * amp / (k + 1.6)
                       for k, f in enumerate(freqs))
            right = sum(math.sin(2 * math.pi * f * t + k * 0.4 + 0.07) * amp / (k + 1.6)
                        for k, f in enumerate(freqs))
            for start in starts:
                dt = t - start
                if 0 <= dt < 0.09:
                    tick = math.sin(2 * math.pi * 880 * dt) * math.exp(-dt * 55) * 0.045
                    left += tick
                    right += tick
            chunk += struct.pack("<hh", int(max(-1, min(1, left)) * 32767),
                                 int(max(-1, min(1, right)) * 32767))
            if len(chunk) >= rate * 4:
                wav.writeframes(chunk)
                chunk.clear()
        if chunk:
            wav.writeframes(chunk)


def srt_time(t: float) -> str:
    ms = round(t * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def caption_cues(text: str, start: float, voice: float) -> list[dict]:
    # Prefer sentence boundaries, keeping each card to two readable lines.
    groups = []
    for sentence in re.split(r"(?<=[.!?]) ", text):
        lines = textwrap.wrap(sentence, 58, break_on_hyphens=False)
        groups.extend(lines[i:i+2] for i in range(0, len(lines), 2))
    weights = [len(" ".join(lines)) + 10 for lines in groups]
    at = start
    cues = []
    for lines, weight in zip(groups, weights, strict=False):
        end = at + voice * weight / sum(weights)
        cues.append({"start": round(at, 3), "end": round(end, 3), "lines": lines})
        at = end
    return cues


def write_captions(timings: list[dict], prefix: str) -> None:
    cues = [cue for item in timings for cue in item["cues"]]
    for ext, header, sep in [("srt", "", ","), ("vtt", "WEBVTT\n\n", ".")]:
        out = []
        for i, cue in enumerate(cues, 1):
            times = " --> ".join(srt_time(cue[k]).replace(",", sep) for k in ("start", "end"))
            out.append(f"{i}\n{times}\n" + "\n".join(cue["lines"]) + "\n")
        (OUT / f"{prefix}.{ext}").write_text(header + "\n".join(out), encoding="utf-8")
    chapters = [f'{srt_time(i["start"])[3:8]} {i["title"]}' for i in timings]
    (OUT / f"{prefix}.chapters.txt").write_text("\n".join(chapters) + "\n", encoding="utf-8")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    port = free_port()
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", port), lambda *a, **kw: QuietHandler(*a, directory=str(ROOT), **kw)
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def launch_chromium(port: int, width: int = W, height: int = H) -> tuple[subprocess.Popen, str]:
    debug = free_port()
    home = Path("/dev/shm/virtax-film-home")
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"HOME": str(home), "XDG_CACHE_HOME": str(home / ".cache"),
                "XDG_CONFIG_HOME": str(home / ".config"), "TMPDIR": str(home)})
    proc = subprocess.Popen(
        ["chromium", "--headless=new", "--no-sandbox", "--disable-gpu",
         "--hide-scrollbars",
         "--font-render-hinting=none", "--force-device-scale-factor=1",
         f"--window-size={width},{height}", f"--remote-debugging-port={debug}",
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
    )
    for _ in range(100):
        try:
            resp = requests.get(f"http://127.0.0.1:{debug}/json/list", timeout=1)
            if resp.ok:
                pages = [p for p in resp.json() if p.get("type") == "page"]
                if pages:
                    return proc, pages[0]["webSocketDebuggerUrl"]
        except requests.RequestException:
            pass
        time.sleep(0.1)
    proc.terminate()
    raise RuntimeError("chromium CDP did not start")


class CDP:
    def __init__(self, url: str) -> None:
        self.ws = websocket.create_connection(url, timeout=30, suppress_origin=True, max_size=32 * 1024 * 1024)
        self.seq = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        self.seq += 1
        self.ws.send(json.dumps({"id": self.seq, "method": method, "params": params or {}}))
        while True:
            reply = json.loads(self.ws.recv())
            if reply.get("id") == self.seq:
                if "error" in reply:
                    raise RuntimeError(f"CDP {method}: {reply['error']}")
                return reply.get("result", {})

    def eval(self, expr: str) -> None:
        result = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "exceptionDetails" in result:
            raise RuntimeError(f"JS error: {result['exceptionDetails']}")

    def png(self) -> bytes:
        result = self.call("Page.captureScreenshot",
                           {"format": "jpeg", "quality": 96, "fromSurface": True})
        return base64.b64decode(result["data"])

    def close(self) -> None:
        self.ws.close()


def render_chunk(http_port: int, timings: list[dict],
                 first: int, last: int) -> list[bytes]:
    """Render [first, last) frames in one short-lived Chromium session."""
    chromium, ws_url = launch_chromium(http_port)
    cdp = CDP(ws_url)
    try:
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Emulation.setDeviceMetricsOverride",
                 {"width": W, "height": H, "deviceScaleFactor": 1, "mobile": False})
        cdp.call("Page.navigate",
                 {"url": f"http://127.0.0.1:{http_port}/docs/demo/film/index.html"})
        for _ in range(100):
            if cdp.call("Runtime.evaluate", {"expression": "window.__ready === true",
                                             "returnByValue": True}).get("result", {}).get("value"):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("film deck did not initialize")
        cdp.eval("window.FILM.setTimings(" + json.dumps(timings) + ")")
        frames = []
        for frame in range(first, last):
            cdp.eval(f"window.FILM.renderAt({frame / FPS:.6f})")
            frames.append(cdp.png())
        return frames
    finally:
        with contextlib.suppress(Exception):
            cdp.close()
        chromium.terminate()
        try:
            chromium.wait(timeout=3)
        except subprocess.TimeoutExpired:
            chromium.kill()


def render_frames(timings: list[dict], output: Path, cover: Path | None = None) -> None:
    """Render frames into a shm spool, then encode once.

    Chromium is short-lived here: on a busy sandbox its browser process can be
    killed under transient pressure. Frames already rendered are kept on disk,
    so a retry resumes from the first missing frame instead of starting over.
    """
    total = sum(item["duration"] for item in timings)
    count = round(total * FPS)
    restore = next(i for i in timings if i["id"] == "restore")
    cover_at = restore["start"] + .53 * restore["duration"]
    temp = tempfile.TemporaryDirectory(dir=os.environ.get("FILM_SPOOL", "/dev/shm"))
    spool = Path(temp.name)
    chunk = 96

    server, http_port = start_server()
    try:
        for _ in range(8):
            frame = 0
            while frame < count:
                path = spool / f"frame_{frame:05d}.jpg"
                if path.exists() and path.stat().st_size > 1000:
                    frame += 1
                    continue
                last = min(frame + chunk, count)
                try:
                    frames = render_chunk(http_port, timings, frame, last)
                except Exception as error:
                    print(f"  restart after {frame}/{count}: {type(error).__name__}", flush=True)
                    time.sleep(2.0)
                    break
                for offset, data in enumerate(frames):
                    t = (frame + offset) / FPS
                    (spool / f"frame_{frame + offset:05d}.jpg").write_bytes(data)
                    if cover is not None and abs(t - cover_at) < 0.5 / FPS:
                        cover.write_bytes(data)
                frame = last
                if frame % (chunk * 10) == 0 or frame == count:
                    print(f"  frames {frame}/{count} ({frame / FPS:.1f}s / {total:.1f}s)", flush=True)
            else:
                break  # all frames present
        else:
            raise RuntimeError("could not complete the frame spool after 8 restarts")
    finally:
        server.shutdown()

    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-framerate", str(FPS), "-i", str(spool / "frame_%05d.jpg"),
         "-an", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-threads", "3",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)],
        check=True,
    )
    temp.cleanup()


def mix_audio(timings: list[dict], silent: Path, final: Path, prefix: str) -> None:
    score_path = FILM / "score.wav"
    starts = []
    acc = 0.0
    for item in timings:
        starts.append(acc)
        acc += item["duration"]
    write_score(score_path, acc, starts)

    inputs = ["-i", str(score_path)]
    filters = ["[0:a]volume=0.85[bed]"]
    labels = ["[bed]"]
    for index, item in enumerate(timings, 1):
        clip = ROOT / item["clip"]
        inputs += ["-i", str(clip)]
        delay = round(item["start"] * 1000)
        filters.append(f"[{index}:a]atempo={item['tempo']},adelay={delay}|{delay},volume=1.35[v{index}]")
        labels.append(f"[v{index}]")
    filters.append(
        "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,"
        "alimiter=limit=0.95[aout]"
    )
    audio = FILM / f"{prefix}-audio.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
         "-filter_complex", ";".join(filters), "-map", "[aout]",
         "-c:a", "aac", "-b:a", "160k", str(audio)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(silent), "-i", str(audio), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart",
         "-shortest", str(final)],
        check=True,
    )
    print(f"mixed audio -> {final}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-audio", action="store_true")
    parser.add_argument("--short", action="store_true", help="condensed narration")
    parser.add_argument("--pillow", action="store_true", help="use the Pillow + Node motion renderer")
    args = parser.parse_args()

    scenes = json.loads((FILM / "scenes.json").read_text(encoding="utf-8"))
    if args.short:
        for scene in scenes:
            scene["narration"] = scene["short"]

    clips = generate_voice(scenes) if not args.no_audio else {}
    timings: list[dict] = []
    at = 0.0
    for scene in scenes:
        voice = probe_duration(clips[scene["id"]]) if not args.no_audio else scene["min"] - 0.5
        tempo = max(.90, min(1.0, voice / (scene["min"] - .38))) if args.short else 1.0
        voice /= tempo
        duration = round(max(scene["min"], voice + 0.38), 3)
        timings.append({
            "id": scene["id"], "title": scene["title"], "text": scene["narration"],
            "cues": caption_cues(scene["narration"], at, voice), "tempo": tempo,
            "start": round(at, 3), "voice": round(voice, 3),
            "duration": round(duration, 3),
            "clip": str(clips[scene["id"]].relative_to(ROOT)) if scene["id"] in clips else None,
        })
        at += duration
    if not args.short:
        (FILM / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
    total = sum(item["duration"] for item in timings)
    print(f"{len(timings)} scenes, {total:.1f}s total")

    name = "virtax-python-film" + ("-short" if args.short else "")
    silent = OUT / f"{name}-silent.mp4"
    final = OUT / f"{name}.mp4"
    if args.pillow:
        from film_render import render_pillow
        render_pillow(timings, silent, None if args.short else OUT / "cover.jpg")
    else:
        render_frames(timings, silent, None if args.short else OUT / "cover.jpg")
    if args.no_audio:
        silent.replace(final)
        print(f"silent -> {final}")
        return 0
    write_captions(timings, name)
    mix_audio(timings, silent, final, name)
    silent.unlink(missing_ok=True)
    print(f"done -> {final}  ({total:.1f}s, {W}\u00d7{H}, {FPS} fps)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
