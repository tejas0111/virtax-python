# Virtax Flow: production release audit

**Decision: hold production release.** At `3d0c05a` (0.1.0, Alpha), the strongest product is a debugging tool for teams running multi-step changes in virtax VMs. Give it a sequence and a health check; it uses memory points and forks to isolate a regression within a resource budget. The operator needs to know **where it ran, what failed, and what it left behind**. Today a successful invocation can answer all three incorrectly or incompletely.

Lead with `bisect` for monotonic regressions and `minimize` for interactions. Keep a Python API for embedding the same engine in CI. A general SDK would duplicate the official client; a hosted scheduler would introduce tenancy and operational requirements before a single run is recoverable. Ship the local tool first.

## Evidence and limits

Reviewed the package, CLI, tests, build metadata, `MANIFEST.in`, `scripts/check.sh`, all three workflows, README, security policy, proto provenance, architecture, coexistence, product spec and cluster guide. Ran the following subset in the existing Python 3.13 environment (grpcio 1.86.1, protobuf 7.37.1): **24 passed**. This was neither a full CI run nor an installed-wheel test.

```sh
env -u VIRTAX_API -u VIRTAX_API_KEY -u VIRTAX_CA PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_cli.py tests/test_release.py tests/test_minimize.py \
  tests/test_parity.py tests/test_compat.py
```

Additional observations below use only the local gRPC fake. They establish client behavior, not hypervisor fidelity, cluster performance or remote cleanup. No cluster, registry upload or benchmark was used.

## Ten findings, in release order

### 1. Blocker — the CLI can silently run a simulation

`src/virtax_flow/__main__.py` advertises `--api` or `VIRTAX_API`. `bisect`, `minimize` and `lineage` check only the argument before deciding to create a fake. `lineage` even manufactures a base, checkpoint and branch. `conformance` checks the environment too. With `VIRTAX_API=127.0.0.1:1` and no `--api`, `bisect examples/bisect-scenario.json` returned **0**, step **6**, with no backend identifier in the JSON. An operator could accept a simulated result as evidence about a deployment.

Require an explicit `--simulate` for the bundled demonstration; otherwise resolve one target or fail before creating resources. Do not silently switch existing demo invocations to a configured live target: migrate examples first and require explicit target selection for mutating commands during the transition. Record backend, build, run ID and simulation status in every output. Detect `virtax-fake` even at an explicit address, following `benchmark.py`.

### 2. Blocker — successful minimization retains resources

`__main__.minimize` creates an image disk and `ddmin-base`, then closes the client. `minimize.py` correctly treats `from_` as borrowed and removes only probes, suppressing removal errors. On a separately hosted local `Control`, the CLI exited 0 but inventory changed from **0 machines / 0 disks / 0 points to 1 / 1 / 0**. The default disposable server hides this. `tests/test_minimize.py` checks the borrowed base and CLI text, not CLI-owned inventory. Also, `state_fidelity_cmd` references `machine.id` in `finally` if creation failed before assignment, masking the original error.

Give the creator responsibility for cleanup. Track acquired IDs immediately, distinguish borrowed, owned and deliberately retained objects, and report residual IDs and cleanup failures alongside the primary error. Test success, cancellation, failed create and failed remove with a server that outlives the command.

### 3. Blocker — dependency metadata permits incompatible installations

`pyproject.toml` allows `grpcio>=1.60` and `protobuf>=4.25`. Under `_pb/virtax/control/`, `machine_pb2_grpc.py` checks for grpcio **1.86.1** and `machine_pb2.py` imports `runtime_version` and validates **7.35.1**. A resolver can satisfy the declared bounds with runtimes that cannot import this package. This is a source-level mismatch; the minimum environment was not installed here.

Pin the code generator and regenerate for the supported floor, or raise the floors to match the shipped code. Resolve `grpcio-status` and the official SDK together. Verify the lowest compatible set and a current set from a local wheelhouse on every advertised Python version; narrow support if necessary.

### 4. Blocker — a smaller failure can be the wrong failure

`minimize.py:probe` treats a failed step as reproduction even when the health check never ran. Removing a prerequisite can therefore replace the original regression with a setup error. `bisect.py` explicitly distinguishes those cases. `minimize` also runs both baseline probes before enforcing its loop budget: **`max_probes=1` produced two probes** locally.

Define `pass`, `target_failure`, `invalid_candidate` and `inconclusive`. Only reduce on the same target predicate; support a caller-supplied failure matcher. Reject budgets below the required baseline or count every acquisition against the limit. Report a 1-minimal subset only after completing the search. Test a missing prerequisite, changing failure signature, flaky check and exact budget boundaries.

### 5. High — a process crash loses ownership and mutation history

`bisect.py` and `planned.py` use in-memory lists and `finally`; `state.py` measures guest state, not durable run state. `compat._with_deadline` can return `timed-out` while its worker still completes a mutation. The existing `Retry` defaults wisely exclude `outcome-unknown`, but a restarted CLI cannot tell whether a previous create succeeded.

Journal intent before each mutation and record the returned ID before the next action. Reconcile unknown outcomes using verifiable ownership; if ambiguous, stop and request inspection. Never infer ownership from a shared name or retry an uncertain create. Make cleanup restartable before adding unattended execution.

### 6. High — automation lacks a stable error and data contract

`errors.py` already defines `Failure` and six specific `VirtaxError` subclasses. CLI functions instead mix printed failures, 0/1 exits and uncaught exceptions. Both scenario loaders open and decode JSON before their handlers. Reports are written directly to their destinations. `Reduction.as_dict()` includes command output; bisect includes culprit arguments. `ClientConfig.api_key` participates in the default dataclass representation. `SECURITY.md` documents plaintext bare endpoints.

Validate the complete scenario before dialing. Centralize error translation, hide key representations, default to TLS for non-loopback targets with explicit plaintext opt-in, and omit command bodies, guest output and credentials from logs and default reports. Separate a diagnostic export from routine telemetry. Verify redaction using synthetic markers in inputs, exceptions and report files.

### 7. High — most maintenance risk sits outside the product promise

`client.py` and `aio.py` total **5,560 lines** of hand-maintained client code, plus 663 lines in `compat.py`. The official SDK is a dev dependency; the CLI constructs the native client directly. `tests/test_parity.py` compares method names on shared namespaces, not signatures or behavior. `tests/test_compat.py` exercises a real official client but patches its private dialer to reach the same fake. This is useful interoperability evidence, not independent server validation.

Freeze general control-plane expansion. Define a narrow typed workflow protocol for image, machine, disk, point, exec and event operations. Run identical behavioral contracts against both adapters. Prefer the official synchronous adapter once cleanup, deadlines and cancellation pass; keep native async support explicitly separate until equivalent behavior is proven.

### 8. High — the public surface is broader than its compatibility guarantees

`__init__.py` exports **55 names**, from `GiB` and `id` to `Benchmark`, `canary` and client models. `tests/test_release.py` checks version agreement and name existence, not compatibility. `py.typed` is present, but workflow client parameters are often untyped and mypy ignores missing imports. The base distribution registers a `pytest11` plugin globally. The fake is also a runtime dependency of several CLI paths.

Document a small supported API, signature and result-schema fixtures, a deprecation window and a migration table. Type-check a downstream consumer of the installed wheel. Make pytest integration opt-in via explicit plugin loading or a separate distribution; an extra alone cannot disable a base entry point. Keep the simulator available through a deliberate testing boundary.

### 9. High — CI validates a checkout, not a release artifact

`.github/workflows/ci.yml` covers Python 3.10–3.13 with editable `.[dev]` installs. `scripts/check.sh` includes lint, mypy, pytest, differential and descriptor checks, but also film codecs, site links and an optional network download. `cluster.yml` and `live.yml` are manual evidence workflows, not distribution checks. In `cluster.yml`, `if: always()` can run conformance after missing-secret validation fails, allowing a fake report under a cluster job. `MANIFEST.in` includes submission material and recursive docs but excludes JSON examples used by the CLI.

Split package, compatibility and media jobs. Gate evidence generation on successful target validation and reject simulated or unknown builds in cluster-labelled artifacts. Reserve `always()` for collecting existing files. Add the offline artifact rehearsal below; never require a live job to demonstrate local correctness.

### 10. Medium — the repository tells three different product stories

The **530-line README** starts with `virtax-python`, film and entry language; the distribution is `virtax-flow`, import `virtax_flow`, and the official SDK is `virtax`. `docs/PRODUCT_SPEC.md` preserves the earlier SDK pitch. The README's logarithmic claim needs the monotonic, checkpointed qualification: CLI `auto` can select linear search. `du -sh` measured **21 MiB** in `docs/demo` and **3.8 MiB** in `site` (working tree, not wheel size). Film tooling shares the dev extra with core tests.

Use **Virtax Flow** consistently. Keep one short install-from-wheel path, one explicit simulation, expected diagnosis, limitations and recovery link. Move the API matrix, test inventory, planner math and interop evidence to reference pages. Archive competition research, checkpoints and films outside user docs and package inputs. Keep Apache-2.0; verify third-party notices for vendored protos and any redistributed fonts separately.

## Local reproduction: test ownership across the CLI boundary

Run from the checkout in the existing environment. The server survives `main()` so teardown cannot conceal leftovers. The desired post-fix result is identical before/after inventory for a successful unretained run.

```python
from virtax_flow import connect
from virtax_flow.__main__ import main
from virtax_flow.testing import Control, StatefulGuest

guest = StatefulGuest()
with Control(exec_handler=guest.handler) as server:
    guest.bind(server)
    with connect(server.endpoint, api_key="test") as client:
        def inventory():
            return tuple(len(group.list()) for group in
                         (client.machine, client.disk, client.point))

        print(inventory())
        print(main(["minimize", "examples/bisect-scenario.json",
                    "--api", server.endpoint]))
        print(inventory())
```

Use a clean environment with `VIRTAX_API_KEY=test` and `VIRTAX_API` and `VIRTAX_CA` unset. For the budget check on this revision, call `minimize(client, [["migrate", "1", "bad"], ["echo", "foo"]], ["healthy"], from_=client.machine.list()[0].id, max_probes=1)` before closing the client and inspect `.probes` on the result. A regression test should create its own borrowed base instead of relying on the leak.

## Delivery sequence and acceptance criteria

The following names, commands and gates are proposals, not shipped features.

### A. Make one run trustworthy — findings 1–6

- **CLI:** add `[project.scripts]` for `virtax-flow`, retaining `python -m virtax_flow`. Start with `doctor`, `bisect`, `minimize`, `runs show` and `runs cleanup --dry-run`. Resolve flags over environment over a named TOML profile over defaults. Use `tomllib` or `tomli` on 3.10. Store endpoint, CA path, timeouts and point/probe limits in profiles; read secrets separately. Reject unknown fields and conflicting simulation/target options.
- **Output:** `--format json` emits one versioned result to stdout; diagnostics go to stderr. Define exits 0 confirmed diagnosis, 1 not reproduced, 2 invalid input, 3 backend failure, 4 incomplete/uncertain outcome or cleanup. Preserve the diagnosis if cleanup changes the exit. Write report files by same-directory temporary file, flush, fsync and atomic replace. Test malformed JSON, interrupted writes and every exit via subprocesses.
- **Recovery:** use a private local SQLite journal with durable commits, schema migrations, run lock, endpoint identity, scenario digest, resource dependencies, ownership and per-action status. Reconcile before resuming; clean dependents first. Kill a child CLI between intent, RPC return and journal commit against a parent-owned fake. Run cleanup twice; require no duplicate mutation, no borrowed deletion, and explicit unresolved records for ambiguous outcomes.
- **Observability:** unify loggers under `virtax_flow`; emit JSON lines with run ID, backend, operation, elapsed time, result and error code. Derive counters for probes, retries, cleanup failures and outstanding owned objects from actual events. Check counts against fake inventory and injected errors. Keep IDs out of metric labels and simulation data out of performance claims.

### B. Reduce the supported surface — findings 7, 8 and 10

| Destination | Decision |
| --- | --- |
| `virtax_flow.workflows` | Keep bisect, minimize, results and planner. Separate pure plan selection from execution; centralize ownership in `runtime`. Keep lineage as a run diagnostic. |
| `virtax_flow.backends` | Put `compat` behind `backends.official`; isolate native sync/async transports and generated stubs. Offer a tested official-client install extra. Retain existing imports as documented shims for at least one minor release. |
| `virtax_flow.testing` | Keep the real-socket fake for contract tests and explicit simulation. Move scripted migration behavior to example fixtures. Keep warm-VM fixtures as an opt-in CI integration. |
| `examples/` and `experimental/` | Show race/explore, compare and canary as recipes over experimental APIs. Move benchmark, conformance and guest fidelity to maintainer diagnostics. Preserve regression tests and the benchmark's refusal to time the fake. |
| `docs/` | Organize around quickstart, scenario format, choosing a strategy, recovery, CLI/API reference and backend limitations. Keep one authoritative guest agent source and verify the packaged copy against it. |

**Gate:** run the same scenarios against both adapters, including invalid steps, late completions and cleanup errors. Compare outcomes and remaining resources, not generated IDs or timings. Check deprecated imports, typed consumer examples and plugin-disabled pytest startup from a clean environment. Defer third-party plugin discovery until a second implementation needs it; use explicit protocol injection and reject unknown backend names meanwhile.

### C. Rehearse distribution locally — finding 9

1. Prepare a versioned local wheelhouse for build, runtime, optional SDK and test dependencies. Separate media dependencies. With `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` pointing there, run `python -m build` in a clean copy and `python -m twine check --strict dist/*`. Inspect wheel and sdist inventories, license files, `py.typed`, guest agent, generated modules and console entry point. Rebuild from the sdist without checkout files.
2. Install each artifact into a fresh environment outside the repository, run `pip check`, import both SDKs in both orders, exercise help, version and an explicit simulated diagnosis using a packaged or independently supplied scenario. Repeat against supported dependency sets. Save exact versions, SHA-256 checksums and test reports locally. Mark missing wheelhouse combinations unverified.
3. Match tag, changelog, metadata and runtime version; verify README links and migration notes. Produce a local release-candidate directory only. Package-name availability, registry ownership and real cluster behavior remain unverified. No upload step belongs in this rehearsal.

### D. Defer daemon mode until recovery is proven

Use one supervised CLI process per CI job first. If queued jobs become necessary, add a foreground `virtax-flow worker` over the same journal with bounded concurrency, leases, graceful shutdown and a local status command. Test two workers competing for one job, process death, lease expiry and restart against the independent fake. A worker must reconcile uncertain actions before accepting more work. Do not add a network service to solve local scheduling.

## Size baseline

Physical lines from `wc -l src/virtax_flow/*.py`: **12,037** across 24 top-level modules, including comments and blanks. Nested testing code adds **3,528** (`fake.py` 3,202; `pytest_plugin.py` 180; `scenarios.py` 140; `__init__.py` 6). `tests/*.py` totals **6,659**. Generated `_pb` and nested `_agent` are outside the top-level count. Size identifies where to review changes; it is not a quality score.

| Module | Lines | Module | Lines | Module | Lines |
| --- | ---: | --- | ---: | --- | ---: |
| `__init__.py` | 119 | `__main__.py` | 421 | `_common.py` | 318 |
| `_events.py` | 116 | `_version.py` | 3 | `aio.py` | 2692 |
| `benchmark.py` | 140 | `bisect.py` | 768 | `client.py` | 2868 |
| `compare.py` | 227 | `compat.py` | 663 | `config.py` | 48 |
| `conformance.py` | 285 | `endpoint.py` | 102 | `errors.py` | 200 |
| `ids.py` | 126 | `lineage.py` | 260 | `minimize.py` | 188 |
| `models.py` | 235 | `planned.py` | 645 | `planner.py` | 387 |
| `promote.py` | 346 | `speculate.py` | 584 | `state.py` | 296 |
