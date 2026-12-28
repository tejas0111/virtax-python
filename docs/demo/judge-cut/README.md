# Submission cut — 87 s

`bash docs/demo/judge-cut/render.sh /absolute/path/to/new.mp4` from the repo
root. Requires Linux, python3, ffmpeg (x11grab, drawtext, libx264), Xvfb,
xauth, xfce4-terminal, DejaVu Sans Mono and xdotool. Use a new output path.
Check crops and font size after rendering; terminal preferences vary.

The [narrated original](../winning-proof/REPORT.md), including its
[timed transcript](../winning-proof/transcript.txt), burnt-in captions,
[WebVTT](../winning-proof/captions.vtt) and 24 fps timing, is unchanged except
for two picture inserts. Audio is stream-copied. No new music.

- **00:04.50–00:07.50**: cropped screen excerpt starting at 66.55 s of the
  [26 Dec terminal archive](../live-run/REPORT.md). This is a **single-guest**
  transaction, not the following three-guest experiment. A later recovery
  command in that archive failed. The three successful drills shown at
  01:11.5 are from the separate `evidence/cluster-2026-12-26` bundle.
- **01:17–01:21.5**: a newly captured terminal actually runs the offline
  verifier. No cluster or credentials needed. The remainder is a labelled
  reconstruction, including the animated counters, not real-time telemetry.

Keep the rendered release file outside Git. The already hosted `winning-proof-87s.mp4`
is the original motion reconstruction and does **not** include these inserts.
