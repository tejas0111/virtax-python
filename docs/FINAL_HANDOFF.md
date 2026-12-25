# Final hand-in: the user-only live proof

Everything that can be built and verified without a virtax cluster is done and
green (see `docs/checkpoint-7.md`). The remaining step needs credentials or a
KVM host that only you have; this sandbox has no `/dev/kvm` and no cluster
credentials, and no `GITHUB_TOKEN` is available to dispatch workflows.

## 1. Produce real-cluster evidence (pick one)

**A. GitHub Actions (recommended, ~10 min, no local KVM needed):**
1. In `https://github.com/tejas0111/virtax-python` → **Settings → Secrets and
   variables → Actions → New repository secret**, add `VIRTAX_API` (bare host
   or `https://...`) and `VIRTAX_API_KEY` from `vx` / `.virtax-state/api-key`.
2. **Actions → live cluster proof → Run workflow**, keep defaults
   (`mode=remote`, `version=0.1.19`), click **Run workflow**.
3. Download the `real-cluster-evidence` artifact when it finishes.

**B. GitHub Actions with a fresh self-hosted virtax:**
Use `mode=install` and set `runner` to a self-hosted KVM host with kernel
6.17+ (standard `ubuntu-24.04` GitHub-hosted runners lack both). No secrets
needed; the workflow follows the official `one-server` recipe.

**C. Local shell against a cluster you already have:**
```bash
export VIRTAX_API=<address> VIRTAX_API_KEY=<key>
./scripts/prove-live.sh
```
The script refuses to run without both variables and writes only real output.

All three paths write the same six reports: `conformance.json`,
`benchmark.json`, `differential.json`, `bisect.json`, `state-fidelity.json`,
`lineage.json`, plus `cluster-info.txt` in Actions. `state-fidelity.json` is
the empirical `/proc` process/socket/file diff across a real captured memory
point; nothing in the repository fabricates it.

## 2. Attach the evidence to SUBMISSION.md

Add a short section with the cluster build (`vx cluster version`), the exact
commands run, and links to the six JSON files (commit them under
`evidence/` or attach them as required by the submission form). State plainly
which numbers came from the cluster and which came from the fake plane.

## 3. Record a ≤3-minute real-cluster video

Screen-record a terminal showing `vx cluster version`, then
`python -m virtax_flow doctor`, `conformance`, `bisect
examples/bisect-cluster-scenario.json --api "$VIRTAX_API" --max-points 4`,
and `state-fidelity`, narrating the measured timings. Keep the existing
72 s / 125 s animated films as overview; the real terminal recording is the
proof judges look for. Avoid printing `VIRTAX_API_KEY` on screen.

## 4. Final submit

Click the hackathon's final submit button **yourself** before
2 Jan 2027 23:59 CET. This repository never submits or publishes on your behalf.
