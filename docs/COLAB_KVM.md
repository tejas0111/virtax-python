# Why Google Colab cannot run virtax (QEMU/KVM attempt, December 2026)

User requested trying to install QEMU with KVM on a Google Colab runtime and
running virtax there. We did this explicitly rather than assuming it was
impossible. **QEMU installs; KVM does not exist on the Colab host.** This is a
hardware/kernel boundary, not a configuration mistake.

## Exact attempt and observed output

Colab CPU standard runtime (`accelerator=NONE`, `shape=SHAPE_STANDARD`,
`variant=VARIANT_CPU`):

```bash
apt-get update -qq
apt-get install -y -qq qemu-system-x86 qemu-utils
# QEMU emulator version 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.20)

uname -r                      # 6.6.159+
grep -m1 -E 'vmx|svm' /proc/cpuinfo   # (empty)
ls -l /dev/kvm                # No such file or directory
ls /sys/module/kvm*           # (empty)
modprobe kvm                  # FATAL: Module kvm not found in directory /lib/modules/6.6.159+
modprobe kvm_intel            # FATAL: Module kvm_intel not found in directory /lib/modules/6.6.159+
modprobe kvm_amd              # FATAL: Module kvm_amd not found in directory /lib/modules/6.6.159+
qemu-system-x86_64 -accel kvm -m 64 -nographic -display none -no-reboot -kernel /dev/null
# Could not access KVM kernel module: No such file or directory
# qemu-system-x86_64: -accel kvm: failed to initialize kvm: No such file or directory
```

The same probe was repeated on the eligible **T4 GPU** runtime (`6.6.159+`,
QEMU 8.2.2): also no `/dev/kvm`, no `vmx`/`svm`, `-accel kvm` fails identically.
The eligible V5E1 TPU runtime was unavailable. There are also no
`VIRTAX_API`, `VIRTAX_API_KEY`, `GITHUB_TOKEN` or `INSTABOX_API_KEY` variables
in any Colab runtime, so a remote cluster cannot be reached from it either.

We therefore booted a real Debian Linux guest under QEMU **TCG** on Colab to
exercise `guest/state_agent.py` against real `/proc` and `savevm`/`loadvm`
snapshots; see `docs/QEMU_TCG_EVIDENCE.md`. That is real QEMU evidence, not KVM
and not virtax.

## Why QEMU TCG is not a substitute

`qemu-system-x86_64` runs without `-accel kvm` using TCG binary translation,
but virtax's memory-included points are built on KVM VM state and require a
KVM-capable Linux host with `/dev/kvm` (and the 6.17+ kernel mentioned in the
hackathon FAQ). TCG cannot expose `/dev/kvm` to a guest or provide the
KVM memory semantics that points/forks depend on. Installing QEMU on Colab
therefore cannot produce real virtax runs or real-cluster evidence.

## What this unblocks / what it does not

- Confirmed independently: Colab **can** run this repository's fake-plane
  verification in a clean environment (907 tests at the time of the Colab run, 30/30 proto descriptor
  parity, 27/27 dual-SDK differential).
- Confirmed independently: `guest/state_agent.py` works against real `/proc`
  on a real Linux kernel (see `tests/test_state.py`).
- **Unavailable on this Colab runtime**: real virtax cluster runs, real capture/fork timing,
  real `state-fidelity.json`. Those require either a KVM host or a remote
  virtax endpoint. See [the subsequent KVM cluster results](../evidence/README.md).

This documents the third independent host path checked for KVM (the local
instabox sandbox, Google Colab CPU, and the Colab kernel's loadable modules),
all with the same result. Per the workflow rules, this blocker is documented
and we take the software-only path rather than fabricating cluster evidence.
