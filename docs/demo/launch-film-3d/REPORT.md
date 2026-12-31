# One cut. Three matching ledgers.

[Watch the 68-second film](launch-film-3d.mp4) · [1920×1080 poster](launch-film-3d-poster.jpg) · [English descriptive captions / transcript](captions.vtt) · [Original score](score.m4a)

**3D reconstruction of recorded v11 evidence.** This disclosure stays on every frame. The hardware is a visual metaphor for SQLite files, not footage of an appliance or console. Web and cache ran on **one** guest, db on another, with a separate client guest. Packets, plate heights, forks and timing illustrate the mechanism; they do not encode event times or exact row counts. The labels give the measured counts. This is one operator-captured workload on one worker, not independent attestation or a claim about arbitrary applications.

## What the shots show

| Time | On screen | Evidence |
|---|---|---|
| 00–09 | Eight writers. Spaced independent checkpoints restore 135 rows each on web and cache, 276 on db. | [Workload and spaced control](../concurrent-2026-12-30/REPORT.md#workload) |
| 09–14 | Five immediate pairs, five splits. The table shows each restored count; web and cache agree within a pair. | [All five pairs on the same stream](../concurrent-2026-12-30/REPORT.md#independent-captures-under-load), not an estimated failure rate |
| 14–19 | A point saves a guest; a fork starts another guest from that state. | [Point, fork and Fleet Cut](../../ARCHITECTURE.md#fleet-cut-quiesce-capture-resume) |
| 19–28 | Replaying the spaced db fork adds 141 rows to web and 141 to cache. At 276 each the copies agree, but four window acknowledgments were absent from db and cannot be recovered by replay. | [Recovery results](../concurrent-2026-12-30/REPORT.md#repair-stops-at-the-restored-db) |
| 28–42 | The app closes admission (27 busy refusals), drains active work and pauses writers. Both data guests take memory points behind one barrier before resuming. | [Fleet Cut and fresh writes](../concurrent-2026-12-30/REPORT.md#fleet-cut-and-fresh-writes), [coordinator](../../../src/virtax_flow/fleet.py) |
| 42–47 | Restored IDs and payloads agree: all 41,984 pre-cut IDs plus 128 in the measured window, 42,112 per tier. | [Recorded results](verified.txt). The window includes return from the cut call. This does not guarantee inclusion of writes accepted after resume. |
| 47–56 | Fresh servers on restored files accept 64 more orders with zero errors; 42,176 equal rows each. | [Fresh-process check](../concurrent-2026-12-30/REPORT.md#fleet-cut-and-fresh-writes), not continuity of a TCP session |
| 56–68 | Offline verification, historical v11 test gate and six-second end card with repository, site and command. | [Verifier](../../../scripts/verify_evidence.py) checks three file hashes and matches 13 events against the run JSON. The film's on-screen label records the 30 Dec v11 gate: 1,317 passed, 2 skipped, 1 xfailed (1,320 collected). See the [tests section](../../../README.md#tests) for current counts. |

The film build checks [verifier stdout](verified.txt) from `python3 -B scripts/verify_evidence.py --concurrent --explain` against the recorded bundle. It does not rerun the cluster or the test suite. The frames retain the historical v11 run values, not current suite counts.

## Rendering and sound

The branch in the site mark becomes a physical stack branching into a fork. Independent stacks separate, db sends orange carriers back to the other tiers and four markers stay outside the restored copy. A copper lock closes around the group. At restore, cool green rails replace the signal orange. An exploded view, moving camera and lock passing behind and in front of the stacks make the spatial relationships visible.

[film.js](film.js) creates a Three.js WebGL scene, not a projected drawing. A 32° perspective camera orbits, cranes and dollies through 14 shots. Beveled meshes have independent 3D transforms, depth testing, directional key and rim lights, hemisphere fill, Phong highlights and textured contact shadows. **Shadow mapping and WebGL antialiasing are disabled in this deadline rescue.** The lock and its three torus sections change geometry over time. The fastest split, fork, capture and barrier sweeps use two subframes over a 180° shutter interval; other frames use one sample. This is not an eight-sample motion-blur render.

**Resolution disclosure:** the physical WebGL stage is rendered at **640×360** and enlarged into the **1920×1080** output canvas. All text, disclosure labels, numbers, progress lines and the flat brand mark are composited separately at **native 1920×1080**. Text is sharp and legible, but the physical models have visibly soft/jagged edges at full size. The final delivery is **68.000 seconds, 60 fps, 4,080 frames**, H.264 / yuv420p / limited-range BT.709 with BT.709 primaries and transfer, plus the original 48 kHz stereo AAC audio. It is not a native-1080p WebGL render or a captured product interface.

### Recovery of the failed encode

The supplied 4,080 PNG files were counted and ordered numerically into `/data/tmp/film-seq/%04d.png`. An immediate recovery encode succeeded, but actual contact-sheet inspection revealed that the images were cropped upper-left fragments of a 1080p layout: the 3D models, main titles and reconstruction disclosure were outside the 640×360 canvas. They were non-blank but **not visually usable**. Merely fixing the MP4 container would not fix the film.

The targeted repair retained the low-cost WebGL stage, restored the reference 1920×1080 camera viewport and output canvas, and scaled only the WebGL image before drawing full-resolution titles. `render.mjs` was corrected to use deterministic `i / 60` timestamps (the inherited renderer used `i / 30`), explicit four-digit frame indices, and fail-fast errors instead of silently skipping frames. Four independent 1,020-frame ranges rebuilt the required PNGs. The deliverable is this repaired sequence, **not** the rejected cropped recovery encode. The old corrupt `rendered-film.mp4` and absolute delivery symlink were removed.

[Site palette](../../../site/style.css): paper `#f4f1ea`, ink `#151412`, signal `#a83a12`, with dark sage and warm gray for legibility. [Site mark](../../../site/assets/logo.svg) and local Newsreader, IBM Plex Mono and Inter [font files and licenses](../../../site/assets/fonts/). No external image assets. Original 120 BPM stereo score “Contact pair” retained from the earlier cut, with the same cut times. [score.mjs](score.mjs) synthesizes tines, a plucked bass, pad, brushed noise and mechanical clicks. No stock samples, narration or third-party music. Captions describe the action; the story is also readable muted without the optional track.

## Rebuild

From this directory on Linux. Tested with Node 22.23.3, Chromium 156, FFmpeg 7.1.6 including libx264 and AAC, and Python 3.10+ with NumPy and OpenCV. Keep dependencies, previews, logs and intermediate media outside the repository:

```sh
export FILM_WORK="$(mktemp -d /data/tmp/virtax-film-XXXXXX)"
export FILM_DEPS="$FILM_WORK/deps"
export CHROMIUM=/usr/bin/chromium
npm install --prefix "$FILM_DEPS" --no-audit --no-fund three@0.188.0 puppeteer-core@24.37.2
python3 -m pip install --target "$FILM_WORK/py" numpy==2.2.4 opencv-python-headless==4.11.0.86
bash build.sh 1 7 12 16 22 26 31 34 40 44 49 54 59 66  # numbered PNG previews
# Optional: bash sound.sh regenerates the supplied score.m4a
bash build.sh                                           # master + poster + site copies
ffmpeg -v error -xerror -i launch-film-3d.mp4 -f null -
PYTHONPATH="$FILM_WORK/py" python3 -B audit.py
# Full integrity, regular-file, metadata, decode, and visual-metrics checks:
PYTHONPATH="$FILM_WORK/py" bash verify.sh
```

[render.mjs](render.mjs) serves only local assets over loopback. Headless Chromium uses SwiftShader and `--no-sandbox`; use an isolated build environment with trusted local files. Each frame is rendered from its timestamp and saved losslessly as `%04d.png` in `$FILM_WORK`. The master uses libx264 CRF 18, `veryfast`, four encoder threads, `+faststart`, exactly 4,080 video frames, and streams the original AAC track unchanged. `-shortest` is intentionally not used in the repaired build: with this AAC input it truncated two video frames in the first recovery encode. Both tracks are already 68 seconds long. [build.sh](build.sh) extracts the poster at 44 seconds and copies both assets and captions to `site/assets/`. `audit.py` saves a 255-frame `contact.jpg` and per-frame DIS flow CSV in `$FILM_WORK`.

To rebuild faster on a multi-core machine, after dependency setup and the evidence check:

```sh
for start in 0 1020 2040 3060; do
  FRAME_START=$start FRAME_END=$((start+1020)) node render.mjs > "$FILM_WORK/render-$start.log" 2>&1 &
done
wait
ffmpeg -nostdin -v warning -framerate 60 -i "$FILM_WORK/%04d.png" -i score.m4a \
  -map 0:v -map 1:a -vf 'scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p' \
  -c:v libx264 -crf 18 -preset veryfast -threads 4 -colorspace bt709 -color_trc bt709 \
  -color_primaries bt709 -color_range tv \
  -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0 \
  -c:a copy -frames:v 4080 -movflags +faststart \
  -y "$FILM_WORK/launch-film-3d.mp4"
```

## Checks

- Evidence verifier: PASS, 3 hashed files, server build `14b855de77d891b0`. Output matched `verified.txt` exactly.
- Text: 30 px minimum at 1080p, 32 px reconstruction disclosure and 34 px command. Canvas glyph bounds and mutual text separation are checked on every rendered frame. Fourteen corrected full-resolution preview stills were visually inspected in a contact sheet before launching the repaired sequence. There was no separate text-versus-geometry collision pass in this rescue; do not treat inherited claims about 680 collision probes as verification of this file.
- Audio: original supplied `score.m4a`, unchanged; measured **−16.1 LUFS integrated, 6.0 LU LRA, −2.7 dBTP** with `ffmpeg -af ebur128=peak=true`. No narration; descriptive VTT captions match the shot boundaries. Audio was checked by meters, not listened to in this rescue.
- Caption timing: all 14 cue ranges exactly match the 14 scene intervals from 0 to 68 seconds. Text contrast against paper, calculated using WCAG relative luminance: ink **16.32:1**, gray **7.63:1**, signal **5.68:1**, sage **6.94:1** (all ≥4.5:1).

### Final-file verification (31 Dec 2026)

Full machine output is retained in [verification.txt](verification.txt); the finished-file 255-frame sheet is [contact.jpg](contact.jpg).

| Check | Observed result |
|---|---|
| `FILM_WORK=/data/tmp/film-verification bash verify.sh` | **Exit 0**; integrity checks, metadata assertions, complete decode and `audit.py` completed |
| `ffprobe -show_streams -show_format -of json launch-film-3d.mp4` | 1920×1080, H.264 High, 60/1 nominal and average fps, 4,080 frames, 68.000000 s; AAC stereo 48,000 Hz, 68.000000 s |
| Pixel format / color | yuv420p, tv range, BT.709 matrix, transfer and primaries. Explicit `h264_metadata` VUI tagging was necessary; container flags alone omitted transfer/primaries in the first encode. This was repaired by lossless stream-copy remux. |
| Fast start | Top-level atoms `ftyp`, **`moov`**, `free`, **`mdat`** |
| `ffmpeg -nostdin -v error -xerror -i launch-film-3d.mp4 -f null -` | **Exit 0**, no decoding errors |
| Blank / duplicate checks | **4,080 decoded frames checked, zero blank frames, zero exact consecutive proxy duplicates** |
| Motion review | Longest low-motion runs: **0.68 s** in 52–56 s and **0.97 s** in 62–68 s. Hold share **3.58%**. These exceed the 0.6 s per-shot guidance, but remain reading holds with continued camera travel, not frozen frames. Kept deliberately for the final counts and command; not represented as a full motion-gate pass. |
| SHA-256 / file type | Docs and site MP4, poster and VTT are byte-identical regular files. No absolute delivery symlink or corrupt `rendered-film.mp4` remains. MP4 SHA-256: `81617307d5902bba99ecb98020a2eae722d5b4c7a116830e4007f2c63766e5de` |
| Poster | Newly extracted at 44 s from the repaired film; 1920×1080 JPEG, 166,681 bytes |
| `.venv/bin/python -m pytest -q tests/test_release_media.py` (repository root) | **8 passed in 0.56 s** |
| Chromium 156 / Puppeteer HTML5 playback over local HTTP | **Played successfully, no media error**; `videoWidth=1920`, `videoHeight=1080`, `duration=68`, `currentTime` advanced to 0.477332 s. Muted browser check; not an audio listening review. |
| `node --check film.js`, `node --check render.mjs`, `bash -n build.sh`, `bash -n verify.sh` | **Exit 0** |
| `git diff --check` (repository root) | **Exit 0** |

Fourteen full-resolution scene stills and a further 136 half-second-offset mid-animation samples were reviewed: perspective, occlusion, model motion, large text and disclosure are present, with no cropped layouts or blank scenes. This is sampled visual inspection plus an all-frame automated check, not a claim that a human watched the film twice in real time.

### Known quality limits

This is a deadline-repaired, stylized true-3D film, not a photorealistic native-HD hardware render. The weakest visual aspect is the enlarged 640×360 physical stage, especially diagonal rails and the orange barrier; sharp native-HD typography keeps the evidence and command readable. Shadow mapping is disabled, although the textured contact shadows remain. Only fast mechanics receive two temporal samples; this does not meet the playbook's eight-sample blur ideal. There are no clickable app controls in this conceptual hardware scene, so real-app screenshot diff and click-frame audit do not apply. The evidence is operator-captured and dated; the film does not rerun the cluster, establish arbitrary-app correctness, or present this hardware as a real appliance.
