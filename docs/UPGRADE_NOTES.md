# Upstream virtax 0.1.22–0.1.27 and compatibility notes

Compatibility status, 1 Jan 2027: **latest tested: virtax 0.1.27 / rules 15**.
Source/protobuf parity and the dev dependency remain pinned to 0.1.27; this is
not a claim of compatibility with the newest upstream release. Newer upstream
releases exist through **0.1.30 / rules 16**; no 0.1.28–0.1.30 runtime,
descriptor parity or official-adapter validation is claimed here.

Release-note review only (not upgrade testing):

- [0.1.28](https://github.com/boxd-sh/virtax/releases/tag/v0.1.28) retains rules
  15 and includes security fixes, including a conditional 0.1.27 restore of the
  wrong memory region after earlier host restarts. Read upstream Security and
  Upgrading before deployment; the pinned evidence does not establish whether
  that condition applied to the recorded lab.
- [0.1.29](https://github.com/boxd-sh/virtax/releases/tag/v0.1.29) introduces
  rules 16. The capacity gate rejects rules 16 as `unsupported_version`
  (`decision=unknown`, exit 3); generic RPC connectivity is not compatibility
  proof.
- [0.1.30](https://github.com/boxd-sh/virtax/releases/tag/v0.1.30) changes official
  Python SDK waits and fixes calls while capture holds a machine. Those deltas
  need separate adapter and real cut/recovery/restore/fresh-write validation.

The 0.1.22–0.1.27 review below used upstream release notes and published
official Python SDK wheels (30 Dec 2026), with evidence scope updated below:

- `v0.1.22` (26 Dec 2026, rules 10 → 11): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.22>
- `v0.1.23` (27 Dec 2026, rules 11 → 12): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.23>
- `v0.1.24` (27 Dec 2026, fixes, rules 12): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.24>
- `v0.1.25` (28 Dec 2026, rules 12 → 13): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.25>
- `v0.1.26` (29 Dec 2026, rules 13 → 14): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.26>
- `v0.1.27` (30 Dec 2026, rules 14 → 15): <https://github.com/boxd-sh/virtax/releases/tag/v0.1.27>

## Upstream 0.1.26–0.1.27 (rules 14–15) — source sync and scoped 31 Dec evidence

- **Rules 14 (0.1.26):** workers drain only after releasing their disks and
  their last machine; `memory_kept`/put-away placement is bounded by both the
  keep value and the put-away file; a pinned point keeps its memory/state;
  wake-give-up leaves a machine wanted hibernated; ingress/control per-address
  sign-in limits; DNS-01 proofs are kept per certificate. It ships a new host
  module and guest init; an ingress node joins the cluster network.
- **Rules 15 (0.1.27):** storage server keeps host CPUs out of deep idle while
  a pool volume of an NVMe-over-TCP target is open; captures/hibernations wait
  with the machine running while a disk waits for pool room; leader logs points
  holding another machine's memory; `up` checks `nf_conntrack_netlink`; a
  machine above 64 processors is refused. It fixes memory put-away failure,
  host-restart stale-region capture (#2966), image-layer merge (#3023), and 35
  issues; raises rules irreversibly to 15.
- **Wire additions (descriptor-checked, 30/30 identical to official 0.1.27):**
  `NotDrained.disks`, `Proposed.controls`, `Built.of_itself`,
  `Worker.memory_kept`, `Worker.holding`/`Holding`, `WaitingSaid/Words`,
  `NodeNameTooLong` relocation, ingress `proofs`, internal `Nodes.AgreedUpTo`,
  `TooManyProcessors`, `WriteRequest.new`, guest-init `Forget`,
  `Net.former`. Control API RPC names are unchanged through 0.1.27.
- **This repository:** vendored protos and generated stubs synced to `v0.1.27`
  (30 Dec 2026); `scripts/check_proto_parity.py` reports 30/30 descriptors
  byte-identical to official 0.1.27; `pyproject.toml` dev pin and
  `scripts/differential.py` default target is `virtax==0.1.27` (27/27 checks on
  the fake). The vendored stub generation still applies the documented
  `files.proto` qualification needed by `protoc`; descriptors are unaffected.
- **Capacity gate and fake:** capacity rules **1–13 and 15** are allowlisted;
  rules **14 and 16** (and other unreviewed generations) fail closed as
  `unsupported_version`. Rules 13/15 use the existing-layer guard, and rules 15
  also rejects put-away inventory with hidden accounting. See [CAPACITY.md](CAPACITY.md)
  for synthetic coverage and limits; this is not live multi-worker validation.
  The fake models the 0.1.25 control surface with selected rules-15 inventory
  fixtures; generated fields alone do not emulate new platform behavior.
- **Evidence scope:** start with the [30 Dec concurrent SQLite report](demo/concurrent-2026-12-30/REPORT.md) and [verification guide](VERIFICATION.md). The committed real-cluster evidence bundles remain
  historical 0.1.25/rules-13 (28 Dec) and 0.1.21/rules-10 (26 Dec), plus the
  separate [31 Dec 0.1.27/rules-15 four-report check](../evidence/cluster-2026-12-31-0127/README)
  (build `c4473dc9b62ba4b2`): conformance 13/13, consistent Fleet Cut, three
  recovered coordinator drills, transaction 64 pre-orders → 66 restored rows
  per tier → fresh order 67 accepted. The concurrent SQLite experiment was
  **not rerun** on 0.1.27. A fresh
  30 Dec live check on the 0.1.25 cluster with the synced client passed
  conformance 13/13, guest-hooks verified, live recovery consistent, and a
  204.4 s consistent Fleet Cut transaction run (pre-cut 5,391 → restored 5,399
  equal → next 5,400 accepted, cleanup ok); see commit `7069530`.
  The guest-service image was rebuilt from current source on 30 Dec and
  re-pushed to both temporary ttl.sh tags (`:4h`, `:24h`) with manifest digest
  `sha256:18ce36ba…`; the 28 Dec evidence was captured with the earlier image
  digest `sha256:1ad7bd7d…`, so the rebuilt tag is a source delta mirror, not
  the exact historical image.

## What changed upstream that matters here

- **Rules 11 (0.1.22):**
  - A disk a worker still holds goes to no other machine and cannot be removed
    until the worker lets it go (`DiskNotLetGo`); `machine create --point`
    accepts only the point's own disks or a copy of them (#2110, #2088).
  - Guest service answers `ConfigureAnswer.configured=false` and
    `HookAnswer.done=false` are no longer treated as success (#2198). Our
    [guest service](GUEST_SERVICE.md) always returned those flags and its tests
    already treat `False` as failure, so 0.1.22+ matches that contract.
  - A machine started from a point configures its guest services with its own
    machine id **before** the `after-start-from-point` hook (#2352). This is the
    rule our restored-fork proof relied on when a fork of a Fleet Cut point kept
    cut ownership (`fork-continue-live.json`, on 0.1.21).
  - `vx machine create --wait` no longer waits forever on a non-leader first
    node (#2370); event following no longer skips events sharing one timestamp
    (#2176); an `exec` timeout counts from the call (#2210).
  - Rules 11's other changes are hold/record/access/ingress rules. Capacity
    placement inputs are unchanged.
- **Rules 12 (0.1.23):**
  - A disk whose worker's local store lost its newest writes carries `lost`
    (the worker's name) in the API and SDKs and is refused with `DiskLost` for
    plugging, creating a machine over it, copying, growing, starting, waking and
    capturing. A worker's store coming back lifts the mark. `ls`/console do not
    show it yet (upstream known limit).
  - Capture layer chains no longer stick at 64 layers (#2398); storage cleaning
    handles partial 4096-byte runs (#2407); x86-64 machines use one package
    with all cores (#2357); ingress wake holds connections while waking (#2366).
  - Wire additions without renumbering any existing field: `Disk.lost`,
    `DiskLost`, cluster `Reported.Found/Lost/Reached`, `Volume.lost`,
    `TooManyWaiting`, `CertificateJudged`, `JudgeCertificates`, `judged` fields,
    ingress `AliasAlone/ShownPair`, control `IssuerNotHttps`, guest `inside`
    (`Chunk.ended/cut`, `Written.joined/missed`, `JoinStart.had`,
    `TunnelStart.halves`, `Joined`), guest `files` `Open/Browse/Set` and guest
    init `Ended`. No control API RPC was added or renamed since 0.1.21.

## What this repository now does about it

- **Vendored protos synced to `v0.1.27`** (`proto/`; see
  [`proto/README.md`](../proto/README.md)), regenerated with
  `scripts/generate.sh`; `scripts/check_proto_parity.py` reports **30/30**
  shared descriptors byte-identical to the official `virtax` 0.1.27 wheel;
  the live differential recorded on 28 Dec against official 0.1.25 shows
  0 differences, and the fake differential against official 0.1.27 agrees
  27/27.
- **SDK dependency pinned to `virtax==0.1.27`** in the `dev` extra;
  `scripts/differential.py` runs against official 0.1.27 and reports
  **27/27** semantic checks agree on the fake.
- **Capacity gate accepts rules 1–13 and 15.** Rules 11 leaves placement inputs
  unchanged. Under rules 12 a disk with `lost` set blocks its point with issue
  `disk_lost` (so the point supplies no pool or warm slots and is never named
  in `warm_copy_targets`); one-command discovery skips points over lost disks
  and an explicitly named one raises `point_disk_lost`; blocked points are also
  excluded from actionable `advice` fields (copy targets, added-worker copies
  and added-worker sizing). Under rules 13 the gate applies conservative
  shared-layer accounting: rules 13 counts a machine's own memory plus the
  layers under it and shared layers once per worker, but node inventory exposes
  no layer graph, so the gate computes physical slots minus the number of
  distinct demanded points (`P`), then caps at demand, for each worker's slots
  (`slots_exact`, `slots_known`, `slots_possible`) and reports
  `layer_accounting="conservative_shared_layers"`. Live measurement
  shows member `memory_given` increments by exactly one `shape.memory` per live
  machine regardless of shared point layers, so the layer-inclusive placement
  accounting is not observable from node inventory; the model is a conservative
  bound, not an exact cluster fit. With nonzero or absent RAM counters on a
  candidate, the existing-layer guard now yields no confirmed slots and
  incomplete evidence; these historical reports predate that guard. Rules 15
  uses the same guard plus the put-away refusal described above; rules 14 and
  unreviewed generations including 16 fail closed as `unsupported_version`.
  See [`CAPACITY.md`](CAPACITY.md)
  and the capacity tests in `tests/test_capacity_gate.py` and
  `tests/test_capacity_auto.py`.
- **`models.Disk.lost` and `models.Point.doubtful`** expose the fields the
  official 0.1.23+ SDK model has (capacity already handled point `doubtful`
  blockers from the raw proto).
- **Full test suite:** [CI run 53183457792](https://github.com/tejas0111/virtax-python/actions/runs/53183457792),
  commit `f379d89`, with `virtax==0.1.27` installed: **1,714 collected;
  Python 3.10: 1,707 passed, 7 skipped in 259.63 s;
  Python 3.11: 1,707 passed, 7 skipped in 204.94 s;
  Python 3.12: 1,706 passed, 8 skipped in 245.37 s;
  Python 3.13: 1,706 passed, 8 skipped in 194.60 s;
  all jobs succeeded; ruff and mypy clean**. The extra skip on 3.12–3.13 is
  the headless Chromium DOM check timing out, not a passing browser check.

## What is **not** verified on 0.1.22 / 0.1.23

- The earlier committed real-cluster evidence in `evidence/cluster-2026-12-26/` was
  captured on **virtax 0.1.21 (build `8c7846ee18fee6db`, rules 10)** and stays
  labelled that way (the 28 Dec 2026 live run now provides a 0.1.25 / rules-13
  bundle in `evidence/cluster-2026-12-28-0125/`). It was not re-captured on 0.1.23: `virtax-install up`
  raises rules irreversibly (10 → 11 → 12), rebuilds/swaps the worker host
  module for 0.1.22 and replaces the guest init/kernel, and the single-worker
  remote host is the source of that pinned evidence.
- Consequently, at that point `scripts/verify_evidence.py` required build
  `8c7846ee18fee6db` (its default still checks that pinned 0.1.21 bundle; the
  28 Dec rules-13 bundle below is verified with `--dir`), the
  `.github/workflows/live.yml` cluster-proof job keeps its default `0.1.21` so
  the saved reports reproduce, and no real-cluster claim was made then for
  0.1.22/0.1.23 features (for example, real rules-12 `DiskLost` handling is
  unit/fake-tested only).
- If you upgrade a cluster to 0.1.23 and want to re-baseline evidence: run
  `python3 -B scripts/verify_evidence.py` for the old bundle, then re-run
  `docs/REPRODUCE_ALL.md` against the upgraded cluster. Expect the build hash
  and rules number to change and `verify_evidence.py` to reject the old build
  until the verifier's pinned build is updated with fresh reports.

## Backward-compatibility check on the live 0.1.21 cluster (27 Dec 2026)

The 0.1.23-synced client (commit `b84e651`: vendored protos, generated stubs,
SDK adapter) was run against the live **virtax 0.1.21**
(rules 10) cluster from a worktree on the cluster host, using the cluster's
existing 0.1.21 SDK environment with `PYTHONPATH` pointing at the new source:

- `python -m virtax_flow doctor` → api `10.40.14.123:7400` ok, build
  `8c7846ee18fee6db` (rules 10), leader `ctl-0` at `10.255.255.251`.
- `python -m virtax_flow conformance --api ...` → **13/13 checks passed**
  (version, leader, nodes, events, network lifecycle, image.oci, disk lifecycle,
  machine create/exec/fs, machine.until, point and fork, port lifecycle, typed
  failure, secret store).
- `capacity-gate --forks 3` on the empty cluster returned `invalid` /
  `no_ready_points` (exit 2) cleanly. Re-run on 27 Dec with the rules-12
  discovery code (which also calls `Disk.List` to skip lost/doubtful points)
  from commit `a6d43d6`: same clean `no_ready_points` against the live 0.1.21
  server, so the new read path works on rules 10 too.
- After the run the cluster was clean: **0 machines, 0 points, 0 networks**.

Compare the [27 Dec report](../evidence/client-2026-12-27/conformance.json)
with the [26 Dec baseline](../evidence/cluster-2026-12-26/conformance.json):
`pytest -q tests/test_verify_evidence.py::test_real_bundle` checks the same
server build, all 13 check names and passing outcomes. This offline check
does not create resources. Live conformance **does** create and remove
temporary resources, including a machine and a fork.

The 27 Dec file is separate from the 24-report manifest. Its SHA-256 at
retrieval from the cluster host was
`4d1246914116a755291238fe6342f812f654a2add7788dac2a169ab37f75c30f`.
It records the server build and check results, not the client revision,
cleanup inventory or capacity probe. Those are operator observations, not
independent attestations. Neither run tested a rules-12 server.

## Identifying the client on a new run

`python -m virtax_flow conformance --json report.json` now saves `client_version`
(virtax-flow, **not** the upstream SDK), `client_source_sha256`, and `server_rules`.
The server build and rules come from the same `cluster.version` check. A failed
check leaves the build unknown and rules null, even if the server recovers.

To compare a checkout with a report, run from the repo root:

```sh
PYTHONPATH=src python -c 'from virtax_flow.conformance import _source_digest; print(_source_digest())'
```

This hashes sorted package-relative Python file names (UTF-8, `/` separators,
NUL terminator), each followed by its raw SHA-256 digest. A missing fingerprint
is not a match. This identifies on-disk source at check start, not dependencies,
loaded bytecode, a Git commit or independent attestation. Historical reports
remain unchanged.

## Re-baselining the evidence on a newer virtax release

The 26 Dec bundle stays pinned on 0.1.21 / rules 10 (the 28 Dec live
0.1.25 / rules 13 bundle is described below). To re-baseline on another release:

1. **Use a fresh cluster at the target release.** The rules raise is one-way
   (10 → 11 → 12) and 0.1.22 rebuilds and swaps the worker host module; take a
   snapshot or a separate host if the old evidence must stay reproducible.
2. **Re-run the proof into a new directory** following
   [`REPRODUCE_ALL.md`](REPRODUCE_ALL.md) — all 24 reports,
   `cluster-info.txt` and `proof3.log`. Keep the old directory and its commit
   until the new bundle verifies.
3. **Regenerate `MANIFEST.json`** with the snippet in `REPRODUCE_ALL.md`; it
   reads the new build and rules generation from `cluster-info.txt` (currently
   build `8c7846ee18fee6db`, rules `10`).
4. **Update the verifier's pinned expectations** in
   `scripts/verify_evidence.py` for the new bundle: the rules literals
   (`require("RULES: 10" ...)`, `rules=10` in the capacity-gate check) and any
   bundle-specific measured values that changed (ledger numbers, timings,
   capacities). `python3 -B scripts/verify_evidence.py --dir <new dir>` reports each
   mismatch by name.
5. **Update public claims and labels**: build/rules strings in README,
   SUBMISSION, `docs/` and the site, film labels if they show the old build,
   the `.github/workflows/live.yml` default `version`, and the test counts if
   tests change. Keep the old bundle's commit hash so the 0.1.21 run remains
   reproducible.
6. **Verify offline and in CI**: `python3 -B scripts/verify_evidence.py --dir
   <new dir>` (expect `PASS: 24 ...`), `./scripts/check.sh`, commit/push, and
   confirm CI and the live site.

## Remaining upstream limitations relevant to this project

- `vx disk get` and the console do not show `lost` yet.
- A machine moved off a rebooting worker can still lose an in-flight
  connection (#2172); a follower of events starting "from now" that breaks
  before its first event can miss what happened in between (#2176). Our SDK's
  waits read beside events and reopen from the last seen position.

## 28 December: compatibility probe, not a new server baseline

Compared every `*_pb2.py` module in the published [0.1.23](https://pypi.org/project/virtax/0.1.23/),
[0.1.24](https://pypi.org/project/virtax/0.1.24/) and [0.1.25](https://pypi.org/project/virtax/0.1.25/)
Python wheels in separate interpreters. All 30 serialized descriptors matched
across versions, none added or removed. With the 0.1.25 client there were
27/27 matching observations **on the fake**, not a rules-13 runtime test.
Reproduce from the dev environment without replacing the pinned SDK:

```sh
scratch=$(mktemp -d)
python -m pip install --no-deps --target "$scratch" virtax==0.1.25
PYTHONPATH="$scratch" python scripts/check_proto_parity.py
python scripts/differential.py --official "$scratch" --version 0.1.25
```

[0.1.24](https://github.com/boxd-sh/virtax/releases/tag/v0.1.24) stays at rules
12. [0.1.25](https://github.com/boxd-sh/virtax/releases/tag/v0.1.25) introduces
rules 13: captures of ended runs can explicitly fail, doubtful disks block
capture, and placement counts shared memory layers per worker. The capacity
gate accepts rules 13 with conservative shared-layer accounting: physical
slots minus one slot per distinct demanded point, then capped at demand (`layer_accounting="conservative_shared_layers"`), because node inventory exposes no layer graph;
this is a conservative bound, not exact cluster fit. SDK parity cannot prove
these behaviors or justify a one-way upgrade of the evidence host.


## 28 December live 0.1.25 run

A fresh single-node real virtax **0.1.25** cluster (build `14b855de77d891b0`,
rules 13) ran on a KVM host with 8 vCPU / 32 GiB,
2 members (`worker-0` + `ingress-0`), one worker. The results are in
[`evidence/cluster-2026-12-28-0125/`](../evidence/cluster-2026-12-28-0125/),
the prior 24-JSON bundle. The 26 Dec 0.1.21 / rules-10 bundle remains pinned
as the earlier 24-JSON run.

- **Verification:** `python3 -B scripts/verify_evidence.py --dir
  evidence/cluster-2026-12-28-0125 --explain` → **PASS: 24 JSON files passed,
  build `14b855de77d891b0`**. The bundle includes `capacity-gate.json` and
  `capacity-manifest.json` from a live rules-13 capacity run, and the verifier
  validates the rules-13 capacity report (`layer_accounting`
  `conservative_shared_layers`) and manifest.
- **Rules-13 capacity run:** two real equal-640 MiB points created for the gate
  (6 forks each = demand 12, 512 MiB margin; points removed afterward):
  `decision=deficit`, exit 1, `issues=[]`; `worker-0` reported
  `slots_exact=42`, `slots_known=12`, `slots_possible=12`; baseline pool
  **fit** (flow **12**, missing **0**), warm flow **0** (missing **12**),
  losing `worker-0` left **12 missing** (warm and pool deficit 12); `advice`:
  `slots_needed_min {warm:12, pool:12}`,
  `max_confirmed_slots_per_worker=12`, `additional_workers=1`,
  `copy_points_for_warm` both points, `warm_copy_targets` both points →
  `worker-0`, `warm_copies_for_added_workers` both points,
  `drain_safe_workers=[]`. Live member `memory_given` increments one
  `shape.memory` per live machine regardless of shared point layers, so the
  conservative shared-layer model is a bound, not exact cluster fit.
- **Conformance:** 13/13 checks passed. Live dual-SDK differential against the
  official `virtax` 0.1.25 SDK reported **0 differences**.
- **Benchmark medians:** cold boot 1.848 s, capture 0.0946 s, disk copy
  0.00205 s, start from point 0.0231 s. Lineage: 596 events / 152 nodes.
- **Transaction fleet:** back-to-back independent points (1.044 s span)
  restored 6 / 34 / 42 with 43 of 43 capture-window acks missing from the
  earliest tier (6/6 pre-capture acks retained); next order 7 rejected.
  Staggered independent run ended at 2,672 / 3,347 / 4,011 with 1,337 orders
  missing (range 2,673–4,009); next order 2,673 rejected. Fleet Cut restored
  5,404 / 5,404 / 5,404, covered all 5,396 pre-snapshot acks, formed a prefix
  of 7,258 post orders, and accepted and persisted order 5,405 equally on all
  three tiers (205.4 s). A matched cut-window measurement (1.914 s from
  pre-snapshot to the Fleet Cut call's return) observed 10 acks and 1 busy refusal; the restored ledgers include 8 of those 10 acks (5,404 = 5,396 +
  8) and every pre-snapshot ack; the fenced window recorded 1 busy reply. The
  other 2 are not in the restored ledgers and their order numbers (5,405–5,406)
  follow the restored prefix; admission is closed until Resume, so they are
  acknowledged after Resume and appear among the 7,258 post-Resume orders
  (client acks at cut return: 5,396 + 10 = 5,406 > restored 5,404). **Guarantee
  boundary:** no order acknowledged before admission closes at Quiesce is lost;
  the 2 late acks are post-Resume writes rolled back by the restore (client
  timestamps only; no independent server-side admission log; the horizon
  experiment is a separate SQLite schema-migration compatibility check). Per-ack timestamps in the JSON (`cut_window_ack_times`) show the first 8 acknowledgments (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acknowledgments (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; cut window 1.914 s); the two late acks are timestamped after the gap, consistent with post-Resume acknowledgments.
- **Single-guest tiers:** `transaction-live` consistent, 61.02 s; independent
  points torn; Fleet Cut next order 65 accepted.
- **Fleet Cut writer proof:** `fleet-cut` and `fleet-cut-fenced` consistent,
  3 points; fenced run 88.23 s. **Fork continue:** restored 208 each, order 209
  accepted over TCP on the restored web fork, final ledgers 209 each equal.
  **Session continue:** one established TCP session survived fork restore on
  local port 41222; the restored fork continued from ack 171 to 183 (contiguous
  172–183, total 183) with equal restored ledgers (171 → 183); the original
  machine kept serving to 251.
- **Recovery/Schedules/Horizon:** three SIGKILL drills recovered in 0.55 s
  (preparing, 0 points), 0.75 s (capturing, 1 point), 1.13 s (resuming, 2
  points). Schedules reported violation with 2 pass / 4 fail. Horizon was
  `rollback-window` with first failure boundary 2 and recovery at 3. SQLite
  horizon was consistent (old reader missed `order-42` at boundary 2, recovered
  at 3; dual-write repair passed all four).
- **Paired benchmark:** 10 trials with arm order alternating by trial (odd:
  independent then Fleet Cut; even: Fleet Cut then independent). First-read
  epoch divergence: independent 4/10, Fleet Cut 0/10 (10/10 equal). Median
  total: independent 1.423 s (p95 1.663 s), Fleet Cut 2.220 s (p95 2.378 s).
- **Guest hooks/state:** `guest-hooks` and `guest-hooks-commands` verified;
  `state-fidelity` and `state-fidelity-server` identical.
- **Caveats unchanged:** the [26 Dec 0.1.21 archive notes](demo/live-run/REPORT.md)
  document a passed single-guest transaction and failed recovery with
  `wrong-phase` at 01:43. The raw capture and edited export are no longer
  retained in this checkout; the transcript and separate-run JSON records remain
  (the three recovered SIGKILL drills are a separate run).
  The rules-13 capacity gate reports a conservative shared-layer bound rather
  than an exact cluster fit; the 26 Dec rules-10 capacity result stays pinned
  alongside the latest rules-13 measurement.
