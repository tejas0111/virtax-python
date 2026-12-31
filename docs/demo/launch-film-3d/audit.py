"""Decode the master, check delivery constraints and produce a 255-frame sheet."""

import hashlib
import itertools
import json
import os
import re
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
os.chdir(Path(__file__).resolve().parent)
film = "launch-film-3d.mp4"
work = Path(os.environ.get("FILM_WORK", "/data/tmp/virtax-launch-" + str(os.getuid())))
work.mkdir(exist_ok=True, parents=True)


def capture(cmd):
    return sp.check_output(cmd, stderr=sp.STDOUT, text=True)


def pipe(filters, fmt="rgb24", frames=()):
    return sp.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-threads",
            "2",
            "-i",
            film,
            "-an",
            "-vf",
            filters,
            *frames,
            "-pix_fmt",
            fmt,
            "-f",
            "rawvideo",
            "-",
        ],
        stdout=sp.PIPE,
    )


streams = json.loads(capture(["ffprobe", "-v", "error", "-show_streams", "-of", "json", film]))[
    "streams"
]
video = streams[0]
assert len(streams) == 2
expected = dict(
    width=1920,
    height=1080,
    codec_name="h264",
    r_frame_rate="60/1",
    pix_fmt="yuv420p",
    color_range="tv",
    color_space="bt709",
    color_transfer="bt709",
    color_primaries="bt709",
)
expected.update(nb_frames="4080", duration="68.000000", avg_frame_rate="60/1")
for key, value in expected.items():
    assert video[key] == value, (key, video.get(key), value)
print(expected)
audio = streams[1]
assert (audio["codec_name"], audio["sample_rate"], audio["channels"]) == ("aac", "48000", 2)
levels = capture(
    ["ffmpeg", "-hide_banner", "-i", film, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]
)
tail = levels.split("Summary:")[-1]
print(tail)
loudness, lra, peak = [
    float(re.search(k + r":\s*([0-9.-]+)", tail)[1]) for k in ["I", "LRA", "Peak"]
]
assert -16.5 <= loudness <= -15.5 and peak <= -2 and 3 <= lra <= 12
assert abs(float(audio["duration"]) - 68) < 0.025
for name in [film, "launch-film-3d-poster.jpg"]:
    digest = hashlib.sha256(Path(name).read_bytes()).hexdigest()
    assert digest == hashlib.sha256((Path("../../../site/assets") / name).read_bytes()).hexdigest()
    print("SHA-256 (docs = site)", name, digest)
assert cv2.imread("launch-film-3d-poster.jpg").shape == (1080, 1920, 3)

# Probe the first frame against the actual repository CSS ground and logo base.
pr = pipe("scale=in_color_matrix=bt709:out_range=full", frames=("-frames:v", "1"))
f = np.frombuffer(pr.stdout.read(), dtype="uint8").reshape(1080, 1920, 3)
assert pr.wait() == 0
for x, y, sample, margin in [(10, 10, [244, 241, 234], 6), (97, 65, [22, 21, 19], 4)]:
    print("RGB", x, y, f[y, x].tolist(), sample)
    assert np.max(np.abs(f[y, x] - np.array(sample))) <= margin


def luminance(color):
    a = np.array(color) / 255
    return np.where(a < 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) @ np.array(
        [0.2126, 0.7152, 0.0722]
    )


for color in [[21, 20, 18], [82, 75, 65], [168, 58, 18], [56, 89, 69]]:
    contrast = (luminance([244, 241, 234]) + 0.05) / (luminance(color) + 0.05)
    print("contrast", color, round(contrast, 2))
    assert contrast >= 4.5

# Compare all consecutive decoded frames via a small luma proxy; if no two
# downscaled frames coincide, no full-resolution duplicate is possible.
flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
prev = None
p = pipe("scale=320:180:flags=area:in_color_matrix=bt709:out_range=full")
cuts = [0, 4, 9, 14, 19, 24, 28, 32, 36, 42, 47, 52, 56, 62, 68]
# Each cue starts at the corresponding hard cut and ends at the next one.
clock = re.findall(r"00:(\d+):(\d+)\.000 --> 00:(\d+):(\d+)\.000", Path("captions.vtt").read_text())
assert [(60 * int(a) + int(b), 60 * int(c) + int(d)) for a, b, c, d in clock] == list(
    itertools.pairwise(cuts)
)
framecount = int(video["nb_frames"])
speeds = np.zeros(framecount)
dup = 0
sheet = np.empty((17 * 108, 15 * 192, 3), np.uint8)
for i in range(framecount):
    raw = p.stdout.read(320 * 180 * 3)
    frame = np.frombuffer(raw, dtype="uint8").reshape(180, 320, 3)
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    assert gray.std() > 20 and np.count_nonzero(gray < 90) > 500, ("blank frame", i)
    if i % 16 == 8:
        y, x = divmod(i // 16, 15)
        sheet[y * 108 : (y + 1) * 108, x * 192 : (x + 1) * 192] = cv2.resize(
            frame, (192, 108), interpolation=cv2.INTER_AREA
        )
    if prev is not None:
        dup += int(np.array_equal(gray, prev))
        vectors = flow.calc(prev, gray, None)
        mag = cv2.magnitude(vectors[:, :, 0], vectors[:, :, 1]).ravel()
        k = int(0.95 * len(mag))
        mag.partition(k)
        speeds[i] = mag[k] * 6 * 60
    prev = gray
assert p.wait() == 0
print("Frames checked for blank output:", framecount)
cv2.imwrite(str(work / "contact.jpg"), sheet[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
np.savetxt(work / ("motion-" + Path(film).stem + ".csv"), speeds, fmt="%.3f")
held = []
for a, b in itertools.pairwise(cuts):
    speed = speeds[a * 60 + 2 : b * 60 - 1]
    starts = np.flatnonzero(np.diff(np.r_[0, (speed < 30).astype(int), 0]) == 1)
    ends = np.flatnonzero(np.diff(np.r_[0, (speed < 30).astype(int), 0]) == -1)
    longest = max(ends - starts, default=0)
    held.append(longest)
    print(f"{a}-{b}s: {longest / 60:.2f} s longest hold; median p95 {np.median(speed):.1f} px/s")
print("Duplicates:", dup, f"Hold share: {sum(held) / framecount:.2%}")
assert dup <= framecount * 0.002
print("Longest hold (frames):", max(held))
if max(held) > 36 or sum(held) / framecount > 0.06:
    print("REVIEW: low-motion shots exceed launch-film flow guidance")
