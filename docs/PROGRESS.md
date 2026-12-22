# Progress

## Done

- Hackathon page and rules read and recorded (`docs/challenge-brief.md`).
- Sponsor docs read: quickstart, one-server, services, Control API, TypeScript
  and Rust SDKs, vx, architecture, roadmap.
- Research: `docs/research/past-winners.md` (no previous virtax edition; the
  Supabase and Fly.io comparables with sources), `competitors.md` (13 products),
  `ideas.md` (43 ideas by four methods, clustered, top 15 attacked),
  `decision.md` (scores, the pick, the backup, pre-mortem).
- Protos vendored from npm `virtax@0.1.16`; three rpc/return name collisions
  fixed and documented in `proto/README.md`; stubs generated.
- Sync client (machines, disks, points, networks, ports, hosts, ranges, cluster,
  secrets, access, images, streaming exec/spawn, files, waits, forks,
  `fork_many`/`branches`) and async client for the core surface.
- The fake control plane (`virtax.testing.control`), a real gRPC server.
- 30 tests pass, 1 cluster smoke test is skipped without `VIRTAX_API`; ruff and
  mypy clean. `examples/demo.py` runs with no cluster.
- Repo: README, ARCHITECTURE (Mermaid), PRODUCT_SPEC, DESIGN, ADRs, CI,
  Dockerfile, compose, Makefile, issue/PR templates, LICENSE, CONTRIBUTING,
  SECURITY, CHANGELOG, `.env.example`, `RUNNING_ON_A_CLUSTER.md`.
- Landing page and docs (`site/`), screenshots, a 71 s captioned video and a
  56 s cut (`docs/demo/`).
- Judge simulation (`docs/JUDGES.md`) and the submission draft (`SUBMISSION.md`).
- Production layer: typed error subclasses, retries with backoff, leader discovery
  and reconnect, `ClientConfig`/`Retry`, a user-agent and logging. Tested against the
  fake (including a two-node leader-fallback test).
- Async parity for the whole core surface (phases, forks, branches, spawn,
  hosts, secrets, access), the fake's Access service, and tests for all of it.
  Coverage is 85% of the hand-written client.
- Device hotplug, egress rules and net names in the client and the fake, tested.
- Host and secret stores served by the fake, with the SDK's host and secret
  operations tested; machine move/back tested. Coverage measured: 82% of the
  hand-written client (ids 100%, models 98%, errors 88%).
- Warm-VM test kit: `virtax_golden` and `virtax_sandbox` fixtures (a fork per test),
  and the async client now covers the phase changes, forks, disk/port/cluster groups.
- Event waits survive a stream ending: `until` and `watch` reopen from the last
  event, `cluster.events(resume=True)` does the same, and the fake can cut a
  stream once to test it.
- A pytest plugin (`virtax.testing.pytest_plugin`, auto-registered), an API
  coverage map (`docs/API_COVERAGE.md`) and a worked tutorial
  (`docs/TUTORIAL.md`, executed end to end before it was written).

## Next (the submitter's steps)

- [ ] Push the repository to a public GitHub URL and replace `your-org` links.
- [ ] Run `tests/test_cluster.py` on a server with KVM (the only unproven part).
- [ ] Register the team on virtax.dev and join the Discord.
- [ ] Review and submit `SUBMISSION.md` with the video at the form.

## Decisions

1. **Python SDK** over the flashier branchable sandbox: the sandbox is more
   novel but cannot be finished or verified without a real cluster, and an
   entry must run. The SDK includes the marquee fork/branch workflow.
2. **Vendor the protos, commit the stubs**: install without `protoc`, every API
   field available (`docs/adr/0001`).
3. **The fake runs the real servicers on a real socket** (`docs/adr/0003`).
4. **Models keep `.raw`** (`docs/adr/0002`).
5. **Honesty over claims**: no cluster run is claimed anywhere; the video and
   README say what is real and what is not.

## Open risks

- No real cluster in this environment (no `/dev/kvm`) - the "running on
  virtax" rule is proven only by the fake and the official protos here.
- No GitHub token: the public repo must be pushed by the submitter.
- No public address or deploy credentials: the landing page has no live URL.
- No TTS: the video is captioned.
- The async client covers the core, not every sync operation.
- The fake implements the core services, not every API method.

## Skills

None installed. The session's skills were followed in spirit (planning, tests,
verification before claiming done); no skill marketplace was reachable and no
new skill was needed. Remotion is not installed: the video uses Pillow and
ffmpeg, which are.
