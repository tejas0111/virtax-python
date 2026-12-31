# Virtax Flow product release film

> **Run scope:** This film depicts the 26 Dec 2026 virtax 0.1.21/rules-10 run; the latest 28 Dec 2026 0.1.25/rules-13 bundle is `evidence/cluster-2026-12-28-0125/` (numbers differ).

Historical export no longer shipped. Retained sources: [Timed transcript](transcript.txt) · [Captions](captions.srt) / [VTT](captions.vtt) · [Storyboard data](scenes.json)

Verified export: 87.000 seconds, 4826327 bytes. H.264, 1920×1080, 24 fps, yuv420p, 2,088 frames; stereo AAC at 48 kHz. Full audio/video decode passed. Narration uses Edge TTS, `en-US-AndrewNeural`.

This is a narrated motion reconstruction of saved real-cluster evidence. The animated order stream, counters, topology and timing illustrate captured results; they are not live telemetry or a screen recording. The persistent on-screen label reads `REAL CLUSTER EVIDENCE · MOTION RECONSTRUCTION`.

## Story beats

1. Hook: your app was healthy; your rollback lost a customer’s order.
2. Product: Virtax Flow proves what survives a rollback.
3. Topology: three guests (web, db, cache) plus one external client.
4. Back-to-back independent captures spanning ~4.1s: restored web=5/db=25/cache=45 and lost 110 orders acknowledged during the capture window from earliest tier, providing the fair control.
5. Spaced/staggered independent captures: missing 1,146 orders (IDs 2315-3460), ledger ends 2314/2885/3464, fresh stack rejected 2315.
6. A fresh stack rejects order 6 as out of sequence.
7. Split screen: back-to-back checkpoints (5 / 25 / 45) vs Fleet Cut (4,663 on all tiers).
8. All 4,649 pre-cut acknowledgments survive.
9. Fresh order 4,664 persists on all three tiers.
10. Restored forks: real forks of the three cut points wake their stopped processes through the guest service and accept order 210 over TCP, with equal ledgers (209 → 210); original fleet keeps advancing (325 → 336).
11. Paired benchmark: 5/10 independent divergences, 10/10 Fleet Cut matches. Medians 3.200s vs 4.784s.
12. SQLite migration: the new reader always passes.
13. Boundary 2: old reader misses `order-42`.
14. Boundary 3: backfill recovers it.
15. Dual write: both readers pass at every boundary.
16. Three SIGKILL recovery drills, all recovered.
17. Offline verifier: `PASS: 24 JSON files passed`.
18. Close: repository, live site and evidence paths.

## Exact evidence used

- `fork-continue-live.json`: real forks from all three Fleet Cut points restored equal at 209, stopped before Resume, resumed via the guest service and accepted order 210 over TCP on all three tiers (equal at 210); original fleet advanced 325 → 336; cleanup ok.
- `transaction-fleet.json`: back-to-back control ledgers `web 5 / db 25 / cache 45`; 110 of 111 capture-window acknowledgments missing from the earliest tier (0 of 4 pre-capture acks missing); rejected order 6 out of sequence unchanged. Separate spaced arm: 1,146 missing (IDs 2315–3460), ledgers 2,314 / 2,885 / 3,464. Fleet Cut restores `4,663` on all three tiers, preserves `4,649` pre-cut acknowledgments, and accepts fresh order `4,664` on all tiers.
- `fleet-cut.json`: three guests quiesce and resume; restored epochs equal; writers advance after resume.
- `fleet-paired-benchmark.json`: 10 trials; independent epochs diverged in 5; Fleet Cut matched in 10.
- `horizon-sqlite.json`: boundary 2 old reader misses `order-42`; boundary 3 recovers it; dual-write repair passes all four boundaries for both readers.
- `fleet-recovery-live.json`: three SIGKILL drills in preparing, capturing and resuming; all recovered with writers advancing.

## Rebuild

From this directory, with Python 3, Pillow, FFmpeg/FFprobe, and network access for voice synthesis:

```sh
python3 capture.py
python3 audio.py
python3 render.py
python3 check.py
cp work/launch.mp4 ../winning-proof.mp4
```

`work/` holds temporary narration, PCM, frames and the rendered launch file. The renderer uses `../film/fonts/` and `../film/score.wav`. `check.py` reruns source assertions, checks stream metadata, decodes the full movie and writes `work/check.jpg`.
