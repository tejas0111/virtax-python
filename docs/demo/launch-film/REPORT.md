# One cut. Three matching ledgers.

Native-1080p, 60 fps editorial launch film for **virtax-flow**. No WebGL, 3D renderer, hardware mockup or enlarged low-resolution video layer is used.

- [Watch the finished film](../../../site/assets/launch-film.mp4)
- [1920×1080 poster](../../../site/assets/launch-film-poster.jpg)
- [English descriptive captions](../../../site/assets/launch-film.vtt)
- [Finished-file checks and SHA-256](verified.txt)
- [Scene contact sheet](key-stills.jpg) · [227-frame audit sheet](contact.jpg)

## Editorial direction

The film leads with the actual restored-row result, explains why independently captured state can disagree, and follows the admission fence through drain, barrier, capture and resume. It then proves both equality and useful fresh writes, separates the newer server-release checks, and ends on a command a viewer can run without credentials.

The chosen direction is **warm editorial / evidence in motion**, rather than a terminal-only walkthrough or a geometric 3D metaphor. Paper `#f4f1ea`, ink `#1e1b16`, signal `#e06a3d` and sage `#41634f` follow the supplied direction. Signal is used for large graphical bars and moving row markers, never small low-contrast text. Newsreader gives the real numbers weight; Inter carries explanations; IBM Plex Mono carries commands and source labels. The local site font files and their OFL licences are retained in `site/assets/fonts/`; no web font request is needed.

Three devices replace the old hardware-stage approach: large native-resolution measured totals; a five-stage admission/barrier schematic with moving rows; and cropped, unmodified pixels from the actual Proof Lab. Five paired comparisons, native number interpolation, a moving ledger-row reading rail, gentle camera travel, quintic entrances and masked paper-edge transitions keep the picture moving without inventing telemetry. Reading rails and packet movement are schematic, not additional measured events.

## Story and claims ledger

All workload values below are operator-captured observations on one worker, not external attestation or an arbitrary-application guarantee. Synthetic order payloads were written to **real SQLite WAL databases on the recorded real cluster**. The film does not rerun that cluster.

| Film time | Claim / visible action | Source and qualification |
|---|---|---|
| 00–07 | 42,112 matching rows per tier; 41,984 pre-cut acknowledgments; eight concurrent clients; 30 Dec 2026 | [Concurrent run report](../concurrent-2026-12-30/REPORT.md); `python3 -B scripts/verify_evidence.py --concurrent --explain` was rerun for this build; exact output in [verifier-output.txt](verifier-output.txt). Server **0.1.25 / rules 13**, client source synced to 0.1.27. |
| 07–12 | All five immediate pairs diverged; actual restored web/cache and db totals shown | Same report and verifier: 921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774. Five observations on one stream, explicitly not a failure-rate estimate. Paired graphic strokes mark disagreement, not a shared quantitative axis; the printed numbers are authoritative. |
| 12–17 | Spaced restore 135/135/276; db-log repair reaches 276/276/276; four window acknowledgments remain unrecovered | Same recorded run. Animated bar interpolation illustrates repair; intermediate interpolated numbers are a motion transition, not new measurements. |
| 17–23 | Close admission, drain active writes | [Fleet Cut architecture](../../ARCHITECTURE.md), [coordinator implementation](../../../src/virtax_flow/fleet.py), [application fence](../../FENCE_ADAPTER.md). Schematic sequence, not measured packet timing. |
| 23–29 | Pause cooperating writers; capture both data guests behind the barrier | Same architecture and 30 Dec report. Web/cache shared Guest A; db used Guest B; client guest was separate. The application must enforce the fence. |
| 29–34 | 27 busy refusals; actual Proof Lab view | Same report and verifier. [Fresh native-1920×1080 screenshot](proof-lab-fleet.png) of local `site/proof-lab.html`, with recorded step 7 selected. [Capture metadata](capture-meta.json). No simulated replay/fake-plane page is presented as a live cluster. |
| 34–41 | 41,984 pre-cut + 128 window acknowledgments = 42,112 rows per tier; equal IDs and payload SHA-256 | Same report and verifier. This is the recorded window result, **not a promise to preserve writes admitted after Resume**. Animated count-ups settle on these measured results. |
| 41–48 | Fresh servers accept 64 additional orders, zero errors; 42,176 equal rows each | Same report and verifier. Fresh processes from restored files over the restored network path, not continuation of an existing TCP connection. |
| 48–55 | Separate 31 Dec 0.1.27/rules-15 checks: conformance 13/13; live transaction and Fleet Cut consistent; three recovery drills recovered | [31 Dec evidence](../../../evidence/cluster-2026-12-31-0127/README), `conformance-0127.json`, `live-transaction-0127.json`, `fleet-cut-0127.json`, `fleet-recovery-0127.json`. Build `c4473dc9b62ba4b2`. Recorded JSON inspected, **not rerun by film build**. Live transaction had 64 pre-orders, 66 restored rows per tier and order 67 accepted. Not the eight-client SQLite experiment. |
| 55–61 | Offline verifier command; PASS; three file hashes and 13 agreeing progress events; actual Proof Lab | The command was run during capture; its output is replayed as labelled excerpts, not claimed to be a live shell. No install, cluster or credentials needed. Verifier checks integrity/meaning, not the operator's identity. |
| 61–68 | Repository, site, command; 1:49 recording and offline verifier in repo | Existing [actual 29 Dec screen recording](../live-fleet-0125/REPORT.md) is a separate historical run. **No footage from that recording is spliced into this cut**. The persistent footer and close explicitly disclose recorded single-worker motion reconstruction, not live telemetry. |

## Actual product pixels, not a mock dashboard

`capture.mjs` opens the actual current local Proof Lab in headless Chromium at **1920×1080**, device scale 1, waits for fonts and network idle, selects the real range control and saves spaced/Fleet Cut/fresh states. No site file is changed. These PNGs are pinned source assets, not stale supplied images. The two film appearances use the Fleet Cut state.

The film crops the real screenshot at **(370, 210, 1165, 655)** to emphasize its working console. The largest displayed crop, including camera travel, remains smaller than its source pixels. The UI is not redrawn, fabricated, upscaled or altered. Small text inside the screenshot is supporting context; large editorial captions carry all essential claims.

## Audio provenance

The user explicitly authorized retaining the project's original 68-second score. `score.m4a` is the retained original composition, copied unchanged from the earlier launch-film package; the local `score-source.mjs` retains its deterministic original synthesis source. The original composition is called **“Contact pair”**: tines, plucked bass, soft pad, brushed noise and short mechanical pair sounds. No protected recording, stock loop, external music, voiceover or sample was fetched or reconstructed. The score includes synthesized SFX; its existing internal cue placement is retained rather than falsely described as newly frame-matched foley.

`sound.sh` reproduces the supplied synthesis/mastering chain: 48 kHz stereo, static gain to a −16 LUFS target, a conservative look-ahead limiter and 224 kb/s AAC. The delivered score is not needlessly re-encoded: it is stream-copied into the final MP4. Its last **1.46 seconds fade cleanly**. Final audio meters, rather than a claim of human listening, are retained in `audio-meter.txt`.

## Rebuild

Tested stack: Node 22.23.3, Chromium 156, FFmpeg 7.1.6, puppeteer-core 24.37.2, Python with Pillow, NumPy and OpenCV. The Chromium flag `--no-sandbox` is only for this isolated trusted-local-source build environment. All large intermediates and dependencies stay outside the repository.

```sh
cd docs/demo/launch-film
export FILM_DEPS=/data/tmp/Codex/editorial-film-deps
npm install --prefix "$FILM_DEPS" --no-audit --no-fund puppeteer-core@24.37.2
# Optional: refresh actual UI captures and verifier stdout. The checked-in PNGs pin this cut.
node capture.mjs
# Optional: regenerate the authorized original score (otherwise use supplied score.m4a).
bash sound.sh
bash build.sh
node layout-check.mjs
node playback-check.mjs
python3 footer-check.py
```

`film.js` is a pure, fractional-timestamp 1920×1080 Canvas composition. No real-time animation loop, randomness or wall clock affects frames. `render.mjs` renders exactly **4,080 frames at i/60**, losslessly streams native PNGs directly to FFmpeg with backpressure, and encodes H.264 once. The first 1.05 seconds of each shot receive eight cut-aware temporal samples over a 180° shutter; slow subpixel camera travel afterward receives one sample. This adaptive sampling is an explicit optimization, **not a claim that every final frame used eight samples**. The output is yuv420p, TV-range BT.709 with explicit H.264 VUI tags, CRF 20 / preset fast, plus `+faststart`.

`finish.sh` muxes the authorized stereo AAC unchanged, extracts the 3-second 1080p poster, installs the descriptive VTT and runs `audit.py`. Set `FILM_OUT` to change the external picture intermediate. `FRAME_START` and `FRAME_END` permit deterministic partial picture renders. `node render.mjs 3 31 65` writes optional native PNG previews. It is not necessary to retain thousands of intermediates.

## QA interpretation

The final technical results, hashes and ffprobe JSON are in **verified.txt**. The visual QA includes every decoded frame for nonblank/duplicate checks, 227 review thumbnails, 11 full-resolution scene stills, OCR, and sampled optical flow. The descriptive VTT uses exactly the eleven scene intervals from the source timeline. `layout-check.mjs` probes canvas text bounds every sixth frame (680 timestamps); it does not pretend to inspect small text already contained inside the unchanged product screenshot.

Additional reproducibility evidence: `inputs.json` hashes the pinned composition, screenshot, score, captions and eight local WOFF2 font inputs. Two independent `node render.mjs 31 65` invocations produced byte-identical native PNGs at both timestamps. The render's PNG decoder and filter thread counts are explicitly bounded to one, preventing the image-pipe decoder stall observed during an earlier rejected attempt. `audio-samples.json` records zero decoded samples at full scale and a last-100-ms RMS of −75.1 dBFS. Nobody has listened to this cut yet; muted browser playback and numerical audio inspection do not establish perceptual audio quality.

Deliberate departures from the general film template: 68 seconds follows the assignment rather than its default 40–60 seconds; CRF 20 follows the <40 MB delivery budget; actual 1× native-1080p captures remain at or below their source size rather than being enlarged Retina captures; two requested signal/verification colors are retained; no voiceover or 3D means their associated gates are not applicable. Essential facts are carried by the large editorial text, with supporting source/version/disclosure lines deliberately denser. Optical-flow values include the large still paper background and are diagnostic, not claimed to meet a camera-heavy 3D motion threshold. No claim is made that the inherited SFX were newly synchronized or that limiter activation was measured.

## Finished-file results — 31 Dec 2026, 22:14 UTC (footer-corrected delivery)

**PASS.** `python3 -u audit.py` exited **0**, with the following observed stdout:

```text
PASS: 4080 frames; 1920x1080 60 fps H.264/BT709/yuv420p; AAC 48k stereo; decode exit 0; 0 proxy duplicates; 16431333 bytes
```

| Check | Observed result |
|---|---|
| Finished MP4 | **68.000 s**, **16,431,333 bytes** (16.43 MB / 15.67 MiB), **1920×1080**, constant **60/1** nominal and average frame rate, **4,080 frames** |
| Picture | H.264 High, yuv420p, TV-range BT.709 primaries/transfer/matrix, native composition and lossless PNG pipe |
| Sound | AAC stereo **48,000 Hz**, 68.000 s; integrated **−16.1 LUFS**, **6.0 LU** LRA, **−2.7 dBTP**; `audio-meter.txt` |
| Full decode | `ffmpeg -nostdin -v error -xerror -i site/assets/launch-film.mp4 -f null -`: **exit 0**, empty error output |
| Streaming | Top-level atoms `ftyp`, **`moov` before `mdat`**: faststart PASS |
| All-frame audit | 4,080 nonblank decoded frames, **0 exact consecutive duplicates** at the 480×270 audit proxy, longest exact duplicate run **0.000 s**; minimum mean absolute interframe difference **0.0762** / 255; `motion-summary.json` and `flow.csv` |
| Captions | Eleven scene-aligned intervals, exact 0–68 s, no overlap; delivered VTT byte-identical to source; browser parses **11 cues** |
| Browser | `node playback-check.mjs`: **exit 0**; Chromium decoded native dimensions, advanced to **1.017186 s**, successfully sought **7, 31 and 65 s**, no media error; final English cue active at 65 s; `playback.json` |
| Corrected scene footer | `python3 footer-check.py`: **exit 0**; decoded MP4 at **52 / 57 / 63 / 67 s** reads **09 / 10 / 11 / 11**, confirmed by OCR and visual review; [footer review](footer-review.png), [machine results](footer-check.json) |
| Source layout | `node layout-check.mjs`: **680 samples**, **0 text overlaps**, **0 safe-area violations**; `layout-audit.json` |
| Text contrast | Ink **15.215:1**, muted **5.875:1**, sage **5.962:1** against paper; signal orange is graphical fill only; `contrast.json` |
| Poster | Freshly extracted at 3.000 s from the delivered MP4, **1920×1080** |

### Inspected output, not just metadata

Reviewed the finished-file **227-frame `contact.jpg`** and **11-scene `key-stills.jpg`**, plus eight decoded full-resolution stills at **3, 9, 15, 26, 38, 45, 58 and 65 seconds**. Large numbers and typography remain crisp; no text collision, clipped title or unwanted empty composition was observed at these samples. The barrier queue, actual Proof Lab pixel crop, row-total arithmetic, separate dated recheck and readable final URLs were specifically checked. `ocr.txt` retains OCR from all eleven native scene stills. The paper masks at exact cut boundaries are intentional. Small source text within the actual app screenshot is supporting context, not the only presentation of an essential claim. This is an inspected sample review plus automated all-frame checks, **not a claim of human full-film audiovisual playback**.

### Delivery integrity

```text
SHA-256 site/assets/launch-film.mp4
f4c262924d6a93db184275d7ca24b2f1c82f3758241ba34ff1bad929553c828d
```

Poster, captions and authorized score hashes, complete ffprobe JSON, decode result and audio-meter summary are in `verified.txt`. Poster, source captions and delivered VTT remain **byte-identical** to the prior delivery (`sha256sum -c /data/tmp/Codex/launch-film-footer-before.sha256`: all three OK).

### Final judge-review correction

Judge review found that the footer's scene-number expression clamped the last three scenes to `09`. Replaced only that formatting expression with `String(n+1).padStart(2,'0')`, updated its pinned input hash, and reran **`bash build.sh` through its complete `audit.py` stage** successfully. The MP4, ffprobe/hash record, all audit stills/sheets, OCR, motion and audio diagnostics are regenerated from the corrected delivery. The story, timeline, score, captures and captions are unchanged. Scene 09 occupies **48–55 s**, scene 10 **55–61 s**, and scene 11 **61–68 s**; therefore 57 s correctly displays **10**, not 09. Reviewed the regenerated eleven-scene sheet and four decoded footer crops; the 10/11 labels are clear and aligned. `tests/test_release_media.py` adds a source regression; its integrity test derives the MP4 hash dynamically, so no hardcoded old SHA required replacement. Full-frame native decoded samples are retained as `footer-frame-52.jpg`, `footer-frame-57.jpg`, `footer-frame-63.jpg` and `footer-frame-67.jpg`.

Footer OCR initially confused the monospaced zero with `@` and the double-one with `141`; the check now uses full-line OCR plus a digits-only isolated-number fallback. The saved review crops were also inspected directly, so OCR is not the sole evidence.

Post-replacement verification: `python3 -m pytest -q tests/test_release.py tests/test_release_media.py tests/test_site.py` — **27 passed in 2.50 s**; `python3 -m ruff check tests/test_release_media.py` — **All checks passed**. Delivery hashes, pinned input hashes, caption byte identity and report-link assertions passed. Scoped `git diff --check` passed after removing trailing spaces from FFmpeg's progress lines in the saved meter logs; the audit formatter now normalizes those spaces without changing measurements. `python3 -m py_compile docs/demo/launch-film/audit.py docs/demo/launch-film/footer-check.py` passed. No README or CONTRIBUTING edits were made for this correction.

### QA delay and repair

The initial `finish.sh` did not fail in muxing: its audit was silently spending minutes inside Tesseract's default threaded OCR. A second invocation inadvertently duplicated it. Both own audit trees were stopped, `OMP_THREAD_LIMIT=1` and a 120-second per-command bound were added, and one clean audit then exited 0 and produced every referenced artifact. This changed **QA tooling only**, not composition or encoded media. Browser QA's local server lacked an HTML content type, and its original wall-clock sleep was fragile under concurrent decoding. The server header and media-progress wait were corrected; final browser playback, seeks and cue parsing passed. No claim is made that earlier interrupted shell exits were passes.
