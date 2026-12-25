# QEMU on Google Colab: what actually ran (and what it does NOT prove)

Per the user's request, we installed QEMU on Colab and tried to enable KVM on
every Colab runtime type available to this account. **KVM is not available on
any of them**, so we booted a real Debian Linux guest under QEMU **TCG**
(binary translation) and measured `guest/state_agent.py` against a real
QEMU `savevm`/`loadvm` snapshot. This is real empirical data about real `/proc`
state — but it is **QEMU TCG, not KVM and not virtax**. It is not live-cluster
evidence and must never be presented as such.

## KVM probes on all eligible Colab runtimes

| Runtime | Kernel | `/dev/kvm` | `vmx`/`svm` | `-accel kvm` |
| --- | --- | --- | --- | --- |
| CPU standard | 6.6.159+ | absent | absent | `Could not access KVM kernel module` |
| T4 GPU standard | 6.6.159+ | absent | absent | `Could not access KVM kernel module` |
| V5E1 TPU | runtime unavailable (service unavailable / quota) | — | — | — |

`modprobe kvm`, `kvm_intel`, `kvm_amd` all fail with `Module ... not found in
directory /lib/modules/6.6.159+`. QEMU 8.2.2 installs cleanly on both CPU and
T4 runtimes. See also `docs/COLAB_KVM.md`.

## Real QEMU TCG experiment (T4 runtime)

1. Built a Debian 12 (bookworm, kernel `6.1.0-50-amd64`, Python 3.11.2) ext4
   disk image with `debootstrap` + `mkfs.ext4 -d` + `qemu-img convert` to qcow2,
   and copied `guest/state_agent.py` into the guest at `/opt_state_agent.py`.
2. Booted with `qemu-system-x86_64 -accel tcg -m 1024 -drive
   file=disk.qcow2,format=qcow2,if=virtio -kernel vmlinuz-6.1.0-50-amd64
   -initrd initrd.img-6.1.0-50-amd64 -append "root=/dev/vda console=ttyS0 rw
   init=/bin/sh" -nographic -monitor unix:mon.sock,server,nowait`.
3. Started two user-space daemons (a sleeping process and a TCP listener on
   port 8080) and wrote `/etc/app.conf`; ran `python3
   /opt_state_agent.py inspect --paths /etc/app.conf` (`before2.json`).
4. Issued `savevm snap2` over the QEMU monitor.
5. Killed the daemons and overwrote `/etc/app.conf`; ran the agent again
   (`mutated.json`). `compare_states` reported 3 lost `python3` processes,
   lost `tcp:8080`, and changed `/etc/app.conf` — the agent detects real
   mutation on a real kernel.
6. Issued `loadvm snap2`; ran the agent again (`after.json`). Exact restoration
   of all 3 user daemons, `tcp:8080` LISTEN, and `/etc/app.conf` sha256
   `d96184da...`; RSS delta `-408 kB` (inside the 4096 kB tolerance).
7. **New empirical finding**: `StateDiff.identical` was still `False` solely
   because Linux `kworker/*` workqueue thread names churned across QEMU resume
   (`restored_diff` in `docs/qemu-tcg-fidelity.json`). Kernel worker threads
   are not guest workload processes.

## Code change driven by this real-kernel evidence

- `guest/state_agent.py` (and its packaged copy) now marks each process with
  `"kernel": true|false` based on an empty `/proc/<pid>/cmdline` (the definitive
  Linux signal for kernel threads).
- `StateDiff` reports `kernel_threads_changed` transparently, and
  `compare_states` excludes kernel threads from the user-space
  `processes_added`/`processes_lost` diff so ordinary kernel workqueue churn
  does not produce a false-negative fidelity report.

This improves fidelity measurement on real kernels; it does **not** validate
virtax memory-included points. Only a real `live.yml` / `prove-live.sh` run can
produce `state-fidelity.json` against virtax.

## Re-run with the kernel-aware v2 agent (`docs/qemu-tcg-v2-fidelity.json`)

Repeated the same real QEMU TCG `savevm snap3` → mutate → `loadvm snap3`
experiment with the updated `guest/state_agent.py` (7 user processes, 51
kernel threads, TCP 8080 LISTEN, `/etc/app.conf` = `fidelity-v2\n`):

- **After mutation**: `compare_states` reported 4 lost `python3` user
  processes, `tcp:8080` lost, `/etc/app.conf` changed, `-31180 kB` RSS,
  `identical: false`.
- **After `loadvm snap3`**: `identical: true`, exact user processes, TCP 8080
  LISTEN and file hash restored, RSS delta `+56 kB` (within the 4096 kB
  tolerance), with `kernel_threads_changed: 6` reported transparently.

This is honest empirical validation of the observer's `/proc` logic against a
real Linux kernel and a real VM snapshot — not virtax, not KVM.
