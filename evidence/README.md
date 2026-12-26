# Real-cluster evidence — 26 December 2026

Ten JSON reports written by one run of [`scripts/prove-live.sh`](../scripts/prove-live.sh)
against a real single-node virtax 0.1.21 cluster (KVM box: Linux 6.18.0-boxd6,
2 vCPU / 8 GiB). The API key was passed through the environment and is not in
this directory. `proof3.log` is the complete command output of that run;
`cluster-info.txt` records the build, rules and member count read through the
SDK. Additional files after the ten reports are explicitly labelled below.

| Field | Value |
| - | - |
| Cluster build | `8c7846ee18fee6db` (rules 10) |
| Members | 2 (leader `ctl-0`) |
| Guest service | `virtax-flow` mounted from `ttl.sh/virtax-flow-guest-de559c4d32cdad15:2h` |
| Run finished | 2026-12-26 12:41 UTC |
| Repo state | committed on `main` with the proof in commit `9f60e37` |
| Invocation | `VIRTAX_FLOW_GUEST_SERVICE_IMAGE=<image> ./scripts/prove-live.sh`; full log in `proof3.log` |

| Artifact | Real-cluster result |
| - | - |
| `conformance.json` | **13 passed, 0 failed** semantic checks |
| `benchmark.json` | 3 rounds, medians: cold boot **1.815 s**, capture **0.168 s**, disk copy **0.005 s**, start from point **0.044 s** |
| `differential.json` | Live dual-SDK check: our client and official `virtax` 0.1.21 observed identical values for all 14 compared fields (`differences: {}`) |
| `bisect.json` | `first_bad=6`, `reproduced=true`, strategy `segmented`, 3 points for 8 steps, 95.8 s |
| `state-fidelity.json` | `identical=true` (0 process/socket/file changes, 0 KiB memory delta), `cleanup_ok=true`. The workload is a single idle `sleep` process; no listening sockets or configured files were present (`hostnames_differ=true` is expected). |
| `lineage.json` | Event-derived live graph: 1,528 events, 395 nodes, 395 removed (separate from the 204-event simulated replay) |
| `schedules.json` | `status=violation`: **2 pass, 4 fail** across 6 legal orders, witness and adjacent swap recorded. The report warns prefix checkpoints may carry hook side effects; the separate uncached replay files below confirm both orders from a fresh root. |
| `horizon.json` | `status=rollback-window`: old reader breaks at boundary **2** and recovers at boundary **3** |
| `guest-hooks.json` | `status=verified`: `before-capture`, `after-start-from-point`, `before-capture`, `after-wake` (lifecycle dispatch, audit, cleanup) |
| `fleet-cut.json` | `status=consistent`: 3 machines, 3 points, quiesce+resume audit on all three. Restored fork keeps the cut in Hooks; fence/restored epochs **168 / 88 / 9** equal, restored writers advance after Resume to **169 / 89 / 10**, original live writers advance to **176 / 93 / 11**, `cleanup_ok=true`, 83.4 s |
| `state-fidelity-server.json` (additional) | Follow-up real run with the new `--workload server`: the guest runs a real listening Python server on TCP **18123** and seeds `/var/lib/virtax-flow-fidelity/state`. Fork diff: **identical**, 2 user processes (`sleep` pid 1, `python3` pid 2) with no pid changes, one LISTEN socket, unchanged file sha256, 0 KiB RSS delta, `cleanup_ok=true` |
| `guest-hooks-commands.json` (additional) | A later `guest-hooks` run using the updated verifier defaults (`true` for all three hook moments): all four audit entries executed a non-empty command with return code 0 (9–31 ms), `status=verified`, cleanup ok |
| `schedules-replay-fail.json` / `schedules-replay-pass.json` (additional) | Uncached fresh-root replays on the real cluster: witness order `A.read B.read A.commit B.commit` → fail (`/count='1'` expected `'2'`), passing neighbor → pass (`/count='2'`), both `cleanup_ok=true`, exit 1 / 0 |
| `capacity-gate.json` (additional) | Read-only N−1 gate on two real equal-1 GiB points (manifest `capacity-manifest.json`, demand 6 forks, 512 MiB margin): `decision=deficit`, exit 1, rules **10**, `warm_status=deficit`, `pool_status=deficit`, `issues=[]`. The single candidate worker `worker-0` reports **4** exact/known/possible slots; both points have `whole_on=[]`; the 2-cut shows 2 missing placed forks (4/6), and losing `worker-0` gives 6 missing. No resources leaked. |

`pytest -q -m cluster` on the same cluster passed **2 tests** (conformance and
Fleet Cut). The local hermetic suite passed **967 tests, 2 skipped** (the two
cluster tests). Fleet Cut was also run twice more sequentially on the same
cluster (both `consistent`, 3 points, cleanup ok, 83.8 s and 94.2 s).

A 158 s 1080p terminal film made from these captured outputs (typeset replay;
waits omitted and labelled; one fresh `doctor` call) is at
[`../docs/demo/real-cluster-proof.mp4`](../docs/demo/real-cluster-proof.mp4)
with its [transcript](../docs/demo/real-cluster-proof-transcript.txt) and
[provenance notes](../docs/demo/real-cluster-proof-notes.md).

## What this does and does not establish

Verified on real virtax hardware: the control API surface, typed errors,
disk/point/fork lifecycle, strict readiness, guest-service registration and
hooks with real commands, the three-machine Fleet Cut with a real writing
process stopped and resumed through guest hooks, restored forks that still own
the cut and advance after Resume, schedule and horizon failures, a real
capacity deficit with a min-cut explanation, and cleanup.

The Fleet Cut workload proves three independent guest writers are fenced at
their own epochs and restored equal; it does not prove a shared multi-machine
application transaction invariant (the TCP transaction demo still uses fake
point bookkeeping and real local processes/ledgers). Only one worker was
available for capacity, so the N−1 result is dominated by the baseline
shortage; multi-worker failure injection was not possible on this single-node
cluster. `state-fidelity.json` in the proof3 bundle uses an idle `sleep` guest; the
follow-up `state-fidelity-server.json` adds a real listening Python server and
seeded file hash (identical, socket preserved, cleanup ok) but is still a
small single-process workload, not a complex database.

The 54 s / 81 s launch films and the 204-event replay are fake-plane overviews;
the 158 s terminal replay uses real cluster output.

## Reproduce

On a cluster with `virtax-flow` registered (see
[`docs/GUEST_SERVICE.md`](../docs/GUEST_SERVICE.md)):

```bash
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat ~/virtax-live/.virtax-state/api-key)"
export VIRTAX_FLOW_GUEST_SERVICE_IMAGE=ttl.sh/virtax-flow-guest-de559c4d32cdad15:2h
./scripts/prove-live.sh
```

`VIRTAX_FLOW_GUEST_SERVICE_IMAGE` makes the script require `fleet-cut status=consistent`
and `guest-hooks status=verified` instead of accepting `unavailable`.
