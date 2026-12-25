# Checkpoint 7 — cycle 242 (early checkpoint, 25 Dec 2026)

This checkpoint is written early (checkpoint 6 was at cycle 211; the cadence
would fall at ~261) to preserve state across an environment restart and the
strategy change made at cycle 239.

## What the entry is

`tejas0111/virtax-python` (`virtax_flow`), a virtax-native workflow layer on
memory-included points: `speculate`, `bisect` with cost/storage-bounded
checkpoint planning, `promote.canary`, warm-VM pytest fixtures, `Lineage`, a
deployable stdlib in-guest `/proc` observer (`guest/state_agent.py`), and
`adapt()` onto boxd's official `virtax` 0.1.19 client. Live site:
https://tejas0111.github.io/virtax-python/ (interactive `replay.html`),
72 s / 125 s captioned films in `docs/demo/`.

## Verified state (commit `6df3fea`, site `4a4cf28`)

- `./scripts/check.sh` -> `ALL CHECKS PASSED`: **444 passed, 2 real-cluster
  skipped, 0 warnings**; ruff + mypy clean over 111 files; 30/30 protobuf
  descriptors byte-identical to official `virtax` 0.1.19; 27/27 fake
  dual-SDK differential; 204 exact-event replay verification; 71.9 s / 125.4 s
  H.264/AAC films with SRT/VTT; 0 broken local links; no secrets.
- Coverage freshly measured with `coverage run -m pytest -q`: **90%**
  (8335 statements, 874 missed). Per-test pytest timeout raised 120 -> 240 s
  after two judges hit spurious timeouts under heavy concurrent load.
- Fresh clone on Google Colab CPU runtime installed with
  `pip install -e ".[dev]"` and ran the full suite: 444 passed, 2 skipped.

## Strategy change (cycle 239)

Scores plateaued at ~7.0–7.7 for 10+ cycles and **every** blind judge in
rounds 70–95 ranks the entry outside the prizes **solely** because
`.github/workflows/live.yml` and `cluster.yml` have 0 runs. No software-only
change can close that gap, so feature additions stopped and effort moved to
making the user-run live proof succeed on its first execution:

- `.github/workflows/live.yml` defaults to `mode=remote` (no KVM needed with
  `VIRTAX_API` / `VIRTAX_API_KEY` secrets). `mode=install` was audited line by
  line against `docs.virtax.dev/setup/install/one-server` and the real
  0.1.19 installer scripts; 9 first-run defects fixed (arch-aware official
  installer, kernel >= 6.17 + writable `/dev/kvm` gate, idempotent SSH key,
  `ssh`/`sshd`, `jq`-free route parsing, ufw/firewalld rules, 64 GiB pool,
  `vx cluster version`, mask-before-`GITHUB_ENV` heredoc, upload
  `if-no-files-found: warn`, 90-minute timeout). Every `run: |` block is
  syntax-checked with `bash -n` by `tests/test_docs.py`.
- `scripts/prove-live.sh` added: one-command local live proof producing all six
  JSON artifacts, refusing to run without credentials.

## Blocked paths (documented, never faked)

1. This instabox sandbox: no `/dev/kvm`, no `vmx`/`svm`, no
   `qemu-system-x86_64`, no `INSTABOX_API_KEY`, no `GITHUB_TOKEN`.
2. Google Colab CPU runtime: installed QEMU 8.2.2, but kernel 6.6.159+ has no
   `kvm`/`kvm_intel`/`kvm_amd` module, no `/dev/kvm`, no vmx/svm;
   `-accel kvm` fails. Evidence: `docs/COLAB_KVM.md`.
3. No `VIRTAX_API` / `VIRTAX_API_KEY` secrets are available to this sandbox.

## Remaining weakness and decisive user step

No real virtax cluster run or real-cluster video exists; all numbers in the
site, films, replay and 27/27 differential are explicitly labeled fake-plane.
The decisive step is user-only: **Actions -> "live cluster proof" -> Run
workflow** (`mode=remote` with `VIRTAX_API`/`VIRTAX_API_KEY` secrets, or
`mode=install` on a 6.17+ KVM host), or `./scripts/prove-live.sh` locally;
then attach `conformance.json`, `benchmark.json`, `differential.json`,
`bisect.json`, `state-fidelity.json`, `lineage.json` and a <=3-min real-cluster
video to `SUBMISSION.md` before 2 Jan 2027 23:59 CET. Final submit/publish is
never done automatically.
