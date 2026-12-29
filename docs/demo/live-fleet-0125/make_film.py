#!/usr/bin/env python3
"""Build the live-run proof film from an actual screen recording of the 0.1.25 cluster run.

Inputs (work/):
  raw-capture.mp4              1600x900 15 fps x11grab recording of xterm+tmux
  live-transaction-fleet.json  JSON written by that exact run
Output:
  live-fleet-0125.mp4          1920x1080 H.264/AAC with narration, captions, cards
  transcript.txt / captions.srt / captions.vtt / REPORT.md
"""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = HERE / "work"
CARDS = WORK / "cards"
VOICE = WORK / "voice"
VOICE_NAME = "en-US-AndrewNeural"

W, H = 1920, 1080
INK = "#061e1d"
PANEL = "#082623"
PANEL2 = "#10342f"
RULE = "#285149"
WHITE = "#f8f6ea"
MINT = "#99f8c4"
MUTED = "#a1c1b6"
CORAL = "#ff9577"
GOLD = "#fee1a1"

FONTS = ROOT / "docs/demo/film/fonts"

# Timeline (seconds). Raw capture segments are cut only at chapter boundaries.
TITLE = 4.0
RAW_A = (4.0, 18.0)
SPEED_A = 1.5
JUMP = 1.6
RAW_B = (128.0, 343.5)
SPEED_B = 2.5
OUTRO = 7.6

SEG_A_DUR = (RAW_A[1] - RAW_A[0]) / SPEED_A
T_JUMP0 = TITLE + SEG_A_DUR
T_JUMP1 = T_JUMP0 + JUMP
SEG_B_DUR = (RAW_B[1] - RAW_B[0]) / SPEED_B
T_SEG_B1 = T_JUMP1 + SEG_B_DUR
TOTAL = T_SEG_B1 + OUTRO


def font(name: str, size: int):
    f = ImageFont.truetype(str(FONTS / name), size)
    if name == "Inter.ttf":
        f.set_variation_by_axes([28, 660])
    return f


def load_run():
    path = WORK / "live-transaction-fleet.json"
    if not path.exists():
        path = HERE / "live-transaction-fleet.json"
    d = json.loads(path.read_text())
    assert d["status"] == "consistent" and d["cleanup_ok"] is True
    assert d["errors"] == [] and d["cleanup_errors"] == []
    assert d["backend"]["simulated"] is False and d["backend"]["build"] == "14b855de77d891b0"
    ind, fleet = d["independent"], d["fleet"]
    assert ind["torn"] is True and ind["next"]["result"] == "rejected"
    assert fleet["consistent"] is True and fleet["restored"]["equal"] is True
    assert fleet["next"]["result"] == "accepted"
    # Exact figures used by the cards, captions and narration for this run.
    assert abs(d["seconds"] - 332.4) < 0.1
    assert fleet["pre_orders"] == 5446 and fleet["restored"]["lengths"] == {"web": 5456, "db": 5456, "cache": 5456}
    assert fleet["next"]["order"] == 5457 and fleet["cut_window_acks"] == 11 and fleet["cut_window_busy"] == 1
    assert abs(fleet["cut_window_seconds"] - 1.961) < 0.005
    assert ind["missing_count"] == 1306 and ind["next"]["order"] == 2741
    fast = d["back_to_back"]
    assert fast["lengths"] == {"web": 6, "db": 38, "cache": 46}
    assert fast["capture_window_acks"] == 50 and fast["capture_window_missing_from_earliest"] == 49
    assert fast["next"]["order"] == 7 and fast["next"]["result"] == "rejected"
    return d


def wrap(draw, text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_cards(run):
    CARDS.mkdir(parents=True, exist_ok=True)
    W_, H_ = W, H

    # ---------- title ----------
    im = Image.new("RGB", (W_, H_), INK)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W_, 8), fill=MINT)
    d.text((104, 92), "virtax-flow", font=font("Inter.ttf", 38), fill=WHITE)
    d.text((104, 140), "checkpoint-native operations on virtax", font=font("IBMPlexMono-Regular.ttf", 20), fill=MUTED)
    chip = "ACTUAL SCREEN RECORDING"
    cf = font("IBMPlexMono-SemiBold.ttf", 20)
    cw = d.textlength(chip, font=cf)
    d.rounded_rectangle((W_ - 104 - cw - 36, 92, W_ - 104, 136), 22, outline=MINT, width=2)
    d.text((W_ - 104 - cw - 18, 101), chip, font=cf, fill=MINT)

    d.text((104, 250), "Watch Fleet Cut", font=font("Inter.ttf", 108), fill=WHITE)
    d.text((104, 376), "run live.", font=font("Inter.ttf", 108), fill=MINT)
    d.text((110, 536), "Real virtax 0.1.25 cluster  ·  rules 13", font=font("IBMPlexMono-Regular.ttf", 26), fill=GOLD)
    d.text((110, 578), "build 14b855de77d891b0  ·  one worker", font=font("IBMPlexMono-Regular.ttf", 26), fill=GOLD)
    body = ("Three networked tier guests and an external client.\n"
            "No animation: this is the terminal as the run produced it,\n"
            "shown at 1.5× then 2.5× speed.")
    d.multiline_text((110, 648), body, font=font("Inter.ttf", 30), fill=WHITE, spacing=14)

    # right-side terminal motif (real lines from this run)
    px, py, pw, ph = 1130, 230, 686, 540
    d.rounded_rectangle((px, py, px + pw, py + ph), 24, fill=PANEL, outline=RULE, width=2)
    d.ellipse((px + 24, py + 24, px + 40, py + 40), fill=CORAL)
    d.ellipse((px + 54, py + 24, px + 70, py + 40), fill=GOLD)
    d.ellipse((px + 84, py + 24, px + 100, py + 40), fill=MINT)
    mono = font("IBMPlexMono-Regular.ttf", 21)
    lines = [
        "$ python scripts/live_transaction_fleet.py \\",
        "    --api $VIRTAX_API --progress",
        "",
        "[+  0.0s] connected: real cluster",
        "[+ 139.1s] four guests running",
        "[+ 189.9s] independent back-to-back",
        "[+ 239.1s] Fleet Cut starting: 5446",
        "[+ 241.1s] Fleet Cut returned:",
        "    status=consistent 1.961s",
        "[+ 275.2s] restored ledgers:",
        "    equal=True  5456 each",
        "[+ 288.8s] fresh fleet stack:",
        "    order 5457 accepted (exit 0)",
    ]
    y = py + 78
    for i, line in enumerate(lines):
        col = MINT if line.startswith("    ") else WHITE
        if line.startswith("[+"):
            col = GOLD
        if line in ("    status=consistent 1.961s", "    equal=True  5456 each", "    order 5457 accepted (exit 0)"):
            col = MINT
        d.text((px + 34, y), line, font=mono, fill=col)
        y += 32

    d.text((104, 900), "github.com/tejas0111/virtax-python  ·  tejas0111.github.io/virtax-python",
           font=font("IBMPlexMono-Regular.ttf", 22), fill=MUTED)
    im.save(CARDS / "title.png")

    # ---------- jump card ----------
    im = Image.new("RGB", (W_, H_), INK)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W_, 8), fill=GOLD)
    d.text((110, 310), "REAL-TIME WAIT SKIPPED", font=font("IBMPlexMono-SemiBold.ttf", 28), fill=GOLD)
    d.text((104, 380), "Four microVMs booting.", font=font("Inter.ttf", 82), fill=WHITE)
    d.multiline_text((110, 500),
                     "About two minutes on a loaded shared host.\n"
                     "Same continuous live run; the terminal output is unedited.\n"
                     "Next: independent checkpoints, then Fleet Cut.",
                     font=font("Inter.ttf", 32), fill=MUTED, spacing=14)
    im.save(CARDS / "jump.png")

    # ---------- outro ----------
    ind, fleet = run["independent"], run["fleet"]
    pre = fleet["pre_orders"]
    restored = fleet["restored"]["lengths"]["web"]
    nxt = fleet["next"]["order"]
    missing = ind["missing_count"]
    im = Image.new("RGB", (W_, H_), INK)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W_, 8), fill=MINT)
    d.text((104, 84), "LIVE RUN RESULT  ·  29 DEC 2026  ·  virtax 0.1.25  ·  rules 13",
           font=font("IBMPlexMono-SemiBold.ttf", 24), fill=MINT)
    d.text((104, 150), "One live run, start to finish.", font=font("Inter.ttf", 70), fill=WHITE)
    stats = [
        (f"{pre:,}", "acknowledged before the cut", "all retained"),
        (f"{restored:,}", "restored equal on all three tiers", "fresh stack persists next"),
        (f"{nxt:,}", "next order accepted on every tier", "exit 0"),
        (f"{missing:,}", "acknowledged orders missing", "with staggered independent points"),
    ]
    xs = [104, 1000]
    ys = [300, 520]
    for (value, label, note), x, y in zip(stats, [xs[0], xs[1], xs[0], xs[1]], [ys[0], ys[0], ys[1], ys[1]]):
        col = CORAL if value.startswith(f"{missing:,}") else MINT
        d.text((x, y), value, font=font("Inter.ttf", 88), fill=col)
        d.text((x + 4, y + 108), label, font=font("Inter.ttf", 27), fill=WHITE)
        d.text((x + 4, y + 146), note, font=font("IBMPlexMono-Regular.ttf", 20), fill=MUTED)
    d.line((104, 730, W_ - 104, 730), fill=RULE, width=2)
    d.text((104, 764), "status consistent · cleanup ok · 332.4 s live (2.5× in this film) · 1 worker",
           font=font("IBMPlexMono-Regular.ttf", 24), fill=GOLD)
    d.text((104, 820), "github.com/tejas0111/virtax-python  ·  tejas0111.github.io/virtax-python",
           font=font("IBMPlexMono-SemiBold.ttf", 26), fill=WHITE)
    d.multiline_text((104, 874),
                     "Actual screen recording of one live run on a shared host; counts vary per run.\n"
                     "Real-time boot wait skipped before the first checkpoint; output unedited.",
                     font=font("Inter.ttf", 22), fill=MUTED, spacing=8)
    im.save(CARDS / "outro.png")

    # ---------- top bar overlay (transparent PNG) ----------
    bar = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    bd.rectangle((0, 0, W, 46), fill=PANEL)
    bd.line((0, 46, W, 46), fill=RULE, width=2)
    bd.text((96, 11), "virtax-flow  ·  LIVE CLUSTER RUN", font=font("IBMPlexMono-SemiBold.ttf", 21), fill=WHITE)
    label = "ACTUAL SCREEN RECORDING  ·  1.5× then 2.5× SPEED"
    bw = bd.textlength(label, font=font("IBMPlexMono-SemiBold.ttf", 20))
    bd.text((W - 96 - bw, 12), label, font=font("IBMPlexMono-SemiBold.ttf", 20), fill=MINT)
    bar.save(CARDS / "topbar.png")


# (start_seconds, narration. Captions are the same text.)
LINES = [
    (0.20, "This is an actual screen recording: a live run of virtax-flow on a real virtax cluster, version zero point one twenty-five."),
    (8.25, "Doctor confirms the live endpoint, the real build, rules thirteen, and one leader."),
    (15.10, "The command boots four guests: web, database and cache tiers, plus an external client that acknowledges every order."),
    (24.60, "First, it takes independent checkpoints back-to-back across the three tier guests."),
    (38.90, "Their ledgers disagree: six, thirty-eight and forty-six. Order seven is rejected. Forty-nine of fifty capture-window acknowledgements are missing."),
    (50.60, "Staggered independent captures lose one thousand three hundred and six acknowledged orders. The next order is rejected too."),
    (60.20, "Then Fleet Cut fences all three guests, drains admitted work, captures and resumes. It returns in one point nine six seconds, with eleven acknowledgements and one busy refusal."),
    (72.10, "Every order acknowledged before the cut survives: five thousand four hundred and forty-six."),
    (78.60, "All three restored ledgers are equal: five thousand four hundred and fifty-six. A fresh stack accepts order five thousand four hundred and fifty-seven on every tier."),
    (90.20, "Same workload, real timing: three hundred and thirty-two seconds live on a busy shared host."),
    (96.50, "The run itself reports consistent, cleanup okay, zero errors."),
    (102.20, "virtax-flow: know what survives a rollback, before your customers find out."),
]


def synth_voice():
    VOICE.mkdir(parents=True, exist_ok=True)
    out = []
    for i, (at, text) in enumerate(LINES):
        path = VOICE / f"line{i:02d}-{hashlib.sha256(text.encode()).hexdigest()[:8]}.mp3"
        if not path.exists() or path.stat().st_size == 0:
            for attempt in range(6):
                try:
                    sp.run(["edge-tts", "--voice", VOICE_NAME, "--rate=+2%", "--text", text,
                            "--write-media", str(path)], check=True, stderr=sp.PIPE, timeout=45)
                    break
                except (sp.CalledProcessError, sp.TimeoutExpired):
                    if attempt == 5:
                        raise
        dur = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                     "-of", "csv=p=0", str(path)]))
        out.append({"at": at, "text": text, "path": path, "dur": dur})
    return out


def check_timing(vo):
    for i, line in enumerate(vo):
        end = line["at"] + line["dur"]
        line["end"] = end
        print(f"{i:02d} at {line['at']:6.2f} dur {line['dur']:5.2f} end {end:6.2f}  {line['text'][:60]}")
        if end > TOTAL - 0.15:
            raise SystemExit(f"line {i} runs past film end {TOTAL:.2f}")
        if i + 1 < len(vo) and end > vo[i + 1]["at"] - 0.10:
            raise SystemExit(f"line {i} end {end:.2f} overlaps line {i + 1} at {vo[i + 1]['at']:.2f}")
    if vo[0]["at"] < 0.05:
        raise SystemExit("first line too early")


def make_ass(vo):
    def ts(t):
        cs = int(round(t * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,26,&H00EAF6F8,&H00EAF6F8,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,80,80,3,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [head]
    for line in vo:
        text = line["text"].replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{ts(line['at'])},{ts(line['end'])},Cap,,0,0,0,,{text}\n")
    path = WORK / "captions.ass"
    path.write_text("".join(lines))
    return path


def run(cmd):
    print("+", " ".join(str(c) for c in cmd[:10]), "..." if len(cmd) > 10 else "")
    sp.run(cmd, check=True)


def render_base():
    dur_total = TOTAL
    vf = (
        f"[0:v]trim=duration={TITLE},setpts=PTS-STARTPTS,fps=24,format=yuv420p[v0];"
        f"[1:v]split=2[r1][r2];"
        f"[r1]trim=start={RAW_A[0]}:end={RAW_A[1]},setpts=(PTS-STARTPTS)/{SPEED_A},fps=24,"
        "scale=1728:972:flags=lanczos,pad=1920:1080:96:46:color=0x061e1d,"
        "drawbox=x=0:y=0:w=1920:h=46:color=0x082623:t=fill,"
        "drawbox=x=0:y=1018:w=1920:h=62:color=0x082623:t=fill,format=yuv420p[v1];"
        f"[2:v]trim=duration={JUMP},setpts=PTS-STARTPTS,fps=24,format=yuv420p[v2];"
        f"[r2]trim=start={RAW_B[0]}:end={RAW_B[1]},setpts=(PTS-STARTPTS)/{SPEED_B},fps=24,"
        "scale=1728:972:flags=lanczos,pad=1920:1080:96:46:color=0x061e1d,"
        "drawbox=x=0:y=0:w=1920:h=46:color=0x082623:t=fill,"
        "drawbox=x=0:y=1018:w=1920:h=62:color=0x082623:t=fill,format=yuv420p[v3];"
        f"[3:v]trim=duration={OUTRO},setpts=PTS-STARTPTS,fps=24,format=yuv420p[v4];"
        "[v0][v1][v2][v3][v4]concat=n=5:v=1:a=0[base]"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-framerate", "24", "-t", str(TITLE), "-i", str(CARDS / "title.png"),
        "-i", str(WORK / "raw-capture.mp4"),
        "-loop", "1", "-framerate", "24", "-t", str(JUMP), "-i", str(CARDS / "jump.png"),
        "-loop", "1", "-framerate", "24", "-t", str(OUTRO), "-i", str(CARDS / "outro.png"),
        "-filter_complex", vf, "-map", "[base]", "-an",
        "-t", f"{TOTAL:.3f}", "-r", "24", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", str(WORK / "base.mp4"),
    ])


def render_overlays_and_audio(vo, ass):
    # audio
    audio_inputs = []
    filters = []
    for i, line in enumerate(vo):
        audio_inputs += ["-i", str(line["path"])]
        delay = int(round(line["at"] * 1000))
        filters.append(f"[{i}:a]aresample=48000,adelay={delay}|{delay}[v{i}]")
    vin = "".join(f"[v{i}]" for i in range(len(vo)))
    n = len(vo)
    score_idx = n
    audio_inputs += ["-stream_loop", "-1", "-i", str(ROOT / "docs/demo/film/score.wav")]
    graph = (
        ";".join(filters)
        + f";{vin}amix=inputs={n}:duration=longest:normalize=0,highpass=f=70,"
        "loudnorm=I=-16:TP=-2:LRA=8[vox];"
        f"[{score_idx}:a]aresample=48000,volume=1.35,afade=t=in:d=0.8,"
        f"afade=t=out:st={TOTAL - 2.8:.2f}:d=2.8,atrim=duration={TOTAL:.3f}[mus];"
        f"[vox][mus]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94:level=false:latency=1[aout]"
    )
    run([
        "ffmpeg", "-y", "-v", "error", *audio_inputs,
        "-filter_complex", graph, "-map", "[aout]", "-t", f"{TOTAL:.3f}",
        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(WORK / "mix.m4a"),
    ])

    # final video: base + topbar overlay + burned captions + audio
    vf = (
        "[0:v][1:v]overlay=0:0:enable='between(t,4.0,13.333)+between(t,14.933,101.133)',"
        f"subtitles='{ass.as_posix()}',format=yuv420p[vfin]"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(WORK / "base.mp4"),
        "-loop", "1", "-framerate", "24", "-i", str(CARDS / "topbar.png"),
        "-i", str(WORK / "mix.m4a"),
        "-filter_complex", vf,
        "-map", "[vfin]", "-map", "2:a",
        "-t", f"{TOTAL:.3f}", "-r", "24",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", str(HERE / "live-fleet-0125.mp4"),
    ])


def stamp(t):
    m = int(t // 60)
    s = t - m * 60
    return f"00:{m:02d}:{s:06.3f}".replace(".", ",")


def write_docs(run, vo):
    transcript = ["VIRTAX FLOW  /  Live run on a real virtax 0.1.25 cluster (rules 13)", ""]
    for line in vo:
        transcript.append(f"[{line['at']:6.2f}-{line['end']:6.2f}] {line['text']}")
    transcript += [
        "",
        "On screen: actual x11grab screen recording of an xterm/tmux session on the 8 vCPU KVM host.",
        "Commands run live: python -m virtax_flow doctor; python scripts/live_transaction_fleet.py --api $VIRTAX_API --progress --json live-transaction-fleet.json",
        "Raw 4–18 s plays at 1.5× (the first 4 s of the capture are omitted); the real-time wait while four",
        "guests booted (raw 18–128 s) is skipped on a labelled card; raw 128 s to the end plays at 2.5×.",
        "Terminal output is unedited.",
        "This is a separate live run from evidence/cluster-2026-12-28-0125; its own JSON is work/live-transaction-fleet.json.",
        "github.com/tejas0111/virtax-python",
        "tejas0111.github.io/virtax-python",
    ]
    (HERE / "transcript.txt").write_text("\n".join(transcript) + "\n")
    srt, vtt = [], []
    for i, line in enumerate(vo):
        body = textwrap.fill(line["text"], 72)
        start, end = stamp(line["at"]), stamp(line["end"])
        srt.append(f"{i + 1}\n{start} --> {end}\n{body}\n")
        vstart, vend = start.replace(",", "."), end.replace(",", ".")
        vtt.append(f"{i + 1}\n{vstart} --> {vend}\n{body}\n")
    (HERE / "captions.srt").write_text("\n".join(srt))
    (HERE / "captions.vtt").write_text("WEBVTT\n\n" + "\n".join(vtt))


def main():
    run_data = load_run()
    make_cards(run_data)
    vo = synth_voice()
    check_timing(vo)
    ass = make_ass(vo)
    render_base()
    render_overlays_and_audio(vo, ass)
    write_docs(run_data, vo)
    print("wrote", HERE / "live-fleet-0125.mp4")


if __name__ == "__main__":
    main()
