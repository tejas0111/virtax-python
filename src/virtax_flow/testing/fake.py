"""An in-memory control plane that speaks the Virtax protocol.

It runs a real gRPC server with the same protobuf services a cluster serves,
so a client reaches it over a socket exactly as it reaches a cluster. Tests
of the SDK, of a guest service or of a tool built on Virtax then need no
KVM, no root and no server.

    from virtax_flow.testing import control

    with control() as cluster:
        client = connect(cluster.endpoint, api_key="test")
        machine = client.machine.create(
            client.image.oci("docker.io/library/busybox:1.37").id, wait=True
        )
        assert client.machine.exec(machine.id, ["hostname"]).text.strip() == machine.name

The fake checks that calls are right but does not mimic a cluster's timing.
Disks from images are ready at once and machines start at once. It keeps
every event it makes, so ``Cluster/Events`` and the SDK's waits behave as
they do against a cluster.
"""

from __future__ import annotations

import ipaddress
import queue
import secrets
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from concurrent import futures
from contextlib import contextmanager
from copy import deepcopy
from typing import Any, NoReturn, TypeVar

import grpc
from google.protobuf import any_pb2
from google.protobuf.message import Message
from google.rpc import status_pb2
from grpc_status import rpc_status

from .._pb.virtax.cluster import access_pb2 as cluster_access_pb2
from .._pb.virtax.cluster import cluster_pb2 as cluster_model
from .._pb.virtax.cluster import ingress_pb2 as ingress_model
from .._pb.virtax.cluster import services_pb2 as services_model
from .._pb.virtax.control import (
    access_pb2,
    access_pb2_grpc,
    certificate_pb2,
    certificate_pb2_grpc,
    cluster_pb2,
    cluster_pb2_grpc,
    disk_pb2,
    disk_pb2_grpc,
    fs_pb2,
    fs_pb2_grpc,
    gateway_pb2,
    gateway_pb2_grpc,
    guest_service_pb2,
    guest_service_pb2_grpc,
    host_pb2,
    host_pb2_grpc,
    host_service_pb2,
    host_service_pb2_grpc,
    inside_pb2,
    inside_pb2_grpc,
    issuer_pb2,
    issuer_pb2_grpc,
    license_pb2,
    license_pb2_grpc,
    machine_pb2,
    machine_pb2_grpc,
    network_pb2,
    network_pb2_grpc,
    point_pb2,
    point_pb2_grpc,
    port_pb2,
    port_pb2_grpc,
    range_pb2,
    range_pb2_grpc,
    registry_pb2,
    registry_pb2_grpc,
    secret_pb2,
    secret_pb2_grpc,
    usage_reports_pb2,
    usage_reports_pb2_grpc,
    zone_pb2,
    zone_pb2_grpc,
)
from .._pb.virtax.machine import machine_pb2 as machine_model
from .._pb.virtax.machine import model_pb2 as model

ExecHandler = Callable[[list[str], bytes, cluster_model.Placed], dict[str, Any]]
StreamHandler = Callable[
    [list[str], Iterator[bytes], cluster_model.Placed], Iterator[dict[str, Any]]
]

# The issuer names the fake's cluster offers.
ISSUERS = ("default", "letsencrypt")


def _new(prefix: str) -> str:
    return prefix + secrets.token_hex(10)


def _fail(context: grpc.ServicerContext, code: grpc.StatusCode, message: str, detail) -> NoReturn:
    status = status_pb2.Status(code=code.value[0], message=message)
    packed = any_pb2.Any()
    packed.Pack(detail)
    status.details.append(packed)
    context.abort_with_status(rpc_status.to_status(status))
    raise AssertionError("abort_with_status returned")


def _machine_of(event: cluster_pb2.Event) -> str | None:
    which = event.WhichOneof("what")
    if which is None:
        return None
    payload = getattr(event, which)
    return payload.machine if hasattr(payload, "machine") else None


_Message = TypeVar("_Message", bound=Message)


def _copy_message(message: _Message) -> _Message:
    result = type(message)()
    result.CopyFrom(message)
    return result


def _inventory(items: Iterable[_Message], key: Callable[[_Message], str]) -> dict[str, _Message]:
    result: dict[str, _Message] = {}
    for item in items:
        name = key(item)
        if name in result:
            raise ValueError(f"duplicate capacity inventory key: {name}")
        result[name] = _copy_message(item)
    return result


def _denied(handler, message: str):
    def deny(request, context):
        context.abort(grpc.StatusCode.PERMISSION_DENIED, message)

    if handler is None or handler.unary_unary:
        return grpc.unary_unary_rpc_method_handler(deny)
    if handler.unary_stream:
        return grpc.unary_stream_rpc_method_handler(deny)
    if handler.stream_unary:
        return grpc.stream_unary_rpc_method_handler(deny)
    return grpc.stream_stream_rpc_method_handler(deny)


class _Methods(grpc.ServerInterceptor):
    def __init__(self, control: Control, record: bool, allowed: set[str] | None):
        self.control = control
        self.record = record
        self.allowed = None if allowed is None else frozenset(allowed)

    def intercept_service(self, continuation, handler_call_details):
        method = handler_call_details.method
        if self.record:
            with self.control._lock:
                self.control.method_calls.append(method)
        handler = continuation(handler_call_details)
        if self.allowed is not None and method not in self.allowed:
            return _denied(handler, "method not allowed by the fake")
        return handler


class _Auth(grpc.ServerInterceptor):
    """The API's rule: every call carries a key, except leadership.

    With no key configured the fake accepts any Bearer token; give
    ``Control(api_key=...)`` and only that key is accepted.
    """

    OPEN = ("/virtax.control.cluster.Cluster/Leadership",)

    def __init__(self, key: str | None = None):
        self._key = key

    def intercept_service(self, continuation, handler_call_details):
        handler = continuation(handler_call_details)
        if handler is None or handler_call_details.method in self.OPEN:
            return handler
        metadata = dict(handler_call_details.invocation_metadata or ())
        given = metadata.get("authorization", "")
        if self._key is None:
            ok = given.startswith("Bearer ") and len(given) > len("Bearer ")
        else:
            ok = given == f"Bearer {self._key}"
        if ok:
            return handler

        return _denied(handler, "the caller has not proven who it is")


class Control:
    """A running fake cluster. Use it as a context manager, or call :meth:`close`."""

    def __init__(
        self,
        address: str = "127.0.0.1",
        port: int = 0,
        exec_handler: ExecHandler | None = None,
        stream_handler: StreamHandler | None = None,
        api_key: str | None = None,
        *,
        record_methods: bool = False,
        allowed_methods: set[str] | None = None,
    ):
        self._lock = threading.RLock()
        self.method_calls: list[str] = []
        self._version = cluster_pb2.VersionAnswer(build="virtax-fake", rules=8)
        self._changed = threading.Condition(self._lock)
        self._machines: dict[str, cluster_model.Placed] = {}
        self._boot: dict[str, str] = {}
        self._blocks: dict[str, dict[str, str]] = {}
        self._disks: dict[str, model.Disk] = {}
        self._points: dict[str, model.Point] = {}
        self._point_files: dict[str, dict[bytes, bytes]] = {}
        # Modelled live state captured and resumed with points: processes and
        # listening sockets (still a simulation, not real VM memory).
        self._processes: dict[str, dict[str, str]] = {}
        self._sockets: dict[str, dict[int, str]] = {}
        self._point_state: dict[str, dict[str, Any]] = {}
        self._frozen: dict[str, set[str]] = {}
        self._logs: dict[str, list[tuple[str, str]]] = {}
        self._kept: dict[str, dict[str, list[str]]] = {}
        self._networks: dict[str, model.Network] = {}
        self._ports: dict[str, ingress_model.PublicPort] = {}
        self._hosts: dict[str, ingress_model.Host] = {}
        self._stores: dict[str, model.SecretStore] = {}
        self._gateways: dict[str, ingress_model.Gateway] = {}
        self._zones: dict[str, ingress_model.Zone] = {}
        self._certificates: dict[str, ingress_model.Certificate] = {}
        self._credentials: dict[str, model.RegistryCredential] = {}
        self._machine_nets: dict[str, dict[str, str]] = {}
        self._members: dict[str, cluster_model.Member] = {
            "worker-1": cluster_model.Member(
                node=cluster_model.Learner(
                    worker=cluster_model.Worker(name="worker-1", at="10.255.255.249")
                ),
                membership=cluster_model.Membership.MEMBERSHIP_SERVING,
                health=cluster_model.Health.HEALTH_ALIVE,
                build="virtax-fake",
            ),
            "worker-2": cluster_model.Member(
                node=cluster_model.Learner(
                    worker=cluster_model.Worker(name="worker-2", at="10.255.255.252")
                ),
                membership=cluster_model.Membership.MEMBERSHIP_SERVING,
                health=cluster_model.Health.HEALTH_ALIVE,
                build="virtax-fake",
            ),
            "ingress-0": cluster_model.Member(
                node=cluster_model.Learner(
                    ingress=cluster_model.Ingress(name="ingress-0", at="10.255.255.250")
                ),
                membership=cluster_model.Membership.MEMBERSHIP_SERVING,
                health=cluster_model.Health.HEALTH_ALIVE,
                build="virtax-fake",
            ),
        }
        self._license: str | None = None
        self._secrets: dict[tuple[str, str], bytes] = {}
        self._files: dict[str, dict[bytes, bytes]] = {}
        self._modes: dict[str, dict[bytes, int]] = {}
        self._dirs: dict[str, set[bytes]] = {}
        self._events: list[cluster_pb2.Event] = []
        self._at = 0
        self._cut_after: int | None = None
        self._abort_after: int | None = None
        self.event_streams = 0
        self._failures: dict[str, tuple[grpc.StatusCode, int]] = {}
        self.leader_at: str | None = None
        self.phase_delay: float = 0.0
        self.move_delay: float = 0.0
        self.ready_delay: float = 0.0
        self._disk_failure: str | None = None
        self._point_failure: str | None = None
        self._exec_handler = exec_handler
        self._stream_handler = stream_handler
        self._ranges = [
            ingress_model.Range(
                name="public",
                use=ingress_model.RangeUse.RANGE_USE_PORTS,
                blocks=["198.51.100.0/29"],
                only=[
                    model.PortRange(**{"from": 2000, "to": 39999}),
                    model.PortRange(**{"from": 61000, "to": 65535}),
                ],
            ),
            ingress_model.Range(
                name="web",
                use=ingress_model.RangeUse.RANGE_USE_HOSTS,
                blocks=["203.0.113.10"],
            ),
        ]
        self._next_port = 2000
        # Per-machine uploaded state-agent source, keyed by guest path. An
        # overwrite of that path invalidates the modelled agent response.
        self._agent_paths: dict[str, dict[str, bytes]] = {}
        self._guest_services = {
            "echo": services_model.GuestService(
                name="echo",
                image="docker.io/library/busybox:1.37",
                command=["/bin/echo"],
                hooks=[services_model.HOOK_BEFORE_CAPTURE],
            )
        }
        self._guest_runtimes: dict[tuple[str, str], Any] = {}
        self._default_guest_runtimes: dict[str, Any] = {}
        # Every hook the fake dispatched, in order, for assertions and probes.
        self.hook_service_timeout = 5.0
        self.hook_total_timeout = 10.0
        self.guest_hook_log: list[dict[str, Any]] = []
        self._host_services = {
            "metrics": services_model.HostService(
                name="metrics",
                at="worker-1",
                image="docker.io/library/busybox:1.37",
                command=["/bin/sh"],
                args=["-c", "echo metrics"],
                config="{}",
            )
        }
        interceptors: list[grpc.ServerInterceptor] = [_Auth(api_key)]
        if record_methods or allowed_methods is not None:
            interceptors.insert(0, _Methods(self, record_methods, allowed_methods))
        self._server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=16), interceptors=interceptors
        )
        machine_pb2_grpc.add_MachineServicer_to_server(_MachineService(self), self._server)
        disk_pb2_grpc.add_DiskServicer_to_server(_DiskService(self), self._server)
        point_pb2_grpc.add_PointServicer_to_server(_PointService(self), self._server)
        network_pb2_grpc.add_NetworkServicer_to_server(_NetworkService(self), self._server)
        range_pb2_grpc.add_RangeServicer_to_server(_RangeService(self), self._server)
        port_pb2_grpc.add_PortServicer_to_server(_PortService(self), self._server)
        cluster_pb2_grpc.add_ClusterServicer_to_server(_ClusterService(self), self._server)
        guest_service_pb2_grpc.add_GuestServiceServicer_to_server(
            _GuestServiceService(self), self._server
        )
        host_service_pb2_grpc.add_HostServiceServicer_to_server(
            _HostServiceService(self), self._server
        )
        inside_pb2_grpc.add_InsideServicer_to_server(_InsideService(self), self._server)
        fs_pb2_grpc.add_FsServicer_to_server(_FsService(self), self._server)
        host_pb2_grpc.add_HostServicer_to_server(_HostService(self), self._server)
        secret_pb2_grpc.add_SecretServicer_to_server(_SecretService(self), self._server)
        access_pb2_grpc.add_AccessServicer_to_server(_AccessService(self), self._server)
        gateway_pb2_grpc.add_GatewayServicer_to_server(_GatewayService(self), self._server)
        zone_pb2_grpc.add_ZoneServicer_to_server(_ZoneService(self), self._server)
        certificate_pb2_grpc.add_CertificateServicer_to_server(_CertificateService(self), self._server)
        issuer_pb2_grpc.add_IssuerServicer_to_server(_IssuerService(self), self._server)
        registry_pb2_grpc.add_RegistryCredentialServicer_to_server(_RegistryService(self), self._server)
        license_pb2_grpc.add_LicenseServicer_to_server(_LicenseService(self), self._server)
        usage_reports_pb2_grpc.add_UsageReportsServicer_to_server(_UsageService(self), self._server)
        self._port = self._server.add_insecure_port(f"{address}:{port}")
        self._server.start()

    @property
    def endpoint(self) -> str:
        """The address to give :func:`virtax_flow.connect` (no TLS)."""
        return f"127.0.0.1:{self._port}"

    def define_guest_service(
        self,
        name: str,
        *,
        hooks: Any = (),
        image: str = "docker.io/library/busybox:1.37",
        command: Any = ("/bin/true",),
        keeps: str | None = None,
    ) -> None:
        """Declare a guest service the fake cluster offers (like cluster.toml)."""
        with self._lock:
            service = services_model.GuestService(
                name=name, image=image, command=list(command), hooks=list(hooks)
            )
            if keeps is not None:
                service.keeps = keeps
            self._guest_services[name] = service

    @staticmethod
    def _clone_guest(runtime: Any, *, keep_history: bool = False) -> Any:
        if not hasattr(runtime, "clone"):
            return deepcopy(runtime)
        return runtime.clone(keep_history=True) if keep_history else runtime.clone()

    def register_guest_service(
        self, service: str, runtime: Any, *, machine: str | None = None
    ) -> None:
        """Attach an in-process guest service (``GuestServiceCore``) to the fake."""
        with self._lock:
            candidates = {}
            targets = self._machines.keys() if machine is None else (machine,)
            for mid in targets:
                placed = self._machines.get(mid)
                services = placed.inside.services if placed is not None else ()
                use = next((item for item in services if item.service == service), None)
                if machine is None and (use is None or (mid, service) in self._guest_runtimes):
                    continue
                candidate = self._clone_guest(runtime)
                if use is not None:
                    candidate.configure(use.config or "", mid, 0)
                candidates[mid, service] = candidate
            if machine is None:
                self._default_guest_runtimes[service] = runtime
            self._guest_runtimes.update(candidates)

    def _guest_runtime(self, machine: str, service: str) -> Any:
        with self._lock:
            return self._guest_runtimes.get((machine, service))

    def _guest_configure(self, context: grpc.ServicerContext, machine: str, services: Any, why: int) -> None:
        # Caller holds the control lock. Publish only after every service validates.
        if len({use.service for use in services}) != len(services):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "duplicate guest service")
        candidates: dict[tuple[str, str], Any] = {}
        try:
            for use in services:
                key = (machine, use.service)
                current = self._guest_runtimes.get(key)
                if current is not None:
                    runtime = self._clone_guest(current, keep_history=True)
                else:
                    default = self._default_guest_runtimes.get(use.service)
                    if default is None:
                        continue
                    runtime = self._clone_guest(default)
                runtime.configure(use.config or "", machine, why)
                candidates[key] = runtime
        except (ValueError, TypeError) as error:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
        self._guest_runtimes.update(candidates)

    def _guest_hook(self, machine: str, moment: int) -> None:
        placed = self._machines.get(machine)
        if placed is None:
            return
        names = {0: "before-capture", 1: "after-start-from-point", 2: "after-wake"}
        deadline = time.monotonic() + self.hook_total_timeout
        for use in list(placed.inside.services):
            definition = self._guest_services.get(use.service)
            if definition is None or moment not in definition.hooks:
                continue
            runtime = self._guest_runtime(machine, use.service)
            if runtime is None:
                continue
            box: dict[str, Any] = {}

            def run(core: Any = runtime, which: int = moment, out: dict[str, Any] = box) -> None:
                try:
                    out["ok"] = bool(core.hook(which))
                except BaseException as error:  # a hook must never kill the fake
                    out["error"] = str(error)

            began = time.monotonic()
            timed_out = began >= deadline
            if not timed_out:
                thread = threading.Thread(target=run, daemon=True)
                thread.start()
                remaining = deadline - time.monotonic()
                thread.join(max(0.0, min(self.hook_service_timeout, remaining)))
                timed_out = thread.is_alive()
            entry = {
                "machine": machine,
                "service": use.service,
                "moment": names.get(moment, str(moment)),
                "ok": (not timed_out) and bool(box.get("ok", False)),
                "error": "timeout" if timed_out else str(box.get("error", "")),
                "duration_ms": round((time.monotonic() - began) * 1000, 2),
            }
            with self._lock:
                self.guest_hook_log.append(entry)

    def take_method_calls(self) -> list[str]:
        """Return and clear the attempted RPC paths recorded so far."""
        with self._lock:
            calls, self.method_calls = self.method_calls, []
            return calls

    def seed_capacity(
        self,
        *,
        version: cluster_pb2.VersionAnswer | None = None,
        members: Iterable[cluster_model.Member] | None = None,
        points: Iterable[model.Point] | None = None,
        disks: Iterable[model.Disk] | None = None,
    ) -> None:
        """Atomically replace supplied inventory with private protobuf copies."""
        with self._lock:
            new_members = self._members
            if members is not None:
                new_members = _inventory(
                    members, lambda m: m.node.worker.name or m.node.ingress.name
                )
            new_points = self._points if points is None else _inventory(points, lambda p: p.id)
            new_disks = self._disks if disks is None else _inventory(disks, lambda d: d.id)
            if version is not None:
                self._version = _copy_message(version)
            self._members, self._points, self._disks = new_members, new_points, new_disks

    def fail_next(
        self,
        method: str,
        code: grpc.StatusCode = grpc.StatusCode.UNAVAILABLE,
        times: int = 1,
    ) -> None:
        """Make the next ``times`` calls of ``method`` (such as "Network.Create") fail."""
        with self._lock:
            self._failures[method] = (code, times)

    def _maybe_fail(self, context, method: str) -> None:
        with self._lock:
            entry = self._failures.get(method)
            if not entry or entry[1] <= 0:
                return
            self._failures[method] = (entry[0], entry[1] - 1)
            code = entry[0]
        context.abort(code, f"the fake failed {method} on purpose")

    def fail_next_disk(self, why: str) -> None:
        """The next disk made from an image can never become ready."""
        with self._lock:
            self._disk_failure = why

    def fail_next_point(self, why: str) -> None:
        """The next captured point can never become ready."""
        with self._lock:
            self._point_failure = why

    def cut_events_once(self, after: int = 0) -> None:
        """End the next event stream after ``after`` events, as a node restart would."""
        with self._lock:
            self._cut_after = after

    def abort_events_once(self, after: int = 0) -> None:
        """Abort the next event stream after ``after`` events, as a crash would."""
        with self._lock:
            self._abort_after = after

    def files(self, machine: str) -> dict[bytes, bytes]:
        """A machine's files, shared by ``exec`` and ``machine.fs``."""
        with self._lock:
            return self._files.setdefault(machine, {})

    def close(self) -> None:
        self._server.stop(grace=0).wait()

    def __enter__(self) -> Control:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- state ------------------------------------------------------------

    def _emit(self, event: cluster_pb2.Event) -> None:
        with self._changed:
            self._at += 1
            event.at = self._at
            event.time.GetCurrentTime()
            self._events.append(event)
            self._changed.notify_all()

    def _arrive(self, machine: str, target: str, before: str) -> None:
        with self._changed:
            placed = self._machines.get(machine)
            if placed is None or placed.moving != target:
                return
            placed.on = target
            placed.ClearField("moving")
            placed.ClearField("arriving")
            placed.ClearField("held_still_at_most")
            self._emit(
                cluster_pb2.Event(
                    machine_moved=cluster_pb2.MachineMoved(
                        machine=machine, to=target, **{"from": before}
                    )
                )
            )

    def _disk_ready(self, disk: str) -> None:
        with self._changed:
            found = self._disks.get(disk)
            if found is not None and not found.ready:
                found.ready = True
                self._emit(cluster_pb2.Event(disk_ready=cluster_pb2.DiskReady(disk=disk)))
                self._changed.notify_all()

    def _fail_pending_points(self, machine: str, why: str) -> None:
        for point in self._points.values():
            if point.of == machine and not point.ready and not point.failed:
                point.failed = why
                self._emit(
                    cluster_pb2.Event(
                        point_failed=cluster_pb2.PointFailed(point=point.id, of=machine, why=why)
                    )
                )

    def _point_ready(self, point: str) -> None:
        with self._changed:
            found = self._points.get(point)
            if found is None or found.ready or found.failed:
                return
            source = self._machines.get(found.of)
            # Entering hibernation invalidates live captures, but a capture
            # taken *after* hibernation can finish without waking the guest.
            if source is None or source.phase == machine_model.Phase.PHASE_STOPPED or (
                source.phase == machine_model.Phase.PHASE_HIBERNATED
                and not self._point_state.get(point, {}).get("captured_asleep")
            ):
                self._fail_pending_points(found.of, "source machine no longer active")
                return
            found.ready = True
            self._emit(cluster_pb2.Event(point_ready=cluster_pb2.PointReady(point=point, of=found.of)))

    def _settle_locked(self, placed: cluster_model.Placed, phase: machine_model.Phase) -> None:
        before = placed.phase
        if phase in (machine_model.Phase.PHASE_STOPPED, machine_model.Phase.PHASE_HIBERNATED):
            placed.ClearField("on")
            placed.ClearField("moving")
            placed.ClearField("arriving")
            placed.ClearField("held_still_at_most")
            reason = machine_model.Phase.Name(phase).removeprefix("PHASE_").lower()
            if before != phase:
                self._fail_pending_points(placed.id, f"source machine {reason}")
        elif phase == machine_model.Phase.PHASE_RUNNING and not placed.on:
            for name, member in self._members.items():
                if (
                    member.node.HasField("worker")
                    and member.membership == cluster_model.Membership.MEMBERSHIP_SERVING
                    and member.health == cluster_model.Health.HEALTH_ALIVE
                    and member.placement != cluster_model.Placement.PLACEMENT_EXCLUDED
                ):
                    placed.on = name
                    break
            else:
                placed.waiting = "no eligible worker"
                return
        placed.phase = phase
        if placed.phase == placed.wanted:
            placed.ClearField("waiting")
        if before != phase:
            self._emit(
                cluster_pb2.Event(
                    machine_phase=cluster_pb2.MachinePhase(
                        machine=placed.id, to=phase, **{"from": before}
                    )
                )
            )

            if before == machine_model.Phase.PHASE_HIBERNATED and phase == machine_model.Phase.PHASE_RUNNING:
                self._guest_hook(placed.id, services_model.HOOK_AFTER_WAKE)

    def _settle(self, machine: str, phase: machine_model.Phase) -> None:
        with self._changed:
            placed = self._machines.get(machine)
            if placed is None or placed.wanted != phase:
                return
            self._settle_locked(placed, phase)

    def _machine(self, machine: str) -> cluster_model.Placed | None:
        with self._lock:
            return self._machines.get(machine)

    def _machine_or_fail(self, context: grpc.ServicerContext, machine: str) -> cluster_model.Placed:
        found = self._machine(machine)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such machine",
                machine_model.NoSuchMachine(machine=machine),
            )
        return found

    def _machine_named(self, context: grpc.ServicerContext, machine: str) -> None:
        with self._lock:
            known = machine in self._machines
        if not known:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such machine",
                machine_model.NoSuchMachine(machine=machine),
            )

    def _inside_machine(self, context: grpc.ServicerContext, machine: str) -> cluster_model.Placed:
        placed = self._machine_or_fail(context, machine)
        if placed.shape.kind == model.Kind.KIND_EFI:
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                "nothing of virtax runs inside an efi machine",
            )
            raise AssertionError("unreachable")
        return placed

    def _disk_or_fail(self, context: grpc.ServicerContext, disk: str) -> model.Disk:
        with self._lock:
            found = self._disks.get(disk)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such disk",
                model.NoSuchDisk(disk=disk),
            )
        return found

    def _point_or_fail(self, context: grpc.ServicerContext, point: str) -> model.Point:
        with self._lock:
            found = self._points.get(point)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such point",
                model.NoSuchPoint(point=point),
            )
        return found

    def _default_exec(
        self, command: list[str], input_: bytes, machine: cluster_model.Placed
    ) -> tuple[bytes, bytes, int]:
        if not command:
            return b"", b"no command\n", 2
        uploaded = self._agent_paths.get(machine.id, {}).get(command[1]) if len(command) > 1 else None
        if (
            command[0] == "python3"
            and uploaded is not None
            and b"virtax_flow_state_agent" in uploaded
            and "inspect" in command
        ):
            # Modelled equivalent of guest/state_agent.py: reads the fake's
            # files/processes/sockets so the SDK's inspection/diff/bisect path
            # is exercised hermetically (not real /proc state).
            import hashlib
            import json

            at = command.index("--paths") if "--paths" in command else len(command)
            paths = command[at + 1 :]
            files = self._files.get(machine.id, {})
            procs = self._processes.get(machine.id, {})
            socks = self._sockets.get(machine.id, {})
            snapshot = {
                "schema": 1,
                "hostname": machine.name,
                "boot_id": "virtax-fake-boot",
                "processes": [
                    {"pid": index + 1, "comm": str(name), "state": str(status),
                     "ppid": 0, "rss_kb": 1024}
                    for index, (name, status) in enumerate(sorted(procs.items()))
                ],
                "sockets": [
                    {"proto": "tcp", "port": int(port), "state": "LISTEN"}
                    for port in sorted(socks)
                ],
                "memory": {
                    "mem_total_kb": 1048576,
                    "mem_available_kb": 1048576 - 1024 * len(procs),
                    "rss_kb": 1024 * len(procs),
                },
                "files": {
                    str(path): (
                        hashlib.sha256(files[path.encode()]).hexdigest()
                        if path.encode() in files else "MISSING"
                    )
                    for path in paths
                },
            }
            return json.dumps(snapshot, separators=(",", ":")).encode(), b"", 0
        name, rest = command[0], command[1:]
        if name in ("sh", "bash") and "-c" in rest:
            position = rest.index("-c")
            if position + 1 < len(rest):
                inner = rest[position + 1].split()
                if inner:
                    return self._default_exec(inner, input_, machine)
        if name == "hostname":
            return (machine.name + "\n").encode(), b"", 0
        if name == "whoami":
            return b"root\n", b"", 0
        if name == "uname":
            return (
                f"Linux {machine.name} 6.17.0-virtax #1 SMP x86_64 GNU/Linux\n".encode(),
                b"",
                0,
            )
        if name == "id":
            return b"uid=0(root) gid=0(root) groups=0(root)\n", b"", 0
        if name == "pwd":
            return b"/\n", b"", 0
        if name == "echo":
            text = " ".join(rest)
            # Minimal shell redirection so real busybox scenarios also run on
            # the fake: `echo ok > /tmp/x` and `echo ok >> /tmp/x`.
            for operator in (">>", ">"):
                if operator in rest:
                    at = rest.index(operator)
                    if at + 1 < len(rest):
                        path = rest[at + 1].encode()
                        payload = (" ".join(rest[:at]) + "\n").encode()
                        with self._lock:
                            files = self._files.setdefault(machine.id, {})
                            if operator == ">>":
                                files[path] = files.get(path, b"") + payload
                            else:
                                files[path] = payload
                        return b"", b"", 0
            return (text + "\n").encode(), b"", 0
        if name == "test" or name == "[":
            args = rest[:-1] if name == "[" and rest and rest[-1] == "]" else rest
            negate = args[:1] == ["!"]
            if negate:
                args = args[1:]
            if len(args) == 2 and args[0] in ("-f", "-e"):
                exists = args[1].encode() in self._files.get(machine.id, {})
                ok = (not exists) if negate else exists
                return b"", b"", 0 if ok else 1
        if name == "exit":
            try:
                code = int(rest[0]) if rest else 0
            except ValueError:
                return b"", b"exit: numeric argument required\n", 2
            return b"", b"", code & 0xFF
        if name == "rm" and rest:
            with self._lock:
                self._files.get(machine.id, {}).pop(rest[0].encode(), None)
            return b"", b"", 0
        if name == "cat" and rest:
            data = self._files.get(machine.id, {}).get(rest[0].encode())
            if data is None:
                return b"", f"cat: {rest[0]}: No such file or directory\n".encode(), 1
            return data, b"", 0
        return b"", f"{name}: not found\n".encode(), 127


def _device_name(device: model.Device) -> str:
    return device.net.name if device.HasField("net") else device.block.name


class _MachineService(machine_pb2_grpc.MachineServicer):
    def __init__(self, control: Control):
        self.c = control

    def Create(self, request: machine_pb2.CreateRequest, context) -> cluster_model.Placed:
        self.c._maybe_fail(context, "Machine.Create")
        c = self.c
        with c._lock:
            start = request.start
            which = start.WhichOneof("from")
            if which == "oci":
                boot = c._disk_or_fail(context, start.oci.disk).id
                shape = model.Shape(
                    kind=model.Kind.KIND_OCI,
                    cpus=start.oci.size.cpus or 1,
                    memory=start.oci.size.memory or 1024**3,
                )
                if start.oci.size.HasField("most"):
                    shape.most.cpus = start.oci.size.most.cpus
                    shape.most.memory = start.oci.size.most.memory
                inside = start.oci.inside
            elif which == "efi":
                boot = c._disk_or_fail(context, start.efi.disk).id
                shape = model.Shape(
                    kind=model.Kind.KIND_EFI,
                    cpus=start.efi.size.cpus or 1,
                    memory=start.efi.size.memory or 1024**3,
                )
                inside = model.Inside()
            elif which == "point":
                point = c._point_or_fail(context, start.point.point)
                c._disk_or_fail(context, start.point.disk)
                boot = start.point.disk
                shape = model.Shape()
                shape.CopyFrom(point.shape)
                inside = model.Inside()
                inside.CopyFrom(point.inside)
            else:
                raise ValueError("a machine starts from an oci image, an efi disk or a point")
            boot_disk = c._disks.get(boot)
            if boot_disk is None or not boot_disk.ready:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "the disk is not ready",
                    model.NotReady(disk=boot),
                )
            mid = _new("mch_")
            on = request.on or "worker-1"
            member = c._members.get(on)
            if member is None or member.node.WhichOneof("kind") != "worker":
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    f"no such worker: {on}",
                    machine_model.NoSuchMachine(machine=on),
                )
            placed = cluster_model.Placed(
                id=mid,
                shape=shape,
                inside=inside,
                on=on,
                phase=machine_model.Phase.PHASE_RUNNING,
                wanted=machine_model.Phase.PHASE_RUNNING,
                name=request.described.name or f"machine-{len(c._machines) + 1}",
            )
            placed.made.GetCurrentTime()
            c._guest_configure(context, mid, inside.services, 0)
            c._machines[mid] = placed
            c._boot[mid] = boot
            # Shape is the point's own device snapshot. Only bind blocks to
            # supplied copies, never attach a point's frozen disk directly.
            devices = {d.net.name: d for d in shape.devices if d.HasField("net")}
            mounts = {
                d.block.name: d.block.mount_at
                for d in shape.devices
                if d.HasField("block") and d.block.HasField("mount_at")
            }
            for requested in request.devices:
                device = _copy_message(requested)
                name = _device_name(device)
                if device.HasField("block"):
                    if device.block.HasField("mount_at"):
                        mounts[name] = device.block.mount_at
                    elif name in mounts:
                        device.block.mount_at = mounts[name]
                devices[name] = device
            placed.shape.ClearField("devices")
            placed.shape.devices.extend(devices.values())
            c._blocks[mid] = {k: d.block.disk for k, d in devices.items() if d.HasField("block")}
            c._machine_nets[mid] = {k: d.net.network for k, d in devices.items() if d.HasField("net")}
            c._files[mid] = (
                dict(c._point_files.get(start.point.point, {}))
                if which == "point"
                else {}
            )
            state = c._point_state.get(start.point.point, {}) if which == "point" else {}
            c._processes[mid] = dict(state.get("processes", {}))
            c._sockets[mid] = dict(state.get("sockets", {}))
            c._dirs.setdefault(mid, {b"/"})
            if which == "point":
                c._guest_hook(mid, services_model.HOOK_AFTER_START_FROM_POINT)
            c._emit(cluster_pb2.Event(machine_created=cluster_pb2.MachineCreated(machine=mid)))
            c._emit(
                cluster_pb2.Event(
                    machine_phase=cluster_pb2.MachinePhase(
                        machine=mid,
                        to=machine_model.Phase.PHASE_RUNNING,
                        **{"from": machine_model.Phase.PHASE_STOPPED},
                    )
                )
            )
            answer = cluster_model.Placed()
            answer.CopyFrom(placed)
            return answer

    def Get(self, request: machine_pb2.GetRequest, context) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, request.machine)
        answer = cluster_model.Placed()
        answer.CopyFrom(placed)
        return answer

    def List(self, request: machine_pb2.ListRequest, context) -> machine_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._machines.values())
        if request.HasField("phase"):
            found = [m for m in found if m.phase == request.phase]
        if request.HasField("on"):
            found = [m for m in found if m.on == request.on]
        if request.HasField("kind"):
            found = [m for m in found if m.shape.kind == request.kind]
        if request.HasField("network"):
            found = [
                m
                for m in found
                if request.network in self.c._machine_nets.get(m.id, {}).values()
            ]
        if request.HasField("disk"):
            found = [m for m in found if self.c._boot.get(m.id) == request.disk]
        if request.matching.HasField("name"):
            found = [m for m in found if m.name == request.matching.name]
        if request.matching.labels:
            found = [
                m
                for m in found
                if all(m.labels.get(k) == v for k, v in request.matching.labels.items())
            ]
        if request.matching.tags:
            found = [
                m for m in found if all(tag in m.tags for tag in request.matching.tags)
            ]
        answer = machine_pb2.ListAnswer()
        answer.machines.extend(found)
        return answer

    def Update(self, request: machine_pb2.UpdateRequest, context) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, request.machine)
        if request.described.HasField("name"):
            placed.name = request.described.name
        if request.described.HasField("labels"):
            placed.labels.clear()
            placed.labels.update(request.described.labels.labels)
        if request.described.HasField("tags"):
            placed.tags[:] = list(request.described.tags.tags)
        answer = cluster_model.Placed()
        answer.CopyFrom(placed)
        return answer

    def Remove(self, request: machine_pb2.RemoveRequest, context) -> machine_pb2.RemoveAnswer:
        self.c._maybe_fail(context, "Machine.Remove")
        placed = self.c._machine_or_fail(context, request.machine)
        if placed.phase in (
            machine_model.Phase.PHASE_RUNNING,
            machine_model.Phase.PHASE_PAUSED,
        ):
            _fail(
                context,
                grpc.StatusCode.FAILED_PRECONDITION,
                "the machine is running",
                machine_model.WrongPhase(phase=placed.phase),
            )
        with self.c._lock:
            self.c._fail_pending_points(placed.id, "source machine removed")
            boot = self.c._boot.pop(placed.id, "")
            blocks = self.c._blocks.pop(placed.id, {})
            self.c._machine_nets.pop(placed.id, None)
            del self.c._machines[placed.id]
            for key in [key for key in self.c._guest_runtimes if key[0] == placed.id]:
                del self.c._guest_runtimes[key]
            self.c._files.pop(placed.id, None)
            self.c._dirs.pop(placed.id, None)
            self.c._agent_paths.pop(placed.id, None)
            self.c._processes.pop(placed.id, None)
            self.c._sockets.pop(placed.id, None)
            # What pointed at it points at nothing now.
            for port in self.c._ports.values():
                if port.HasField("to") and port.to.machine == placed.id:
                    port.ClearField("to")
            for host in self.c._hosts.values():
                if host.HasField("to") and host.to.machine == placed.id:
                    host.ClearField("to")
            for gateway in self.c._gateways.values():
                if gateway.to == placed.id:
                    gateway.ClearField("to")
            self.c._emit(
                cluster_pb2.Event(machine_removed=cluster_pb2.MachineRemoved(machine=placed.id))
            )
        left = ([boot] if boot else []) + list(blocks.values())
        return machine_pb2.RemoveAnswer(removed=placed.id, left=left)

    def _wanted(
        self, machine: str, phase: machine_model.Phase
    ) -> cluster_model.Wanted:
        c = self.c
        with c._changed:
            placed = c._machines[machine]
            if placed.wanted != placed.phase:
                # A second request while the first is still under way: the
                # cluster calls the first off.
                starting = placed.wanted == machine_model.Phase.PHASE_RUNNING
                doing = (
                    cluster_model.Doing.DOING_START
                    if starting
                    else cluster_model.Doing.DOING_HIBERNATION
                )
                why = (
                    f"a {machine_model.Phase.Name(phase)} came while it was still "
                    f"{machine_model.Phase.Name(placed.wanted)}"
                )
                placed.called_off.CopyFrom(cluster_model.LastCalledOff(doing=doing, why=why))
                placed.called_off.at.GetCurrentTime()
                c._emit(
                    cluster_pb2.Event(
                        machine_called_off=cluster_pb2.MachineCalledOff(
                            machine=machine,
                            doing=(
                                cluster_pb2.MachineCalledOff.DOING_START
                                if starting
                                else cluster_pb2.MachineCalledOff.DOING_HIBERNATION
                            ),
                            why=why,
                        )
                    )
                )
            placed.wanted = phase
            placed.waiting = f"the {machine_model.Phase.Name(phase).removeprefix('PHASE_').lower()} has not happened yet"
            if c.phase_delay:
                timer = threading.Timer(c.phase_delay, c._settle, args=(machine, phase))
                timer.daemon = True
                timer.start()
            else:
                c._settle_locked(placed, phase)
            return cluster_model.Wanted(machine=machine, wanted=phase)

    def Start(self, request: machine_pb2.StartRequest, context) -> cluster_model.Wanted:
        self.c._maybe_fail(context, "Machine.Start")
        self.c._machine_or_fail(context, request.machine)
        return self._wanted(request.machine, machine_model.Phase.PHASE_RUNNING)

    def Stop(self, request: machine_pb2.StopRequest, context) -> cluster_model.Wanted:
        self.c._maybe_fail(context, "Machine.Stop")
        self.c._machine_or_fail(context, request.machine)
        return self._wanted(request.machine, machine_model.Phase.PHASE_STOPPED)

    def Pause(self, request: machine_pb2.PauseRequest, context) -> cluster_model.Wanted:
        self.c._machine_or_fail(context, request.machine)
        return self._wanted(request.machine, machine_model.Phase.PHASE_PAUSED)

    def Resume(self, request: machine_pb2.ResumeRequest, context) -> cluster_model.Wanted:
        self.c._machine_or_fail(context, request.machine)
        return self._wanted(request.machine, machine_model.Phase.PHASE_RUNNING)

    def Hibernate(self, request: machine_pb2.HibernateRequest, context) -> cluster_model.Wanted:
        self.c._machine_or_fail(context, request.machine)
        self.c._guest_hook(request.machine, services_model.HOOK_BEFORE_CAPTURE)
        return self._wanted(request.machine, machine_model.Phase.PHASE_HIBERNATED)

    def Wake(self, request: machine_pb2.WakeRequest, context) -> cluster_model.Wanted:
        self.c._machine_or_fail(context, request.machine)
        return self._wanted(request.machine, machine_model.Phase.PHASE_RUNNING)

    def Resize(self, request: machine_pb2.ResizeRequest, context) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, request.machine)
        if request.HasField("cpus"):
            placed.shape.cpus = request.cpus
        if request.HasField("memory"):
            placed.shape.memory = request.memory
        answer = cluster_model.Placed()
        answer.CopyFrom(placed)
        return answer

    def Console(
        self, request_iterator: Iterator[machine_pb2.ConsoleRequest], context
    ) -> Iterator[machine_pb2.Chunk]:
        context.send_initial_metadata(())
        first = next(request_iterator)
        self.c._machine_or_fail(context, first.machine)
        for request in request_iterator:
            if request.WhichOneof("request") == "typed":
                yield machine_pb2.Chunk(bytes=request.typed.bytes)

    def _same(self, context, machine: str) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, machine)
        answer = cluster_model.Placed()
        answer.CopyFrom(placed)
        return answer

    def _unplug(self, placed: cluster_model.Placed, name: str) -> None:
        self.c._machine_nets[placed.id].pop(name, None)
        self.c._blocks[placed.id].pop(name, None)
        for index, device in enumerate(placed.shape.devices):
            if _device_name(device) == name:
                del placed.shape.devices[index]
                break

    def Plug(self, request: machine_pb2.PlugRequest, context) -> cluster_model.Placed:
        with self.c._lock:
            placed = self.c._machine_or_fail(context, request.machine)
            name = _device_name(request.device)
            self._unplug(placed, name)
            placed.shape.devices.append(request.device)
            if request.device.HasField("net"):
                self.c._machine_nets[placed.id][name] = request.device.net.network
            elif request.device.HasField("block"):
                self.c._blocks[placed.id][name] = request.device.block.disk
            return _copy_message(placed)

    def Unplug(self, request: machine_pb2.UnplugRequest, context) -> cluster_model.Placed:
        with self.c._lock:
            placed = self.c._machine_or_fail(context, request.machine)
            self._unplug(placed, request.name)
            return _copy_message(placed)

    def Egress(self, request: machine_pb2.EgressRequest, context) -> cluster_model.Placed:
        return self._same(context, request.machine)

    def Names(self, request: machine_pb2.NamesRequest, context) -> cluster_model.Placed:
        return self._same(context, request.machine)

    def Move(self, request: machine_pb2.MoveRequest, context) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, request.machine)
        with self.c._lock:
            before = placed.on
            if request.to:
                member = self.c._members.get(request.to)
                if member is None:
                    context.abort(grpc.StatusCode.NOT_FOUND, f"no such node: {request.to}")
                assert member is not None
                if member.node.WhichOneof("kind") != "worker":
                    context.abort(
                        grpc.StatusCode.FAILED_PRECONDITION,
                        f"{request.to} is not a worker",
                    )
            target = request.to or ("worker-2" if before != "worker-2" else "worker-1")
            if request.HasField("held_still_at_most"):
                placed.held_still_at_most = request.held_still_at_most
            if self.c.move_delay:
                placed.moving = target
                setattr(placed.arriving, "from", before)
                timer = threading.Timer(
                    self.c.move_delay, self.c._arrive, args=(placed.id, target, before)
                )
                timer.daemon = True
                timer.start()
            else:
                placed.on = target
                self.c._emit(
                    cluster_pb2.Event(
                        machine_moved=cluster_pb2.MachineMoved(
                            machine=placed.id, to=target, **{"from": before}
                        )
                    )
                )
            answer = cluster_model.Placed()
            answer.CopyFrom(placed)
            return answer

    def Moving(self, request: machine_pb2.MovingRequest, context) -> Iterator[machine_pb2.MoveProgress]:
        context.send_initial_metadata(())
        placed = self.c._machine_or_fail(context, request.machine)
        if not placed.HasField("moving"):
            return
        target = placed.moving
        before = getattr(placed.arriving, "from") or placed.on
        preparing = machine_pb2.MoveProgress(
            machine=placed.id, to=target, step=machine_pb2.MoveProgress.Step.STEP_PREPARING
        )
        setattr(preparing, "from", before)
        yield preparing
        copying = machine_pb2.MoveProgress(
            machine=placed.id,
            to=target,
            step=machine_pb2.MoveProgress.Step.STEP_COPYING_MEMORY,
            round=0,
            remaining=1024 * 1024,
        )
        setattr(copying, "from", before)
        yield copying
        with self.c._changed:
            while placed.HasField("moving") and context.is_active():
                self.c._changed.wait(0.05)
        if not placed.HasField("moving"):
            yield machine_pb2.MoveProgress(
                machine=placed.id, to=placed.on, step=machine_pb2.MoveProgress.Step.STEP_DONE,
                held_still=18,
            )

    def Back(self, request: machine_pb2.BackRequest, context) -> cluster_model.Placed:
        placed = self.c._machine_or_fail(context, request.machine)
        with self.c._lock:
            placed.on = "worker-1"
            answer = cluster_model.Placed()
            answer.CopyFrom(placed)
            return answer

    def Capture(self, request: machine_pb2.CaptureRequest, context) -> model.Point:
        self.c._maybe_fail(context, "Machine.Capture")
        placed = self.c._machine_or_fail(context, request.machine)
        if placed.phase in (
            machine_model.Phase.PHASE_RUNNING,
            machine_model.Phase.PHASE_PAUSED,
        ):
            self.c._guest_hook(placed.id, services_model.HOOK_BEFORE_CAPTURE)
        with self.c._lock:
            if placed.phase not in (
                machine_model.Phase.PHASE_RUNNING,
                machine_model.Phase.PHASE_PAUSED,
                machine_model.Phase.PHASE_HIBERNATED,
            ):
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "a stopped machine cannot be captured",
                    machine_model.CannotSave(why="the machine is stopped"),
                )
            pid = _new("pnt_")
            failure = self.c._point_failure
            self.c._point_failure = None
            point = model.Point(
                id=pid,
                of=placed.id,
                name=request.described.name or f"point of {placed.name}",
                shape=placed.shape,
                ready=False if failure else not self.c.ready_delay,
                inside=placed.inside,
            )
            for key, value in request.described.labels.labels.items():
                point.labels[key] = value
            point.tags.extend(request.described.tags.tags)
            if failure:
                point.failed = failure
            point.made.GetCurrentTime()
            point.disks.add(name="boot", disk=self.c._boot[placed.id])
            for name, disk in self.c._blocks.get(placed.id, {}).items():
                point.disks.add(name=name, disk=disk)
            self.c._points[pid] = point
            for each in point.disks:
                self.c._frozen.setdefault(each.disk, set()).add(pid)
                held = self.c._disks.get(each.disk)
                if held is not None:
                    held.frozen = True
            self.c._point_files[pid] = dict(self.c._files.get(placed.id, {}))
            self.c._point_state[pid] = {
                "captured_asleep": placed.phase == machine_model.Phase.PHASE_HIBERNATED,
                "processes": dict(self.c._processes.get(placed.id, {})),
                "sockets": dict(self.c._sockets.get(placed.id, {})),
            }
            self.c._emit(
                cluster_pb2.Event(
                    point_captured=cluster_pb2.PointCaptured(point=pid, of=placed.id)
                )
            )
            if point.failed:
                self.c._emit(
                    cluster_pb2.Event(
                        point_failed=cluster_pb2.PointFailed(
                            point=pid, of=placed.id, why=point.failed
                        )
                    )
                )
            elif point.ready:
                self.c._emit(
                    cluster_pb2.Event(
                        point_ready=cluster_pb2.PointReady(point=pid, of=placed.id)
                    )
                )
            else:
                timer = threading.Timer(self.c.ready_delay, self.c._point_ready, args=(pid,))
                timer.daemon = True
                timer.start()
            answer = model.Point()
            answer.CopyFrom(point)
            return answer


class _DiskService(disk_pb2_grpc.DiskServicer):
    def __init__(self, control: Control):
        self.c = control

    def _made(self, disk: model.Disk) -> model.Disk:
        with self.c._lock:
            self.c._disks[disk.id] = disk
            self.c._emit(cluster_pb2.Event(disk_created=cluster_pb2.DiskCreated(disk=disk.id)))
            if disk.ready:
                self.c._emit(cluster_pb2.Event(disk_ready=cluster_pb2.DiskReady(disk=disk.id)))
            elif not disk.failed:
                timer = threading.Timer(self.c.ready_delay, self.c._disk_ready, args=(disk.id,))
                timer.daemon = True
                timer.start()
        answer = model.Disk()
        answer.CopyFrom(disk)
        return answer

    def Create(self, request: disk_pb2.CreateRequest, context) -> model.Disk:
        disk = model.Disk(
            id=_new("dsk_"),
            size=request.size,
            ready=True,
            name=request.described.name or "",
        )
        disk.made.GetCurrentTime()
        if request.described.HasField("labels"):
            disk.labels.update(request.described.labels.labels)
        disk.tags.extend(request.described.tags.tags)
        return self._made(disk)

    def FromImage(self, request: disk_pb2.FromImageRequest, context) -> model.Disk:
        with self.c._lock:
            failure = self.c._disk_failure
            self.c._disk_failure = None
        disk = model.Disk(
            id=_new("dsk_"),
            size=10 * 1024**3,
            ready=False if failure else not self.c.ready_delay,
            name=request.described.name or "",
        )
        if failure:
            disk.failed = failure
        disk.made.GetCurrentTime()
        disk.says.image = request.image
        return self._made(disk)

    def FromUrl(self, request: disk_pb2.FromUrlRequest, context) -> model.Disk:
        disk = model.Disk(
            id=_new("dsk_"),
            size=10 * 1024**3,
            ready=True,
            name=request.described.name or "",
        )
        disk.made.GetCurrentTime()
        return self._made(disk)

    def Copy(self, request: disk_pb2.CopyRequest, context) -> model.Disk:
        self.c._maybe_fail(context, "Disk.Copy")
        source = self.c._disk_or_fail(context, request.disk)
        with self.c._lock:
            frozen_by = self.c._frozen.get(source.id) or set()
            points = [self.c._points.get(pid) for pid in frozen_by]
            point = next((each for each in points if each is not None and not each.ready), None)
            if point is not None:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "the point is not ready",
                    model.NotReady(point=point.id),
                )
        disk = model.Disk(
            id=_new("dsk_"),
            size=source.size,
            ready=True,
            name=request.described.name or "",
        )
        disk.made.GetCurrentTime()
        return self._made(disk)

    def Grow(self, request: disk_pb2.GrowRequest, context) -> model.Disk:
        disk = self.c._disk_or_fail(context, request.disk)
        if request.size < disk.size:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "a disk only grows")
        with self.c._lock:
            disk.size = request.size
        answer = model.Disk()
        answer.CopyFrom(disk)
        return answer

    def Get(self, request: disk_pb2.GetRequest, context) -> model.Disk:
        self.c._maybe_fail(context, "Disk.Get")
        with self.c._lock:
            return _copy_message(self.c._disk_or_fail(context, request.disk))

    def List(self, request: disk_pb2.ListRequest, context) -> disk_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._disks.values())
        if request.HasField("frozen"):
            found = [d for d in found if d.frozen == request.frozen]
        answer = disk_pb2.ListAnswer()
        answer.disks.extend(found)
        return answer

    def Update(self, request: disk_pb2.UpdateRequest, context) -> model.Disk:
        disk = self.c._disk_or_fail(context, request.disk)
        if request.described.HasField("name"):
            disk.name = request.described.name
        answer = model.Disk()
        answer.CopyFrom(disk)
        return answer

    def Ready(self, request: disk_pb2.ReadyRequest, context) -> model.Disk:
        self.c._maybe_fail(context, "Disk.Ready")
        disk = self.c._disk_or_fail(context, request.disk)
        with self.c._changed:
            while not disk.ready and not disk.failed and context.is_active():
                self.c._changed.wait(0.2)
            answer = model.Disk()
            answer.CopyFrom(disk)
            return answer

    def Remove(self, request: disk_pb2.RemoveRequest, context) -> disk_pb2.RemoveAnswer:
        self.c._disk_or_fail(context, request.disk)
        with self.c._lock:
            holder = next(
                (machine for machine, disk in self.c._boot.items() if disk == request.disk),
                None,
            )
            if holder is not None:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "a machine has the disk as a block",
                    model.DiskInUse(disk=request.disk, machine=holder),
                )
            frozen_by = self.c._frozen.get(request.disk)
            if frozen_by:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "a point holds the disk",
                    model.DiskHeld(disk=request.disk, point=next(iter(frozen_by))),
                )
            del self.c._disks[request.disk]
            self.c._emit(
                cluster_pb2.Event(disk_removed=cluster_pb2.DiskRemoved(disk=request.disk))
            )
        return disk_pb2.RemoveAnswer(removed=request.disk)

    def Pin(self, request: disk_pb2.PinRequest, context) -> model.Disk:
        with self.c._lock:
            disk = self.c._disk_or_fail(context, request.disk)
            arch = disk.architecture if disk.HasField("architecture") else 0
            compatible = sorted(
                name
                for name, member in self.c._members.items()
                if member.node.WhichOneof("kind") == "worker"
                and (member.has.architecture if member.HasField("has") else 0) == arch
            )
            on = list(request.on) or compatible
            answer = _copy_message(disk)
            answer.ClearField("pinned")
            answer.pinned.on.extend(on)
            answer.pinned.workers = len(on)
            if set(on) != set(compatible):
                answer.pinned.to.extend(on)
            self.c._disks[disk.id] = _copy_message(answer)
            return answer

    def Unpin(self, request: disk_pb2.UnpinRequest, context) -> model.Disk:
        with self.c._lock:
            disk = self.c._disk_or_fail(context, request.disk)
            answer = _copy_message(disk)
            answer.ClearField("pinned")
            self.c._disks[disk.id] = _copy_message(answer)
            return answer


class _PointService(point_pb2_grpc.PointServicer):
    def __init__(self, control: Control):
        self.c = control

    def Get(self, request: point_pb2.GetRequest, context) -> model.Point:
        self.c._maybe_fail(context, "Point.Get")
        with self.c._lock:
            return _copy_message(self.c._point_or_fail(context, request.point))

    def List(self, request: point_pb2.ListRequest, context) -> point_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._points.values())
        if request.HasField("of"):
            found = [p for p in found if p.of == request.of]
        answer = point_pb2.ListAnswer()
        answer.points.extend(found)
        return answer

    def Update(self, request: point_pb2.UpdateRequest, context) -> model.Point:
        point = self.c._point_or_fail(context, request.point)
        if request.described.HasField("name"):
            point.name = request.described.name
        answer = model.Point()
        answer.CopyFrom(point)
        return answer

    def Ready(self, request: point_pb2.ReadyRequest, context) -> model.Point:
        self.c._maybe_fail(context, "Point.Ready")
        point = self.c._point_or_fail(context, request.point)
        with self.c._changed:
            while not point.ready and not point.failed and context.is_active():
                self.c._changed.wait(0.2)
            answer = model.Point()
            answer.CopyFrom(point)
            return answer

    def Remove(self, request: point_pb2.RemoveRequest, context) -> point_pb2.RemoveAnswer:
        point = self.c._point_or_fail(context, request.point)
        with self.c._lock:
            del self.c._points[request.point]
            self.c._point_files.pop(request.point, None)
            self.c._point_state.pop(request.point, None)
            in_use = set(self.c._boot.values())
            for blocks in self.c._blocks.values():
                in_use.update(blocks.values())
            removed_disks: list[str] = []
            for each in point.disks:
                disk = each.disk
                holders = self.c._frozen.get(disk)
                if holders is None:
                    continue
                holders.discard(request.point)
                if not holders:
                    del self.c._frozen[disk]
                    # Real virtax removes a point's frozen disks with the
                    # point; disks still attached to a machine survive.
                    if disk not in in_use:
                        self.c._disks.pop(disk, None)
                        removed_disks.append(disk)
                        continue
                    held = self.c._disks.get(disk)
                    if held is not None:
                        held.frozen = False
            self.c._emit(
                cluster_pb2.Event(point_removed=cluster_pb2.PointRemoved(point=request.point))
            )
            for disk in removed_disks:
                self.c._emit(cluster_pb2.Event(disk_removed=cluster_pb2.DiskRemoved(disk=disk)))
        return point_pb2.RemoveAnswer(removed=request.point)

    def Pin(self, request: point_pb2.PinRequest, context) -> model.Point:
        with self.c._lock:
            point = self.c._point_or_fail(context, request.point)
            arch = point.needs.architecture if point.HasField("needs") else 0
            compatible = sorted(
                name
                for name, member in self.c._members.items()
                if member.node.WhichOneof("kind") == "worker"
                and (member.has.architecture if member.HasField("has") else 0) == arch
            )
            on = list(request.on) or compatible
            answer = _copy_message(point)
            answer.ClearField("pinned")
            answer.pinned.on.extend(on)
            answer.pinned.workers = len(on)
            if set(on) != set(compatible):
                answer.pinned.to.extend(on)
            self.c._points[point.id] = _copy_message(answer)
            return answer

    def Unpin(self, request: point_pb2.UnpinRequest, context) -> model.Point:
        with self.c._lock:
            point = self.c._point_or_fail(context, request.point)
            answer = _copy_message(point)
            answer.ClearField("pinned")
            self.c._points[point.id] = _copy_message(answer)
            return answer


class _NetworkService(network_pb2_grpc.NetworkServicer):
    def __init__(self, control: Control):
        self.c = control

    def Create(self, request: network_pb2.CreateRequest, context) -> model.Network:
        self.c._maybe_fail(context, "Network.Create")
        network = model.Network(
            id=_new("net_"),
            name=request.described.name or f"network-{len(self.c._networks) + 1}",
        )
        network.made.GetCurrentTime()
        if request.HasField("range"):
            network.range = request.range
        with self.c._lock:
            self.c._networks[network.id] = network
            self.c._emit(
                cluster_pb2.Event(
                    network_created=cluster_pb2.NetworkCreated(network=network.id)
                )
            )
        answer = model.Network()
        answer.CopyFrom(network)
        return answer

    def Get(self, request: network_pb2.GetRequest, context) -> model.Network:
        with self.c._lock:
            network = self.c._networks.get(request.network)
        if network is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such network",
                model.NoSuchNetwork(network=request.network),
            )
        answer = model.Network()
        answer.CopyFrom(network)
        return answer

    def List(self, request: network_pb2.ListRequest, context) -> network_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._networks.values())
        answer = network_pb2.ListAnswer()
        answer.networks.extend(found)
        return answer

    def Update(self, request: network_pb2.UpdateRequest, context) -> model.Network:
        with self.c._lock:
            network = self.c._networks.get(request.network)
            if network is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such network",
                    model.NoSuchNetwork(network=request.network),
                )
            assert network is not None
            if request.described.HasField("name"):
                network.name = request.described.name
            answer = model.Network()
            answer.CopyFrom(network)
            return answer

    def Remove(self, request: network_pb2.RemoveRequest, context) -> network_pb2.RemoveAnswer:
        with self.c._lock:
            holder = next(
                (
                    machine
                    for machine, nets in self.c._machine_nets.items()
                    if request.network in nets.values()
                ),
                None,
            )
            if holder is not None:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "a machine has a net on the network",
                    model.NetworkInUse(network=request.network),
                )
            if request.network not in self.c._networks:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such network",
                    model.NoSuchNetwork(network=request.network),
                )
            del self.c._networks[request.network]
            self.c._emit(
                cluster_pb2.Event(
                    network_removed=cluster_pb2.NetworkRemoved(network=request.network)
                )
            )
        return network_pb2.RemoveAnswer(removed=request.network)


class _RangeService(range_pb2_grpc.RangeServicer):
    def __init__(self, control: Control):
        self.c = control

    def List(self, request: range_pb2.ListRequest, context) -> range_pb2.ListAnswer:
        answer = range_pb2.ListAnswer()
        answer.ranges.extend(self.c._ranges)
        return answer

    def Get(self, request: range_pb2.GetRequest, context) -> ingress_model.Range:
        for span in self.c._ranges:
            if span.name == request.range:
                return span
        _fail(
            context,
            grpc.StatusCode.NOT_FOUND,
            "no such range",
            ingress_model.NoSuchRange(range=request.range),
        )
        raise AssertionError("unreachable")


class _PortService(port_pb2_grpc.PortServicer):
    def __init__(self, control: Control):
        self.c = control

    def Allocate(self, request: port_pb2.AllocateRequest, context) -> ingress_model.PublicPort:
        self.c._maybe_fail(context, "Port.Allocate")
        span = next((r for r in self.c._ranges if r.name == request.range), None)
        if span is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such range",
                ingress_model.NoSuchRange(range=request.range),
            )
        if request.HasField("to"):
            with self.c._lock:
                known = request.to.machine in self.c._machines
                nets = dict(self.c._machine_nets.get(request.to.machine, {}))
            if not known:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such machine",
                    machine_model.NoSuchMachine(machine=request.to.machine),
                )
            if request.to.net not in nets:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "the machine has no such net",
                    machine_model.NoTap(net=request.to.net),
                )
        address = request.address or span.blocks[0].split("/")[0]
        if request.address:
            try:
                in_range = any(
                    ipaddress.ip_address(request.address)
                    in ipaddress.ip_network(block, strict=False)
                    for block in span.blocks
                )
            except ValueError:
                in_range = False
            if not in_range:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "the address is not of this range",
                    ingress_model.NotInRange(address=request.address),
                )
        if span.use != ingress_model.RangeUse.RANGE_USE_PORTS:
            _fail(
                context,
                grpc.StatusCode.FAILED_PRECONDITION,
                "the range does not give out ports",
                ingress_model.NotForPorts(range=request.range),
            )
        with self.c._lock:
            taken = {p.port for p in self.c._ports.values() if p.address == address}
            allowed = (
                [
                    each
                    for given in span.only
                    for each in range(getattr(given, "from"), given.to + 1)
                    if 1 <= each <= 65535
                ]
                if span.only
                else list(range(1, 65536))
            )
            free = [each for each in allowed if each not in taken]
            if not free:
                _fail(
                    context,
                    grpc.StatusCode.RESOURCE_EXHAUSTED,
                    "no free port",
                    ingress_model.NoFreePort(address=address),
                )
            asked = request.port if request.HasField("port") else None
            if asked is not None and asked.WhichOneof("port_or_range") == "port":
                port = asked.port
                if port not in allowed:
                    _fail(
                        context,
                        grpc.StatusCode.FAILED_PRECONDITION,
                        "the range never gives out this port",
                        ingress_model.NotInRange(address=address),
                    )
                if port in taken:
                    _fail(
                        context,
                        grpc.StatusCode.RESOURCE_EXHAUSTED,
                        "that port is taken",
                        ingress_model.PortTaken(port=port, address=address),
                    )
            elif asked is not None:
                low, high = getattr(asked.ports, "from"), asked.ports.to
                inside = [each for each in free if low <= each <= high]
                if not inside:
                    _fail(
                        context,
                        grpc.StatusCode.RESOURCE_EXHAUSTED,
                        "no free port in that span",
                        ingress_model.NoFreePort(address=address),
                    )
                port = inside[0]
            else:
                later = [each for each in free if each >= self.c._next_port]
                port = later[0] if later else free[0]
            self.c._next_port = port + 1
            made = ingress_model.PublicPort(
                id=_new("prt_"),
                range=request.range,
                address=address,
                port=port,
                protocol=request.protocol,
                name=request.described.name or "",
            )
            if request.HasField("to"):
                made.to.CopyFrom(request.to)
            getattr(made, "from").extend(getattr(request, "from").blocks)
            made.made.GetCurrentTime()
            self.c._ports[made.id] = made
            answer = ingress_model.PublicPort()
            answer.CopyFrom(made)
            return answer

    def Get(self, request: port_pb2.GetRequest, context) -> ingress_model.PublicPort:
        with self.c._lock:
            port = self.c._ports.get(request.port)
        if port is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such port",
                ingress_model.NoSuchPort(port=request.port),
            )
        assert port is not None
        answer = ingress_model.PublicPort()
        answer.CopyFrom(port)
        return answer

    def List(self, request: port_pb2.ListRequest, context) -> port_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._ports.values())
        if request.HasField("machine"):
            found = [p for p in found if p.HasField("to") and p.to.machine == request.machine]
        if request.HasField("range"):
            found = [p for p in found if p.range == request.range]
        if request.matching.HasField("name"):
            found = [p for p in found if p.name == request.matching.name]
        answer = port_pb2.ListAnswer()
        answer.ports.extend(found)
        return answer

    def Update(self, request: port_pb2.UpdateRequest, context) -> ingress_model.PublicPort:
        with self.c._lock:
            port = self.c._ports.get(request.port)
            if port is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such port",
                    ingress_model.NoSuchPort(port=request.port),
                )
            assert port is not None
            if request.described.HasField("name"):
                port.name = request.described.name
            answer = ingress_model.PublicPort()
            answer.CopyFrom(port)
            return answer

    def Point(self, request: port_pb2.PointRequest, context) -> ingress_model.PublicPort:
        with self.c._lock:
            port = self.c._ports.get(request.port)
            if port is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such port",
                    ingress_model.NoSuchPort(port=request.port),
                )
            assert port is not None
            port.ClearField("to")
            if request.HasField("to"):
                port.to.CopyFrom(request.to)
            answer = ingress_model.PublicPort()
            answer.CopyFrom(port)
            return answer

    def Allow(self, request: port_pb2.AllowRequest, context) -> ingress_model.PublicPort:
        with self.c._lock:
            port = self.c._ports.get(request.port)
            if port is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such port",
                    ingress_model.NoSuchPort(port=request.port),
                )
            assert port is not None
            getattr(port, "from")[:] = list(getattr(request, "from").blocks)
            answer = ingress_model.PublicPort()
            answer.CopyFrom(port)
            return answer

    def Release(self, request: port_pb2.ReleaseRequest, context) -> port_pb2.ReleaseAnswer:
        with self.c._lock:
            if request.port not in self.c._ports:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such port",
                    ingress_model.NoSuchPort(port=request.port),
                )
            del self.c._ports[request.port]
        return port_pb2.ReleaseAnswer(released=request.port)


class _ClusterService(cluster_pb2_grpc.ClusterServicer):
    def __init__(self, control: Control):
        self.c = control

    def Version(self, request: cluster_pb2.VersionRequest, context) -> cluster_pb2.VersionAnswer:
        self.c._maybe_fail(context, "Cluster.Version")
        with self.c._lock:
            return _copy_message(self.c._version)

    def _member(self, context, node: str) -> cluster_model.Member:
        found = self.c._members.get(node)
        if found is None:
            context.abort(grpc.StatusCode.NOT_FOUND, "no such node")
        assert found is not None
        return found

    def _same(self, member: cluster_model.Member) -> cluster_model.Member:
        answer = cluster_model.Member()
        answer.CopyFrom(member)
        return answer

    def _control(self) -> cluster_model.Control:
        return cluster_model.Control(name="ctl-0", at="10.255.255.251")

    def Nodes(self, request: cluster_pb2.NodesRequest, context) -> cluster_pb2.NodesAnswer:
        self.c._maybe_fail(context, "Cluster.Nodes")
        with self.c._lock:
            return cluster_pb2.NodesAnswer(
                members=list(self.c._members.values()),
                controls=[self._control()],
                leader="ctl-0",
            )

    def Node(self, request: cluster_pb2.NodeRequest, context) -> cluster_pb2.NodeAnswer:
        with self.c._lock:
            member = self.c._members.get(request.node)
        if member is not None:
            return cluster_pb2.NodeAnswer(member=self._same(member))
        if request.node == "ctl-0":
            return cluster_pb2.NodeAnswer(control=self._control())
        context.abort(grpc.StatusCode.NOT_FOUND, "no such node")
        raise AssertionError("unreachable")

    def Join(self, request: cluster_pb2.JoinRequest, context) -> cluster_model.Member:
        worker = request.node.worker
        ingress = request.node.ingress
        name = worker.name or ingress.name
        if not name:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "a node has a name")
        made = cluster_model.Member(
            node=request.node,
            membership=cluster_model.Membership.MEMBERSHIP_SERVING,
            health=cluster_model.Health.HEALTH_ALIVE,
            build="virtax-fake",
        )
        with self.c._lock:
            self.c._members[name] = made
        return self._same(made)

    def Drain(self, request: cluster_pb2.DrainRequest, context) -> cluster_model.Member:
        member = self._member(context, request.node)
        with self.c._lock:
            member.membership = cluster_model.Membership.MEMBERSHIP_DRAINED
        return self._same(member)

    def Undrain(self, request: cluster_pb2.UndrainRequest, context) -> cluster_model.Member:
        member = self._member(context, request.node)
        with self.c._lock:
            member.membership = cluster_model.Membership.MEMBERSHIP_SERVING
        return self._same(member)

    def Exclude(self, request: cluster_pb2.ExcludeRequest, context) -> cluster_model.Member:
        member = self._member(context, request.node)
        with self.c._lock:
            member.placement = cluster_model.Placement.PLACEMENT_EXCLUDED
        return self._same(member)

    def Include(self, request: cluster_pb2.IncludeRequest, context) -> cluster_model.Member:
        member = self._member(context, request.node)
        with self.c._lock:
            member.placement = cluster_model.Placement.PLACEMENT_INCLUDED
        return self._same(member)

    def Leave(self, request: cluster_pb2.LeaveRequest, context) -> cluster_pb2.LeaveAnswer:
        self._member(context, request.node)
        with self.c._lock:
            del self.c._members[request.node]
        return cluster_pb2.LeaveAnswer(left=request.node)

    def Leadership(
        self, request: cluster_pb2.LeadershipRequest, context
    ) -> Iterator[cluster_pb2.LeadershipAnswer]:
        context.send_initial_metadata(())
        yield cluster_pb2.LeadershipAnswer(
            leader=cluster_model.Control(name="ctl-0", at=self.c.leader_at or "10.255.255.251")
        )
        while context.is_active():
            context.time_remaining()  # type: ignore[attr-defined]
            import time

            time.sleep(0.2)

    def Events(
        self, request: cluster_pb2.EventsRequest, context
    ) -> Iterator[cluster_pb2.Event]:
        c = self.c
        c.event_streams += 1
        # A real server sends its headers when the stream starts, before any
        # event; a waiter can then know the stream's cursor is fixed.
        context.send_initial_metadata(())
        after = request.after if request.HasField("after") else c._at
        with c._changed:
            cut = c._cut_after
            c._cut_after = None
            abort = c._abort_after
            c._abort_after = None
        sent = 0
        while context.is_active():
            with c._changed:
                batch = [
                    event
                    for event in c._events
                    if event.at > after
                    and (
                        not request.HasField("machine")
                        or request.machine == _machine_of(event)
                    )
                ]
                if batch:
                    after = batch[-1].at
                elif not request.follow:
                    return
                else:
                    c._changed.wait(0.5)
                    continue
            # The lock is released before a caller may read slowly.
            for event in batch:
                if cut is not None and sent >= cut:
                    return
                if abort is not None and sent >= abort:
                    context.abort(
                        grpc.StatusCode.UNAVAILABLE, "the control node restarted"
                    )
                sent += 1
                yield event

    def Totals(self, request: cluster_pb2.TotalsRequest, context) -> cluster_pb2.Totals:
        with self.c._lock:
            machines = list(self.c._machines.values())
            workers = sum(
                1 for entry in self.c._members.values() if entry.node.HasField("worker")
            )
            cpus = sum(placed.shape.cpus for placed in machines)
            memory = sum(placed.shape.memory for placed in machines)
            pool = sum(disk.size for disk in self.c._disks.values())
            reserve = len(self.c._points) * (1024**3 // 10)
        return cluster_pb2.Totals(
            workers=workers,
            machines=len(machines),
            cpus=cpus,
            memory=memory,
            memory_used=memory // 2,
            pool=max(pool, 1024**3),
            pool_used=pool + reserve,
        )

    def Pool(self, request: cluster_pb2.PoolRequest, context) -> cluster_pb2.PoolAnswer:
        with self.c._lock:
            volumes = [
                cluster_pb2.PoolVolumeSeen(
                    volume=disk.id,
                    size=disk.size,
                    used=0,
                    handed=1 if disk.frozen else 0,
                    by=[{"node": "worker-1", "handed": 1 if disk.frozen else 0, "used": 0}],
                )
                for disk in self.c._disks.values()
            ]
            reserve = len(self.c._points) * (1024**3 // 10)
        return cluster_pb2.PoolAnswer(volumes=volumes, reserve=reserve)


class _GuestServiceService(guest_service_pb2_grpc.GuestServiceServicer):
    def __init__(self, control: Control):
        self.c = control

    def Get(self, request: guest_service_pb2.GetRequest, context) -> services_model.GuestService:
        found = self.c._guest_services.get(request.service)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                f"no such guest service: {request.service}",
                services_model.NoSuchGuestService(service=request.service),
            )
        answer = services_model.GuestService()
        answer.CopyFrom(found)
        return answer

    def List(
        self, request: guest_service_pb2.ListRequest, context
    ) -> guest_service_pb2.ListAnswer:
        return guest_service_pb2.ListAnswer(
            guest_services=list(self.c._guest_services.values())
        )


class _HostServiceService(host_service_pb2_grpc.HostServiceServicer):
    def __init__(self, control: Control):
        self.c = control

    def Get(self, request: host_service_pb2.GetRequest, context) -> services_model.HostService:
        found = self.c._host_services.get(request.service)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                f"no such host service: {request.service}",
                services_model.NoSuchHostService(service=request.service),
            )
        answer = services_model.HostService()
        answer.CopyFrom(found)
        return answer

    def List(
        self, request: host_service_pb2.ListRequest, context
    ) -> host_service_pb2.ListAnswer:
        return host_service_pb2.ListAnswer(
            host_services=list(self.c._host_services.values())
        )


class _InsideService(inside_pb2_grpc.InsideServicer):
    def __init__(self, control: Control):
        self.c = control

    def Exec(
        self, request_iterator: Iterator[inside_pb2.ExecRequest], context
    ) -> Iterator[inside_pb2.Written]:
        first = next(request_iterator)
        start = first.start
        machine = self.c._inside_machine(context, start.machine)
        context.send_initial_metadata(())
        command = list(start.exec.command)
        limit = start.exec.timeout if start.exec.HasField("timeout") else None
        deadline = time.monotonic() + limit if limit else None
        # Feed stdin on a thread, so the handler can emit output before the
        # client closes its request half. This models interactive and
        # cancellable bidi streams rather than waiting for all input first.
        stdin: queue.Queue[object] = queue.Queue()

        def feed() -> None:
            try:
                for request in request_iterator:
                    if request.WhichOneof("request") != "typed":
                        continue
                    kind = request.typed.WhichOneof("typed")
                    if kind == "bytes":
                        stdin.put(request.typed.bytes)
                    elif kind == "end":
                        stdin.put(None)
                        return
                    elif kind == "signal":
                        stdin.put(f"SIGNAL:{inside_pb2.Signal.Name(request.typed.signal)}")
                    elif kind == "resize":
                        stdin.put(
                            f"RESIZE:{request.typed.resize.columns}x{request.typed.resize.rows}"
                        )
            except grpc.RpcError:
                # The client cancelled the stream: close the input.
                pass
            finally:
                stdin.put(None)

        threading.Thread(target=feed, daemon=True).start()

        def chunks() -> Iterator[bytes]:
            while True:
                item = stdin.get()
                if item is None or isinstance(item, str):
                    return
                assert isinstance(item, bytes)
                yield item

        stream_handler = self.c._stream_handler
        if stream_handler is not None:
            done = object()
            out: queue.Queue[object] = queue.Queue()

            def produce() -> None:
                try:
                    for answer in stream_handler(command, chunks(), machine):
                        out.put(answer)
                    out.put(done)
                except BaseException as error:
                    out.put(error)

            threading.Thread(target=produce, daemon=True).start()
            try:
                while context.is_active():
                    remaining = deadline - time.monotonic() if deadline is not None else None
                    if remaining is not None and remaining <= 0:
                        context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
                    try:
                        item = out.get(timeout=min(0.2, remaining) if remaining is not None else 0.2)
                    except queue.Empty:
                        continue
                    if deadline is not None and time.monotonic() >= deadline:
                        context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
                    if item is done:
                        return
                    if isinstance(item, BaseException):
                        context.abort(grpc.StatusCode.UNKNOWN, f"exec handler failed: {item!r}")
                    if isinstance(item, dict):
                        yield from self._written(item, start.machine)
                stdin.put(None)
                return
            finally:
                stdin.put(None)

        typed_in = bytearray()
        while context.is_active():
            remaining = deadline - time.monotonic() if deadline is not None else None
            if remaining is not None and remaining <= 0:
                context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
            try:
                item = stdin.get(timeout=min(0.2, remaining) if remaining is not None else 0.2)
            except queue.Empty:
                continue
            if item is None or isinstance(item, str):
                break
            assert isinstance(item, bytes)
            typed_in += item
        if not context.is_active():
            return
        if deadline is not None and time.monotonic() >= deadline:
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
        kept_as = getattr(start.exec, "as")
        if start.exec.keep and kept_as:
            self.c._kept.setdefault(start.machine, {})[kept_as] = command
        handler = self.c._exec_handler
        if handler is not None:
            answer: dict = {}
            failures: list[BaseException] = []
            completed = False

            def compute() -> None:
                nonlocal completed
                try:
                    answer.update(handler(command, bytes(typed_in), machine) or {})
                    completed = True
                except BaseException as error:
                    failures.append(error)

            worker = threading.Thread(target=compute, daemon=True)
            worker.start()
            while worker.is_alive() and context.is_active():
                remaining = deadline - time.monotonic() if deadline is not None else None
                if remaining is not None and remaining <= 0:
                    context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
                worker.join(min(0.2, remaining) if remaining is not None else 0.2)
            if not context.is_active():
                return
            if failures or not completed:
                # Match untimed handler failures: fail the RPC, never synthesize
                # an empty successful command result after a worker crashed.
                context.abort(
                    grpc.StatusCode.UNKNOWN,
                    f"exec handler failed: {failures[0]!r}" if failures else "exec worker did not complete",
                )
            output = answer.get("output", b"")
            errors = answer.get("errors", b"")
            code = answer.get("code", 0)
            signal = answer.get("signal")
        else:
            output, errors, code = self.c._default_exec(command, bytes(typed_in), machine)
            signal = None
        if deadline is not None and time.monotonic() >= deadline:
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "the command ran too long")
        written = self._written(
            {"output": output, "errors": errors, "code": code, "signal": signal},
            start.machine,
        )
        yield from written

    def _written(
        self, answer: dict[str, Any], machine_id: str
    ) -> list[inside_pb2.Written]:
        output, errors = answer.get("output", b""), answer.get("errors", b"")
        code, signal = answer.get("code"), answer.get("signal")
        if isinstance(output, str):
            output = output.encode()
        if isinstance(errors, str):
            errors = errors.encode()
        for stream, text in (("STREAM_OUTPUT", output), ("STREAM_ERRORS", errors)):
            for line in (text or b"").decode("utf-8", "replace").splitlines():
                self.c._logs.setdefault(machine_id, []).append((stream, line))
        result: list[inside_pb2.Written] = []
        if output:
            result.append(inside_pb2.Written(output=output))
        if errors:
            result.append(inside_pb2.Written(errors=errors))
        if signal:
            result.append(inside_pb2.Written(exited=inside_pb2.Exited(signal=signal)))
        elif code is not None:
            result.append(inside_pb2.Written(exited=inside_pb2.Exited(code=code)))
        return result

    def Logs(self, request: inside_pb2.LogsRequest, context) -> Iterator[inside_pb2.Line]:
        context.send_initial_metadata(())
        self.c._inside_machine(context, request.machine)
        with self.c._changed:
            everything = list(self.c._logs.get(request.machine, []))
        seen = len(everything)
        shown = everything[-request.tail :] if request.tail else everything
        for stream, line in shown:
            yield inside_pb2.Line(stream=stream, line=line)
        while request.follow and context.is_active():
            with self.c._changed:
                self.c._changed.wait(0.2)
                fresh = self.c._logs.get(request.machine, [])[seen:]
                seen += len(fresh)
            # The lock is released before a caller may read slowly.
            for stream, line in fresh:
                yield inside_pb2.Line(stream=stream, line=line)

    def Join(
        self, request_iterator: Iterator[inside_pb2.JoinRequest], context
    ) -> Iterator[inside_pb2.Written]:
        first = next(request_iterator)
        start = first.start
        self.c._inside_machine(context, start.machine)
        context.send_initial_metadata(())
        command = self.c._kept.get(start.machine, {}).get(start.exec)
        if command is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such exec",
                inside_pb2.NoSuchExec(exec=start.exec),
            )
        for _request in request_iterator:
            pass
        yield inside_pb2.Written(output=f"joined {start.exec}: {' '.join(command or [])}\n".encode())
        yield inside_pb2.Written(exited=inside_pb2.Exited(code=0))

    def Environment(self, request: inside_pb2.EnvironmentRequest, context) -> cluster_model.Placed:
        placed = self.c._inside_machine(context, request.machine)
        with self.c._lock:
            placed.inside.environment.CopyFrom(request.environment)
            answer = cluster_model.Placed()
            answer.CopyFrom(placed)
            return answer

    def Services(self, request: inside_pb2.ServicesRequest, context) -> cluster_model.Placed:
        with self.c._lock:
            placed = self.c._inside_machine(context, request.machine)
            self.c._guest_configure(context, request.machine, request.services, 1)
            attached = {use.service for use in request.services}
            for use in placed.inside.services:
                if use.service not in attached:
                    self.c._guest_runtimes.pop((placed.id, use.service), None)
            del placed.inside.services[:]
            placed.inside.services.extend(request.services)
            answer = cluster_model.Placed()
            answer.CopyFrom(placed)
        return answer

    def Call(
        self, request_iterator: Iterator[inside_pb2.CallRequest], context
    ) -> Iterator[inside_pb2.Chunk]:
        payload = bytearray()
        start = None
        context.send_initial_metadata(())
        for request in request_iterator:
            kind = request.WhichOneof("request")
            if start is None and kind == "start":
                start = request.start
            elif start is not None and kind == "chunk":
                payload += request.chunk.bytes
            else:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, "expected one start then chunks")
        if start is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "missing call start")
        else:
            with self.c._lock:
                placed = self.c._inside_machine(context, start.machine)
                # The built-in echo stream fixture is available without attachment.
                attached = any(use.service == start.service for use in placed.inside.services)
                if not attached and start.service != "echo":
                    _fail(
                        context, grpc.StatusCode.NOT_FOUND, "no such service",
                        inside_pb2.NoSuchService(service=start.service),
                    )
                runtime = self.c._guest_runtime(start.machine, start.service) if attached else None
            if runtime is not None:
                try:
                    answer = runtime.call(start.method, bytes(payload))
                except KeyError:
                    context.abort(
                        grpc.StatusCode.NOT_FOUND,
                        f"the guest service {start.service} has no method {start.method}",
                    )
                except ValueError as error:
                    context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
                yield inside_pb2.Chunk(bytes=answer)
                return
        yield inside_pb2.Chunk(bytes=bytes(payload))

    def Tunnel(
        self, request_iterator: Iterator[inside_pb2.TunnelRequest], context
    ) -> Iterator[inside_pb2.Chunk]:
        context.send_initial_metadata(())
        payload = bytearray()
        for request in request_iterator:
            if request.WhichOneof("request") == "chunk":
                payload += request.chunk.bytes
        yield inside_pb2.Chunk(bytes=bytes(payload))

class _FsService(fs_pb2_grpc.FsServicer):
    def __init__(self, control: Control):
        self.c = control

    def _entry(self, path: bytes, data: bytes, mode: int = 0o644) -> fs_pb2.Entry:
        entry = fs_pb2.Entry(
            name=path.rsplit(b"/", 1)[-1],
            path=path,
            type=fs_pb2.EntryType.ENTRY_TYPE_FILE,
            size=len(data),
            mode=mode,
        )
        entry.modified.GetCurrentTime()
        return entry

    def Write(
        self, request_iterator: Iterator[fs_pb2.WriteRequest], context
    ) -> fs_pb2.Entry:
        first = next(request_iterator)
        start = first.start
        self.c._inside_machine(context, start.machine)
        data = bytearray()
        for request in request_iterator:
            if request.WhichOneof("request") == "chunk":
                data += request.chunk.bytes
        with self.c._lock:
            if start.HasField("size") and len(data) != start.size:
                _fail(
                    context,
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "the size does not match the bytes",
                    fs_pb2.SizeMismatch(said=start.size, arrived=len(data)),
                )
            self.c._files.setdefault(start.machine, {})[start.path] = bytes(data)
            self.c._modes.setdefault(start.machine, {})[start.path] = start.mode or 0o644
            uploaded = self.c._agent_paths.setdefault(start.machine, {})
            path_str = start.path.decode("utf-8", "replace")
            if b"virtax_flow_state_agent" in data:
                uploaded[path_str] = bytes(data)
            else:
                uploaded.pop(path_str, None)
        return self._entry(start.path, bytes(data), start.mode or 0o644)

    def Read(self, request: fs_pb2.ReadRequest, context) -> Iterator[fs_pb2.Read]:
        context.send_initial_metadata(())
        self.c._inside_machine(context, request.machine)
        with self.c._lock:
            data = self.c._files.get(request.machine, {}).get(request.path)
        if data is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such file",
                fs_pb2.NotFound(path=request.path),
            )
        assert data is not None
        offset = request.offset or 0
        length = request.length or (len(data) - offset)
        piece = data[offset : offset + length]
        mode = self.c._modes.get(request.machine, {}).get(request.path, 0o644)
        yield fs_pb2.Read(entry=self._entry(request.path, data, mode))
        for at in range(0, len(piece), 64 * 1024):
            yield fs_pb2.Read(bytes=piece[at : at + 64 * 1024])
        yield fs_pb2.Read(end=fs_pb2.End(sent=len(piece)))

    def Stat(self, request: fs_pb2.StatRequest, context) -> fs_pb2.Entry:
        self.c._inside_machine(context, request.machine)
        with self.c._lock:
            data = self.c._files.get(request.machine, {}).get(request.path)
            is_dir = request.path in self.c._dirs.get(request.machine, set())
        if data is None and not is_dir:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such file",
                fs_pb2.NotFound(path=request.path),
            )
        if is_dir:
            return fs_pb2.Entry(
                name=request.path.rsplit(b"/", 1)[-1] or b"/",
                path=request.path,
                type=fs_pb2.EntryType.ENTRY_TYPE_DIRECTORY,
                mode=0o755,
            )
        mode = self.c._modes.get(request.machine, {}).get(request.path, 0o644)
        return self._entry(request.path, data or b"", mode)

    def List(self, request: fs_pb2.ListRequest, context) -> Iterator[fs_pb2.Entry]:
        context.send_initial_metadata(())
        self.c._inside_machine(context, request.machine)
        prefix = request.path.rstrip(b"/") + b"/"
        with self.c._lock:
            files = dict(self.c._files.get(request.machine, {}))
        for path, data in files.items():
            if path.startswith(prefix) and b"/" not in path[len(prefix) :]:
                yield self._entry(path, data)

    def Mkdir(self, request: fs_pb2.MkdirRequest, context) -> fs_pb2.Entry:
        self.c._inside_machine(context, request.machine)
        with self.c._lock:
            self.c._dirs.setdefault(request.machine, {b"/"}).add(request.path)
        return fs_pb2.Entry(
            name=request.path.rsplit(b"/", 1)[-1],
            path=request.path,
            type=fs_pb2.EntryType.ENTRY_TYPE_DIRECTORY,
            mode=request.mode or 0o755,
        )

    def Remove(self, request: fs_pb2.RemoveRequest, context) -> fs_pb2.RemoveAnswer:
        self.c._inside_machine(context, request.machine)
        with self.c._lock:
            files = self.c._files.get(request.machine, {})
            directories = self.c._dirs.get(request.machine, set())
            if request.path in directories:
                prefix = request.path.rstrip(b"/") + b"/"
                under = [each for each in files if each.startswith(prefix)]
                if under and not request.recursive:
                    _fail(
                        context,
                        grpc.StatusCode.FAILED_PRECONDITION,
                        "the directory is not empty",
                        fs_pb2.NotEmpty(path=request.path),
                    )
                for each in under:
                    del files[each]
                directories.discard(request.path)
                return fs_pb2.RemoveAnswer(removed=request.path)
            removed = files.pop(request.path, None)
            if removed is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such file",
                    fs_pb2.NotFound(path=request.path),
                )
        return fs_pb2.RemoveAnswer(removed=request.path)

    def Rename(self, request: fs_pb2.RenameRequest, context) -> fs_pb2.Entry:
        self.c._inside_machine(context, request.machine)
        with self.c._lock:
            files = self.c._files.get(request.machine, {})
            source = getattr(request, "from")
            data = files.get(source)
            if data is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such file",
                    fs_pb2.NotFound(path=source),
                )
            if request.to in files and not request.overwrite:
                _fail(
                    context,
                    grpc.StatusCode.FAILED_PRECONDITION,
                    "the destination exists",
                    fs_pb2.Exists(path=request.to),
                )
            del files[source]
            files[request.to] = data
        return self._entry(request.to, data)

    def Realpath(self, request: fs_pb2.RealpathRequest, context) -> fs_pb2.RealpathAnswer:
        return fs_pb2.RealpathAnswer(path=request.path)


@contextmanager
def control(
    exec_handler: ExecHandler | None = None,
    *,
    stream_handler: StreamHandler | None = None,
    address: str = "127.0.0.1",
    port: int = 0,
) -> Iterator[Control]:
    """Run a fake control plane for the ``with`` block."""
    cluster = Control(
        address=address, port=port, exec_handler=exec_handler,
        stream_handler=stream_handler,
    )
    try:
        yield cluster
    finally:
        cluster.close()


class _HostService(host_pb2_grpc.HostServicer):
    """Hosts: a domain with TLS, routed to a machine. In memory."""

    def __init__(self, control: Control):
        self.c = control

    def _get(self, context, host: str) -> ingress_model.Host:
        found = self.c._hosts.get(host)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such host",
                ingress_model.NoSuchHost(host=host),
            )
        return found

    def Create(self, request: host_pb2.CreateRequest, context) -> ingress_model.Host:
        if request.HasField("to") and request.to.machine:
            with self.c._lock:
                known = request.to.machine in self.c._machines
            if not known:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such machine",
                    machine_model.NoSuchMachine(machine=request.to.machine),
                )
        made = ingress_model.Host(
            id=_new("hst_"),
            hostname=request.hostname,
            mode=request.mode,
            ready=True,
            name=request.described.name or request.hostname,
            resolves=True,
        )
        made.to.CopyFrom(request.to)
        if request.HasField("proxy_protocol"):
            made.proxy_protocol = request.proxy_protocol
        if request.HasField("wakes"):
            made.wakes = request.wakes
        getattr(made, "from").extend(getattr(request, "from").blocks)
        if request.HasField("wakes"):
            made.wakes = request.wakes
        made.cluster.zone = "example.com"
        made.made.GetCurrentTime()
        with self.c._lock:
            self.c._hosts[made.id] = made
        answer = ingress_model.Host()
        answer.CopyFrom(made)
        return answer

    def Get(self, request: host_pb2.GetRequest, context) -> ingress_model.Host:
        found = self._get(context, request.host)
        answer = ingress_model.Host()
        answer.CopyFrom(found)
        return answer

    def List(self, request: host_pb2.ListRequest, context) -> host_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._hosts.values())
        if request.HasField("machine"):
            found = [h for h in found if h.to.machine == request.machine]
        if request.HasField("certificate"):
            found = [h for h in found if h.certificate == request.certificate]
        if request.matching.HasField("name"):
            found = [h for h in found if h.name == request.matching.name]
        answer = host_pb2.ListAnswer()
        answer.hosts.extend(found)
        return answer

    def Update(self, request: host_pb2.UpdateRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        if request.described.HasField("name"):
            host.name = request.described.name
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def Point(self, request: host_pb2.PointRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        if request.to.machine:
            self.c._machine_named(context, request.to.machine)
        host.to.CopyFrom(request.to)
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def Allow(self, request: host_pb2.AllowRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        getattr(host, "from")[:] = list(getattr(request, "from").blocks)
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def Certify(self, request: host_pb2.CertifyRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        choice = request.certificate.WhichOneof("choice")
        if choice == "issuer" and request.certificate.issuer not in ISSUERS:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such issuer",
                ingress_model.NoSuchIssuer(issuer=request.certificate.issuer),
            )
        if choice == "certificate" and request.certificate.certificate not in self.c._certificates:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such certificate",
                ingress_model.NoSuchCertificate(certificate=request.certificate.certificate),
            )
        host.certificate = (
            request.certificate.certificate if choice == "certificate" else "crt_demo"
        )
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def ProxyProtocol(self, request: host_pb2.ProxyProtocolRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        host.proxy_protocol = request.on
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def Ready(self, request: host_pb2.ReadyRequest, context) -> ingress_model.Host:
        host = self._get(context, request.host)
        answer = ingress_model.Host()
        answer.CopyFrom(host)
        return answer

    def Remove(self, request: host_pb2.RemoveRequest, context) -> host_pb2.RemoveAnswer:
        self._get(context, request.host)
        with self.c._lock:
            del self.c._hosts[request.host]
        return host_pb2.RemoveAnswer(removed=request.host)


class _SecretService(secret_pb2_grpc.SecretServicer):
    """Secret stores. Values go in and never come back out, as on a cluster."""

    def __init__(self, control: Control):
        self.c = control

    def _store(self, context, store: str) -> model.SecretStore:
        found = self.c._stores.get(store)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such secret store",
                model.NoSuchStore(store=store),
            )
        return found

    def _users(self, store: str, name: str | None = None) -> list[str]:
        """Who refers to a secret (or any secret of a store), by id."""
        users: list[str] = []

        def same(given) -> bool:
            return given.store == store and (name is None or given.name == name)

        for machine in self.c._machines.values():
            environment = machine.inside.environment
            if any(
                same(value.secret)
                for value in environment.env.values()
                if value.WhichOneof("env_value") == "secret"
            ):
                users.append(machine.id)
            if any(same(each.secret) for each in environment.files):
                users.append(machine.id)
        for certificate in self.c._certificates.values():
            if certificate.WhichOneof("source") == "secrets" and (
                same(certificate.secrets.certificate) or same(certificate.secrets.key)
            ):
                users.append(certificate.id)
        for credential in self.c._credentials.values():
            if credential.HasField("secret") and same(credential.secret):
                users.append(credential.id)
        return sorted(set(users))

    def CreateStore(self, request: secret_pb2.CreateStoreRequest, context) -> model.SecretStore:
        store = model.SecretStore(id=_new("sto_"), name=request.described.name or "store")
        store.made.GetCurrentTime()
        with self.c._lock:
            for name, value in request.secrets.items():
                self.c._secrets[(store.id, name)] = value
                store.secrets.append(name)
            self.c._stores[store.id] = store
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def GetStore(self, request: secret_pb2.GetStoreRequest, context) -> model.SecretStore:
        store = self._store(context, request.store)
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def ListStores(self, request: secret_pb2.ListStoresRequest, context) -> secret_pb2.ListStoresAnswer:
        with self.c._lock:
            found = list(self.c._stores.values())
        answer = secret_pb2.ListStoresAnswer()
        answer.stores.extend(found)
        return answer

    def UpdateStore(self, request: secret_pb2.UpdateStoreRequest, context) -> model.SecretStore:
        store = self._store(context, request.store)
        if request.described.HasField("name"):
            store.name = request.described.name
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def _set(self, store: model.SecretStore, name: str, value: bytes) -> None:
        with self.c._lock:
            if name not in store.secrets:
                store.secrets.append(name)
            self.c._secrets[(store.id, name)] = value

    def Set(self, request: secret_pb2.SetRequest, context) -> model.SecretStore:
        store = self._store(context, request.secret.store)
        self._set(store, request.secret.name, request.value)
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def SetAll(self, request: secret_pb2.SetAllRequest, context) -> model.SecretStore:
        store = self._store(context, request.store)
        with self.c._lock:
            # vx: set-all replaces every secret of the store.
            for key in [key for key in self.c._secrets if key[0] == store.id]:
                del self.c._secrets[key]
            del store.secrets[:]
            for name, value in request.secrets.items():
                self.c._secrets[(store.id, name)] = value
                store.secrets.append(name)
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def Remove(self, request: secret_pb2.RemoveRequest, context) -> model.SecretStore:
        store = self._store(context, request.secret.store)
        users = self._users(store.id, request.secret.name)
        if users:
            _fail(
                context,
                grpc.StatusCode.FAILED_PRECONDITION,
                "the secret is in use",
                model.SecretInUse(secret=request.secret),
            )
        with self.c._lock:
            self.c._secrets.pop((store.id, request.secret.name), None)
            store.secrets[:] = [n for n in store.secrets if n != request.secret.name]
        answer = model.SecretStore()
        answer.CopyFrom(store)
        return answer

    def RemoveStore(self, request: secret_pb2.RemoveStoreRequest, context) -> secret_pb2.RemoveStoreAnswer:
        self._store(context, request.store)
        if self._users(request.store):
            _fail(
                context,
                grpc.StatusCode.FAILED_PRECONDITION,
                "the store is in use",
                model.StoreInUse(store=request.store),
            )
        with self.c._lock:
            del self.c._stores[request.store]
            for key in [k for k in self.c._secrets if k[0] == request.store]:
                del self.c._secrets[key]
        return secret_pb2.RemoveStoreAnswer(removed=request.store)

    def Get(self, request: secret_pb2.GetRequest, context) -> secret_pb2.SecretSeen:
        self._store(context, request.secret.store)
        if (request.secret.store, request.secret.name) not in self.c._secrets:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such secret",
                model.NoSuchSecret(secret=request.secret),
            )
        seen = secret_pb2.SecretSeen(store=request.secret.store, name=request.secret.name)
        seen.set.GetCurrentTime()
        seen.used_by.extend(self._users(request.secret.store, request.secret.name))
        return seen

    def List(self, request: secret_pb2.ListRequest, context) -> secret_pb2.ListAnswer:
        store = self._store(context, request.store)
        answer = secret_pb2.ListAnswer()
        for name in store.secrets:
            seen = secret_pb2.SecretSeen(store=store.id, name=name)
            seen.set.GetCurrentTime()
            seen.used_by.extend(self._users(store.id, name))
            answer.secrets.append(seen)
        return answer


class _AccessService(access_pb2_grpc.AccessServicer):
    """Who the caller is, and API keys. In memory."""

    def __init__(self, control: Control):
        self.c = control
        self._keys: dict[str, cluster_access_pb2.ApiKey] = {}
        self._attempts: set[str] = set()
        self._pairings: dict[str, tuple[str, str, Any]] = {}
        self._by_pairing: dict[str, str] = {}

    def _person(self) -> cluster_access_pb2.Person:
        return cluster_access_pb2.Person(
            id="person-1", email="ada@example.com", name="Ada"
        )

    def _session(self) -> access_pb2.Session:
        return access_pb2.Session(token="session-demo", person=self._person())

    def Me(self, request: access_pb2.MeRequest, context) -> access_pb2.MeAnswer:
        return access_pb2.MeAnswer(person=self._person(), key="key_demo")

    def Provider(self, request: access_pb2.ProviderRequest, context) -> access_pb2.ProviderAnswer:
        return access_pb2.ProviderAnswer(issuer="fake")

    def Begin(self, request: access_pb2.BeginRequest, context) -> access_pb2.BeginAnswer:
        attempt = _new("att_")
        self._attempts.add(attempt)
        return access_pb2.BeginAnswer(attempt=attempt, at="127.0.0.1:7400")

    def Finish(self, request: access_pb2.FinishRequest, context) -> access_pb2.Session:
        if request.attempt not in self._attempts:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such attempt",
                access_pb2.NoSuchAttempt(),
            )
        self._attempts.discard(request.attempt)
        return self._session()

    def Pair(self, request: access_pb2.PairRequest, context) -> access_pb2.PairAnswer:
        pairing = _new("pr_")
        code = f"{secrets.randbelow(1_000_000):06d}"
        what = request.what or "cli"
        since = access_pb2.PairingAnswer()
        since.since.GetCurrentTime()
        self._pairings[code] = (pairing, what, since.since)
        self._by_pairing[pairing] = code
        return access_pb2.PairAnswer(pairing=pairing, code=code, at="127.0.0.1:7400")

    def Pairing(self, request: access_pb2.PairingRequest, context) -> access_pb2.PairingAnswer:
        found = self._pairings.get(request.code)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such pairing",
                access_pb2.NoSuchPairing(),
            )
        assert found is not None
        return access_pb2.PairingAnswer(what=found[1], since=found[2])

    def Approve(self, request: access_pb2.ApproveRequest, context) -> access_pb2.ApproveAnswer:
        if request.code not in self._pairings:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such pairing",
                access_pb2.NoSuchPairing(),
            )
        return access_pb2.ApproveAnswer(approved=request.code)

    def Paired(self, request: access_pb2.PairedRequest, context) -> access_pb2.Session:
        if request.pairing not in self._by_pairing:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such pairing",
                access_pb2.NoSuchPairing(),
            )
        return self._session()

    def SignOut(self, request: access_pb2.SignOutRequest, context) -> access_pb2.SignOutAnswer:
        return access_pb2.SignOutAnswer(signed_out="session")

    def GetKey(self, request: access_pb2.GetKeyRequest, context) -> cluster_access_pb2.ApiKey:
        with self.c._lock:
            found = self._keys.get(request.key)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such key",
                access_pb2.NoSuchKey(key=request.key),
            )
        answer = cluster_access_pb2.ApiKey()
        answer.CopyFrom(found)
        return answer

    def UpdateKey(
        self, request: access_pb2.UpdateKeyRequest, context
    ) -> cluster_access_pb2.ApiKey:
        with self.c._lock:
            found = self._keys.get(request.key)
            if found is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such key",
                    access_pb2.NoSuchKey(key=request.key),
                )
            assert found is not None
            if request.described.HasField("name"):
                found.name = request.described.name
            found.labels.update(request.described.labels.labels)
            found.tags.extend(request.described.tags.tags)
            answer = cluster_access_pb2.ApiKey()
            answer.CopyFrom(found)
            return answer

    def CreateKey(self, request: access_pb2.CreateKeyRequest, context) -> access_pb2.CreateKeyAnswer:
        made = cluster_access_pb2.ApiKey(
            id=_new("key_"), of="person-1", name=request.described.name or "key"
        )
        made.made.GetCurrentTime()
        if request.HasField("expires"):
            made.expires.CopyFrom(request.expires)
        with self.c._lock:
            self._keys[made.id] = made
        return access_pb2.CreateKeyAnswer(key=made, secret="vx_" + secrets.token_urlsafe(16))

    def ListKeys(self, request: access_pb2.ListKeysRequest, context) -> access_pb2.ListKeysAnswer:
        with self.c._lock:
            keys = list(self._keys.values())
        answer = access_pb2.ListKeysAnswer()
        answer.keys.extend(keys)
        return answer

    def RevokeKey(self, request: access_pb2.RevokeKeyRequest, context) -> access_pb2.RevokeKeyAnswer:
        with self.c._lock:
            if request.key not in self._keys:
                context.abort(grpc.StatusCode.NOT_FOUND, "no such key")
            del self._keys[request.key]
        return access_pb2.RevokeKeyAnswer(revoked=request.key)


class _GatewayService(gateway_pb2_grpc.GatewayServicer):
    """SSH gateways. In memory."""

    def __init__(self, control: Control):
        self.c = control

    def _get(self, context, gateway: str) -> ingress_model.Gateway:
        found = self.c._gateways.get(gateway)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such gateway",
                ingress_model.NoSuchGateway(gateway=gateway),
            )
        return found

    def Create(self, request: gateway_pb2.CreateRequest, context) -> ingress_model.Gateway:
        if request.to:
            self.c._machine_named(context, request.to)
        span = next((r for r in self.c._ranges if r.name == request.range), None)
        if span is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such range",
                ingress_model.NoSuchRange(range=request.range),
            )
        assert span is not None
        address = request.address or span.blocks[0].split("/")[0]
        with self.c._lock:
            taken = {g.port for g in self.c._gateways.values() if g.address == address}
            asked = request.port if request.HasField("port") else None
            if asked is not None and asked.WhichOneof("port_or_range") == "port":
                port = asked.port
                if port in taken:
                    _fail(
                        context,
                        grpc.StatusCode.RESOURCE_EXHAUSTED,
                        "that port is taken",
                        ingress_model.PortTaken(port=port, address=address),
                    )
            else:
                port = 2200
                while port in taken:
                    port += 1
        made = ingress_model.Gateway(
            id=_new("gtw_"),
            range=request.range,
            address=address,
            port=port,
            name=request.described.name or "",
        )
        if request.HasField("to"):
            made.to = request.to
        getattr(made, "from").extend(getattr(request, "from").blocks)
        made.host_key.key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoKeyOnlyForTheFake"
        made.host_key.fingerprint = "SHA256:demo-fingerprint"
        for key in request.keys:
            made.keys.append(
                ingress_model.SshKey(
                    id=_new("ssh_"),
                    key=key.key,
                    fingerprint=f"SHA256:{len(key.key)}",
                    users=key.users,
                    name=key.name or "",
                )
            )
        made.made.GetCurrentTime()
        with self.c._lock:
            self.c._gateways[made.id] = made
        answer = ingress_model.Gateway()
        answer.CopyFrom(made)
        return answer

    def Get(self, request: gateway_pb2.GetRequest, context) -> ingress_model.Gateway:
        found = self._get(context, request.gateway)
        answer = ingress_model.Gateway()
        answer.CopyFrom(found)
        return answer

    def List(self, request: gateway_pb2.ListRequest, context) -> gateway_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._gateways.values())
        if request.HasField("machine"):
            found = [g for g in found if g.to == request.machine]
        if request.HasField("range"):
            found = [g for g in found if g.range == request.range]
        if request.matching.HasField("name"):
            found = [g for g in found if g.name == request.matching.name]
        answer = gateway_pb2.ListAnswer()
        answer.gateways.extend(found)
        return answer

    def Update(self, request: gateway_pb2.UpdateRequest, context) -> ingress_model.Gateway:
        gateway = self._get(context, request.gateway)
        if request.described.HasField("name"):
            gateway.name = request.described.name
        answer = ingress_model.Gateway()
        answer.CopyFrom(gateway)
        return answer

    def Point(self, request: gateway_pb2.PointRequest, context) -> ingress_model.Gateway:
        gateway = self._get(context, request.gateway)
        if request.HasField("to"):
            self.c._machine_named(context, request.to)
            gateway.to = request.to
        else:
            gateway.ClearField("to")
        answer = ingress_model.Gateway()
        answer.CopyFrom(gateway)
        return answer

    def Allow(self, request: gateway_pb2.AllowRequest, context) -> ingress_model.Gateway:
        gateway = self._get(context, request.gateway)
        del getattr(gateway, "from")[:]
        getattr(gateway, "from").extend(getattr(request, "from").blocks)
        answer = ingress_model.Gateway()
        answer.CopyFrom(gateway)
        return answer

    def Authorize(self, request: gateway_pb2.AuthorizeRequest, context) -> ingress_model.SshKey:
        gateway = self._get(context, request.gateway)
        key = ingress_model.SshKey(
            id=_new("ssh_"),
            key=request.key,
            fingerprint=f"SHA256:{len(request.key)}",
            users=request.users,
            name=request.described.name or "",
        )
        with self.c._lock:
            gateway.keys.append(key)
        return key

    def Revoke(self, request: gateway_pb2.RevokeRequest, context) -> gateway_pb2.RevokeAnswer:
        gateway = self._get(context, request.gateway)
        with self.c._lock:
            kept = [k for k in gateway.keys if k.id != request.key and k.key != request.key]
            if len(kept) == len(gateway.keys):
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such key",
                    ingress_model.NoSuchSshKey(key=request.key),
                )
            del gateway.keys[:]
            gateway.keys.extend(kept)
        return gateway_pb2.RevokeAnswer(revoked=request.key)

    def Remove(self, request: gateway_pb2.RemoveRequest, context) -> gateway_pb2.RemoveAnswer:
        self._get(context, request.gateway)
        with self.c._lock:
            del self.c._gateways[request.gateway]
        return gateway_pb2.RemoveAnswer(removed=request.gateway)


class _ZoneService(zone_pb2_grpc.ZoneServicer):
    """DNS zones and records. In memory."""

    def __init__(self, control: Control):
        self.c = control

    def _get(self, context, zone: str) -> ingress_model.Zone:
        found = self.c._zones.get(zone)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such zone",
                ingress_model.NoSuchZone(zone=zone),
            )
        return found

    def Create(self, request: zone_pb2.CreateRequest, context) -> ingress_model.Zone:
        made = ingress_model.Zone(
            id=_new("zon_"),
            domain=request.domain,
            name_servers=[f"ns1.{request.domain}"],
            delegated=True,
            name=request.described.name or request.domain,
        )
        made.made.GetCurrentTime()
        with self.c._lock:
            self.c._zones[made.id] = made
        answer = ingress_model.Zone()
        answer.CopyFrom(made)
        return answer

    def Get(self, request: zone_pb2.GetRequest, context) -> ingress_model.Zone:
        found = self._get(context, request.zone)
        answer = ingress_model.Zone()
        answer.CopyFrom(found)
        return answer

    def List(self, request: zone_pb2.ListRequest, context) -> zone_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._zones.values())
        answer = zone_pb2.ListAnswer()
        answer.zones.extend(found)
        return answer

    def Update(self, request: zone_pb2.UpdateRequest, context) -> ingress_model.Zone:
        zone = self._get(context, request.zone)
        if request.described.HasField("name"):
            zone.name = request.described.name
        answer = ingress_model.Zone()
        answer.CopyFrom(zone)
        return answer

    def Set(self, request: zone_pb2.SetRequest, context) -> ingress_model.Zone:
        zone = self._get(context, request.zone)
        with self.c._lock:
            kept = [
                record
                for record in zone.records
                if not (record.name == request.name and record.kind == request.kind)
            ]
            del zone.records[:]
            zone.records.extend(kept)
            zone.records.append(
                ingress_model.DnsRecord(
                    name=request.name,
                    kind=request.kind,
                    values=request.values,
                    ttl=request.ttl,
                    by=ingress_model.DnsRecord.By.BY_CLUSTER,
                )
            )
        answer = ingress_model.Zone()
        answer.CopyFrom(zone)
        return answer

    def Unset(self, request: zone_pb2.UnsetRequest, context) -> ingress_model.Zone:
        zone = self._get(context, request.zone)
        with self.c._lock:
            kept = [
                record
                for record in zone.records
                if not (record.name == request.name and record.kind == request.kind)
            ]
            del zone.records[:]
            zone.records.extend(kept)
        answer = ingress_model.Zone()
        answer.CopyFrom(zone)
        return answer

    def Remove(self, request: zone_pb2.RemoveRequest, context) -> zone_pb2.RemoveAnswer:
        self._get(context, request.zone)
        with self.c._lock:
            del self.c._zones[request.zone]
        return zone_pb2.RemoveAnswer(removed=request.zone)


class _CertificateService(certificate_pb2_grpc.CertificateServicer):
    """Certificates. In memory; every one is issued at once."""

    def __init__(self, control: Control):
        self.c = control

    def _keep(self, made: ingress_model.Certificate) -> ingress_model.Certificate:
        made.made.GetCurrentTime()
        made.expires.GetCurrentTime()
        with self.c._lock:
            self.c._certificates[made.id] = made
        answer = ingress_model.Certificate()
        answer.CopyFrom(made)
        return answer

    def Given(self, request: certificate_pb2.GivenRequest, context) -> ingress_model.Certificate:
        made = ingress_model.Certificate(
            id=_new("crt_"),
            state=ingress_model.Certificate.State.STATE_ISSUED,
            name=request.described.name or "",
        )
        made.secrets.certificate.CopyFrom(request.certificate)
        made.secrets.key.CopyFrom(request.key)
        return self._keep(made)

    def Issue(self, request: certificate_pb2.IssueRequest, context) -> ingress_model.Certificate:
        if request.issuer and request.issuer not in ISSUERS:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such issuer",
                ingress_model.NoSuchIssuer(issuer=request.issuer),
            )
        made = ingress_model.Certificate(
            id=_new("crt_"),
            hostnames=request.hostnames,
            state=ingress_model.Certificate.State.STATE_ISSUED,
            name=request.described.name or "",
        )
        made.issuer.issuer = request.issuer
        return self._keep(made)

    def Get(self, request: certificate_pb2.GetRequest, context) -> ingress_model.Certificate:
        found = self.c._certificates.get(request.certificate)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such certificate",
                ingress_model.NoSuchCertificate(certificate=request.certificate),
            )
        answer = ingress_model.Certificate()
        answer.CopyFrom(found)
        return answer

    def List(self, request: certificate_pb2.ListRequest, context) -> certificate_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._certificates.values())
        if request.HasField("issuer"):
            found = [c for c in found if c.issuer.issuer == request.issuer]
        if request.HasField("covering"):
            name = request.covering

            def covers(certificate) -> bool:
                return any(
                    hostname == name
                    or (hostname.startswith("*.") and name.endswith(hostname[1:]))
                    for hostname in certificate.hostnames
                )

            found = [c for c in found if covers(c)]
        if request.matching.HasField("name"):
            found = [c for c in found if c.name == request.matching.name]
        answer = certificate_pb2.ListAnswer()
        answer.certificates.extend(found)
        return answer

    def Update(self, request: certificate_pb2.UpdateRequest, context) -> ingress_model.Certificate:
        with self.c._lock:
            found = self.c._certificates.get(request.certificate)
            if found is None:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such certificate",
                    ingress_model.NoSuchCertificate(certificate=request.certificate),
                )
            assert found is not None
            if request.described.HasField("name"):
                found.name = request.described.name
            answer = ingress_model.Certificate()
            answer.CopyFrom(found)
            return answer

    def Ready(self, request: certificate_pb2.ReadyRequest, context) -> ingress_model.Certificate:
        return self.Get(certificate_pb2.GetRequest(certificate=request.certificate), context)

    def Renew(self, request: certificate_pb2.RenewRequest, context) -> ingress_model.Certificate:
        return self.Get(certificate_pb2.GetRequest(certificate=request.certificate), context)

    def Remove(self, request: certificate_pb2.RemoveRequest, context) -> certificate_pb2.RemoveAnswer:
        self.Get(certificate_pb2.GetRequest(certificate=request.certificate), context)
        with self.c._lock:
            del self.c._certificates[request.certificate]
        return certificate_pb2.RemoveAnswer(removed=request.certificate)


class _IssuerService(issuer_pb2_grpc.IssuerServicer):
    def __init__(self, control: Control):
        self.c = control

    def _seen(self) -> ingress_model.IssuerSeen:
        return ingress_model.IssuerSeen(ca=ingress_model.IssuerSeen.Ca(name="default", certificate="ca.pem"))

    def Get(self, request: issuer_pb2.GetRequest, context) -> issuer_pb2.GetAnswer:
        return issuer_pb2.GetAnswer(issuer=self._seen(), default=True)

    def List(self, request: issuer_pb2.ListRequest, context) -> issuer_pb2.ListAnswer:
        return issuer_pb2.ListAnswer(issuers=[self._seen()], default="default")


class _RegistryService(registry_pb2_grpc.RegistryCredentialServicer):
    def __init__(self, control: Control):
        self.c = control

    def Create(self, request: registry_pb2.CreateRequest, context) -> model.RegistryCredential:
        made = model.RegistryCredential(
            id=_new("rgc_"),
            registry=request.registry,
            username=request.username,
            name=request.described.name or "",
        )
        if request.WhichOneof("password") == "secret":
            made.secret.CopyFrom(request.secret)
        made.made.GetCurrentTime()
        with self.c._lock:
            self.c._credentials[made.id] = made
        answer = model.RegistryCredential()
        answer.CopyFrom(made)
        return answer

    def Get(self, request: registry_pb2.GetRequest, context) -> model.RegistryCredential:
        found = self.c._credentials.get(request.credential)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such registry credential",
                model.NoSuchCredential(credential=request.credential),
            )
        answer = model.RegistryCredential()
        answer.CopyFrom(found)
        return answer

    def List(self, request: registry_pb2.ListRequest, context) -> registry_pb2.ListAnswer:
        with self.c._lock:
            found = list(self.c._credentials.values())
        if request.HasField("registry"):
            found = [c for c in found if c.registry == request.registry]
        answer = registry_pb2.ListAnswer()
        answer.credentials.extend(found)
        return answer

    def Update(self, request: registry_pb2.UpdateRequest, context) -> model.RegistryCredential:
        found = self.c._credentials.get(request.credential)
        if found is None:
            _fail(
                context,
                grpc.StatusCode.NOT_FOUND,
                "no such registry credential",
                model.NoSuchCredential(credential=request.credential),
            )
        if request.HasField("username"):
            found.username = request.username
        if request.described.HasField("name"):
            found.name = request.described.name
        if request.WhichOneof("password") == "secret":
            found.secret.CopyFrom(request.secret)
        elif request.WhichOneof("password") == "text":
            found.ClearField("secret")
        answer = model.RegistryCredential()
        answer.CopyFrom(found)
        return answer

    def Remove(self, request: registry_pb2.RemoveRequest, context) -> registry_pb2.RemoveAnswer:
        with self.c._lock:
            if request.credential not in self.c._credentials:
                _fail(
                    context,
                    grpc.StatusCode.NOT_FOUND,
                    "no such registry credential",
                    model.NoSuchCredential(credential=request.credential),
                )
            del self.c._credentials[request.credential]
        return registry_pb2.RemoveAnswer(removed=request.credential)


class _LicenseService(license_pb2_grpc.LicenseServicer):
    def __init__(self, control: Control):
        self.c = control

    def _seen(self) -> license_pb2.LicenseSeen:
        if self.c._license is None:
            return license_pb2.LicenseSeen(none=license_pb2.LicenseSeen.Unheld())
        held = license_pb2.LicenseSeen.Held(
            license=license_pb2.LicenseNamed(id="lic_demo", licensee="Demo Team")
        )
        return license_pb2.LicenseSeen(valid=held)

    def Install(self, request: license_pb2.InstallRequest, context) -> license_pb2.LicenseSeen:
        if not request.text.strip():
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "that is not a license")
        with self.c._lock:
            self.c._license = request.text
        return self._seen()

    def Get(self, request: license_pb2.GetRequest, context) -> license_pb2.LicenseSeen:
        return self._seen()

    def Remove(self, request: license_pb2.RemoveRequest, context) -> license_pb2.LicenseSeen:
        with self.c._lock:
            self.c._license = None
        return self._seen()


class _UsageService(usage_reports_pb2_grpc.UsageReportsServicer):
    def __init__(self, control: Control):
        self.c = control

    def Get(self, request: usage_reports_pb2.GetRequest, context) -> usage_reports_pb2.Reporting:
        return usage_reports_pb2.Reporting(sent=False)
