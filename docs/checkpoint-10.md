# Checkpoint 10 — 28 December 2026 (through cycle 604)

Working checkpoint after the fresh virtax 0.1.25 (rules 13) evidence run and
the rules-13 capacity work. Earlier checkpoints are in `docs/archive/`.

## Verified state

- Repository: `evidence/cluster-2026-12-28-0125/` — 24 JSON reports,
  `cluster-info.txt`, `MANIFEST.json` and raw logs (`proof-live.log`,
  `proof-extras-partial.log`, `proof-remaining.log`,
  `proof-tx-fleet-rerun.log`, `proof-notes.txt`).
  `python3 scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain`
  → `PASS: 24 JSON files passed, build 14b855de77d891b0`.
- Earlier pinned bundle `evidence/cluster-2026-12-26/` (virtax 0.1.21, rules
  10, build `8c7846ee18fee6db`) still verifies: 24 JSON.
- Fresh cluster: single-node KVM on boxd box `wide-bay`, 8 vCPU / 32 GiB,
  2 members (`worker-0`, `ingress-0`), one worker.
- Tests: `pytest -q` → 1,244 passed, 2 skipped, 1 xfailed; ruff and mypy
  clean; clean-clone `uv pip install -e ".[dev]"` quickstart verified.
- Headline 0.1.25 numbers: independent back-to-back 6/34/42 (1.044 s span;
  43 of 43 capture-window acks missing from earliest tier); staggered
  independent missing 1,337; Fleet Cut 5,396 pre-snapshot acks, restored
  5,404 equal, next order 5,405, post 7,258, matched 1.914 s cut window with
  10 acks and 1 busy refusal (8 in restored prefix); fork continuation
  208→209; session continuity 171→183 on port 41222 (original 251);
  recovery 0.55/0.75/1.13 s; paired benchmark 10 trials alternating arm
  order, divergence 4/10 vs 0/10, total medians 1.423 vs 2.220 s.
- Capacity rules 13: accepted with conservative shared-layer accounting
  (`layer_accounting="conservative_shared_layers"`); live run: two 640 MiB
  points, demand 12 → slots_exact 42, slots_known/possible 12, baseline pool
  fit (flow 12), warm deficit 12, worker loss 12/12, advice 1 additional
  worker. A slot double-counting bug was fixed in `7baad8d`.

## Blind judging

Panels ran from cycle 598 through 604 (fresh subagents each time; only the
submission and the official three criteria supplied). Scores by cycle
(sponsor / veteran / skeptic, out of 30): 598: 25/26/26; 599: 25/24/18;
600: 25/22/21; 601: 26/22/23.5; 603: 25/23/21; 604: 25/22/22.
Median mean ≈ 23/30 (7.7/10). No rank against competitors is claimed;
judges consistently said competitor ranking was unsupported without
independent evidence.

## Recurring weaknesses

1. Single-worker real hardware: only one `virtax-worker`; multi-worker
   placement and failover are covered by unit/oracle tests only.
2. Fleet Cut requires an application admission fence; without it `consistent`
   certifies the protocol, not transactional integrity.
3. Paired benchmark first-read epoch metric favours stopped consumers; the
   capture-time ledger comparison is the transaction-fleet experiment.
4. Cut-window acknowledgment timing uses per-ack timestamps (`cut_window_ack_times`) and
   `cut_returned_after_seconds` (first 8 acks within ~0.13 s, then a ~1.75 s gap, final 2 at cut
   return; `cut_window_acks_in_restored` = 8); there is no separate server-side admission log.
5. Evidence hashes are self-attested (operator-generated manifest/verifier).
6. The primary 87 s proof film is the 28 Dec 0.1.25 run; the earlier 87 s film
   illustrates the 26 Dec 0.1.21 run, and both are scoped as such.

## Blockers

- `thin-star` (the second boxd machine) runs a different kernel without
  matching virtax host-module headers; org machine limit is 2/2. A
  machine-limit request for 4 VMs was submitted to boxd and is pending.
- Rules-13 capacity layer accounting is a conservative bound because the
  cluster inventory exposes no layer graph.

## Next targets

- If a second worker host becomes available: two-worker placement/failover
  evidence (S3/MinIO bucket pool over TLS was identified as the viable
  storage path; NVMe-oF target is unavailable on these hosts).
- Further tighten benchmark claims or add a capture-time state check that
  does not depend on consumer scheduling.
- Refresh the film numbers for the 0.1.25 run if time permits.
