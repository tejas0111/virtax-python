# Brief (source-linked)

Read 2026-12-22. The stored page text is `docs/research/hackathon-page.txt`
(hash in `.sha256`); the long-form notes are `docs/challenge-brief.md`.

## Sources

- Hackathon: <https://virtax.dev/hackathon/>
- Docs: <https://docs.virtax.dev/> (index: <https://docs.virtax.dev/llms.txt>)
- Roadmap: <https://virtax.dev/roadmap/>
- Architecture: <https://virtax.dev/architecture/>
- Performance: <https://docs.virtax.dev/internals/performance.md>
- Control API: <https://docs.virtax.dev/reference/api.md>
- Source: <https://github.com/boxd-sh/virtax>

### Field check — 27 Dec 2026, cycle 358

The [official rules](https://virtax.dev/hackathon/) still judge use of virtax,
difficulty and build quality. [PyPI](https://pypi.org/project/virtax/) lists
0.1.23. Three public [topic](https://github.com/topics/virtax) projects,
README evidence only, not confirmed submissions or head-to-head tests:
[Forkline](https://github.com/boothlord/forkline) promotes a winning live
agent branch; [Holdfast](https://github.com/GGGODLIN/holdfast) keeps TCP
connections alive while idle machines sleep; [vxpg](https://github.com/gifarz/vxpg)
targets PostgreSQL branching. Holdfast is the closest substitute for the
session demo. Lead instead with a release engineer's harder question: after
restoring three tiers, which acknowledged orders survive, and does the next
write stick on all three? Use the independent capture as the measured control.

27 Dec, cycle 359: rechecked the official criteria above and PyPI (0.1.23).
[Holdfast's example](https://github.com/GGGODLIN/holdfast#readme) describes
the peer resetting a connection before wake. That is a different failure
from a restored application rejecting the next order. Compare writes after
restore, not a during-capture loss count against a pre-capture guarantee.

## What the page says (as of today)

- **Dates**: 21 Dec 2026 - 2 Jan 2027, submissions close **2 Jan 2027 23:59 CET**.
- **Prizes**: 1st $10,000, 2nd $3,000, 3rd $2,000; one prize per team.
- **Teams**: 1-4 people, 18+, each on one team; every member joins the boxd
  Discord and stars the repo.
- **Judging**: "the virtax team judges the technology: what an entry does with
  virtax, how hard the problem is and how well it is built. Not the presentation
  or the business idea." (No weights are given; I assume equal.)
- **Hand-in**: a public repository with a README (what it does, how to run it,
  what is new) and a video of at most 3 minutes, through
  <https://virtax.dev/hackathon/submit>. The last hand-in counts.
- **Entries**: built during the hackathon and running on virtax; earlier code is
  allowed if the README says what was made during it; third-party code under its
  own license.
- **Wanted ideas**: apps on top (managed DBs, Kubernetes, AI sandboxes); host or
  guest services (metadata, metrics, log shipper); integration points (eBPF,
  placement, metering, custom API endpoints); **a Python SDK or an SDK in another
  language**; installers for AWS/GCP or more host distributions. "Other ideas
  count too."
- **No license needed** for the hackathon; a cluster runs without a key.

## Assumptions logged

- Equal weights across the three judging axes (none are given).
- "Running on virtax" includes a client/tooling entry: the page's own ideas list
  a Python SDK.
- The deadline is CET (Amsterdam, the organizer's seat).

## 26 December 2026 — rules and hand-in recheck

Sources checked: [event and registration](https://virtax.dev/hackathon/#register), [full rules](https://virtax.dev/hackathon/#rules), [submission form](https://virtax.dev/hackathon/submit).

- **Window:** registration opened 21 December 2026. Register and submit by **2 January 2027, 23:59 CET (22:59 UTC)**. The last submission counts.
- **Eligibility:** one team per person, 1–4 members aged 18+. Every member must join `#virtax-hackathon` on [Discord](https://discord.gg/ka46ermEUB). Registration asks for a [GitHub star](https://github.com/boxd-sh/virtax) for human verification. Boxd employees, contractors and their household members cannot win; prizes must be lawful to pay where entrants live.
- **Build:** run on virtax using your own server. Identify work done during the event in the README if reusing earlier code. Respect third-party licenses and the repository code of conduct.
- **Judging:** what the entry does with virtax, problem difficulty and engineering quality. Judges may ask for a live run. **Prizes:** $10,000 / $3,000 / $2,000, one per team. Winners must reply within 14 days; the contact receives payment by bank transfer within 30 days of replying.
- **Hand-in:** a team member supplies the registered team name, any member's email, public repository, video link and a few sentences explaining the project and its use of virtax. README: what it does, how to run it, what is new. Required video: show it running in **3 minutes or less**; screen recording accepted via YouTube, Loom or an accessible file. A separate demo link is optional.

**Assumption log (26 December).** CET is explicit. No scoring weights are published; equal weighting above is a planning assumption. The form does not specify who must star the repository beyond the registration prompt. It gives no minimum worker count. Disclose the single-worker setup and show a real run; an offline check alone does not demonstrate cluster execution.

**Research implication:** show how a restored stack handles the next order, then how the old reader misses a confirmed order during migration. [Field update and evidence](research/competition/2026-12-26-field-update.md).

### 28 Dec 2026 — new sponsor release and operator baseline

Rechecked [judging, deadline and FAQ](https://virtax.dev/hackathon/): one
server is enough to enter, not evidence of failover. A video must show the
entry running. Use a terminal excerpt, not just motion graphics. [Holdfast](https://github.com/GGGODLIN/holdfast#readme)
reports 10/10 requests answered after sleep vs 5/10 without it. That is a
credible, narrow peer-timeout demo, not an independent benchmark here. Our
operator question is different: can the restored tiers accept a write?
[Upstream performance](https://docs.virtax.dev/internals/performance.md)
checks acknowledged rows after moving Postgres, not rolling back a group.
Compare next writes from the same ledger format, not absolute order counts.

[0.1.24](https://github.com/boxd-sh/virtax/releases/tag/v0.1.24) and
[0.1.25](https://github.com/boxd-sh/virtax/releases/tag/v0.1.25) shipped since
the previous check. Rules 13 change memory accounting; descriptor agreement
is not permission to use rules-12 sizing. See [client checks](UPGRADE_NOTES.md).

The latest live-cluster evidence is the **28 Dec 2026** run on virtax **0.1.25** (build `14b855de77d891b0`, rules 13; `evidence/cluster-2026-12-28-0125/`, 24 JSON reports): independent points restored 6 / 34 / 42, Fleet Cut restored 5,404 equal ledgers and persisted next order 5,405, a matched 1.914 s cut window saw 10 acknowledgments and 1 busy refusal with 8 of those 10 acknowledgments in the restored ledgers plus every pre-snapshot acknowledgment (the other 2 are not in the restored ledgers and their order numbers 5,405–5,406 follow the restored prefix; admission is closed until Resume, so they are acknowledged after Resume and appear among the 7,258 post-Resume orders; client acks at cut return 5,396 + 10 = 5,406 > restored 5,404; per-ack timestamps in `cut_window_ack_times` show the first 8 acks (orders 5,397–5,404, matching the restored prefix; `cut_window_acks_in_restored` = 8) within ~0.13 s at cut start, then a ~1.75 s gap and the final 2 acks (5,405–5,406) at the cut's return after Resume (`cut_returned_after_seconds` 1.911; 1.914 s window), consistent with post-Resume acknowledgment; fenced window 1 busy refusal), restored forks resumed and accepted 208 → 209, the restored session continued on port 41222 (restored 171 → final 183; original 251), coordinator recovery took 0.55 / 0.75 / 1.13 s, and the rules-13 capacity gate returned deficit on two 640 MiB points (demand 12; 12 known slots, pool fit with flow 12 missing 0, warm flow 0 missing 12, loss 12 missing; advice 1 additional 12-slot worker) using conservative shared-layer accounting (see [README](../README.md)). Earlier 26 Dec 2026 numbers on virtax 0.1.21 (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`) describe that earlier run.

### 28 Dec 2026 recheck

Re-read https://virtax.dev/hackathon/: unchanged. Deadline 2 Jan 2027 23:59 CET; hand-in is a public repo with README + a video of 3 minutes or less through virtax.dev/hackathon/submit (a team may hand in again; last counts). Judging: what the entry does with virtax, how hard the problem is, how well it is built; a video should show it running; they may ask to see an entry run.

### Field update — 30 Dec 2026

Rechecked the sources on 30 Dec 2026:
- Hackathon page <https://virtax.dev/hackathon/> is unchanged: runs 21 Dec 2026
  to 2 Jan 2027; hand-in is a public repository + README + video (≤3 min) via
  <https://virtax.dev/hackathon/submit>; judging is what the entry does with
  virtax, problem difficulty and engineering quality; prizes $15k total.
- PyPI <https://pypi.org/project/virtax/> now lists **0.1.27** (0.1.26 rules 14
  on 29 Dec, 0.1.27 rules 15 on 30 Dec 2026); descriptors changed additively in
  5 shared files vs 0.1.25. This repository synced vendored protos/stubs to
  v0.1.27 and checks 30/30 descriptor parity; live evidence remains pinned to
  the 28 Dec 0.1.25/rules-13 bundle and the 26 Dec 0.1.21/rules-10 bundle.
- GitHub topic <https://github.com/topics/virtax> (30 Dec 2026) shows active
  public entries including vxpg, sandbar, virtax-h, virtax-gaming, vxmeta,
  as-you-were, lifeboat, rewind, viltrum, virtax-go and midstep; earlier
  surveyed comparators (Holdfast, Forkline, vxpg) remain the closest.
