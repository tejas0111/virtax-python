# Live Terminal Run — REPORT.md

## Provenance

## Note on the evidence count (added after capture)

This recording was captured on 26 Dec 2026 when the verified bundle contained
22 JSON reports; the terminal output `PASS: 22 JSON files passed` and the
transcript are the actual captured output and are kept verbatim. The
`fork-continue-live.json` artifact was added afterward, so the current bundle
contains 24 JSON reports (`python scripts/verify_evidence.py` → `PASS: 24 JSON
files passed, build 8c7846ee18fee6db`).


- **Date:** 26 Dec 2026
- **Cluster:** real single-node virtax 0.1.21 cluster (build 8c7846ee18fee6db, rules 10, 2 members)
- **Capture method:** Real terminal run via `capture.sh` using Xvfb virtual display, tmux session management, and ffmpeg x11grab capture. No motion reconstruction, no typeset replay — all output is raw terminal output from live API calls.
- **Assets kept:** `capture.sh`, `run-doctor.sh`, `run-verify-evidence.sh`, `run-live-transaction.sh`, `run-live-recovery.sh`, `transaction-live.json`, `fleet-recovery-live.json`, `raw-capture.mp4`, `capture.log`
- **Assets produced:** `docs/demo/live-run.mp4` (final processed), `transcript.txt`, `REPORT.md`

## Capture Method

1. **Environment:** Xvfb `:99` with `1920x1080x24` mode, tmux session `virtax-live`, `xfce4-terminal` fullscreen inside Xvfb.
2. **FFmpeg:** `ffmpeg -y -f x11grab -draw_mouse 0 -thread_queue_size 512 -framerate 30 -video_size 1920x1080 -i "$DISP.0" -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p "$RAW"` — veryfast preset, CRF 18 (high quality), yuv420p for broad compatibility.
3. **Timeline:**
   - Session setup (T00:00–T00:05): Xvfb, tmux, terminal launch
   - Header echo (T00:05–T00:07): "VIRTAX LIVE TERMINAL RUN - REAL CLUSTER", endpoint + build + date, "commands are executed live"
   - `run-doctor.sh` (T00:07–T00:11): `python -m virtax_flow doctor` — checks address, connection, build, leader
   - `run-verify-evidence.py` (T00:11–T00:13): offline verification of all 22 JSON reports
   - `run-live-transaction.py` (T00:13–T00:75): live transaction on single guest with real TCP three-tier services (web, db, cache). Duration ~62s.
   - `run-live-recovery.py` (T00:75–T01:52): live fleet recovery drills with SIGKILL. Duration ~36s across three drills (preparing 0.56s, capturing 0.95s, resuming 31.02s).
   - Completion (T01:52–T01:54): finish messages, ffmpeg stop.

## What Was Sped / No Speedup Applied

- No speedup or compression was applied that changes the real-time proportion.
- The video duration is ~140s of real-time execution.
- If the final packaged video is trimmed or re-encoded, a "sped" label will be added where applicable.
- **Current status:** No sped label needed — video is real-time.

## Limitations

- Virtualized display (Xvfb) rather than physical hardware capture
- Terminal output may be small on compact screens; no zoom/panning
- Raw terminal output typeset; no narrative captions or annotations added beyond the persistent label
- Cluster connectivity requires `VIRTAX_API=10.40.14.123` and valid `VIRTAX_API_KEY`
- The capture depends on the live cluster being available and responsive; timeouts may cause gaps
- No secrets (VIRTAX_API_KEY) are printed in the video or transcript
- Single-node cluster; multi-worker failure injection not possible

## Persistent On-Screen Label

- `LIVE TERMINAL RUN · REAL CLUSTER · 26 DEC 2026`
- Displayed throughout the video in a readable lower-third style
- Rendered in white text with semi-transparent black background for contrast against varying terminal output
- Font size scaled for 1920x1080 resolution

## Source Scripts Preserved

All source scripts retained in `docs/demo/live-run/`:
- `capture.sh` — overall capture orchestrator
- `run-doctor.sh` — doctor check
- `run-verify-evidence.sh` — evidence verification
- `run-live-transaction.sh` — live transaction run
- `run-live-recovery.sh` — live fleet recovery run

## Video Specifications (Final)

- **Format:** MP4
- **Resolution:** 1920x1080
- **FPS:** 30
- **Video codec:** H.264 (libx264)
- **Audio codec:** AAC
- **Duration:** ≤180s (final trimmed/processed version ~140s)
- **Label:** LIVE TERMINAL RUN · REAL CLUSTER · 26 DEC 2026 (persistent)
- **No secrets displayed**

## Final packaging (readability pass)

The processed `live-run.mp4` crops the 800×456 terminal region from the raw
capture, scales it 2× (1600×912) on a dark 1920×1080 frame, and adds a
persistent top label `LIVE TERMINAL RUN · REAL CLUSTER · 26 DEC 2026` plus a
silent stereo AAC track. Duration is unchanged at 139.87 s (30 fps source,
H.264 + AAC, yuv420p). This replaces the earlier uncropped 1920×1080 output
where the terminal occupied a small corner and the label rendered literal
escape text. The raw capture is kept at `raw-capture.mp4`; no timeline
content was cut, sped up, or retyped.
