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
| **doctor** | Check the API, build and leader | `--api API`, `--timeout SECONDS` | Yes |
| **conformance** | Run every semantic check (fake or real) | `--api API`, `--json PATH` | Yes/No (fake OK) |
| **benchmark** | Measure fork steps on a real cluster | `--api API`, `--rounds N`, `--json PATH` | Real only (refuses fake) |
| **capacity-gate** | Check fork capacity without mutations | `manifest` (pos), `--forks N`, `--points`, `--api API` | Yes; use the [offline demo](CAPACITY.md#try-it-offline-first-synthetic-no-cluster) without a cluster |
| **certify** | Certify restore points | `points` (pos), `--api`, `--simulate`, `--service`, `--timeout`, `--no-fresh-write` | Yes/No |
| **bisect** | Find first bad step of a JSON scenario | `scenario` (pos), `--api`, `--simulate`, `--strategy`, `--max-points` | Yes/No |
| **state-fidelity** | Measure real guest state preserved across fork | `--api API`, `--paths`, `--workload {sleep,server}`, `--json PATH` | Yes |
| **guest-hooks** | Verify guest lifecycle hooks and fork state | `--api`, `--json`, `--simulate`, `--optional`, `--image`, `--paths` | Yes/No |
| **guest-service** | Serve virtax-flow guest service on unix socket | `socket_path` (pos), `--socket`, `--paths`, `--config` | No |
| **horizon** | Scan forward boundaries for old-reader rollback | `scenario` (pos), `--api`, `--simulate`, `--json PATH` | Yes/No |
| **schedules** | Model-check legal actor interleavings on forks | `scenario` (pos), `--api`, `--max-forks`, `--max-points`, `--replay`, `--simulate` | Yes/No |
| **lineage** | Reconstruct fork provenance from Cluster/Events | `--api`, `--json`, `--simulate` | Yes/No |
| **minimize** | Delta-debug a failing step sequence with ddmin | `scenario` (pos), `--api`, `--simulate`, `--max-probes` | Yes/No |

**Key:** Commands flagged "Yes" require `VIRTAX_API`; "Yes/No" also accept `--simulate` for the fake control plane. Exit codes: 0 = success, 1 = failure, 2 = usage/error, 4 = cleanup failure.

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

| Target | Command |
|---|---|
| `verify-demo` | `python3 -B scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125 --explain && python3 -B scripts/verify_evidence.py` |
| `verify-full` | `check verify-demo` |
| `verify-demo--film` | `python3 -B scripts/verify_evidence.py --film` |
| `verify-demo--concurrent` | `python3 -B scripts/verify_evidence.py --concurrent` |

---

## Examples

```bash
virtax-flow --help
python -m virtax_flow doctor --api https://api.example.com
python -m virtax_flow certify P1 P2 P3 --simulate
python -m virtax_flow capacity-gate --forks 4
python -m virtax_flow bisect scenario.json --simulate
python3 -B scripts/verify_evidence.py --explain
```
