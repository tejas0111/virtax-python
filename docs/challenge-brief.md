# Challenge brief: virtax holiday hackathon

Sources: <https://virtax.dev/hackathon/> and <https://docs.virtax.dev/>, read 2026-12-21.
Rules quoted from the hackathon page's "The full rules" section; where I paraphrase, the
source is linked.

## At a glance

| | |
| - | - |
| Organizer | Azin Tech Operating Company B.V., the company behind boxd and virtax |
| Dates | Registration opened 21 Dec 2026; submissions close **2 Jan 2027, 23:59 CET** |
| Team | 1 to 4 people, each on one team; 18+ |
| Prizes | 1st $10,000, 2nd $3,000, 3rd $2,000 (one prize per team) |
| Entry | Public repository + README + video of 3 minutes or less |
| Judging | "The virtax team judges the technology: what an entry does with virtax, how hard the problem is and how well it is built. Not the presentation or the business idea." |

## Judging criteria and weights

The page states the three axes explicitly but **gives no weights**. Per the task
instructions I assume equal weight for:

1. **What the entry does with virtax** (1/3 assumed) - does it use virtax genuinely,
   and does it extend the platform rather than sit beside it?
2. **How hard the problem is** (1/3 assumed) - engineering difficulty, depth of the
   API surface touched, correctness under concurrency/streaming/failure.
3. **How well it is built** (1/3 assumed) - code quality, tests, docs, whether it runs.

"Not the presentation or the business idea" means design polish and market size are
tie-breakers at most. The video is a *demonstration* requirement, not a pitch.

## Required or sponsor technology

- **virtax** is the only sponsor technology. The rules require entries to be "built
  during the hackathon and running on virtax". It must be genuinely used, not mentioned.
- The control plane is the product: `vx`, the console, the TypeScript SDK and Rust SDK
  are all clients of one gRPC API (`virtax.control.*`). Anything built on that API is
  fair game.
- The hackathon page's Ideas section (from the roadmap) explicitly welcomes:
  apps on top (managed DBs, Kubernetes, AI sandboxes), host/guest services, integration
  points (eBPF, placement, metering, custom API endpoints), **more languages: a Python
  SDK**, and installers (GCP/AWS/other host distributions).

## Eligibility, submission and deliverables

- 18+, solo or team of up to 4, each person on one team. Employees/contractors of boxd
  and people they live with may build but cannot win.
- Entries must be lawful and must not harm others; the virtax repository code of
  conduct applies on Discord and to every entry.
- Earlier code is allowed "if your README says what you built during the hackathon";
  third-party code is allowed under its own license.
- Hand-in: a member of the team sends **a public repository with a README (what it
  does, how to run it, what is new)** and **a video of three minutes or less**, through
  <https://virtax.dev/hackathon/submit>. Last hand-in before the deadline counts.
- The organizers may ask to see an entry run. Judges' decision is final.
- Registration requires every member to join `#virtax-hackathon` on the boxd Discord
  and to star <https://github.com/boxd-sh/virtax> (the page uses this to verify humans).
- No license is needed for the hackathon: "A hackathon entry is not commercial use",
  and a cluster runs without a license key.

## Prize categories

Only the three place prizes are listed. There are no stated niche or special prizes
(e.g. no "best Python SDK" or "best use of points"). Any niche angle is therefore a
*route into the top three*, not a separate purse.

## README requirements (from the task, reinforced by the rules)

The rules' README requirement is minimal (what it does, how to run it, what is new).
The task instructions ask for much more, and a stronger README can only help a judge
who has to run the thing.

## Ambiguities and the assumptions I chose

| Ambiguity | Assumption |
| - | - |
| Weights of the three judging axes | Equal (1/3 each), since unstated |
| "Running on virtax" for a client library or developer tool | The Ideas section lists a Python SDK as a wanted entry, so an SDK that talks to the virtax API counts; the demo must show it driving a cluster (or a protocol-faithful fake where no cluster is available) |
| Whether a live cluster is available to every entrant | The FAQ says entrants need their own Linux server with KVM and kernel 6.17+. Our build environment has no `/dev/kvm`, so the entry is developed against a protocol-faithful fake control plane and must be verified on a real cluster by the submitter |
| Timezone of the deadline | CET, as stated (Europe/Amsterdam on 2 Jan is CET) |
| Team eligibility / Discord / GitHub star | Out of scope for code; the human submitter must do these |
| What "public repository" means | A public GitHub repo; our environment has no `GITHUB_TOKEN`, so the repo is prepared locally and pushed by the submitter |
| Whether a polished landing page matters | Judging says no, but the task asks for one; it is a tie-breaker, not a strategy |

## What this means for strategy

Because the judges weight engineering and depth on virtax, the winning move is a
*hard, real* piece of virtax engineering that fills a stated roadmap gap and can be
tested without hand-waving. Presentation is deliberately not where the score comes from.
