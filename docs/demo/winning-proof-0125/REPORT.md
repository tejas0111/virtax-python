# Virtax Flow product release film — 0.1.25 / rules 13

> **Run scope:** This film depicts the 28 Dec 2026 virtax 0.1.25/rules-13 run (build `14b855de77d891b0`), backed by the 24 JSON reports in `evidence/cluster-2026-12-28-0125/`. The earlier 26 Dec 2026 0.1.21/rules-10 export is no longer shipped ([retained notes](../winning-proof/REPORT.md)); its numbers differ.

Historical export no longer shipped. Retained sources: [Timed transcript](transcript.txt) · [Captions](captions.srt) / [VTT](captions.vtt) · [Storyboard data](scenes.json)

Verified export: 87.000 seconds, 4837194 bytes. H.264, 1920×1080, 24 fps, yuv420p, 2,088 frames; stereo AAC at 48 kHz. Full audio/video decode passed. Narration uses Edge TTS, `en-US-AndrewNeural` (rate `+2%`). Source assertions, stream metadata, full decode and a review frame are verified by `check.py`.

This is a narrated motion reconstruction of saved real-cluster evidence. The animated order stream, counters, topology and timing illustrate captured results; they are not live telemetry or a screen recording. The persistent on-screen label reads `REAL CLUSTER EVIDENCE · MOTION RECONSTRUCTION`.

## Story beats

1. Hook: your app was healthy; your rollback lost a customer’s order.
2. Product: Virtax Flow proves what survives a rollback.
3. Topology: three guests (web, db, cache) handle orders; an outside client remembers every confirmation.
4. Tear: separate checkpoints stop each ledger at a different order.
5. Back-to-back independent captures: restored web=6 / db=34 / cache=42 across a 1.044 s span; the earliest tier lost all 43 of 43 capture-window acknowledged orders (all 6 pre-capture acks survived).
6. A fresh stack tries order 7: rejected as out of sequence, unchanged.
7. Split screen: Fleet Cut pauses writes across all three guests; ledgers now match.
8. Every order confirmed before the cut survives — 5,396.
9. The next order sticks on all three tiers at 5,405.
10. Restored forks wake their stopped processes and accept order 209 over TCP equally on all three tiers (208 → 209); the original fleet keeps advancing (304 → 881).
11. Paired benchmark: 10 alternating-order trials; separate restores disagreed on 4 first reads; Fleet Cut matched 10/10. Medians 1.423 s vs 2.220 s.
12. SQLite migration rollback: the new reader always passes.
13. Boundary 2: the old reader cannot see `order-42`.
14. Boundary 3: backfill recovers it, but leaves a gap.
15. Dual write: both readers pass at every boundary.
16. Three coordinator SIGKILL recovery drills (preparing, capturing, resuming) all recovered with writers advancing.
17. Offline verifier: `PASS: 24 JSON files passed, build 14b855de77d891b0`.
18. Close: repository, live site and evidence paths.

The staggered-capture arm is also part of the underlying evidence: independent points restored 2,672 / 3,347 / 4,011 and missed 1,337 acknowledged orders (IDs 2,673–4,009).

## Exact evidence used

All from `evidence/cluster-2026-12-28-0125/` (24 JSON files verified by `scripts/verify_evidence.py`):

- `transaction-fleet.json`: back-to-back control ledgers `web 6 / db 34 / cache 42` across a 1,044.307 ms span; 43 of 43 capture-window acknowledgments missing from the earliest tier (0 of 6 pre-capture acks missing; 49 end capture acks); fresh stack rejected order 7 out of sequence unchanged. Separate staggered arm: 1,337 missing (IDs 2,673–4,009), ledgers 2,672 / 3,347 / 4,011, fresh stack rejected 2,673. Fleet Cut `cut_id` `e74d136e974b490cba65b66ad9942072`: restored equal at 5,404 on all three tiers, covers all 5,396 pre-snapshot acknowledgments, prefix of 7,258 post-Resume orders, and next order 5,405 accepted on all tiers.
- `fleet-cut.json`: three guests quiesce and resume (`consistent`, `cleanup_ok`, `application_consistency: unverified`); restored epochs equal; writers advance after resume.
- `fork-continue-live.json`: real forks from all three cut points restored equal at 208, stopped before Resume, resumed via the guest service and accepted order 209 over TCP on all three tiers (equal at 209); original fleet advanced 304 → 881; cleanup ok.
- `fleet-paired-benchmark.json`: 10 alternating-order trials (odd independent→fleet, even fleet→independent); independent first-read divergence 4/10, Fleet Cut equal 10/10; median total 1.423 s vs 2.220 s. Metric is first-read epoch disagreement, not a pure capture-time tear rate.
- `horizon-sqlite.json`: boundary 2 old reader misses `order-42`; boundary 3 backfill recovers it; dual-write repair passes all four boundaries for both readers.
- `fleet-recovery-live.json`: three SIGKILL drills in preparing, capturing and resuming; all recovered with writers advancing.

## Rebuild

From this directory, with Python 3, Pillow, FFmpeg/FFprobe, and network access for voice synthesis:

```sh
python3 capture.py
python3 audio.py
python3 render.py
python3 check.py
cp work/launch.mp4 ../winning-proof-0125.mp4
```

`work/` holds temporary narration, PCM, frames and the rendered launch file. The renderer uses `../film/fonts/` and `../film/score.wav`. `check.py` reruns source assertions, checks stream metadata, decodes the full movie and writes `work/check.jpg`.

## Sources

- Saved real-cluster bundle: `evidence/cluster-2026-12-28-0125/` (24 JSON files, `PASS: 24 JSON files passed, build 14b855de77d891b0`)
- Storyboard data: `scenes.json`
- Timed transcript, captions and script: `transcript.txt`, `captions.srt`, `captions.vtt`, `capture.py`, `audio.py`, `render.py`
- Film: `docs/demo/winning-proof-0125.mp4` (site copy `site/assets/winning-proof-0125.mp4`)
- Earlier 26 Dec 2026 0.1.21/rules-10 film: `docs/demo/winning-proof.mp4` ([report](../winning-proof/REPORT.md))
- Repository: <https://github.com/tejas0111/virtax-python> · Site: <https://tejas0111.github.io/virtax-python/>
