# Transactional fence adapter for Fleet Cut

> **Run scope:** this page describes the **26 Dec 2026** run on virtax **0.1.21** (build `8c7846ee18fee6db`, rules 10; `evidence/cluster-2026-12-26/`). For the **30 Dec 2026 concurrent SQLite run** on virtax **0.1.25** (build `14b855de77d891b0`, rules 13), see the [workload guide](CONCURRENT_SQLITE.md) and [recorded report](demo/concurrent-2026-12-30/REPORT.md).

`src/virtax_flow/fence.py` provides a reusable, stdlib-only admission fence that
turns Fleet Cut's arbitrary shell commands into an explicit protocol. It can run
inside a guest service command, as a CLI, or directly in tests.

## State machine

```
OPEN --quiesce--> CLOSING --drain ok + flush ok--> FENCED (token, drained_seq)
  ^                                                  |
  |                                                  | resume (agreement)
  +--------------------------RESUMED------------------+
```

* **OPEN** – admission is open; operations run normally.
* **CLOSING** – admission is closed; in-flight operations are draining.
* **FENCED** – admission stays closed; carries a monotonic fence token and the
  last durably committed sequence.
* **RESUMED** – admission re-opens after participant agreement.

A timed-out quiesce never reports success and leaves the fence fenced/closed.

## Protocol invariants

1. **Busy refusals during closing/draining.** Once `close_admission()` runs, every
   new `admit()` returns `allowed=False` with an explicit `busy`/`refused`
   response.
2. **Drain waits for zero.** `drain()` blocks until the in-flight counter is
   zero or the deadline expires; on timeout it returns `ok=False`.
3. **Durable flush.** The configured flush/checkpoint callback runs only after
   the drain succeeds; a failing or timing-out flush blocks publication.
4. **Publish token + sequence.** On success a monotonic integer token and the
   drained committed sequence are stored and persisted.
5. **Refuse while fenced.** While fenced, all admission attempts are refused.
6. **Resume requires agreement.** Resume succeeds only when at least the
   configured quorum (default: all) of participants report the same token and
   drained sequence. A mismatch rejects resume and leaves the fence fenced.
7. **Idempotent, not replayable.** Re-running quiesce with the same certified cut
   returns the same token; re-running resume after success returns success.
   Quiescing a cut name that was already released is rejected. Only one quiesce
   transition may be in progress; a second cut cannot take over the fence.
8. **Timeout behavior.** A timeout returns `ok=False`, `timed_out=True`, with no
   token, and does not claim success. A timed-out, unflushed or otherwise
   uncertified fence cannot be resumed with supplied tokens; retry quiesce for
   the same cut to completion.
9. **Membership is bound at quiesce.** Resume must use the stored participant
   list; a subset (or unknown participant) is rejected. State directories from a
   different cut are rejected too.
10. **Crash recovery and fail-closed corruption.** State is written atomically
   with fsync; reopening the store restores fenced/open status, token, sequence
   and participants. Unreadable or malformed state fails closed (admission
   refused, fence reported fenced) rather than silently reopening admission.

## CLI

Guest-service reference commands can call the module directly:

```sh
python3 /opt/virtax-flow/fence.py quiesce \
  --state /var/lib/virtax-flow/fence \
  --cut "$CUT" \
  --participants machine-a,machine-b,machine-c \
  --drained-seq 4649 \
  --timeout 4 \
  --flush '/opt/orders/bin/drain-and-flush'

python3 /opt/virtax-flow/fence.py resume \
  --state /var/lib/virtax-flow/fence \
  --cut "$CUT" \
  --participant-tokens 7,7,7 \
  --participant-seqs 4649,4649,4649

python3 /opt/virtax-flow/fence.py status --state /var/lib/virtax-flow/fence
```

Exit codes: `0` success, `1` fence rejected/timed out, `2` usage or I/O error.

`--participants` accepts either a comma list or an integer count. `--state-dirs`
can replace inline token/sequence arguments by reading each participant's
`state.json`. For a single-member store, the member name is its identity. For
a shared membership list, name each source state directory after its owner
(e.g. `/var/lib/fences/machine-a` for `machine-a`). Quiesce records that identity;
resume rejects unknown owners, duplicate owners (including copies or aliases),
and ambiguous multi-member records without a stored identity. With no membership
list the resolved source directory path is the identity. Use trusted state files:
these identifiers do not authenticate a participant.

## Configuring Fleet Cut guest-service commands

Fleet Cut exports the request's **cut ID** as `VIRTAX_CUT` to the `quiesce` and
`resume` commands. This string is not the adapter's numeric fence token. The
following **single-member** example reads the current token and sequence from
the local certified state on every resume, including subsequent cuts. Replace
the machine name and paths with your own:

```json
{
  "quiesce": [
    "python3 /opt/virtax-flow/fence.py quiesce --state /var/lib/virtax-flow/fence --cut=\"$VIRTAX_CUT\" --participants machine-a --drained-seq \"$(cat /var/lib/orders/committed)\" --timeout 3 --flush /opt/orders/bin/drain-and-flush"
  ],
  "resume": [
    "python3 /opt/virtax-flow/fence.py resume --state /var/lib/virtax-flow/fence --cut=\"$VIRTAX_CUT\" --state-dirs /var/lib/virtax-flow/fence"
  ],
  "hook_timeout_seconds": 4
}
```

For multi-member agreement, collect a certified state snapshot from **each**
participant before releasing any of them and pass those directories via
`--state-dirs`. Repeating the local token or sequence is not peer evidence.
The CLI does not update a running process's in-memory fence. The application
must close and drain its writers and supply a stable committed sequence, or
integrate the fence directly (`admit()`/`begin()`); the adapter cannot intercept
arbitrary code.

## What it proves vs. what it does not

* Proves: admission was closed, in-flight work drained, a flush ran, and a
  monotonic token + committed sequence were published; resume only after
  participant agreement.
* Does not prove: that the application's flush actually made all external state
  durable, that every writer honored the fence, or cross-machine transactional
  correctness unless the workload routes through the fence. `quiesce_commands_executed`
  remains evidence that a command ran, not proof of drainage.
