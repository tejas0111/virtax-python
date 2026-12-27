# Field update · 27 December 2026

Snapshot of the public virtax holiday hackathon field, read 27 Dec 2026.
Research only, **not an official gallery, eligibility list or ranking**. Numbers
and claims are project-reported unless this repository verified them; nothing
below was reproduced head-to-head.

## Official rules and pages (rechecked 27 Dec 2026)

- Hackathon page <https://virtax.dev/hackathon/>: unchanged since the 26 Dec
  read — 21 Dec 2026 to 2 Jan 2027, hand in before **2 January at 23:59 CET**;
  $10,000 / $3,000 / $2,000; teams of 1–4; "Send a video of up to three minutes
  so we can see it run. A screen recording is fine." Judging: "what you built
  on virtax and how it works under the hood. The prizes go to the
  engineering."
- Hand-in form <https://virtax.dev/hackathon/submit>: Code, Video (≤3 min,
  "showing it run", YouTube/Loom/file link), Demo optional, What you built.
- Upstream releases: `v0.1.23` is latest (27 Dec 2026, rules 12); PyPI
  `virtax` latest is 0.1.23. Our repo synced protos/SDK to 0.1.23 (cycle 314).

## New public entries found since the 26 Dec update

Found via GitHub repository search sorted by recently updated (queries below);
descriptions come from each repo's page. Depth is not judged here.

| Repo | What the description/README says | Note |
| --- | --- | --- |
| [edycutjong/earlyriser](https://github.com/edycutjong/earlyriser) — **Early Riser** | Lets a sleeping virtax machine answer before all its memory has arrived: 17 patches to virtax's host module (Zig/C), storage server and worker (Rust); custom `checker/` with random schedules (20k+ per arch, 0 wrong bytes); live GitHub workflow wakes a real 2 GiB machine on virtax 0.1.21, compares 524,288 pages (0 wrong), kills the storage server twice; own browser replay demo and 2:43 video; explicitly says speed gain not measured on its own server. | Started 24 Dec; the deepest host/kernel-level entry surfaced so far. Strong on honesty and test design. |
| [shiran-yu/virtax-sentry](https://github.com/shiran-yu/virtax-sentry) | Egress by name and one byte budget for a virtax machine and all its forks, enforced in eBPF. | Host-level egress policy; roadmap "integration points" lane. |
| [LSUDOKO/nine-lives](https://github.com/LSUDOKO/nine-lives) | A running virtax machine that survives `kill -9` of its own monitor. | Process-monitor continuity. |
| [Ghost-Quantum/checkpoint-agent](https://github.com/Ghost-Quantum/checkpoint-agent) | Safe execution for AI agents on virtax points: checkpoint, verify, rollback, fork-and-race. | Crowded agent-safety / speculative execution lane. |
| [Cubiczan/cubiczan-virtax-sandbox](https://github.com/Cubiczan/cubiczan-virtax-sandbox) | Governed AI-agent sandbox orchestrator built on virtax. | Agent sandbox lane. |
| [backburner036-prog/virtax-go](https://github.com/backburner036-prog/virtax-go) | Go SDK for virtax. | Roadmap "more languages" lane; SDKs now span Python (Branchbox, revan997, ours), TS/Rust official, and Go. |
| [hibi89/virtax-holiday-hackathon-2026-2027](https://github.com/hibi89/virtax-holiday-hackathon-2026-2027) — LOWTIDE | Review preview network leases by ID, block stale cleanup plans and verify surviving networks on virtax. | Network lifecycle tooling. |
| [nightloom-dev/virtex-agent](https://github.com/nightloom-dev/virtex-agent) — Lazarus | "virtax Holiday Hackathon" (repo name misspelled `virtex`). | Listed for completeness; no detail read. |

## Previously seen entries that moved

- [nikolas-sapa/virtax-hackathon](https://github.com/nikolas-sapa/virtax-hackathon)
  (**Undo for AI agents**) now shows 251 commits (121 on 26 Dec). The README
  adds real AI-agent jobs (Claude Opus/Sonnet/Haiku running a shop with
  payments and e-mails; nothing wrong left in 10 runs) alongside selective
  rollback of the machines that could have heard a refused payment, the
  gateway holding outbound effects, fork-three-fixes, and 100,000 random
  histories / 525,454 crashes with 0 broken promises. Very strong on
  distributed rollback semantics and real-cluster CI (`virtax.yml`, `ten-times.yml`).
- [VladimirRadev/understudy](https://github.com/VladimirRadev/understudy): still
  the reference for power-loss continuity (52 power cuts, 0 confirmed writes
  lost, 52/52 connections continued, median 4.3 s pause per its README/video).
- [stellarlumens29/branchbox](https://github.com/stellarlumens29/branchbox):
  description now also names "transactional attestation, Postgres branches,
  eBPF egress containment".

## How our entry differs (what the comparison does and does not support)

Our entry (`tejas0111/virtax-python`, **virtax-flow**) is not in the table
above. Its distinct mechanism is a **protocol for one consistent capture
boundary across a stateful multi-tier workload** (Fleet Cut via the virtax
guest service), measured against fair independent captures on the same
workload, plus an **offline verifier** of the 24 saved real-cluster reports
(`python3 scripts/verify_evidence.py`), an N−1 capacity gate with min-cut
advice and remediation, recovery certification, restored-fork/session
continuity proofs, and rules-1–12 support on 0.1.23.

- Entries like Early Riser change virtax itself (host module/worker/storage) —
  deeper platform work than we can claim; we build on the public API and
  guest service as the hackathon asks.
- Entries like Undo/Understudy target continuity or rollback of distributed
  machines; we target **release decisions for acknowledged application orders**
  (web/db/cache receipts across capture/rollback/fresh-write) and make the
  evidence reproducible offline.
- SDKs and agent-safety projects are crowded lanes; we do not claim novelty
  there.
- Fair test still to run if compared directly: same workload, same capture
  spacing, same fault; compare acknowledged-receipt preservation, next-write
  acceptance on every tier, and whether an independent verifier can check the
  saved reports without rerunning the cluster. We have not run rivals' code.

## Sources read 27 Dec 2026

- <https://virtax.dev/hackathon/> and <https://virtax.dev/hackathon/submit>
- <https://github.com/boxd-sh/virtax/releases> and PyPI `virtax` JSON
- <https://github.com/edycutjong/earlyriser> (README)
- <https://github.com/nikolas-sapa/virtax-hackathon> (README)
- GitHub repository search `virtax hackathon`, sorted by recently updated
  (`https://github.com/search?q=virtax+hackathon&type=repositories&s=updated&o=desc`)
- Repo pages for shiran-yu/virtax-sentry, LSUDOKO/nine-lives,
  Ghost-Quantum/checkpoint-agent, Cubiczan/cubiczan-virtax-sandbox,
  backburner036-prog/virtax-go, hibi89/virtax-holiday-hackathon-2026-2027,
  nightloom-dev/virtex-agent (metadata descriptions only)
- Earlier field surveys: [`hackathon-entries.md`](hackathon-entries.md) (23 Dec),
  [`2026-12-26-field-update.md`](2026-12-26-field-update.md)
