"""Real virtax guest service: lifecycle hooks and in-guest state inspection.

Virtax runs a **guest service** inside each ``oci`` machine that is given it
(``[[cluster.guest_services]]`` in ``cluster.toml``). Init passes the program
one argument, the unix socket it must serve on, and calls two RPCs of
``virtax.init.Guest``:

* ``Configure`` when the service starts and whenever its per-machine config
  changes, with the machine id and the config as JSON text;
* ``Hook`` at the moments the service asked for in ``hooks``:
  ``before-capture`` (before a point or hibernation), ``after-start-from-point``
  (a fork or machine started from a point), ``after-wake`` (woken from its own
  hibernation).

:class:`GuestServiceCore` and :func:`serve_unix` implement that contract for
Python, plus two byte methods callable through the control API's
``Inside/Call`` (``client.machine.call``):

* ``/virtax.flow.State/Inspect`` — JSON request ``{"paths": [...]}`` (or empty
  to use the configured paths), JSON snapshot response with the same schema as
  ``guest/state_agent.py``.
* ``/virtax.flow.State/Hooks`` — the configure and hook audit log as JSON.

On ``before-capture`` the service runs the configured quiesce commands in
order within the hook time budget (init waits 5 seconds per hook) and fsyncs
the configured paths. Applications must verify consistency separately.
On ``after-start-from-point`` and ``after-wake`` it runs the configured
resume commands (identity rewrite, service registration, cache reset).
Failures are recorded in the audit log and reported as ``done=False``; they
never raise out of a hook, because virtax continues the capture regardless.
"""

from __future__ import annotations

import json
import math
import os
import signal
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable
from concurrent import futures
from contextlib import suppress
from importlib import resources
from pathlib import Path
from typing import Any

import grpc

from ._pb.virtax.init import guest_pb2, guest_pb2_grpc, init_pb2

HOOK_BEFORE_CAPTURE = init_pb2.HOOK_BEFORE_CAPTURE
HOOK_AFTER_START_FROM_POINT = init_pb2.HOOK_AFTER_START_FROM_POINT
HOOK_AFTER_WAKE = init_pb2.HOOK_AFTER_WAKE

_HOOK_NAMES = {
    HOOK_BEFORE_CAPTURE: "before-capture",
    HOOK_AFTER_START_FROM_POINT: "after-start-from-point",
    HOOK_AFTER_WAKE: "after-wake",
}
_HOOK_COMMANDS = {
    HOOK_BEFORE_CAPTURE: "before_capture",
    HOOK_AFTER_START_FROM_POINT: "after_start_from_point",
    HOOK_AFTER_WAKE: "after_wake",
}
_WHY_NAMES = {
    guest_pb2.WHY_STARTED: "started",
    guest_pb2.WHY_CONFIG_CHANGED: "config-changed",
}
_ALLOWED_CONFIG = {
    "paths",
    "before_capture",
    "after_start_from_point",
    "after_wake",
    "hook_timeout_seconds",
    "fsync",
}
# init waits 5 seconds for each hook; stay under it so the answer arrives.
DEFAULT_HOOK_TIMEOUT_SECONDS = 4.0
MAX_HOOK_TIMEOUT_SECONDS = 4.9
MAX_AUDIT_ENTRIES = 1000
_INSPECT_METHOD = "/virtax.flow.State/Inspect"
_HOOKS_METHOD = "/virtax.flow.State/Hooks"
_INSPECTED_METHODS = {_INSPECT_METHOD, _HOOKS_METHOD}

_inspect_fn: Callable[[list[str] | None], dict[str, object]] | None = None


def _state_inspect(paths: list[str] | None = None) -> dict[str, object]:
    """Run the packaged ``guest/state_agent.py`` inspector on real /proc."""
    global _inspect_fn
    if _inspect_fn is None:
        source = (
            resources.files("virtax_flow")
            .joinpath("_agent/state_agent.py")
            .read_text(encoding="utf-8")
        )
        namespace: dict[str, Any] = {"__name__": "virtax_flow_state_agent"}
        exec(compile(source, "_agent/state_agent.py", "exec"), namespace)
        _inspect_fn = namespace["inspect"]
    return _inspect_fn(paths)


def _string_list(value: Any, key: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{key} must be a list of strings")
    return list(value)


class GuestServiceCore:
    """Transport-independent implementation of the guest-service behaviour.

    The same core is used behind the unix-socket gRPC server in a machine and
    directly by the in-process fake control plane in tests.
    """

    def __init__(self, service: str = "virtax-flow") -> None:
        self.service = service
        self.machine = ""
        self.why = "started"
        self.config: dict[str, Any] = {}
        self.audit: deque[dict[str, Any]] = deque(maxlen=MAX_AUDIT_ENTRIES)
        self.configures: deque[dict[str, Any]] = deque(maxlen=200)
        self._lock = threading.Lock()
        self._flush_worker: threading.Thread | None = None

    def clone(self, *, keep_history: bool = False) -> GuestServiceCore:
        """Start fresh, retaining history only for a same-machine config update."""
        candidate = GuestServiceCore(self.service)
        if keep_history:
            with self._lock:
                candidate.audit.extend(self.audit)
                candidate.configures.extend(self.configures)
        return candidate

    def configure(self, config_json: str, machine: str, why: Any) -> bool:
        """Apply init's Configure call: validate config JSON and remember the machine."""
        try:
            data = json.loads(config_json) if config_json.strip() else {}
        except (json.JSONDecodeError, TypeError) as error:
            raise ValueError(f"invalid config JSON: {error}") from None
        if not isinstance(data, dict):
            raise ValueError("config must be a JSON object")
        unknown = sorted(set(data) - _ALLOWED_CONFIG)
        if unknown:
            raise ValueError(f"unknown config keys: {', '.join(unknown)}")
        raw_timeout = data.get("hook_timeout_seconds", DEFAULT_HOOK_TIMEOUT_SECONDS)
        if raw_timeout is None or isinstance(raw_timeout, bool):
            raise ValueError("hook_timeout_seconds must be a finite positive number")
        try:
            timeout_seconds = float(raw_timeout)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("hook_timeout_seconds must be a finite positive number") from None
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("hook_timeout_seconds must be a finite positive number")
        config: dict[str, Any] = {
            "paths": _string_list(data.get("paths"), "paths"),
            "before_capture": _string_list(data.get("before_capture"), "before_capture"),
            "after_start_from_point": _string_list(
                data.get("after_start_from_point"), "after_start_from_point"
            ),
            "after_wake": _string_list(data.get("after_wake"), "after_wake"),
            "hook_timeout_seconds": min(timeout_seconds, MAX_HOOK_TIMEOUT_SECONDS),
            "fsync": bool(data.get("fsync", True)),
        }
        name = _WHY_NAMES.get(why, str(why))
        with self._lock:
            self.machine = str(machine or self.machine)
            self.why = name
            self.config = config
            self.configures.append(
                {"machine": self.machine, "why": name, "keys": sorted(data)}
            )
        return True

    def _fsync_paths(self, paths: list[str]) -> tuple[list[str], list[str]]:
        """Best-effort fsync; return (errors, missing_paths)."""
        errors: list[str] = []
        missing: list[str] = []
        for raw in paths:
            path = Path(raw)
            try:
                fd = os.open(str(path), os.O_RDONLY)
            except FileNotFoundError:
                missing.append(str(path))
                continue
            except (OSError, ValueError) as error:
                errors.append(f"open {path}: {error}")
                continue
            try:
                os.fsync(fd)
            except OSError as error:
                errors.append(f"fsync {path}: {error}")
            finally:
                try:
                    os.close(fd)
                except OSError as error:
                    errors.append(f"close {path}: {error}")
        return errors, missing

    def _run_command(self, command: str, remaining: float) -> int:
        deadline = time.monotonic() + remaining
        proc = subprocess.Popen(
            command, shell=True, start_new_session=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            return proc.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            proc.wait()
            raise

    def _flush(self, paths: list[str], deadline: float) -> tuple[list[str], list[str]]:
        # An open or fsync may block in the kernel. Keep late results out of the audit.
        result: list[tuple[list[str], list[str]]] = []

        def flush() -> None:
            try:
                result.append(self._fsync_paths(paths))
            except Exception as error:
                result.append(([f"fsync: {error}"], []))
            finally:
                with self._lock:
                    self._flush_worker = None

        if time.monotonic() < deadline:
            with self._lock:
                if self._flush_worker is not None:
                    return ["fsync still in progress from an earlier hook"], []
                worker = threading.Thread(target=flush, daemon=True)
                worker.start()
                self._flush_worker = worker
            worker.join(max(0.0, deadline - time.monotonic()))
            if result and time.monotonic() < deadline:
                return result[0]
        return ["fsync timeout: hook budget exhausted"], []

    def hook(self, moment: Any, *, max_budget: float | None = None) -> bool:
        """Run the commands configured for a hook moment within its time budget."""
        started = time.monotonic()
        if moment not in _HOOK_NAMES:
            raise ValueError(f"unknown hook moment: {moment}")
        name = _HOOK_NAMES[moment]
        key = _HOOK_COMMANDS[moment]
        with self._lock:
            commands = list(self.config.get(key, []))
            timeout_total = float(
                self.config.get("hook_timeout_seconds", DEFAULT_HOOK_TIMEOUT_SECONDS)
            )
            paths = list(self.config.get("paths", []))
            fsync = bool(self.config.get("fsync", True))
            machine = self.machine
        if max_budget is not None:
            timeout_total = min(timeout_total, max_budget)
        deadline = started + timeout_total
        results: list[dict[str, Any]] = []
        fsync_errors: list[str] = []
        fsync_missing: list[str] = []
        for command in commands:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                results.append(
                    {"command": command, "ok": False, "returncode": -1, "error": "budget"}
                )
                continue
            began = time.monotonic()
            try:
                code = self._run_command(command, remaining)
            except subprocess.TimeoutExpired:
                results.append(
                    {
                        "command": command,
                        "ok": False,
                        "returncode": -1,
                        "error": "timeout",
                        "duration_ms": round((time.monotonic() - began) * 1000, 2),
                    }
                )
                continue
            except Exception as error:  # a hook must never raise out of the service
                results.append(
                    {
                        "command": command,
                        "ok": False,
                        "returncode": -1,
                        "error": str(error),
                        "duration_ms": round((time.monotonic() - began) * 1000, 2),
                    }
                )
                continue
            results.append(
                {
                    "command": command,
                    "ok": code == 0,
                    "returncode": code,
                    "duration_ms": round((time.monotonic() - began) * 1000, 2),
                }
            )
        if name == "before-capture" and fsync and paths:
            fsync_errors, fsync_missing = self._flush(paths, deadline)
        expired = time.monotonic() >= deadline
        ok = all(result["ok"] for result in results) and not fsync_errors and not expired
        entry = {
            "moment": name,
            "machine": machine,
            "ok": ok,
            "returncode": next(
                (result["returncode"] for result in results if not result["ok"]), 0
            ) if not fsync_errors and not expired else -1,
            "budget_exhausted": expired,
            "commands": results,
            "fsync_errors": fsync_errors,
            "fsync_missing": fsync_missing,
            "duration_ms": round((time.monotonic() - started) * 1000, 2),
        }
        with self._lock:
            self.audit.append(entry)
        return ok

    def call(self, method: str, payload: bytes) -> bytes:
        """Handle a byte method invoked via the control API's Inside/Call."""
        if method == _INSPECT_METHOD:
            paths: list[str] | None = None
            if payload.strip():
                try:
                    request = json.loads(payload)
                except json.JSONDecodeError as error:
                    raise ValueError(f"invalid inspect request: {error}") from None
                if not isinstance(request, dict):
                    raise ValueError("inspect request must be a JSON object")
                if "paths" in request:
                    paths = _string_list(request["paths"], "paths")
            if paths is None:
                with self._lock:
                    paths = list(self.config.get("paths", []))
            return json.dumps(
                _state_inspect(paths), separators=(",", ":")
            ).encode("utf-8")
        if method == _HOOKS_METHOD:
            with self._lock:
                answer = {
                    "service": self.service,
                    "machine": self.machine,
                    "why": self.why,
                    "config": self.config,
                    "configures": list(self.configures),
                    "audit": list(self.audit),
                }
            return json.dumps(answer, separators=(",", ":")).encode("utf-8")
        raise KeyError(method)


class _Guest(guest_pb2_grpc.GuestServicer):
    def __init__(self, core: GuestServiceCore) -> None:
        self.core = core

    def Configure(
        self, request: guest_pb2.ConfigureRequest, context: grpc.ServicerContext
    ) -> guest_pb2.ConfigureAnswer:
        try:
            configured = self.core.configure(request.config, request.machine, request.why)
        except (ValueError, TypeError) as error:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
            return guest_pb2.ConfigureAnswer(configured=False)
        return guest_pb2.ConfigureAnswer(configured=configured)

    def Hook(
        self, request: guest_pb2.HookRequest, context: grpc.ServicerContext
    ) -> guest_pb2.HookAnswer:
        try:
            remaining = getattr(context, "time_remaining", lambda: None)()
            budget = None if remaining is None else max(0.0, remaining - 0.05)
            done = self.core.hook(request.moment, max_budget=budget)
        except (ValueError, TypeError) as error:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
            return guest_pb2.HookAnswer(done=False)
        return guest_pb2.HookAnswer(done=done)


class _FlowHandler(grpc.GenericRpcHandler):
    def __init__(self, core: GuestServiceCore) -> None:
        self.core = core

    def service(self, handler_call_details: grpc.HandlerCallDetails) -> Any:
        method = handler_call_details.method
        if method not in _INSPECTED_METHODS:
            return None

        def handle(request: bytes, context: grpc.ServicerContext) -> bytes:
            try:
                return self.core.call(method, request)
            except KeyError:
                context.abort(grpc.StatusCode.NOT_FOUND, f"no method {method}")
                return b""
            except (ValueError, TypeError) as error:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
                return b""

        return grpc.unary_unary_rpc_method_handler(
            handle,
            request_deserializer=lambda raw: raw,
            response_serializer=lambda raw: raw,
        )


class GuestServiceServer:
    """A running guest-service gRPC server on a unix socket."""

    def __init__(self, server: grpc.Server, core: GuestServiceCore, path: str) -> None:
        self._server = server
        self.core = core
        self.path = path

    def stop(self, grace: float | None = 0) -> None:
        self._server.stop(grace)
        with suppress(OSError):
            os.unlink(self.path)


def serve_unix(
    socket_path: str, core: GuestServiceCore | None = None, *, max_workers: int = 4
) -> GuestServiceServer:
    """Serve ``virtax.init.Guest`` and the state methods on a unix socket."""
    core = core or GuestServiceCore()
    path = str(socket_path)
    if path.startswith("unix:"):
        path = path[len("unix:") :].lstrip("/")
        path = "/" + path
    with suppress(OSError):
        os.unlink(path)
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=max_workers))
    guest_pb2_grpc.add_GuestServicer_to_server(_Guest(core), server)
    server.add_generic_rpc_handlers((_FlowHandler(core),))
    address = f"unix:{path}"
    bound = server.add_insecure_port(address)
    if bound == 0:
        raise RuntimeError(f"could not bind guest service to {address}")
    server.start()
    return GuestServiceServer(server, core, path)


def serve_forever(socket_path: str, core: GuestServiceCore | None = None) -> int:
    """Run until SIGTERM/SIGINT; used by the container entrypoint."""
    served = serve_unix(socket_path, core)
    stop = threading.Event()

    def request_stop(*_: object) -> None:
        stop.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        # signal.signal raises ValueError outside the main thread (tests).
        with suppress(ValueError):
            signal.signal(sig, request_stop)
    try:
        while not stop.is_set():
            stop.wait(0.5)
    finally:
        served.stop(1.0)
    return 0


__all__ = [
    "HOOK_AFTER_START_FROM_POINT",
    "HOOK_AFTER_WAKE",
    "HOOK_BEFORE_CAPTURE",
    "GuestServiceCore",
    "GuestServiceServer",
    "serve_forever",
    "serve_unix",
]
