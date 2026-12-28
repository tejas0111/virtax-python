# Real-cluster terminal recording: 180 seconds or less

**[Flagship proof film](demo/winning-proof.mp4)** — 87 s (1:27) product-release motion reconstruction of real cluster evidence (1080p H.264 + AAC neural narration). [Transcript](demo/winning-proof/transcript.txt) · [Captions SRT](demo/winning-proof/captions.srt) / [VTT](demo/winning-proof/captions.vtt) · [Notes and sources](demo/winning-proof/REPORT.md). The proof film is a motion reconstruction of saved real-cluster evidence from the 26 Dec 2026 virtax 0.1.21/rules-10 run (its numbers are 26 Dec data; the latest 28 Dec 2026 0.1.25/rules-13 numbers are in `evidence/cluster-2026-12-28-0125/`); it is not a screen recording.

An earlier 158 s 1080p typeset terminal replay of the 26 Dec 2026 real-cluster
run is at [`demo/real-cluster-proof.mp4`](demo/real-cluster-proof.mp4)
([transcript](demo/real-cluster-proof-transcript.txt),
[notes](demo/real-cluster-proof-notes.md)); it replays captured commands and
output verbatim with waits omitted and labelled, plus one fresh `doctor` call.
It is not continuous screen footage. For a live capture, record this on a
connected virtax cluster when one is available. The 58 s and
89 s fake-plane films are overviews only. The proof is the terminal recording:
show the commands, the cluster's responses and the actual outcomes. The values
below are expectations, not measurements from this sandbox.

## Before recording

- From the repository root, activate the environment with the SDK installed.
  [Configure the cluster](RUNNING_ON_A_CLUSTER.md) off camera. Set `VIRTAX_API`,
  `VIRTAX_API_KEY` and, if needed, `VIRTAX_CA`. Disable shell tracing, clear
  the screen and never display the key, environment dump or shell history.
- Use an interactive shell without `errexit` so expected exit 1 results stay
  visible. Run commands individually. Do not use `--simulate`.
- For the [capacity check](CAPACITY.md), replace the two `points[].point`
  values in a local working copy of `examples/capacity-fleet.json` with distinct
  real `pnt_…` IDs from this cluster with the same positive `shape.memory`.
  Keep the fork counts at four and two if you use the six-fork caption.
- Use a large terminal font. The times below are **edited screen time**, not
  runtime estimates. Trim idle waits with a visible “wait shortened” caption;
  retain the command, result and any measured timings from the same run.

## 0–30 s · Identify the cluster and check the API

**0–12 s:** Show the build and the SDK's connection and leader checks. If `vx`
is not installed, use `doctor` alone.

```bash
vx cluster version
python -m virtax_flow doctor
```

**12–30 s:** Hold on the pass/fail summary and any failed checks.

```bash
python -m virtax_flow conformance
```

- **Voiceover:** “This is the cluster build and leader. These checks exercise
  the control API on that endpoint.” Read the actual pass count.

## 30–90 s · Inspect a resumed guest and reproduce a lost update

**30–55 s:** Show `IDENTICAL` or `DIFF`, process and socket counts, RSS delta
and changed-file count. The command hashes `/etc/hostname` inside the guest.

```bash
python -m virtax_flow state-fidelity --paths /etc/hostname
```

- **Caption:** “Guest state before capture vs. a fork resumed from the point.”
  Explain any observed differences rather than inferring equality from exit 0.

**55–90 s:** Keep the witness and adjacent passing/failing orders together on
screen. Print the exit code immediately after the command.

```bash
python -m virtax_flow schedules examples/schedules-lost-update.json
printf 'schedules exit: %s\n' "$?"
```

- **Expected exit 1:** 2 pass, 4 fail across 6 legal schedules. Point to the
  adjacent swap that moves a read before the other actor's commit.
- **Voiceover:** “Both actors read the same counter value. Two commits leave
  only one increment.” Use this explanation if the witness confirms it.

## 90–150 s · Check rollback, hooks and placement

**90–112 s:** Show the new and old reader columns together. Highlight the
first incompatible boundary and the later recovery.

```bash
python -m virtax_flow horizon examples/horizon-rollback.json
printf 'horizon exit: %s\n' "$?"
```

- **Expected exit 1:** `rollback-window`. The old reader misses `order-42` at
  boundary 2 and sees it again after backfill at 3. Check that the new reader
  passes throughout before attributing the failure to rollback.

**112–130 s:** If `virtax-flow` is registered, run the strict hook check:

```bash
python -m virtax_flow guest-hooks
```

- **Caption:** `verified` requires `before-capture`, `after-start-from-point`
  and `after-wake`. Show all three. If the service is absent, use
  `python -m virtax_flow guest-hooks --optional` and label `unavailable` as
  “Service not registered; hooks unverified.” The strict command exits 3
  for an unavailable service.

**130–150 s:** Show the real JSON `decision` and one placement, shortage or
issue that explains it. This separate operator check is outside the live proof.

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json
printf 'capacity exit: %s\n' "$?"
```

- **Voiceover:** “Can six warm forks fit now and after any one candidate
  worker disappears? This reads inventory without reserving or starting VMs.”
- **Exit codes:** 0 `fit`, 1 `deficit`, 2 `invalid`, 3 `unknown`. If suitable
  points are missing, say so; placeholder IDs cannot demonstrate capacity.

## 150–180 s · Locate the bad migration step and close

**150–172 s:** Show the cluster scenario, point budget and actual result.

```bash
python -m virtax_flow bisect examples/bisect-cluster-scenario.json --api "$VIRTAX_API" --max-points 4
```

- **Caption:** “Eight migration steps, at most four points.” The scenario
  expects step 6, which writes `/tmp/broken`. Read the reported strategy,
  culprit and work counts rather than quoting the fake-plane film.

**172–180 s:** Hold on the result. If you also recorded `./scripts/prove-live.sh`
on this cluster, show its actual final `Wrote` line listing the [twelve JSON
reports](FINAL_HANDOFF.md). State the hook status separately. Actions also
provides `cluster-info.txt`; the local script does not.

**If a command fails unexpectedly:** keep the real error and exit code visible,
label the affected claim unverified and skip dependent shots. If you fix the
problem, record the retry and identify it as a retry. Never substitute a
simulated transcript or present a partial proof as a successful run.
