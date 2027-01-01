# virtax-flow CLI Reference

## Global Invocation

```bash
python -m virtax_flow
# or installed entry point
virtax-flow
```

```
usage: python -m virtax_flow [-h] {version,fleet-cut,certify,capacity-gate,doctor,conformance,benchmark,bisect,state-fidelity,guest-hooks,guest-service,horizon,schedules,lineage,minimize} ...
```

---

## Command Reference

| Command | Purpose | Key Options/Arguments | Needs Real Cluster/API |
|---|---|---|---|
| **version** | Print the SDK version | — | No |
| **fleet-cut** | Coordinate checkpoints or recover a journaled cut; verify application invariants separately | `--machines ID,ID`, `--journal PATH`, `--recover JOURNAL`, `--cleanup-points`, `--service`, `--timeout`, `--json PATH`, `--simulate`, `--checkpoint-only` | Yes/No; [fence and recovery semantics](FLEET_CUT.md) |
| **doctor** | Check the API, build and leader | `--api API`, `--timeout SECONDS` | Yes |
| **conformance** | Run every semantic check (fake or real) | `--api API`, `--json PATH` | Yes/No (fake OK) |
| **benchmark** | Measure fork steps on a real cluster | `--api API`, `--rounds N`, `--json PATH` | Real only (refuses fake) |
| **capacity-gate** | Check fork capacity without mutations | `manifest` (pos), `--forks N`, `--points`, `--api API` | Yes; use the [offline demo](CAPACITY.md#try-it-offline-first-synthetic-no-cluster) without a cluster |
| **certify** | Negative/fail-closed demonstration: CLI supplies no application callbacks | `points` (pos), `--api`, `--simulate`, `--service`, `--timeout`, `--no-fresh-write` | Yes/No; [Python success recipe](CERTIFY.md#runnable-python-success-recipe-synthetic) |
| **bisect** | Find first bad step of a JSON scenario | `scenario` (pos), `--api`, `--simulate`, `--strategy`, `--max-points` | Yes/No |
| **state-fidelity** | Measure real guest state preserved across fork | `--api API`, `--paths`, `--workload {sleep,server}`, `--json PATH` | Yes |
| **guest-hooks** | Verify guest lifecycle hooks and fork state | `--api`, `--json`, `--simulate`, `--optional`, `--image`, `--paths` | Yes/No |
| **guest-service** | Serve virtax-flow guest service on unix socket | `socket_path` (pos), `--socket`, `--paths`, `--config` | No |
| **horizon** | Scan forward boundaries for old-reader rollback | `scenario` (pos), `--api`, `--simulate`, `--json PATH` | Yes/No |
| **schedules** | Model-check legal actor interleavings on forks | `scenario` (pos), `--api`, `--max-forks`, `--max-points`, `--replay`, `--simulate` | Yes/No |
| **lineage** | Reconstruct fork provenance from Cluster/Events | `--api`, `--json`, `--simulate` | Yes/No |
| **minimize** | Delta-debug a failing step sequence with ddmin | `scenario` (pos), `--api`, `--simulate`, `--max-probes` | Yes/No |

**Key:** Commands flagged "Yes" require `VIRTAX_API`; "Yes/No" also accept `--simulate` for the fake control plane. Exit codes: 0 = success, 1 = failure, 2 = usage/error, 4 = cleanup failure.

An explicit `--api` can replace `VIRTAX_API`. The read-only capacity gate also
uses exit 3 for `unknown`; see [capacity exit codes](CAPACITY.md).
For live Fleet Cut, register cooperating guest hooks and supply positive quiesce
command counts: missing counts fail closed by default. `--checkpoint-only`
explicitly permits capture without those counts; barriers still run, but this
does not establish application consistency. Recovery uses the original cluster
and journal ownership checks. `--cleanup-points` removes this journal's recorded
points during recovery; omit it to retain them. Simulation creates its own
participants; use real IDs and `--api` for live cuts/recovery.

---

## Offline Evidence Verifier

```bash
python3 -B scripts/verify_evidence.py --help
```

```
usage: verify_evidence.py [-h] [--dir DIR] [--film | --concurrent] [--json JSON] [--explain]
```

**Defaults:** `--dir evidence/cluster-2026-12-26`; without `--film` or `--concurrent`, checks conformance, benchmark, capacity-gate, bisect, state-fidelity, etc.

**Evidence verification commands:**
- `python3 -B scripts/verify_evidence.py --concurrent --explain` — verify concurrent SQLite workload with explanation
- `python3 -B scripts/verify_evidence.py --film` — verify primary live-run film artifacts
- `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain` — custom evidence dir with explanation

---

## Makefile Targets

Run `make install` once from a fresh checkout to create `.venv` and install the
development dependencies before running these checks. `make -n <target>` only
prints the planned commands and works without `.venv`; it does not install
dependencies or run the checks.

| Target | Command |
|---|---|
| `make check` | `bash scripts/check.sh` — full repository gate |
| `make verify` | `make check`, then the 28 Dec/default, film and concurrent evidence verifiers |
| `make lint` | `ruff check src tests examples scripts guest` in `.venv` |
| `make test` | `python3 -B -m pytest -q` in `.venv` |

For cheap artifact-only checks, use the direct verifier commands above; film and
concurrent verification are script flags, not separate Make targets.

---

## Examples

```bash
virtax-flow --help
python -m virtax_flow fleet-cut --simulate
# Expected exit 1: negative/fail-closed demo; simulation replaces ALL supplied
# IDs with ONE generated candidate and provides no invariant/probe callbacks.
python -m virtax_flow certify pnt_example1 pnt_example2 --simulate
# Offline synthetic capacity success (no API variables required):
python3 examples/capacity-fleet-demo.py --workers 3
python -m virtax_flow bisect examples/bisect-scenario.json --simulate
python3 -B scripts/verify_evidence.py --explain
```

Run the negative example separately in shells using `set -e`. For passing
certification, use the [Python recipe](CERTIFY.md#runnable-python-success-recipe-synthetic).
For real capacity discovery, first configure the endpoint/key and create ready
points as described in [the real-cluster guide](CAPACITY.md#run-the-gate-on-a-real-cluster).
