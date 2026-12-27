# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Typed exception subclasses for the API's failure classes.
- Retries with exponential backoff for failures that changed nothing, and a
  `Retry` policy to change or turn them off.
- Leader discovery and reconnect: `follow_leader=True`, or `client.follow_leader()`.
- `ClientConfig`, a user-agent, and logging under the `virtax` logger.
- The fake serves Access, Host and Secret, and can fail a call on purpose.
- The async client takes the same retry, leader fallback, config, user-agent,
  channel options and interceptors as the sync client.
- Async streams cancel when a consumer stops early, and async wait/watch
  honour the same deadline and event-open path as the sync client.
- Event followers keep a stream error apart from a caller deadline, always
  wake their reader, and join a cancelled stream; `until`/`watch` recover from
  an unavailable event stream, and their `Get` honours the wait's deadline.
- Speculative runs pass their timeout to the command, round a fractional exec
  timeout up instead of dropping it to "no limit", and pick the fastest success
  in a batch; sync callable plans run off the event loop. Branch cleanup waits
  for a stop before removing, and materialises devices for every branch.
- `aexplore` reports a plan that raises `CancelledError` as an outcome and
  waits for its siblings; `arace` ignores a cancelled task instead of aborting.
- Forks, branch runs and speculative runs remove the point they made once it is
  no longer needed, and a failed waited capture removes its point too.
- The event follower buffers at most 1024 messages (so a slow consumer applies
  gRPC backpressure), and removing a machine with disks validates the choice
  first and tries every disk before raising the first failure.
- `Exploration.best(key=...)` applies the key only to successes; with none it
  returns the fastest failure instead of calling the key on a missing result.
  `Process.read` says that a command waiting on stdin needs `end()` first.
- `cluster.events`'s timeout bounds the whole resumed stream, not each reopen,
  and the async form takes the same `node`/`after`/`follow`/`resume`/`timeout`
  as the sync one.
- The async client has `fs.mkdir/remove/rename/realpath`, `machine.moving` and
  `image.efi`, and both clients cover the guest and host service catalogs.
- Closing a leadership, moving or events stream early cancels the gRPC call. A
  command passed as one string is refused instead of running its letters.
- Sync `watch` re-asks the machine's state each loop, so a state read that lands
  before the cluster settles cannot drop a change.
- `race` cancels a command whose `spawn` returns after the winner was already
  found, instead of waiting for it to finish on its own.
- `Process.wait()` ends the command's input by itself, and `end()` is
  idempotent, so a spawned command cannot deadlock on an open stdin.
- `until` only reports a called-off operation that was toward the phase it
  waits for, so a called-off start no longer aborts a later wait for stopped.
- A wait that keeps reopening an immediately-ending event stream pauses
  between reopens, so a flapping control node cannot spin a CPU.
- The async client has `terminal=` on exec and `resize`/`signal` on its process,
  and the remaining `U` rows (disk from a URL, leadership, exec terminal and
  process controls) now have tests against the fake.
- `watch`'s timeout now covers the first state read too, not only the loop.
- The fake can abort an event stream as a crashed control node would, and the
  sync and async waits are tested reopening after that `UNAVAILABLE`.
- A spawned process is a context manager in both clients: leaving the block
  cancels the stream.
- The pytest plugin has async fixtures too: `avirtax_client` and
  `avirtax_sandbox` (a warm fork per async test).
- `Console` and `AsyncConsole` are context managers, so a serial console is
  closed with its block.
- A wait that reopens with no event cursor starts at the present and re-reads
  the state, instead of replaying the cluster's whole event history.
- `explore` turns a plan that raises a `BaseException` into an error outcome
  instead of losing the thread's answer and raising `KeyError`.
- The internal event follower signals the end with `StopIteration`, so a
  stream whose message type is `None` or an exception value is still carried.
- `Outcome.ok` and `.text` no longer assume a callable plan returned an
  `ExecResult`; an odd return value is a failed outcome with its text.
- The async `until` applies the same rule as the sync one for a called-off
  operation, through one shared helper.
- The docs name the real repository and site; the last `your-org` placeholders
  are gone from the demo, the video script and the security policy, and the
  coverage table no longer describes rows it does not have.
- A `Get` that hits its wait's deadline reports the SDK's `timed-out`, not
  gRPC's `deadline-exceeded`.
- Following the leader reconnects plainly to the control node (not with the
  ingress endpoint's TLS) and keeps the configured channel options.
- `fork_many`/`branches` answer the machine the wait saw, not the pre-wait
  placement view.
- `outcome-unknown` is never retried, even if a custom `Retry.retry_on` names
  it: the change may already have happened.
- A wait first waits (up to 10 s) for its event stream's metadata, so its cursor
  is fixed before anything is asked, matching the official TypeScript SDK.
- A race worker records a non-`Exception` outcome and then lets it go, instead
  of swallowing a `KeyboardInterrupt` or `SystemExit`.
- Failure codes now use the official SDKs' names for six renamed types, and
  map gRPC `DEADLINE_EXCEEDED` to `timed-out`, `CANCELLED` to `cancelled` and
  an empty `UNIMPLEMENTED` to `not-in-api`.
- Waits use the official SDK's clocks: a 3 s state recheck and a 250 ms pause
  before reopening an ended event stream, in both clients.
- `race`/`arace` take `keep_winner=True` to leave the winning branch running
  for the caller, and `branches` takes a `keep` set for the same purpose.
- `virtax_flow.compare`/`acompare` compare two machines' file trees and report
  files only on one side, changed files and how many are the same.
- `watch`'s later state reads are bounded by its timeout too, not only the
  first one.
- A process whose command has exited stops its input feeder, so the feeder
  thread does not wait on a queue nobody will write again.
- `AsyncProcess.cancel()` also unblocks its request feeder, as the sync one
  already did.
- The pytest plugin's `--virtax-keep-failed` captures a point of a failed
  `virtax_sandbox` test, prints its id, and leaves it for a warm restart.
- `virtax_flow.conformance` / `python -m virtax_flow conformance` runs 13 semantic
  checks against any endpoint with a pass/fail table and `--json` report.
- `virtax_flow.canary` forks, tries plans, routes the winner to a public port
  behind a probe, and rolls back on rejection; `Promotion.commit()` retires
  the old machine.
- `fork`/`fork_many` copy every point disk, not only boot, and pass the
  extra blocks to `Machine/Create`.
- `compare` skips pseudo-filesystems (`/proc`, `/sys`, `/dev`, `/run`),
  bounds the walk and never streams oversized files.
- `canary` rolls back on routing failures too; `arace` uses cancellable
  `spawn` for command plans; async `list` accepts the sync filters.
- `explore`, `race`, `arace`, `aexplore` and `canary` accept `verify(branch)`
  so a branch must pass a state check, not only exit zero; `explore` and
  `canary` also accept `plan_timeout` so a stuck plan never hangs the call.
- `Promotion.commit()` never rolls back onto a stopped production machine if
  removing it fails.
- `Control.fail_next` now injects failures across ten key RPCs, not only two.
- `Control(stream_handler=...)` models incremental, interactive bidi exec:
  output can be emitted for each stdin chunk before the input closes.
- Fixed async verification: `_run_async` no longer inverts `verify`,
  `arace` applies it to command plans too, both support coroutine
  verifiers, and `plan_timeout` is available on the async forms.
- `--virtax-keep-failed` works with the async sandbox fixture too.
- The fake now sends initial metadata on every streaming handler
  and `scripts/differential.py` runs our SDK and the official 0.1.19 SDK
  against the same fake (11/11 semantic checks agree).
- `plan_timeout` now bounds the exec call in `explore` and `canary`, and
  `race` takes `plan_timeout` too; `aexplore`'s timeout path handles
  cancelled tasks safely.
- The fake refuses to capture a stopped machine (as the API docs say)
  and runs simple `sh -c` commands; conformance restarts the machine
  before capturing a point, so the real-cluster path is not broken.
- `compare` skips pseudo-filesystems only by exact path or `/` prefix.
- Async `create` and `stop` take the full sync option set; async
  `aexplore`/`arace` apply `plan_timeout` to exec/spawn deadlines.
- `follow_leader` retries leadership discovery on a fresh channel when
  the current one is closed or unavailable, and logs fallback failures.
- `Promotion.rollback()` no longer hides a failed port repoint.

### Changed

- Vendored protos and the `dev` SDK pin synced to official virtax `0.1.23`
  (rules 12): 30/30 shared descriptors byte-identical, 27/27 dual-SDK checks
  against the 0.1.23 wheel; see `docs/UPGRADE_NOTES.md`.
- Capacity gate accepts rules 11 and 12; under rules 12 a disk carrying `lost`
  blocks its point with issue `disk_lost` (no pool or warm slots, never a warm
  copy target). Newer rule generations still fail closed.
- `models.Disk.lost` and `models.Point.doubtful` expose the fields carried by
  the 0.1.23 official SDK models.
- Capacity-gate discovery skips failed, doubtful and rules-12 lost-disk points
  (`point_disk_lost` / `point_not_ready` when named explicitly), and actionable
  advice excludes blocked points from copy targets, added-worker copies and
  the added-worker sizing total.
- `apply_warm_copies` validates its targets and timing: non-empty, duplicate-free
  string worker lists (a bare string is rejected), finite positive `timeout` and
  `poll`; `capacity-gate --apply-warm-copies` skips empty target lists instead of
  failing the run.
- The fake control plane's `Point.Pin`/`Disk.Pin` now record the pinned state
  and `Unpin` clears it (matching the API shape), enabling full-stack advice and
  `--apply-warm-copies` remediation tests.
- `scripts/verify_evidence.py` validates `MANIFEST.json` when present: schema,
  build, rules generation, and SHA-256 of every listed file (rejecting path
  traversal names); an absent manifest is still allowed.
- `capacity-gate` with a manifest file rejects discovery-only flags
  (`--forks`, `--points`, `--safety-margin-bytes`, `--write-manifest`,
  `--apply-warm-copies`) as `invalid_invocation`; manifest parser error codes are
  pinned by tests.

## [0.1.0] - 2026-12-21

### Added
- `virtax_flow.connect()` and `Client`: endpoint rules, `VIRTAX_API`/`VIRTAX_API_KEY`,
  typed failures parsed from the details trailer.
- Machine operations: create, get, list, update, remove, start, stop, pause,
  resume, hibernate, wake, capture, resize, move, until, watch, fork, exec, spawn.
- Disk, point, network, public port, host, range, cluster, access, secret and
  image operations; file read/write/stat/list/mkdir/rename/remove inside machines.
- `virtax_flow.aio.AsyncClient` for asyncio programs.
- `virtax_flow.testing.control()`: an in-memory control plane over real gRPC, with an
  event log, machine files and the API's typed failures.
- The suite: 209 tests against the fake, one real-cluster smoke test
  (skipped without `VIRTAX_API`); ruff and mypy clean.
- Added `virtax_flow.bisect` / `abisect`: checkpointed binary search over memory
  points, with a CLI, provenance point labels and exact work accounting.
- Fake control plane: `StatefulGuest`, `PointCaptured.of` / `PointReady.of`,
  point labels and tags; async `capture` gained label/tag parity.
- Added a verifiable 196-event interactive replay (`site/replay.html`,
  `scripts/record_trace.py --verify`) and a 64s/109s narrated launch film.
