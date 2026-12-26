# Virtax real-cluster proof

`real-cluster-proof.mp4` · 02:38 (148 s terminal + 10 s close). Silent H.264. Exact commands, scene start times, durations and stdout: `transcript.txt`. Editable storyboard and source: `real-cluster-proof-src/` (`transcript.json`, `capture.py`, `render.py`). To render offline, run `python3 render.py` there with Pillow and FFmpeg; fonts are copied from `docs/demo/film/fonts`.

`python3 capture.py` refreshes the JSON from the box via `/data/tmp/opencode/boxssh` in `~/virtax-proof` using its virtualenv. Only `python -m virtax_flow doctor` queries the cluster afresh. It reported 10.40.14.123:7400, build 8c7846ee18fee6db, rules 10 and ctl-0. Version 0.1.21 is supplied metadata. The other commands read the existing proof run. Every JSON report and `proof3.log` matched `evidence/cluster-2026-12-26/` by SHA-256 at capture (see `hashes.txt`), and local re-execution of every file query produced identical stdout.

- Conformance timestamp 2026-12-26T12:32:06+00:00: 13 passed, 0 failed.
- Guest source mch_6db01f24359e02fafbd9 → fork mch_e36ef76e82cd8f592365. Four successful audit events (with real `true` hook commands in guest-hooks-commands.json), cleanup OK.
- Fleet cut ce88716a9d114d8a80dcd95c5d24b062: 83.412882042001 s. Three points; fence/live/restored/restored-live epochs 168/176/168/169, 88/93/88/89 and 9/11/9/10. Cleanup OK.

This is a typeset terminal replay, not continuous footage. The prompt, titles, emphasis, pacing and captions are editorial. The movie omits original execution waits and shows selected log lines 6–32, selected JSON fields and the file listing. Other experiments are listed only. The source run's full wall time is not inferred. No repo changes or commits.
