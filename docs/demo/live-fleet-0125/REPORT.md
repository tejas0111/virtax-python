# Live-run film — actual screen recording of the 29 Dec 2026 virtax 0.1.25 run

[Watch the film](live-fleet-0125.mp4) (1:49, 1920×1080, H.264 + AAC) ·
[Transcript](transcript.txt) · [Captions SRT](captions.srt) / [VTT](captions.vtt) ·
[Run JSON](live-transaction-fleet.json)

This film is **an actual screen recording**, not a motion reconstruction. It
shows an xterm/tmux session on the 8 vCPU / 32 GiB single-node KVM host
(`wide-bay`), captured with `ffmpeg x11grab` while `virtax-flow doctor` and
`scripts/live_transaction_fleet.py --progress` ran against the real virtax
0.1.25 cluster (build `14b855de77d891b0`, rules 13, 2 members `worker-0` +
`ingress-0`, one worker; guest service image digest
`sha256:1ad7bd7d4a74f813646d6b8be24898a117ef60bf451226fcc040932a35c4bc3d`).

## What the live run showed

The committed [run JSON](live-transaction-fleet.json) is the output of the
recorded command. On this run (a separate live run from the checked
`evidence/cluster-2026-12-28-0125/` bundle; counts vary per run):

| Claim | This run |
| - | - |
| Status | `consistent`, cleanup ok, 0 errors, **332.4 s** |
| Independent back-to-back points | web / db / cache ledgers **6 / 38 / 46** in **1.244 s**; all but one of 50 capture-window acks missing from the earliest tier; next order **7 rejected** |
| Staggered independent points | torn; **1,306** acknowledged orders missing (2,741–4,046 range); next order **2,741 rejected** |
| Fleet Cut window | **1.961 s**; **11** acknowledgements and **1** busy refusal; **10** of the 11 acks in the restored ledgers (pre-cut 5,446 → restored 5,456) |
| Restored ledgers | **5,456** on all three tiers, equal; strict prefix of **7,303** post-Resume orders |
| Fresh stack after restore | accepts and persists order **5,457** on every tier (exit 0) |

Guarantee boundary: the cut window recorded 11 acknowledgements; 10 are in the
restored ledgers (orders 5,447–5,456, timestamps 0.000–0.177 s after the first
in-window ack) and the 11th (order 5,457, timestamped 1.939 s after the first
in-window ack and 0.019 s before the cut call's 1.958 s return) is outside the
restored prefix. (The 1.939 s and 1.958 s figures come from different time
origins, so their small difference is not an independent Resume timestamp.)
Admission is closed until Resume, so this is a post-Resume write outside the
captured point, rolled back by the restore — it is then the fresh-stack next
order 5,457. The JSON records client timestamps, not an independent Resume
timestamp (a consistency pattern). Fleet Cut protects
orders acknowledged before admission closes at Quiesce; the horizon experiment
is a separate SQLite schema-migration compatibility check, not evidence about
post-Resume writes.

## Editing disclosure

- Real-time wait skipped: on this loaded shared host the four microVM guests
  took about 136 s to boot. The film omits raw 0–4 s, plays raw **4–18 s** at
  **1.5×**, cuts to a labelled "real-time wait skipped" card (skipping raw
  18–128 s), then plays raw **128 s to the end** at **2.5×**. Terminal output
  is unedited; the only overlay is the persistent
  `ACTUAL SCREEN RECORDING · 1.5× then 2.5× SPEED` bar, burned captions and
  cards. Audio is synthesized narration (Edge TTS `en-US-AndrewNeural`) with
  the project's procedural score.
- The recording shows the `--progress` stderr stage lines added for this run
  (`scripts/live_transaction_fleet.py --progress`); stdout remained the pure
  JSON summary shown at the end.
- One back-to-back progress line is wider than the 148-column terminal and is
  clipped on screen after "49 of 50 capt"; its full fields are in
  [live-transaction-fleet.json](live-transaction-fleet.json) and the burned
  captions state them.
- The 148-column xterm was captured at 1600×900 via `Xvfb :99` + `ffmpeg
  -f x11grab` on the host, then scaled and letterboxed to 1920×1080.

## Integrity

[`MANIFEST.json`](MANIFEST.json) records SHA-256 for the committed artifacts:
run JSON, edited film, the raw x11grab capture (`raw-capture.mp4`, 8.2 MB,
1600×900 at 15 fps), transcript, captions, this report and `make_film.py`.
Verify with `python scripts/verify_evidence.py --film` → `PASS: film artifacts,
8 hashed files, build 14b855de77d891b0`; the command also runs the same
`transaction-fleet` validation on this run's JSON as on the evidence bundles.

## Rebuild

`work/` is ignored by git; copy the committed `raw-capture.mp4` and
`live-transaction-fleet.json` into `work/`, then:

```bash
python3 make_film.py   # needs Pillow, ffmpeg, ffprobe, edge-tts (network for new TTS)
```

The 87 s `../winning-proof-0125.mp4` remains the summary motion reconstruction
of the checked 28 Dec evidence bundle.
