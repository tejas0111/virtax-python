# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-21

### Added
- `virtax.connect()` and `Client`: endpoint rules, `VIRTAX_API`/`VIRTAX_API_KEY`,
  typed failures parsed from the details trailer.
- Machine operations: create, get, list, update, remove, start, stop, pause,
  resume, hibernate, wake, capture, resize, move, until, watch, fork, exec, spawn.
- Disk, point, network, public port, host, range, cluster, access, secret and
  image operations; file read/write/stat/list/mkdir/rename/remove inside machines.
- `virtax.aio.AsyncClient` for asyncio programs.
- `virtax.testing.control()`: an in-memory control plane over real gRPC, with an
  event log, machine files and the API's typed failures.
- 23 tests, ruff and mypy clean.
