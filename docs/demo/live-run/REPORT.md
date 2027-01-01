# Archived terminal run: transaction passed, recovery failed

[Corrected screen notes](transcript.txt) · Raw recording not retained in this checkout

**Do not use this as a successful recovery demo.** At 01:09, the single-guest
`live_transaction.py` output shows `torn: true`, `fleet_consistent: true`,
`cleanup_ok: true` and 54.94 seconds. At 01:43, `live_fleet_recovery.py`
shows `ConflictError: wrong-phase` and a Hooks cleanup error. The closing
"live run complete" is an unconditional echo. Neither the root cause nor
successful cleanup of this failed attempt was established by the archived video.

The JSON files beside this note are **different runs**: their transaction
reports 55.73 seconds and their recovery reports success. They are not the
recorded commands' output. The successful [three recovery drills](../../../evidence/cluster-2026-12-26/fleet-recovery-live.json)
in the verified bundle are separate again. The 22-report check on screen
predates the fork and session additions to today's 24-report bundle.

## Recording details

26 Dec 2026, virtax 0.1.21 build `8c7846ee18fee6db`, rules 10, one worker.
Xvfb, tmux, xfce4-terminal and ffmpeg x11grab captured the terminal. The
raw capture was cropped to its 800×456 terminal, scaled 2×,
labelled and packaged as 1920×1080 H.264, 30 fps + silent AAC, 139.87 s.
No time compression. Neither the raw capture nor its edited export is retained
in this checkout. The transcript and JSON records remain; the JSON records are
separate runs as noted above. Use [capture.sh](capture.sh) to generate a new
host-specific terminal capture, not to recover the original recording. Its
generated raw video is ignored by git.

The scripts here are host-specific production tools, not a quickstart.
The original script used fixed sleeps, typed its build header and echoed
completion unconditionally. See `c9bca84` for that version. For portable
reproduction use [Fleet Cut](../../FLEET_CUT.md) instead.
