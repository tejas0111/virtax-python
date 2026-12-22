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
