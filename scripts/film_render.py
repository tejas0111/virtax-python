"""Rasterize the film.js storyboard with Pillow and Node (no browser)."""
from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 24
FILM = Path(__file__).resolve().parents[1] / 'docs/demo/film'


@lru_cache(maxsize=64)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    filename = 'IBMPlexMono-Medium' if name == 'Plex' else name
    face = ImageFont.truetype(str(FILM / 'fonts' / f'{filename}.ttf'), size)
    if name == 'Inter':
        face.set_variation_by_axes([14, 600])  # optical size, weight
    elif name == 'Newsreader':
        face.set_variation_by_axes([400, 48])
    return face


@lru_cache(maxsize=300)
def glyphs(text, size, name, align):
    face = font(name, size)
    anchor = align[0].replace('c', 'm') + 's'
    left, top, right, bottom = face.getbbox(text, anchor=anchor)
    mask = Image.new('L', (right-left, bottom-top))
    ImageDraw.Draw(mask).text((-left, -top), text, fill=255, font=face, anchor=anchor)
    return mask, left, top


def render_frame(ops: list) -> Image.Image:
    image = Image.new('RGB', (W, H))
    draw = ImageDraw.Draw(image)
    for kind, x, y, a, b, color, *options in ops:
        if kind == 'box':
            if a and b:
                draw.rounded_rectangle((x, y, x+a, y+b), radius=options[0], fill=color)
        else:
            mask, dx, dy = glyphs(a, b, *options)
            image.paste(color, (round(x)+dx, round(y)+dy), mask)
    return image


def render_pillow(timings: list[dict], output: Path, cover: Path | None = None) -> None:
    total = sum(item['duration'] for item in timings)
    count = round(total * FPS)
    restore = next(item for item in timings if item['id'] == 'restore')
    cover_frame = round((restore['start'] + .53 * restore['duration']) * FPS)
    cmd = [
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-an', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-threads', '3',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output),
    ]
    with subprocess.Popen(['node', str(FILM / 'film.js')], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as deck, subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        assert deck.stdin and deck.stdout and encoder.stdin
        deck.stdin.write(json.dumps(timings).encode())
        deck.stdin.close()
        for index in range(count):
            image = render_frame(json.loads(deck.stdout.readline()))
            if cover and index == cover_frame:
                image.save(cover, quality=95)
            encoder.stdin.write(image.tobytes())
        encoder.stdin.close()
        if deck.wait() or encoder.wait():
            raise RuntimeError('film render failed')
