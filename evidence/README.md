# Real-cluster evidence

## Primary evidence — 30 December 2026 (concurrent SQLite v11)

[Report](../docs/demo/concurrent-2026-12-30/REPORT.md) · [Raw driver log (gzip)](../docs/demo/concurrent-2026-12-30/raw-run.log.gz)

Run `python3 -B scripts/verify_evidence.py --concurrent --explain` from the repository root.
The verifier checks the order and metrics of all 13 events in `raw-run.log.gz` against `concurrent-orders.json.gz`. ISO-8601 timestamps must include a time zone and never move backwards. It also compares the trailing stdout JSON summary with the run JSON for status, duration, cleanup, independent checkpoints, Fleet Cut and fresh writes. `--explain` prints the checked results for the spaced split, five immediate trials, recovery, Fleet Cut and fresh writes. The operator captured the log; the hashes and checks do not provide external attestation.

## Earlier bundle — 28 December 2026 (virtax 0.1.25, rules 13)

`evidence/cluster-2026-12-28-0125/` contains **24 JSON
reports** from a real single-node virtax **0.1.25** cluster (KVM host: 8 vCPU /
32 GiB, build `14b855de77d891b0`, rules 13, 2 members `worker-0` + `ingress-0`,
one worker). The API key was passed through the environment and is not in this
directory. `cluster-info.txt` records the build, rules and member count read
through the SDK; `MANIFEST.json` records SHA-256 digests for the reports and the
captured terminal-output logs.

Captured terminal-output logs from the run are beside the reports (command output and summaries, not full gRPC wire traces or independent timestamps): `proof-live.log`
(`prove-live.sh`, exit 0), `proof-extras-partial.log` (five extras steps
succeeded, then the paired benchmark stopped at pair 6 with a transient guest
quiesce timeout), and `proof-remaining.log` (the paired benchmark retried from
scratch, exit 0, plus the remaining steps). `proof-notes.txt` explains the
sequence. The committed `fleet-paired-benchmark.json` is that complete
10-trial run; the aborted attempt's partial data is not used. They contain no
API keys. `proof-tx-fleet-rerun.log` is the captured stdout summary of the later
transaction-fleet rerun (the run with per-ack timestamps, 205.4 s); for
rules-13 bundles `scripts/verify_evidence.py` cross-checks its status, restored
lengths, next order, missing count, cleanup fields and timing against
`transaction-fleet.json`, and enforces that the reported client timestamps show
restored-prefix acks early in the cut window and post-prefix acks near cut
return (a consistency pattern over client-reported times, not an independent
clock).

The bundle includes rules-13 capacity artifacts (`capacity-gate.json`,
`capacity-manifest.json`) produced by a live run on two points created for the
gate and removed afterward. The capacity gate accepts rules 13 with
conservative shared-layer accounting (`layer_accounting="conservative_shared_layers"`):
it computes physical slots minus the number of distinct demanded points, then
caps at demand.
The [earlier pinned 26 Dec bundle](#earlier-pinned-bundle--26-december-2026-virtax-0121-rules-10)
keeps its own rules-10 capacity measurement and is also 24 JSON files.

| Field | Value |
| - | - |
| Cluster build | `14b855de77d891b0` (rules 13) |
| Members | 2 (`worker-0` + `ingress-0`), one worker |
| Guest service | `virtax-flow` from `ttl.sh/virtax-flow-guest-1ff7d0db549f5733:4h` (temporary 4 h registry tag; mirrored at `:24h`). The 28 Dec bundle was captured with image digest `sha256:1ad7bd7d4a74f813646d6b8be24898a117ef60bf451226fcc040932a35c4bc3d`; both tags were refreshed 30 Dec 2026 13:03 UTC from current source with rebuilt digest `sha256:18ce36badf0f51722699726f7d27b9a090d0e1350b1b468f776610acfff0feee` and re-pushed at 15:22 UTC (same digest) to extend the temporary tag TTL (856-byte manifest list; ttl.sh tags expire). Rebuild from `guest/virtax-flow-guest.Dockerfile` in this repository (`docker build -f guest/virtax-flow-guest.Dockerfile -t <tag> .`) and push to a stable registry before re-running. |
| Host | single-node KVM, 8 vCPU / 32 GiB |
| Manifest generated | 2026-12-28T19:51:28Z |

| Artifact | Real-cluster result |
| - | - |
| `conformance.json` | **13 checks, all ok**; `server_rules=13` |
| `benchmark.json` | 3 rounds; medians cold boot **1.848 s**, capture **0.0946 s**, disk copy **0.00205 s**, start from point **0.0231 s** |
| `differential.json` | Live dual-SDK check against official `virtax` **0.1.25**: **0 differences** |
| `bisect.json` | `first_bad=6`, `reproduced=true`, strategy `segmented`, 3 points for 8 steps, 97.59 s |
| `state-fidelity.json` | `identical=true` (0 process/socket/file changes, 0 KiB memory delta), `cleanup_ok=true` |
| `state-fidelity-server.json` | `identical=true`; real listening Python server on TCP **18123** and seeded file hash preserved across fork, `cleanup_ok=true` |
| `lineage.json` | Event-derived live graph: **596 events, 152 nodes**, 152 removed |
| `schedules.json` | `status=violation`: **2 pass, 4 fail** across 6 legal orders; witness and adjacent swap recorded |
| `schedules-replay-fail.json` / `schedules-replay-pass.json` | Uncached fresh-root replays: witness fails (`/count='1'` expected `'2'`), passing neighbor passes (`/count='2'`), cleanup ok, exit 1 / 0 |
| `horizon.json` | `status=rollback-window`: first failure boundary **2**, recovery at **3** |
| `horizon-sqlite.json` | `status=consistent`; old reader misses acknowledged `order-42` at boundary 2 and recovers at 3; dual-write repair passes all four boundaries for both readers; cleanup ok |
| `guest-hooks.json` | `status=verified`: `before-capture`, `after-start-from-point`, `before-capture`, `after-wake`; cleanup ok |
| `guest-hooks-commands.json` | Follow-up `guest-hooks` run with command execution: all four audit entries executed a non-empty command (return code 0), `status=verified`, cleanup ok |
| `fleet-cut.json` | `status=consistent`: 3 machines, 3 points, quiesce+resume audit on all three, `cleanup_ok=true`, 88.35 s |
| `fleet-cut-fenced.json` | Follow-up Fleet Cut: `status=consistent`, `quiesce_commands_executed=true`, 3 points, cleanup ok, **88.23 s** |
| `transaction-fleet.json` | Back-to-back independent points (capture span **1.044 s**) restored **6 / 34 / 42**; 6/6 pre-capture acks retained; **43 of 43** capture-window acks missing from earliest tier; next order **7** rejected. Staggered independent run: ledgers end **2,672 / 3,347 / 4,011**, **1,337** orders missing (range **2,673–4,009**), next order **2,673** rejected. Fleet Cut: **5,396** pre-snapshot acks, restored **5,404 / 5,404 / 5,404** equal, strict prefix of **7,258** post orders, matched cut window **1.914 s** with **10** acks and **1** busy refusal (restored ledgers include **8** of those 10 acks, 5,396 + 8 = 5,404, and every pre-snapshot ack; the other 2 are not in the restored ledgers and their order numbers (5,405–5,406) follow the restored prefix; admission is closed until Resume, so they are acknowledged after Resume and appear among the 7,258 post-Resume orders, client acks at cut return 5,396 + 10 = 5,406 > restored 5,404; Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments; fenced window **1** busy reply), next order **5,405** accepted and persisted equally on all three tiers; `cleanup_ok=true`, **205.4 s** |
| `transaction-live.json` | Single-guest three-tier workload: `status=consistent`; independent points torn; Fleet Cut next order **65** accepted; cleanup ok, **61.02 s** |
| `fork-continue-live.json` | Restored ledgers equal at **208** each; restored web fork accepted order **209** over TCP; final ledgers **209** each equal; cleanup ok, 107.86 s |
| `session-continue-live.json` | The restored fork continued the same established TCP session on local port **41222** from client ack **171 to 183** (contiguous acks **172–183**, total **183**, no client errors); restored ledgers equal and advanced **171 → 183**; the original machine kept serving to **251**; cleanup ok, 37.36 s |
| `fleet-recovery-live.json` | Three coordinator SIGKILL drills recovered: preparing **0.55 s** (0 points), capturing **0.75 s** (1 point), resuming **1.13 s** (2 points); every recovery and second-recovery `point_set` certified; cleanup ok |
| `fleet-paired-benchmark.json` | 10 trials; arm order alternates by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent); first-read epoch divergence independent **4/10**, Fleet Cut **0/10** (**10/10 equal**); median total independent **1.423 s** (p95 **1.663 s**), Fleet Cut **2.220 s** (p95 **2.378 s**); cleanup ok |
| `capacity-gate.json` / `capacity-manifest.json` (additional) | Rules-13 live run (`--forks 6`, two real equal-640 MiB points, demand 12, 512 MiB margin, `layer_accounting="conservative_shared_layers"`): `decision=deficit`, exit 1, `issues=[]`. `worker-0` reported `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool **fit** (flow **12**, missing **0**), warm flow **0** (missing **12**), losing `worker-0` left **12 missing** (warm and pool deficit 12/12). `advice`: `slots_needed_min {warm:12, pool:12}`, `max_confirmed_slots_per_worker=12`, `additional_workers=1`, `copy_points_for_warm` both point IDs, `warm_copy_targets` both point IDs → `worker-0`, `warm_copies_for_added_workers` both point IDs, `drain_safe_workers=[]`. The points were created for the gate and removed afterward. Live node inventory increments `memory_given` by one `shape.memory` per live machine regardless of shared point layers and exposes no layer graph, so this is a conservative bound, not exact cluster fit. |

Final verification for both bundles:

```bash
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
# PASS: 24 JSON files passed, build 14b855de77d891b0

python3 -B scripts/verify_evidence.py
# PASS: 24 JSON files passed, build 8c7846ee18fee6db
```

For rules-13 bundles the verifier also cross-checks retained terminal-output logs
in the bundle, not just JSON schema/hashes: `proof-tx-fleet-rerun.log` backs
`transaction-fleet.json`; `proof-remaining.log` backs the 10 paired-benchmark
lines, guest-hooks, state-fidelity-server, fleet-cut and both schedule replays;
`proof-extras-partial.log` embeds the exact `fork-continue-live.json` and
`session-continue-live.json` objects; and `proof-live.log` backs the
transaction-live summary plus conformance, benchmark medians, bisect,
lineage, guest-hooks, fleet-cut, schedules and horizon summaries. Missing or
tampered logs fail verification (`tests/test_verify_evidence.py` covers each).

**Manifest regeneration note.** `MANIFEST.json` was regenerated on 29 Dec 2026
only to update the `proof-notes.txt` digest after correcting the retained rerun
duration from 204.88 s to 205.38 s (the value in `proof-tx-fleet-rerun.log` and
`transaction-fleet.json`); `generated_at` changed accordingly, and every other
file digest is unchanged from the 28 Dec manifest.

**Source delta since the 28 Dec bundle.** Changes after this bundle:
`scripts/live_transaction_fleet.py` gained the opt-in `--progress` stderr lines
(stdout JSON unchanged) and its default per-wait timeout rose 300 → 480 s;
`src/virtax_flow/capacity.py` removed a dead rules-13 conditional and, for
rules-13 inventories with incomplete RAM, keeps the optimistic upper bound
instead of zeroing it (the bundle's complete-inventory capacity result is
unchanged); `scripts/make_manifest.py` was added, `scripts/prove-extras.sh`
passes `--progress`, and `scripts/verify_evidence.py` gained the log-cross-check and
film checks. No guest code changed; remaining changes are tests/docs. Current code was re-run live on wide-bay on
29 Dec 2026: conformance 13/13, a fresh `live_transaction_fleet.py` run
(271.8 s, consistent, cleanup ok, pre 5,580 → restored 5,588 equal → next 5,589
accepted; staggered missing 1,369), a fresh `guest-hooks` run (`verified`,
moments `before-capture, after-start-from-point, before-capture, after-wake`,
cleanup ok), and a fresh `live_fleet_recovery.py` run (`status=consistent`,
real cluster, `cleanup_ok=true`, drills preparing/capturing/resuming, no
errors). The current source (cycle 654, synced to virtax 0.1.27) was re-checked
live on wide-bay on 30 Dec 2026 against the still-running 0.1.25/rules-13
cluster: conformance 13/13, guest-hooks `verified`, `live_fleet_recovery.py`
`consistent`, and `live_transaction_fleet.py --progress` **consistent in
204.42 s** (cleanup ok, 0 errors: independent torn with 1,313 missing and next
order rejected; Fleet Cut from 5,391 acknowledged orders, window 1.969 s with
10 acks and 1 busy, restored ledgers equal at 5,399, fresh-stack order 5,400
accepted on all three tiers); `live_fork_continue.py` was **consistent** in
107.998 s (cleanup ok, 0 errors: restored ledgers equal at 205 per tier,
restored forks accepted order 206 over TCP, final equal 206 each); and
`live_session_continue.py` was **consistent** in 37.789 s (cleanup ok, 0
errors: one established TCP session on local port 39026 continued on the
restored fork from ack 162 to 166 while the original reached 260; restored
ledgers equal and advanced to 166); `live_transaction.py` was **consistent**
in 61.58 s (independent points torn; Fleet Cut consistent; cleanup ok); and
`live_fleet_cut.py` was **consistent** with 3 points, and the v11 concurrent
SQLite workload (`scripts/live_concurrent_orders.py`) was **consistent** in
230.917 s (8 clients, max 9 active requests; independent web/cache 135 vs db 276
rows, 145 of 154 capture-window acks missing from web and 4 from db; fair
immediate back-to-back trials 5/5 diverged: 921 vs 1,091; 8,938 vs 9,138; 17,151 vs 17,296; 25,152 vs 25,315; 33,537 vs 33,774;
restored db log replayed over the restored network repaired the independent
fork to 276/276/276 equal payload-digested rows (141 repaired per derived tier,
0 conflicts; the 4 IDs absent from db remain unrecovered); Fleet Cut 27 client-visible busy refusals, restored equal 42,112
rows with payload-aware digests covering 41,984 pre-cut and 128 window acks;
fresh servers on the restored files served a 64-order concurrent batch over the
restored network path to equal 42,176 rows, cleanup ok; see
[v11 report](../docs/demo/concurrent-2026-12-30/REPORT.md)). Run
`python3 -B scripts/verify_evidence.py --concurrent --explain` to check the
report, JSON and [raw driver log (gzip)](../docs/demo/concurrent-2026-12-30/raw-run.log.gz).
The operator captured the log and generated the hashes; this is not external
attestation. The five pairs share a write stream. Those re-runs are not part of this
checked bundle; the bundle's own numbers stay as recorded.

The 0.1.25 archive recording caveats (single-guest transaction passed, recovery
failed with `wrong-phase` at 01:43; successful SIGKILL drills are a separate
run) stay as documented.

## Earlier pinned bundle — 26 December 2026 (virtax 0.1.21, rules 10)

`evidence/cluster-2026-12-26/` is retained as the earlier pinned run: **24 JSON
reports** written against a real single-node virtax 0.1.21 cluster (KVM box:
Linux 6.18.0-boxd6, 2 vCPU / 8 GiB), build `8c7846ee18fee6db`, rules 10. The
API key was passed through the environment and is not in this directory.
`proof3.log` is the complete command output of that run; `cluster-info.txt`
records the build, rules and member count read through the SDK. Additional
files after the twelve reports are explicitly labelled below.


| Field | Value |
| - | - |
| Cluster build | `8c7846ee18fee6db` (rules 10) |
| Members | 2 (leader `ctl-0`) |
| Guest service | `virtax-flow` mounted from `ttl.sh/virtax-flow-guest-de559c4d32cdad15:2h` |
| Run finished | 2026-12-26 12:41 UTC |
| Repo state | committed on main with the evidence bundle |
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
| `fleet-cut-fenced.json` (additional) | Follow-up Fleet Cut run after adding `quiesce_commands_executed`: `status=consistent`, `report.quiesce_commands_executed=true` (quiesce commands ran), 3 points, cleanup ok, 83.6 s |
| `transaction-live.json` (additional) | Real three-tier TCP order workload inside one real guest with real memory/disk points and the Fleet Cut guest barrier: independent points restored torn ledgers (web=3, db=4, cache=4 and web=36, db=37, cache=37); Fleet Cut `consistent` restored identical ledgers 1..69 containing all 68 pre-cut acks and a strict prefix of 99 post-resume acks; a fresh stack from the restored bytes accepted order 70 on all three tiers (1..70 each); cleanup ok, 61.9 s |
| `state-fidelity-server.json` (additional) | Follow-up real run with the new `--workload server`: the guest runs a real listening Python server on TCP **18123** and seeds `/var/lib/virtax-flow-fidelity/state`. Fork diff: **identical**, 2 user processes (`sleep` pid 1, `python3` pid 2) with no pid changes, one LISTEN socket, unchanged file sha256, 0 KiB RSS delta, `cleanup_ok=true` |
| `guest-hooks-commands.json` (additional) | A later `guest-hooks` run using the updated verifier defaults (`true` for all three hook moments): all four audit entries executed a non-empty command with return code 0 (9–31 ms), `status=verified`, cleanup ok |
| `schedules-replay-fail.json` / `schedules-replay-pass.json` (additional) | Uncached fresh-root replays on the real cluster: witness order `A.read B.read A.commit B.commit` → fail (`/count='1'` expected `'2'`), passing neighbor → pass (`/count='2'`), both `cleanup_ok=true`, exit 1 / 0 |
| `capacity-gate.json` (additional) | One-command discovery (`--forks 3 --safety-margin-bytes 536870912 --write-manifest`) on two real equal-640 MiB points (manifest `capacity-manifest.json`, demand 6 = 3 + 3, 512 MiB margin): `decision=deficit`, exit 1, rules **10**, `warm_status=deficit`, `pool_status=deficit`, `issues=[]`. Single worker `worker-0` has **6** exact slots, so the **baseline pool and warm both fit 6/6** after both points were pinned/copied to `worker-0` (`whole_on=["worker-0"]`, `issues=[]`), while the `worker-0` loss scenario leaves **6 missing**. The report includes `advice`: `slots_needed_min {warm:6, pool:6}`, `max_confirmed_slots_per_worker 6`, `additional_workers 1`, `copy_points_for_warm []`, `warm_copy_targets {}`, `warm_copies_for_added_workers` both point IDs, `drain_safe_workers []`. No resources leaked. |
| `transaction-fleet.json` (additional) | Real web/db/cache guests + outside client on one worker. **Fair back-to-back control** (~4.1 s span): ledgers 5 / 25 / 45; 111 capture-window acks, **110 missing from earliest tier**, 0 of 4 pre-capture acks lost; fresh stack rejected order 6 unchanged. **Separate spaced arm**: ledgers 2,314 / 2,885 / 3,464, **1,146 missing** (IDs 2315–3460), fresh stack rejected 2,315. **Fleet Cut** (`714715b322cb4e52ad4dfe9051de6b64`): restored all three equal at **4,663** (same SHA-256), covered all **4,649** pre-cut acks, strict prefix of **6,257** post-Resume orders, 1 `busy` reply, fresh stack persisted **4,664** on all tiers; cleanup ok, 232.74 s |
| `fork-continue-live.json` (additional) | Real forks created from all three Fleet Cut points: restored ledgers equal at 209, each fork kept cut ownership and was **stopped before Resume**, guest service Resume succeeded on all three, restored processes ran and the restored web fork durably accepted order **210** on all three tiers (equal ledgers, different SHA-256 from 209). Original fleet kept advancing (325 → 336); cleanup ok, 96.72 s |
| `session-continue-live.json` (additional) | One real guest: web/db/cache tiers on ports 18201–18203 plus a persistent client holding ONE established TCP connection. Real Fleet Cut paused all four processes and captured a memory point (`ab56189803a24300ad9581674a90c0fe`); the real restored fork kept cut ownership and all four processes were confirmed `State: T` before Resume. After Resume the same connection continued (local port **53518**, contiguous acks **183 → 203**, no client errors) and all three fork ledgers were equal and advanced **183 → 203**; the original machine kept serving (**183 → 383**). Cleanup ok, 32.82 s |
| `horizon-sqlite.json` (additional) | SQLite rollback window on 8 real memory points/forks: old reader misses acknowledged `order-42` at boundary 2 and recovers at 3; dual-write repair passes all four boundaries for both readers; cleanup ok |
| `fleet-recovery-live.json` (additional) | Three Fleet Cut coordinator SIGKILL drills (first Quiesce ack, first journaled point, first Resume ack): recovery **86 / 315 / 884 ms**, all three recovered with writers advancing; every recovery and second-recovery pass certifies its journaled `point_set` (journaled/verified/issues/certified: 0/0, 1/1, 2/2, all certified); cleanup ok |
| `fleet-paired-benchmark.json` (additional) | 10 paired trials, both strategies capture back-to-back: independent epochs diverged at first read in **5/10**; Fleet Cut matched in **10/10**; median combined time 3.200 s vs 4.784 s (small fixed-order sample; metric scope recorded); cleanup ok |

`pytest -q -m cluster` on the same cluster passed **2 tests** (conformance and
Fleet Cut). At that 26 Dec run the local hermetic suite passed **1,167 tests, 6 skipped**
(the two cluster tests); the 30 Dec v11 gate recorded **1,317 passed, 2 skipped,
1 xfailed**. Fleet Cut was also run twice more sequentially on the same
cluster (both `consistent`, 3 points, cleanup ok, 83.8 s and 94.2 s).

The 158 s terminal replay typesets these captured outputs (waits omitted and
labelled; one fresh `doctor` call), rather than showing continuous footage.
Its [transcript](../docs/demo/real-cluster-proof-transcript.txt) and
[provenance notes](../docs/demo/real-cluster-proof-notes.md) are available in
the repository; the video is not published here.

## What this does and does not establish

Verified on real virtax hardware: the control API surface, typed errors,
disk/point/fork lifecycle, strict readiness, guest-service registration and
hooks with real commands, the three-machine Fleet Cut with a real writing
process stopped and resumed through guest hooks, restored forks that still own
the cut and advance after Resume, schedule and horizon failures, a real
capacity deficit with a min-cut explanation, and cleanup.

The Fleet Cut writer workload proves three independent guests are fenced at
their own epochs and restored equal. `transaction-live.json` adds a real
three-tier acknowledged-order workload with real points and the guest barrier:
independent points tore unacknowledged in-flight state; Fleet Cut restored
identical ledgers containing every pre-cut ack and a fresh stack durably
accepted the next order on all tiers. Both runs use one real guest (three
tiers are loopback processes, not three network hosts), and the fresh stack
reads restored ledger bytes rather than resuming live TCP sessions. Only one worker was available for capacity; on the earlier rules-10 bundle the
N−1 result fit pool and warm 6/6 on `worker-0` after pinning/copying both
points while loss of that worker missed 6 (advice: 1 more worker), and on the
latest rules-13 bundle the conservative shared-layer model reported 12 known
slots for demand 12 (physical slots minus the two distinct demanded points,
capped at demand), baseline pool fit (flow 12, missing 0), warm deficit 12 and
worker-loss deficit 12/12 (advice: 1 more 12-slot worker). Multi-worker failure
injection was not possible on either single-node cluster. `state-fidelity.json`
in the proof3 bundle uses an idle `sleep` guest; `state-fidelity-server.json`
adds a real listening Python server and seeded file hash (identical, socket
preserved, cleanup ok) but is still a small single-process workload.

The 58 s / 89 s launch films and the 204-event replay are fake-plane overviews;
the 158 s terminal replay uses real cluster output.

## Reproduce all 24 evidence files (earlier pinned bundle)

Core proof:

```bash
export VIRTAX_API=<address>
export VIRTAX_API_KEY=<key>
export VIRTAX_FLOW_GUEST_SERVICE_IMAGE=<image>
./scripts/prove-live.sh
```

Additional reports:

```bash
./scripts/prove-extras.sh
```

This writes `transaction-fleet.json`, `fork-continue-live.json`,
`session-continue-live.json`, `horizon-sqlite.json`, `fleet-recovery-live.json`, `fleet-paired-benchmark.json`
(`PROOF_BENCHMARK_TRIALS`, default 10), `guest-hooks-commands.json`,
`state-fidelity-server.json`, `fleet-cut-fenced.json`, and
`schedules-replay-fail.json` / `schedules-replay-pass.json` (expected exit
codes 1 and 0).

Capacity artifacts are manual because they need two distinct real points with
equal positive `shape.memory`. Replace the placeholder point IDs in
`examples/capacity-fleet.json`, then run:

```bash
python -m virtax_flow capacity-gate examples/capacity-fleet.json --api "$VIRTAX_API" > capacity-gate.json
```

and record the two points with fork demands 3 and 3 as `capacity-manifest.json` (or generate it with `capacity-gate --api … --forks 3 --write-manifest capacity-manifest.json`). Do not fabricate point
IDs or RAM values.

Final verification (earlier pinned bundle):

```bash
python3 -B scripts/verify_evidence.py
# PASS: 24 JSON files passed, build <build>
```

For the latest 24-JSON rules-13 bundle, run:

```bash
python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain
# PASS: 24 JSON files passed, build 14b855de77d891b0
```

Rough runtimes: transaction-fleet ~233 s, fork-continue-live ~97 s, session-continue-live ~33 s, horizon-sqlite ~113 s,
fleet-recovery-live ~36 s, fleet-paired-benchmark ~384 s for 10 trials,
fleet-cut-fenced ~84 s, and about 10 s for each schedule replay.


## Reproduce

The guest image used here was built from
[`guest/virtax-flow-guest.Dockerfile`](../guest/virtax-flow-guest.Dockerfile);
the `ttl.sh` tag above is temporary (2 h). Build and push a stable image with:

```bash
docker build -f guest/virtax-flow-guest.Dockerfile -t registry.example.com/virtax-flow-guest:0.1.0 .
docker push registry.example.com/virtax-flow-guest:0.1.0
```

Register `virtax-flow` with that image and command
`["/usr/local/bin/python3", "/virtax/services/virtax-flow/opt/virtax-flow/guest_launcher.py"]`
(`docs/GUEST_SERVICE.md`), then point `VIRTAX_FLOW_GUEST_SERVICE_IMAGE` at it.
On a cluster with `virtax-flow` registered (see
[`docs/GUEST_SERVICE.md`](../docs/GUEST_SERVICE.md)):

```bash
export VIRTAX_API=10.40.14.123
export VIRTAX_API_KEY="$(cat ~/virtax-live/.virtax-state/api-key)"
# Build a stable local image from this repo's Dockerfile so the runnable
# command never depends on an externally-expired tag (e.g. ttl.sh :2h TTL).
# Rebuild and re-run anytime: `docker build -f guest/virtax-flow-guest.Dockerfile
# -t virtax-flow-guest:local .` then `export VIRTAX_FLOW_GUEST_SERVICE_IMAGE=virtax-flow-guest:local`.
export VIRTAX_FLOW_GUEST_SERVICE_IMAGE=virtax-flow-guest:local
./scripts/prove-live.sh
```

`VIRTAX_FLOW_GUEST_SERVICE_IMAGE` makes the script require `fleet-cut status=consistent`
and `guest-hooks status=verified` instead of accepting `unavailable`.
