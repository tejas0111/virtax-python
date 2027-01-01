"""The Virtax client.

``connect()`` reads ``VIRTAX_API`` and ``VIRTAX_API_KEY``; what you pass wins
over the environment, as with ``vx``. Every group of operations is a
namespace on the client, named as in the TypeScript SDK: ``client.machine``,
``client.disk``, ``client.network``, ``client.point``, ``client.port``,
``client.range``, ``client.cluster``, ``client.access`` and ``client.image``.
"""

from __future__ import annotations

import builtins
import logging
import queue
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from datetime import datetime
from typing import Any, TypeVar, cast

import grpc

from . import _common, ids, models
from ._events import Follower, _NoEvent
from ._pb.virtax.cluster import access_pb2 as cluster_access_model
from ._pb.virtax.cluster import cluster_pb2 as cluster_model
from ._pb.virtax.cluster import ingress_pb2 as ingress_model
from ._pb.virtax.cluster import services_pb2 as services_model
from ._pb.virtax.control import (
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
from ._pb.virtax.machine import machine_pb2 as machine_model
from ._pb.virtax.machine import model_pb2 as model
from ._version import __version__
from .config import ClientConfig, Retry
from .endpoint import Endpoint, resolve
from .errors import Failure, VirtaxError, from_rpc_error

_DEFAULT = object()
T = TypeVar("T")


class Client:
    """A connection to one Virtax cluster, and every operation on it."""

    def __init__(
        self,
        endpoint: str | None = None,
        api_key: str | None = None,
        ca: bytes | None = None,
        *,
        channel: grpc.Channel | None = None,
        timeout: float | None = 60.0,
        retry: Retry | None = None,
        follow_leader: bool = False,
        user_agent: str | None = None,
        channel_options: Iterable[tuple[str, str]] = (),
        interceptors: Sequence[grpc.ClientInterceptor] = (),
    ):
        self._endpoint, key, ca_bytes = resolve(endpoint, api_key, ca)
        self._ca = ca_bytes
        self._retry = retry or Retry()
        self._follow_leader = follow_leader
        self._user_agent = user_agent or f"virtax-python/{__version__}"
        self._log = logging.getLogger("virtax")
        self._lock = threading.Lock()
        self._interceptors = tuple(interceptors)
        self._channel_options = tuple(channel_options)
        self._older: list[grpc.Channel] = []
        if channel is None:
            channel = _make_channel(self._endpoint, ca_bytes, channel_options)
            if self._interceptors:
                channel = grpc.intercept_channel(channel, *self._interceptors)
        self._channel = channel
        self._metadata: tuple[tuple[str, str], ...] = (("user-agent", self._user_agent),)
        if key:
            self._metadata = (("authorization", f"Bearer {key}"), *self._metadata)
        self._timeout = timeout
        self._bind()
        self.machine = MachineOperations(self)
        self.disk = DiskOperations(self)
        self.point = PointOperations(self)
        self.network = NetworkOperations(self)
        self.range = RangeOperations(self)
        self.port = PortOperations(self)
        self.host = HostOperations(self)
        self.cluster = ClusterOperations(self)
        self.guest_service = GuestServiceOperations(self)
        self.host_service = HostServiceOperations(self)
        self.access = AccessOperations(self)
        self.secret = SecretOperations(self)
        self.image = ImageOperations(self)
        self.gateway = GatewayOperations(self)
        self.zone = ZoneOperations(self)
        self.certificate = CertificateOperations(self)
        self.issuer = IssuerOperations(self)
        self.registry = RegistryOperations(self)
        self.license = LicenseOperations(self)
        self.usage = UsageOperations(self)

    def _bind(self) -> None:
        channel = self._channel
        self._machine = machine_pb2_grpc.MachineStub(channel)
        self._disk = disk_pb2_grpc.DiskStub(channel)
        self._point = point_pb2_grpc.PointStub(channel)
        self._network = network_pb2_grpc.NetworkStub(channel)
        self._port = port_pb2_grpc.PortStub(channel)
        self._range = range_pb2_grpc.RangeStub(channel)
        self._host = host_pb2_grpc.HostStub(channel)
        self._cluster = cluster_pb2_grpc.ClusterStub(channel)
        self._guest_service = guest_service_pb2_grpc.GuestServiceStub(channel)
        self._host_service = host_service_pb2_grpc.HostServiceStub(channel)
        self._access = access_pb2_grpc.AccessStub(channel)
        self._secret = secret_pb2_grpc.SecretStub(channel)
        self._inside = inside_pb2_grpc.InsideStub(channel)
        self._fs = fs_pb2_grpc.FsStub(channel)
        self._gateway = gateway_pb2_grpc.GatewayStub(channel)
        self._zone = zone_pb2_grpc.ZoneStub(channel)
        self._certificate = certificate_pb2_grpc.CertificateStub(channel)
        self._issuer = issuer_pb2_grpc.IssuerStub(channel)
        self._registry = registry_pb2_grpc.RegistryCredentialStub(channel)
        self._license = license_pb2_grpc.LicenseStub(channel)
        self._usage = usage_reports_pb2_grpc.UsageReportsStub(channel)
        # The methods are callable objects, not bound methods: keep a map from
        # each to its (stub attribute, name) so a retry can rebound it after a
        # leader switch. Old keys are kept, since a call in flight holds one.
        names: dict = getattr(self, "_method_names", {})
        for stub_name in (
            "_machine", "_disk", "_point", "_network", "_port", "_range", "_host",
            "_cluster", "_guest_service", "_host_service", "_access", "_secret",
            "_inside", "_fs", "_gateway", "_zone", "_certificate", "_issuer",
            "_registry", "_license", "_usage",
        ):
            stub = getattr(self, stub_name)
            for attribute in dir(stub):
                if attribute.startswith("_"):
                    continue
                value = getattr(stub, attribute)
                if callable(value):
                    names[value] = (stub_name, attribute)
        self._method_names = names

    # -- plumbing ---------------------------------------------------------

    @property
    def endpoint(self) -> Endpoint:
        """Where this client connects."""
        return self._endpoint

    def _fresh(self, method):
        """The same call on the current stub, after a leader switch.

        A stub's methods are ``_UnaryUnaryMultiCallable`` objects, not bound
        methods, so they are looked up in the map ``_bind`` keeps.
        """
        found = getattr(self, "_method_names", {}).get(method)
        if found is None:
            return method
        stub_name, attribute = found
        return getattr(getattr(self, stub_name), attribute)

    def _retrying(self, method, attempt: Callable[[Any], T], retry: bool = True) -> T:
        """Run a call, retrying the failures that changed nothing.

        ``attempt`` takes the method and calls it, so a leader switch can
        rebind it to the new channel's stub before a retry.
        """
        tries = 0
        followed = False
        while True:
            try:
                return attempt(method)
            except grpc.RpcError as error:
                failure = from_rpc_error(error)
                if failure.code == "outcome-unknown":
                    # The change may have happened: a retry can do it twice.
                    raise failure from None
                if (
                    not followed
                    and self._follow_leader
                    and failure.failure.class_ == "unavailable"
                ):
                    followed = True
                    switched = False
                    try:
                        switched = self.follow_leader() is not None
                    except VirtaxError as leader_error:
                        self._log.warning("leader fallback failed: %s", leader_error)
                    if switched:
                        # The bound method belongs to the old channel.
                        method = self._fresh(method)
                if (
                    not retry
                    or tries + 1 >= self._retry.attempts
                    or failure.code not in self._retry.retry_on
                ):
                    raise failure from None
                delay = self._retry.delay(tries)
                self._log.info("retrying after %s in %.2fs", failure.code, delay)
                time.sleep(delay)
                tries += 1

    def _call(self, method, request, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        return self._retrying(
            method,
            lambda current: current(request, metadata=self._metadata, timeout=given),
        )

    def _open(self, method, request, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        return self._retrying(
            method,
            lambda current: current(request, metadata=self._metadata, timeout=given),
        )

    def _iter(self, call) -> Iterator[Any]:
        try:
            yield from call
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None

    def _bidi(self, method, requests, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        # No retry: the request iterator can only be consumed once.
        return self._retrying(
            method,
            lambda current: current(requests, metadata=self._metadata, timeout=given),
            retry=False,
        )

    def wait_for_ready(self, resource: str, timeout: float | None = None):
        """Wait for a disk or a point, by its id, and answer it."""
        kind = ids.kind(resource)
        if kind == "disk":
            return self.disk.ready(resource, timeout=timeout)
        if kind == "point":
            return self.point.ready(resource, timeout=timeout)
        raise ids.InvalidId(f"not something that becomes ready: {resource!r}")

    def follow_leader(self, timeout: float = 5.0) -> str | None:
        """Ask the cluster which control node leads, and connect to it.

        The leader's address is read from ``Cluster/Leadership`` (a stream
        that needs no key), and the client reconnects to it. Returns the new
        gRPC target, or ``None`` if the cluster named no leader. Calls already
        in flight finish on the old channel, which is closed with the client.

        The leader is a control node, so the new channel is plaintext even
        when the first endpoint was an https ingress: that is the same
        control-node channel a bare ``host:7400`` endpoint uses, and the key
        travels there as it does on any such endpoint.
        """
        def leadership():
            call = None
            try:
                call = self._cluster.Leadership(
                    cluster_pb2.LeadershipRequest(),
                    metadata=self._metadata,
                    timeout=timeout,
                )
                return next(iter(call))
            finally:
                if call is not None:
                    call.cancel()

        try:
            answer = leadership()
        except (grpc.RpcError, ValueError):
            # The current channel is unavailable - that is often why we are
            # here. Try once on a fresh channel to the same endpoint before
            # giving up on leader discovery.
            fresh = _make_channel(self._endpoint, self._ca, self._channel_options)
            if self._interceptors:
                fresh = grpc.intercept_channel(fresh, *self._interceptors)
            try:
                self._cluster = cluster_pb2_grpc.ClusterStub(fresh)
                answer = leadership()
            except grpc.RpcError as error:
                raise from_rpc_error(error) from None
            except StopIteration:
                return None
            finally:
                self._cluster = cluster_pb2_grpc.ClusterStub(self._channel)
                fresh.close()
        except StopIteration:
            return None
        leader = answer.leader.at
        if not leader:
            return None
        target = leader if ":" in leader else f"{leader}:7400"
        with self._lock:
            if target != self._endpoint.target:
                endpoint = Endpoint(target, False)
                channel = _make_channel(endpoint, self._ca, self._channel_options)
                if self._interceptors:
                    channel = grpc.intercept_channel(channel, *self._interceptors)
                self._older.append(self._channel)
                self._channel = channel
                self._endpoint = endpoint
                self._bind()
                self._log.info("now connected to the leader at %s", target)
        return target

    def close(self) -> None:
        """Close the connection. Operations after this fail."""
        self._channel.close()
        for channel in self._older:
            channel.close()

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _make_channel(
    endpoint: Endpoint,
    ca: bytes | None,
    options: Iterable[tuple[str, str]],
) -> grpc.Channel:
    given = list(options)
    if endpoint.authority:
        given.append(("grpc.ssl_target_name_override", endpoint.authority))
    credentials = endpoint.credentials(ca)
    if credentials is None:
        return grpc.insecure_channel(endpoint.target, options=given or None)
    return grpc.secure_channel(endpoint.target, credentials, options=given or None)


def connect(
    endpoint: str | None = None,
    api_key: str | None = None,
    ca: bytes | None = None,
    *,
    timeout: float | object | None = _DEFAULT,
    retry: Retry | None = None,
    follow_leader: bool | None = None,
    user_agent: str | None = None,
    interceptors: Sequence[grpc.ClientInterceptor] = (),
    channel_options: Iterable[tuple[str, str]] = (),
    config: ClientConfig | None = None,
) -> Client:
    """A client for the cluster at ``endpoint`` (or ``VIRTAX_API``).

    Pass ``config=ClientConfig(...)`` to give everything in one object; what
    you pass explicitly wins over it, including ``timeout=None`` (no deadline)
    and ``follow_leader=False``.
    """
    if config is not None:
        endpoint = endpoint if endpoint is not None else config.endpoint
        api_key = api_key if api_key is not None else config.api_key
        ca = ca if ca is not None else config.ca
        if timeout is _DEFAULT:
            timeout = config.timeout
        if retry is None:
            retry = config.retry
        if follow_leader is None:
            follow_leader = config.follow_leader
        if user_agent is None:
            user_agent = config.user_agent
        if not interceptors:
            interceptors = config.interceptors
        if not channel_options:
            channel_options = config.channel_options
    if timeout is _DEFAULT:
        timeout = 60.0
    return Client(
        endpoint,
        api_key,
        ca,
        timeout=cast(float | None, timeout),
        retry=retry,
        follow_leader=bool(follow_leader),
        user_agent=user_agent,
        interceptors=interceptors,
        channel_options=channel_options,
    )


class _Group:
    def __init__(self, client: Client):
        self._client = client


class MachineOperations(_Group):
    """Machines: make them, change their phase, wait, fork, reach inside."""

    class Device:
        net = staticmethod(_common.net_device)
        block = staticmethod(_common.block_device)

    device = Device

    def create(
        self,
        from_: str | None = None,
        *,
        point: str | None = None,
        point_disk: str | None = None,
        efi: bool = False,
        cpus: int | None = None,
        memory: int | None = None,
        most_cpus: int | None = None,
        most_memory: int | None = None,
        command: Sequence[str] | None = None,
        args: Sequence[str] | None = None,
        workdir: str | None = None,
        user: str | None = None,
        when_it_ends: str | None = None,
        env: Mapping[str, Any] | None = None,
        env_from: Iterable[str] | None = None,
        files: Iterable[Mapping[str, Any]] | None = None,
        services: Iterable[tuple[str, Mapping[str, Any] | None]] | None = None,
        devices: Iterable[model.Device] | None = None,
        point_disks: Mapping[str, str] | None = None,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
        on: str | None = None,
        wait: bool = False,
        timeout: float | None = None,
    ) -> models.Machine:
        """Make a machine and start it.

        Start it from a boot disk (``from_``), from a point (``point``, with
        the copy of its boot disk in ``point_disk``), or from a disk through
        UEFI (``efi=True``). If ``from_`` is a point id, its boot disk is
        copied for you. The call returns once the cluster has placed the
        machine; pass ``wait=True`` to wait until it runs.
        """
        if from_ is None and point is None:
            raise ValueError("give from_ (a disk or point id) or point=")
        if from_ is not None and ids.kind(from_) == "point" and point is None:
            point, from_ = from_, None
        if point is not None and any(
            given is not None for given in (cpus, memory, most_cpus, most_memory)
        ):
            raise ValueError("a machine from a point takes the point's size: no cpus or memory")
        if point is not None and from_ is None:
            # A caller who already copied the point's boot disk keeps that copy.
            from_ = point_disk or self._client.image.point(point).id
        if from_ is None:
            raise ValueError("a machine from a point needs the point's boot disk copy")
        assert from_ is not None
        if point is not None:
            start = _common.point_start(point, from_)
        elif efi:
            start = _common.efi_start(from_, cpus, memory)
        else:
            start = _common.oci_start(
                from_,
                cpus,
                memory,
                most_cpus,
                most_memory,
                command=command,
                args=args,
                workdir=workdir,
                user=user,
                when_it_ends=when_it_ends,
                env=env,
                env_from=env_from,
                files=files,
                service_list=services,
            )
        derived_devices = False
        if point is not None and devices is None:
            point_info = self._client.point.get(point)
            devices = _common.point_devices(point_info.raw, point_disks)
            derived_devices = True
        request = machine_pb2.CreateRequest(
            start=start,
            described=_common.described(name, labels, tags),
        )
        if devices:
            request.devices.extend(devices)
        if point_disks and not derived_devices:
            request.devices.extend(
                _common.block_device(disk_name, disk_id)
                for disk_name, disk_id in point_disks.items()
                if disk_name != "boot"
            )
        if on is not None:
            request.on = on
        placed = self._client._call(self._client._machine.Create, request)
        machine = models.Machine.from_proto(placed)
        if wait:
            return self.until(machine.id, "running", timeout=timeout)
        return machine

    def _get(self, machine: str, timeout: Any = _DEFAULT) -> models.Machine:
        answer = self._client._call(
            self._client._machine.Get,
            machine_pb2.GetRequest(machine=ids.machine(machine)),
            timeout=timeout,
        )
        return models.Machine.from_proto(answer)

    def get(self, machine: str) -> models.Machine:
        """The machine as the cluster has it now."""
        return self._get(machine)

    def list(
        self,
        *,
        on: str | None = None,
        phase: str | None = None,
        kind: str | None = None,
        network: str | None = None,
        disk: str | None = None,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> list[models.Machine]:
        """The machines, with the filters ``vx machine list`` takes."""
        request = machine_pb2.ListRequest(matching=_common.matching(name, labels, tags))
        if on is not None:
            request.on = on
        if phase is not None:
            request.phase = _common.one_of(machine_model.Phase, "PHASE_", phase, "phase")
        if kind is not None:
            request.kind = _common.one_of(model.Kind, "KIND_", kind, "kind")
        if network is not None:
            request.network = ids.network(network)
        if disk is not None:
            request.disk = ids.disk(disk)
        answer = self._client._call(self._client._machine.List, request)
        return [models.Machine.from_proto(each) for each in answer.machines]

    def update(
        self,
        machine: str,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> models.Machine:
        answer = self._client._call(
            self._client._machine.Update,
            machine_pb2.UpdateRequest(
                machine=ids.machine(machine), described=_common.described(name, labels, tags)
            ),
        )
        return models.Machine.from_proto(answer)

    def remove(self, machine: str, *, disks: str | None = None) -> machine_pb2.RemoveAnswer:
        """Remove a stopped or hibernated machine.

        ``disks="boot"`` removes its boot disk after it; ``disks="all"``
        removes every disk it had. Its disks stay without it.
        """
        given = ids.machine(machine)
        if disks not in (None, "none", "boot", "all"):
            raise ValueError("disks is 'boot', 'all' or 'none'")
        answer = self._client._call(
            self._client._machine.Remove, machine_pb2.RemoveRequest(machine=given)
        )
        if disks in (None, "none"):
            return answer
        wanted = list(answer.left)
        failures: list[VirtaxError] = []
        for index, disk in reversed(list(enumerate(wanted))):
            if disks == "boot" and index != 0:
                continue
            try:
                self._client.disk.remove(disk)
            except VirtaxError as error:
                failures.append(error)
        if failures:
            raise failures[0]
        return answer

    def _phase(self, method, machine: str) -> cluster_model.Wanted:
        return self._client._call(method, machine_pb2.StartRequest(machine=ids.machine(machine)))

    def start(self, machine: str) -> cluster_model.Wanted:
        return self._phase(self._client._machine.Start, machine)

    def stop(
        self, machine: str, *, force: bool = False, grace: float | None = None
    ) -> cluster_model.Wanted:
        """Stop a machine. ``grace`` is the seconds it gets to shut down."""
        request = machine_pb2.StopRequest(machine=ids.machine(machine), force=force)
        if grace is not None:
            request.grace = int(grace)
        return self._client._call(self._client._machine.Stop, request)

    def pause(self, machine: str) -> cluster_model.Wanted:
        return self._phase(self._client._machine.Pause, machine)

    def resume(self, machine: str) -> cluster_model.Wanted:
        return self._phase(self._client._machine.Resume, machine)

    def hibernate(self, machine: str) -> cluster_model.Wanted:
        return self._phase(self._client._machine.Hibernate, machine)

    def wake(self, machine: str) -> cluster_model.Wanted:
        return self._phase(self._client._machine.Wake, machine)

    def capture(
        self,
        machine: str,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
        wait: bool = False,
        timeout: float | None = None,
    ) -> models.Point:
        """Take a point (a snapshot with memory) of a running machine."""
        answer = self._client._call(
            self._client._machine.Capture,
            machine_pb2.CaptureRequest(
                machine=ids.machine(machine), described=_common.described(name, labels, tags)
            ),
        )
        point = models.Point.from_proto(answer)
        if wait:
            try:
                return self._client.point.ready(point.id, timeout=timeout, strict=True)
            except BaseException:
                with suppress(VirtaxError):
                    self._client.point.remove(point.id)
                raise
        return point

    def resize(
        self,
        machine: str,
        *,
        cpus: int | None = None,
        memory: int | None = None,
    ) -> models.Machine:
        answer = self._client._call(
            self._client._machine.Resize,
            machine_pb2.ResizeRequest(
                machine=ids.machine(machine),
                cpus=cpus,
                memory=memory,
            ),
        )
        return models.Machine.from_proto(answer)

    def move(
        self,
        machine: str,
        *,
        to: str | None = None,
        held_still_at_most: float | None = None,
    ) -> models.Machine:
        request = machine_pb2.MoveRequest(machine=ids.machine(machine))
        if to is not None:
            request.to = to
        if held_still_at_most is not None:
            # Milliseconds, as the API field (and the TypeScript SDK) counts it.
            request.held_still_at_most = int(held_still_at_most)
        return models.Machine.from_proto(self._client._call(self._client._machine.Move, request))

    def plug(self, machine: str, device: model.Device) -> models.Machine:
        """Attach a block or net device while the machine runs."""
        answer = self._client._call(
            self._client._machine.Plug,
            machine_pb2.PlugRequest(machine=ids.machine(machine), device=device),
        )
        return models.Machine.from_proto(answer)

    def unplug(self, machine: str, name: str) -> models.Machine:
        """Detach a device by name. Its disk stays."""
        answer = self._client._call(
            self._client._machine.Unplug,
            machine_pb2.UnplugRequest(machine=ids.machine(machine), name=name),
        )
        return models.Machine.from_proto(answer)

    def egress(
        self, machine: str, net: str, rules: str | model.Egress
    ) -> models.Machine:
        """Set a net device's egress rules: ``all``, ``none`` or ``allow ...``."""
        answer = self._client._call(
            self._client._machine.Egress,
            machine_pb2.EgressRequest(
                machine=ids.machine(machine), net=net, egress=_common.parse_egress(rules)
            ),
        )
        return models.Machine.from_proto(answer)

    def names(self, machine: str, net: str, names: Iterable[str]) -> models.Machine:
        """The names other machines on the network find this net by."""
        answer = self._client._call(
            self._client._machine.Names,
            machine_pb2.NamesRequest(machine=ids.machine(machine), net=net, names=list(names)),
        )
        return models.Machine.from_proto(answer)

    def back(self, machine: str, *, silent: bool = False) -> models.Machine:
        """Bring a moved machine back to the worker it came from."""
        request = machine_pb2.BackRequest(machine=ids.machine(machine), silent=silent)
        return models.Machine.from_proto(self._client._call(self._client._machine.Back, request))

    def moving(self, machine: str) -> Iterator[machine_pb2.MoveProgress]:
        """The progress of a live migration, until it is done or fails."""
        call = self._client._open(
            self._client._machine.Moving,
            machine_pb2.MovingRequest(machine=ids.machine(machine)),
            timeout=None,
        )
        try:
            yield from self._client._iter(call)
        finally:
            call.cancel()

    # -- waiting ----------------------------------------------------------

    def until(
        self, machine: str, phase: str, timeout: float | None = None
    ) -> models.Machine:
        """Wait until a machine is in ``phase`` without asking anything of it.

        It follows ``Cluster/Events`` for the machine before it asks its phase,
        as the Control API docs describe, so no change is missed. It raises
        ``VirtaxError`` with ``code == "called-off"`` when someone asked for
        another phase meanwhile, and ``code == "timed-out"`` on the deadline.
        """
        given = ids.machine(machine)
        deadline = None if timeout is None else time.monotonic() + timeout

        def left() -> float | None:
            if deadline is None:
                return None
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        f"the machine did not reach {phase} within {timeout}s",
                        {"machine": given, "phase": phase},
                    )
                )
            return remaining

        def following(after: int | None) -> Follower[cluster_pb2.Event]:
            request = cluster_pb2.EventsRequest(machine=given, follow=True)
            if after is not None:
                request.after = after
            remaining = left()
            call = self._client._open(self._client._cluster.Events, request, timeout=remaining)
            made = Follower(call)
            try:
                remaining = left()
                started = made.started(10 if remaining is None else min(10, remaining))
                left()
            except BaseException:
                made.close()
                raise
            if not started:
                made.close()
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        "the cluster's events did not start within 10 s",
                    )
                )
            return made

        after: int | None = None
        follower = following(after)
        try:
            while True:
                remaining = left()
                try:
                    now = (
                        self.get(given)
                        if remaining is None
                        else self._get(given, timeout=remaining)
                    )
                except VirtaxError as error:
                    if remaining is not None and error.code in (
                        "deadline-exceeded",
                        "timed-out",
                    ):
                        raise VirtaxError(
                            Failure(
                                "unavailable",
                                "timed-out",
                                f"the machine did not reach {phase} within {timeout}s",
                                {"machine": given, "phase": phase},
                            )
                        ) from None
                    raise
                if now.phase == phase:
                    return now
                if _common.called_off_toward(now, phase) and now.wanted != phase:
                    # The cluster called off an operation toward the phase we
                    # wait for. A called-off for another phase is history.
                    raise VirtaxError(
                        Failure(
                            "conflict",
                            "called-off",
                            f"the cluster called off the {now.called_off}",
                            {"machine": given, "doing": now.called_off},
                        )
                    )
                remaining = left()
                try:
                    event = follower.next(
                        timeout=(
                            _common.RECHECK
                            if remaining is None
                            else min(remaining, _common.RECHECK)
                        )
                    )
                except _NoEvent:
                    continue
                except StopIteration:
                    # The stream ended (a control node restarted, say): follow
                    # again from the last event, so nothing is missed.
                    follower.close()
                    # Nothing consumed yet means an event may have gone by
                    # between the stream ending and this reopen: the loop's
                    # next state read covers it, without scanning history.
                    remaining = left()
                    time.sleep(_common.REOPEN_PAUSE if remaining is None else min(
                        remaining, _common.REOPEN_PAUSE
                    ))
                    follower = following(after)
                    continue
                except grpc.RpcError as error:
                    failure = from_rpc_error(error)
                    if failure.failure.class_ != "unavailable":
                        raise failure from None
                    follower.close()
                    remaining = left()
                    time.sleep(_common.REOPEN_PAUSE if remaining is None else min(
                        remaining, _common.REOPEN_PAUSE
                    ))
                    follower = following(after)
                    continue
                after = event.at
        finally:
            follower.close()

    def watch(self, machine: str, timeout: float | None = None) -> Iterator[models.Machine]:
        """Follow a machine, yielding it each time it changes."""
        given = ids.machine(machine)

        def following(after: int | None) -> Follower[cluster_pb2.Event]:
            request = cluster_pb2.EventsRequest(machine=given, follow=True)
            if after is not None:
                request.after = after
            call = self._client._open(self._client._cluster.Events, request, timeout=None)
            made = Follower(call)
            if not made.started():
                made.close()
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        "the cluster's events did not start within 10 s",
                    )
                )
            return made

        # The stream is open before the first read, so nothing between them is missed.
        after: int | None = None
        follower: Follower | None = None
        deadline = None if timeout is None else time.monotonic() + timeout
        try:
            follower = following(after)
            remaining = None if deadline is None else deadline - time.monotonic()
            if remaining is not None and remaining <= 0:
                return
            try:
                seen = self.get(given) if remaining is None else self._get(
                    given, timeout=remaining
                )
            except VirtaxError as error:
                if remaining is not None and error.code in (
                    "deadline-exceeded",
                    "timed-out",
                ):
                    return
                raise
            yield seen
            while True:
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    return
                try:
                    now = (
                        self.get(given)
                        if remaining is None
                        else self._get(given, timeout=remaining)
                    )
                except VirtaxError as error:
                    if error.code == "no-such-machine":
                        return
                    if remaining is not None and error.code in (
                        "deadline-exceeded",
                        "timed-out",
                    ):
                        return
                    raise
                if now != seen:
                    seen = now
                    yield now
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    return
                try:
                    event = follower.next(
                        timeout=(
                            _common.RECHECK
                            if remaining is None
                            else min(remaining, _common.RECHECK)
                        )
                    )
                except _NoEvent:
                    continue
                except StopIteration:
                    # Reopen from the last event rather than give up.
                    follower.close()
                    # Nothing consumed yet means an event may have gone by
                    # between the stream ending and this reopen: the loop's
                    # next state read covers it, without scanning history.
                    time.sleep(_common.REOPEN_PAUSE)
                    follower = following(after)
                    continue
                except grpc.RpcError as error:
                    failure = from_rpc_error(error)
                    if failure.failure.class_ != "unavailable":
                        raise failure from None
                    follower.close()
                    time.sleep(_common.REOPEN_PAUSE)
                    follower = following(after)
                    continue
                after = event.at
        finally:
            if follower is not None:
                follower.close()

    # -- inside -----------------------------------------------------------

    def exec(
        self,
        machine: str,
        command: Sequence[str],
        *,
        input: bytes | Iterable[bytes] | None = None,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        user: str | None = None,
        terminal: tuple[int, int] | None = None,
        timeout: float | None = None,
        keep: bool = False,
        as_name: str | None = None,
    ) -> models.ExecResult:
        """Run a command in an ``oci`` machine and collect what it wrote.

        ``input`` is sent to the command's standard input. For an interactive
        session use :meth:`spawn`.
        """
        requests = self._exec_requests(
            machine, command, input, cwd, env, user, terminal, timeout, keep, as_name
        )
        call = self._client._bidi(self._client._inside.Exec, requests, timeout=None)
        return _read_written(call, self._client)

    def spawn(
        self,
        machine: str,
        command: Sequence[str],
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        user: str | None = None,
        terminal: tuple[int, int] | None = None,
        timeout: float | None = None,
        keep: bool = False,
        as_name: str | None = None,
    ) -> Process:
        """Start a command and keep the stream open to write, read and signal it.

        The request side is fed from a queue, so :meth:`Process.write`,
        :meth:`Process.resize` and :meth:`Process.signal` reach the running
        command, and :meth:`Process.read` reads its output.
        """
        start = self._exec_start(machine, command, cwd, env, user, terminal, timeout, keep, as_name)
        outgoing: queue.Queue[inside_pb2.ExecRequest | None] = queue.Queue()

        def feed() -> Iterator[inside_pb2.ExecRequest]:
            yield inside_pb2.ExecRequest(start=start)
            while True:
                item = outgoing.get()
                if item is None:
                    return
                yield item

        call = self._client._bidi(self._client._inside.Exec, feed(), timeout=None)
        return Process(call, outgoing, self._client)

    def environment(
        self,
        machine: str,
        *,
        env: Mapping[str, Any] | None = None,
        env_from: Iterable[str] | None = None,
        files: Iterable[Mapping[str, Any]] | None = None,
    ) -> models.Machine:
        """Set the variables and secret files for what starts from now on."""
        request = inside_pb2.EnvironmentRequest(
            machine=ids.machine(machine),
            environment=_common.environment(env, env_from, files),
        )
        return models.Machine.from_proto(
            self._client._call(self._client._inside.Environment, request)
        )

    def services(
        self,
        machine: str,
        services: Iterable[tuple[str, Mapping[str, Any] | None]] = (),
    ) -> models.Machine:
        """Set the guest services a machine has (none when the list is empty)."""
        request = inside_pb2.ServicesRequest(
            machine=ids.machine(machine), services=_common.services(services)
        )
        return models.Machine.from_proto(
            self._client._call(self._client._inside.Services, request)
        )

    def logs(
        self, machine: str, *, follow: bool = False, tail: int | None = None
    ) -> Iterator[inside_pb2.Line]:
        """What the machine's command wrote, as lines (optionally following)."""
        request = inside_pb2.LogsRequest(machine=ids.machine(machine), follow=follow)
        if tail is not None:
            request.tail = tail
        call = self._client._open(self._client._inside.Logs, request, timeout=None)
        yield from self._client._iter(call)

    def join(
        self,
        machine: str,
        exec_name: str,
        *,
        input: bytes | Iterable[bytes] | None = None,
    ) -> models.ExecResult:
        """Join a command kept by spawn(keep=True, as_name="...").

        It answers with what the command writes from now on, until it ends.
        """
        def requests() -> Iterator[inside_pb2.JoinRequest]:
            yield inside_pb2.JoinRequest(
                start=inside_pb2.JoinStart(machine=ids.machine(machine), exec=exec_name)
            )
            for piece in _pieces(input):
                yield inside_pb2.JoinRequest(typed=inside_pb2.Typed(bytes=piece))
            yield inside_pb2.JoinRequest(typed=inside_pb2.Typed(end=True))

        call = self._client._bidi(self._client._inside.Join, requests(), timeout=None)
        return _read_written(call, self._client)

    def call(
        self, machine: str, service: str, method: str, request: bytes = b"",
        *, timeout: float | None = None,
    ) -> bytes:
        """Call a guest service's method and answer what it wrote."""
        def requests() -> Iterator[inside_pb2.CallRequest]:
            yield inside_pb2.CallRequest(
                start=inside_pb2.CallStart(
                    machine=ids.machine(machine), service=service, method=method
                )
            )
            # The API reads exactly one request message, even an empty one.
            yield inside_pb2.CallRequest(chunk=inside_pb2.Chunk(bytes=request))

        call = self._client._bidi(self._client._inside.Call, requests(), timeout=timeout)
        return b"".join(chunk.bytes for chunk in self._client._iter(call))

    def tunnel(
        self,
        machine: str,
        *,
        port: int | None = None,
        socket: str | None = None,
        input: bytes | Iterable[bytes] | None = None,
    ) -> bytes:
        """Open a tunnel to a port or socket inside the machine, send bytes, answer bytes."""
        start = inside_pb2.TunnelStart(machine=ids.machine(machine))
        if port is not None:
            start.port.port = port
        else:
            start.socket = socket or ""

        def requests() -> Iterator[inside_pb2.TunnelRequest]:
            yield inside_pb2.TunnelRequest(start=start)
            for piece in _pieces(input):
                yield inside_pb2.TunnelRequest(chunk=inside_pb2.Chunk(bytes=piece))

        call = self._client._bidi(self._client._inside.Tunnel, requests(), timeout=None)
        return b"".join(chunk.bytes for chunk in self._client._iter(call))

    def console(self, machine: str) -> Console:
        """The machine's serial console: write input, read output, close when done."""
        outgoing: queue.Queue[bytes | None] = queue.Queue()

        def feed() -> Iterator[machine_pb2.ConsoleRequest]:
            yield machine_pb2.ConsoleRequest(machine=ids.machine(machine))
            while True:
                item = outgoing.get()
                if item is None:
                    return
                yield machine_pb2.ConsoleRequest(typed=machine_pb2.Chunk(bytes=item))

        call = self._client._bidi(self._client._machine.Console, feed(), timeout=None)
        return Console(call, outgoing, self._client)

    def connect(
        self,
        machine: str,
        *,
        command: Sequence[str] | None = None,
        columns: int = 80,
        rows: int = 24,
    ) -> Process:
        """An interactive shell in a machine: a spawn with a terminal."""
        return self.spawn(machine, command or ["/bin/sh"], terminal=(columns, rows))

    def _exec_start(
        self,
        machine: str,
        command: Sequence[str],
        cwd: str | None,
        env: Mapping[str, str] | None,
        user: str | None,
        terminal: tuple[int, int] | None,
        timeout: float | None,
        keep: bool,
        as_name: str | None,
    ) -> inside_pb2.ExecStart:
        started = inside_pb2.Exec(command=_common.command_words(command))
        if cwd is not None:
            started.cwd = cwd
        if env:
            started.env.update(env)
        if user is not None:
            started.user = user
        if terminal is not None:
            started.terminal.CopyFrom(inside_pb2.Terminal(columns=terminal[0], rows=terminal[1]))
        if timeout is not None:
            # The API's field is whole seconds; round up so 0.5 s is not 0,
            # which the cluster reads as no limit at all.
            started.timeout = _common.whole_seconds(timeout)
        if keep:
            started.keep = keep
        if as_name is not None:
            setattr(started, "as", as_name)
        return inside_pb2.ExecStart(machine=ids.machine(machine), exec=started)

    def _exec_requests(
        self,
        machine: str,
        command: Sequence[str],
        input: bytes | Iterable[bytes] | None,
        cwd: str | None,
        env: Mapping[str, str] | None,
        user: str | None,
        terminal: tuple[int, int] | None,
        timeout: float | None,
        keep: bool,
        as_name: str | None,
    ) -> Iterator[inside_pb2.ExecRequest]:
        # Construct eagerly: exceptions inside a gRPC request generator become
        # transport failures instead of the caller's original validation error.
        start = self._exec_start(
            machine, command, cwd, env, user, terminal, timeout, keep, as_name
        )

        def requests() -> Iterator[inside_pb2.ExecRequest]:
            yield inside_pb2.ExecRequest(start=start)
            if input is not None:
                data = input.read() if hasattr(input, "read") else input
                if isinstance(data, bytes):
                    pieces: Iterable[bytes] = _common.chunks(data)
                else:
                    pieces = data
                for piece in pieces:
                    yield inside_pb2.ExecRequest(typed=inside_pb2.Typed(bytes=piece))
            yield inside_pb2.ExecRequest(typed=inside_pb2.Typed(end=True))

        return requests()

    @property
    def fs(self) -> FsOperations:
        """Files inside machines, through the API, with no SSH server needed."""
        return FsOperations(self._client)

    def fork_many(
        self,
        machine: str,
        count: int = 3,
        *,
        name: str | None = None,
        devices: Iterable[model.Device] | None = None,
        wait: bool = True,
        timeout: float | None = None,
        keep_point: bool = False,
        point_out: builtins.list[models.Point] | None = None,
    ) -> Sequence[models.Machine]:
        """Fork one point into ``count`` machines that share its memory.

        With ``keep_point=True`` the point is left alive for the caller to
        remove (needed when branches may still share its memory pages);
        ``point_out`` receives the captured point.

        If setup fails, owned resources are removed when possible. Incomplete
        teardown is chained to the setup exception as ``cleanup-incomplete``;
        its fields name owned resources and ``retained_*`` removal candidates.
        A point is retained while a branch may still depend on it.

        One capture, one copy of the boot disk per branch, one machine each:
        the copies share the point's memory pages until they write.
        """
        if count < 1:
            raise ValueError("count is at least 1")
        if devices is not None:
            devices = list(devices)
        source = self.get(machine)
        label = name or source.name or source.id
        point = self.capture(source.id, name=f"branches of {label}", wait=True, timeout=timeout)
        made: list[models.Machine] = []
        copies: list[str] = []
        try:
            if "boot" not in point.disks:
                raise VirtaxError(
                    Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": point.id})
                )
            for index in range(count):
                branch_disks: dict[str, str] = {}
                boot_copy = ""
                for disk_name, disk_id in point.disks.items():
                    copy = self._client.disk.copy(
                        disk_id, name=f"{label}-{index}-{disk_name}"
                    )
                    copies.append(copy.id)
                    ready = self._client.disk.ready(
                        copy.id, timeout=timeout, strict=True
                    )
                    if disk_name == "boot":
                        boot_copy = ready.id
                    else:
                        branch_disks[disk_name] = ready.id
                if not boot_copy:
                    raise VirtaxError(
                        Failure(
                            "conflict",
                            "no-boot-disk",
                            "the point has no boot disk",
                            {"point": point.id},
                        )
                    )
                placed = self.create(
                    point=point.id,
                    point_disk=boot_copy,
                    devices=devices,
                    point_disks=branch_disks or None,
                    name=f"{label}-{index}",
                    wait=False,
                    timeout=timeout,
                )
                made.append(placed)
                if wait:
                    made[-1] = self.until(placed.id, "running", timeout=timeout)
        except BaseException as setup_error:
            # Setup fails before branches() yields, so it owns its teardown.
            # Keep recovery ownership visible if an outage prevents removal.
            failures: list[str] = []
            retained_machines: list[str] = []
            retained_disks: list[str] = []
            retained_points: list[str] = []
            for one in made:
                for action in (
                    lambda one=one: self.stop(one.id),
                    lambda one=one: self.until(one.id, "stopped", timeout=60),
                ):
                    try:
                        action()
                    except VirtaxError as error:
                        if error.code != "no-such-machine":
                            failures.append(f"{one.id}: {error}")
                try:
                    self.remove(one.id, disks="all")
                except VirtaxError as error:
                    if error.code != "no-such-machine":
                        retained_machines.append(one.id)
                        failures.append(f"remove {one.id} and its disks: {error}")
            for disk in copies:
                try:
                    self._client.disk.remove(disk)
                except VirtaxError as error:
                    if error.code != "no-such-disk":
                        retained_disks.append(disk)
                        failures.append(f"remove {disk}: {error}")
            # A surviving branch may still share the captured memory pages.
            if retained_machines:
                retained_points.append(point.id)
            else:
                try:
                    self._client.point.remove(point.id)
                except VirtaxError as error:
                    if error.code != "no-such-point":
                        retained_points.append(point.id)
                        failures.append(f"remove {point.id}: {error}")
            if failures:
                cleanup_error = VirtaxError(Failure(
                    "unavailable", "cleanup-incomplete", "; ".join(failures),
                    {"machines": [one.id for one in made], "disks": copies,
                     "points": [point.id], "retained_machines": retained_machines,
                     "retained_disks": retained_disks, "retained_points": retained_points},
                ))
                raise setup_error from cleanup_error
            raise
        if point_out is not None:
            point_out.append(point)
        if not keep_point:
            with suppress(VirtaxError):
                self._client.point.remove(point.id)
        return made

    @contextmanager
    def branches(
        self,
        machine: str,
        count: int = 3,
        *,
        name: str | None = None,
        devices: Iterable[model.Device] | None = None,
        timeout: float | None = None,
        keep: set[str] | None = None,
    ) -> Iterator[Sequence[models.Machine]]:
        """Fork, hand the branches to the block, and remove them after it.

        The point made for them is removed too, unless ``keep`` leaves a winner
        running: a real cluster may share the point's memory pages with it, so
        the caller must remove the winner and then the point (visible through
        ``client.point.list(of=machine)``). Ids in ``keep`` are left running
        for the caller to remove.
        """
        held_points: builtins.list[models.Point] = []
        made = self.fork_many(
            machine, count, name=name, devices=devices, wait=True, timeout=timeout,
            keep_point=True, point_out=held_points,
        )
        branch_set = models.Branches(made)
        branch_set.points = [point.id for point in held_points]
        body_error: BaseException | None = None
        try:
            yield branch_set
        except BaseException as error:
            body_error = error
            raise
        finally:
            failures: list[str] = []
            retained: list[str] = []
            for one in made:
                if keep and one.id in keep:
                    retained.append(one.id)
                    continue
                for action in (
                    lambda one=one: self.stop(one.id),
                    lambda one=one: self.until(one.id, "stopped", timeout=60),
                ):
                    try:
                        action()
                    except VirtaxError as error:
                        if error.code != "no-such-machine":
                            failures.append(f"{one.id}: {error}")
                try:
                    self.remove(one.id, disks="all")
                except VirtaxError as error:
                    if error.code != "no-such-machine":
                        retained.append(one.id)
                        failures.append(f"remove {one.id} and its disks: {error}")
            # Release the point only when every branch is gone; a kept winner
            # may still share its memory pages on a real cluster.
            if not retained:
                for point in reversed(held_points):
                    try:
                        self._client.point.remove(point.id)
                    except VirtaxError as error:
                        if error.code != "no-such-point":
                            failures.append(f"remove {point.id}: {error}")
            if failures:
                failure = VirtaxError(Failure(
                    "unavailable", "cleanup-incomplete", "; ".join(failures),
                    {"machines": [one.id for one in made], "points": branch_set.points},
                ))
                if body_error is not None:
                    raise body_error from failure
                raise failure

    def fork(
        self,
        machine: str,
        *,
        name: str | None = None,
        devices: Iterable[model.Device] | None = None,
        wait: bool = True,
        timeout: float | None = None,
        keep_point: bool = False,
        point_out: builtins.list[models.Point] | None = None,
    ) -> models.Machine:
        """A copy of a running machine, processes included.

        It is the four steps the docs give: capture a point, wait until it is
        ready, copy its boot disk, and start a machine from the point and the
        copy. The point is released by default; pass ``keep_point=True`` and
        ``point_out`` if a real cluster may share its memory pages with the
        running fork, and remove the point after stopping the fork.
        """
        source = self.get(machine)
        if devices is not None:
            devices = list(devices)
        point = self.capture(source.id, name=name or f"fork of {source.name}", wait=True, timeout=timeout)
        copies: list[str] = []
        forked = None
        try:
            if "boot" not in point.disks:
                raise VirtaxError(
                    Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": point.id})
                )
            boot_copy = ""
            branch_disks: dict[str, str] = {}
            for disk_name, disk_id in point.disks.items():
                copy = self._client.disk.copy(
                    disk_id, name=f"{name or source.name}-{disk_name}"
                )
                copies.append(copy.id)
                ready = self._client.disk.ready(copy.id, timeout=timeout, strict=True)
                if disk_name == "boot":
                    boot_copy = ready.id
                else:
                    branch_disks[disk_name] = ready.id
            forked = self.create(
                point=point.id,
                point_disk=boot_copy,
                devices=devices,
                point_disks=branch_disks or None,
                name=name or f"{source.name}-fork",
                wait=False,
                timeout=timeout,
            )
            answer = self.until(forked.id, "running", timeout=timeout) if wait else forked
            if point_out is not None:
                point_out.append(point)
            if not keep_point:
                with suppress(VirtaxError):
                    self._client.point.remove(point.id)
            return answer
        except BaseException:
            if forked is not None:
                with suppress(VirtaxError):
                    self.stop(forked.id)
                with suppress(VirtaxError):
                    self.until(forked.id, "stopped", timeout=60)
                with suppress(VirtaxError):
                    self.remove(forked.id, disks="all")
            for copy_id in copies:
                with suppress(VirtaxError):
                    self._client.disk.remove(copy_id)
            with suppress(VirtaxError):
                self._client.point.remove(point.id)
            raise


class Process:
    """A command kept open: write to it, read what it writes, signal it."""

    def __init__(self, call, outgoing: queue.Queue, client: Client):
        self._call = call
        self._outgoing = outgoing
        self._client = client
        self._exited: models.ExecResult | None = None
        self._ended = False

    def _send(self, request: inside_pb2.ExecRequest) -> None:
        self._outgoing.put(request)

    def write(self, data: bytes | str) -> None:
        if isinstance(data, str):
            data = data.encode()
        self._send(inside_pb2.ExecRequest(typed=inside_pb2.Typed(bytes=data)))

    def end(self) -> None:
        """Close the command's standard input (once)."""
        if self._ended:
            return
        self._ended = True
        self._send(inside_pb2.ExecRequest(typed=inside_pb2.Typed(end=True)))
        self._outgoing.put(None)

    def resize(self, columns: int, rows: int) -> None:
        self._send(
            inside_pb2.ExecRequest(
                typed=inside_pb2.Typed(resize=inside_pb2.Resize(columns=columns, rows=rows))
            )
        )

    def signal(self, name: str = "TERM") -> None:
        self._send(
            inside_pb2.ExecRequest(
                typed=inside_pb2.Typed(signal=getattr(inside_pb2.Signal, f"SIGNAL_{name.upper()}"))
            )
        )

    def read(self) -> Iterator[inside_pb2.Written]:
        """What the command writes, until it ends.

        The command may wait for its standard input to close before it ends;
        call :meth:`end` first when it does. :meth:`wait` does that for you.
        """
        for written in self._client._iter(self._call):
            which = written.WhichOneof("written")
            if which == "exited":
                self._exited = models.ExecResult(
                    b"",
                    b"",
                    written.exited.code if written.exited.WhichOneof("exited") == "code" else None,
                    written.exited.signal if written.exited.WhichOneof("exited") == "signal" else None,
                )
                # The command has ended: no more input can be used, so let
                # the request feeder stop instead of waiting on its queue.
                if not self._ended:
                    self._ended = True
                    self._outgoing.put(None)
            yield written

    def wait(self) -> models.ExecResult:
        """End the command's input, read the rest of its output, answer how it ended."""
        self.end()
        output, errors = bytearray(), bytearray()
        for written in self.read():
            which = written.WhichOneof("written")
            if which == "output":
                output += written.output
            elif which == "errors":
                errors += written.errors
        exited = self._exited or models.ExecResult(b"", b"")
        return models.ExecResult(bytes(output), bytes(errors), exited.code, exited.signal)

    def cancel(self) -> None:
        # Unblock the request feeder before cancelling, or its thread waits on
        # the queue forever.
        self._ended = True
        self._outgoing.put(None)
        self._call.cancel()

    def __enter__(self) -> Process:
        return self

    def __exit__(self, *exc: object) -> None:
        self.cancel()


class Console:
    """A serial console kept open: write input, read output, close when done."""

    def __init__(self, call, outgoing: queue.Queue, client: Client):
        self._call = call
        self._outgoing = outgoing
        self._client = client

    def write(self, data: bytes | str) -> None:
        self._outgoing.put(data.encode() if isinstance(data, str) else data)

    def read(self) -> Iterator[bytes]:
        for chunk in self._client._iter(self._call):
            if chunk.bytes:
                yield chunk.bytes

    def close(self) -> None:
        self._outgoing.put(None)
        self._call.cancel()

    def __enter__(self) -> Console:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class FsOperations(_Group):
    """Files inside an ``oci`` machine: read, write, stat, list, mkdir, remove."""

    def read(
        self,
        machine: str,
        path: str,
        *,
        offset: int | None = None,
        length: int | None = None,
        user: str | None = None,
    ) -> Iterator[bytes]:
        """The file's bytes, in chunks."""
        request = fs_pb2.ReadRequest(machine=ids.machine(machine), path=_bytes(path))
        if offset is not None:
            request.offset = offset
        if length is not None:
            request.length = length
        if user is not None:
            request.user = user
        call = self._client._open(self._client._fs.Read, request, timeout=None)
        for each in self._client._iter(call):
            if each.WhichOneof("read") == "bytes":
                yield each.bytes

    def read_text(self, machine: str, path: str, **kwargs: Any) -> str:
        return b"".join(self.read(machine, path, **kwargs)).decode("utf-8", "replace")

    def write(
        self,
        machine: str,
        path: str,
        data: bytes | str,
        *,
        mode: int | None = None,
        user: str | None = None,
    ) -> fs_pb2.Entry:
        """Write a file, in chunks, and answer its entry."""
        given = data.encode() if isinstance(data, str) else data
        start = fs_pb2.WriteStart(
            machine=ids.machine(machine), path=_bytes(path), size=len(given)
        )
        if mode is not None:
            start.mode = mode
        if user is not None:
            start.user = user

        def requests() -> Iterator[fs_pb2.WriteRequest]:
            yield fs_pb2.WriteRequest(start=start)
            for piece in _common.chunks(given):
                yield fs_pb2.WriteRequest(chunk=fs_pb2.Chunk(bytes=piece))

        try:
            return self._client._fs.Write(
                requests(), metadata=self._client._metadata, timeout=self._client._timeout
            )
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None

    def stat(self, machine: str, path: str, *, user: str | None = None) -> fs_pb2.Entry:
        request = fs_pb2.StatRequest(machine=ids.machine(machine), path=_bytes(path))
        if user is not None:
            request.user = user
        return self._client._call(self._client._fs.Stat, request)

    def list(self, machine: str, path: str, *, user: str | None = None) -> Iterator[fs_pb2.Entry]:
        request = fs_pb2.ListRequest(machine=ids.machine(machine), path=_bytes(path))
        if user is not None:
            request.user = user
        call = self._client._open(self._client._fs.List, request, timeout=None)
        yield from self._client._iter(call)

    def mkdir(
        self, machine: str, path: str, *, mode: int | None = None, user: str | None = None
    ) -> fs_pb2.Entry:
        request = fs_pb2.MkdirRequest(machine=ids.machine(machine), path=_bytes(path))
        if mode is not None:
            request.mode = mode
        if user is not None:
            request.user = user
        return self._client._call(self._client._fs.Mkdir, request)

    def remove(
        self, machine: str, path: str, *, recursive: bool = False, user: str | None = None
    ) -> fs_pb2.RemoveAnswer:
        request = fs_pb2.RemoveRequest(
            machine=ids.machine(machine), path=_bytes(path), recursive=recursive
        )
        if user is not None:
            request.user = user
        return self._client._call(self._client._fs.Remove, request)

    def rename(
        self, machine: str, from_: str, to: str, *, overwrite: bool = False, user: str | None = None
    ) -> fs_pb2.Entry:
        request = fs_pb2.RenameRequest(
            machine=ids.machine(machine), to=_bytes(to), overwrite=overwrite
        )
        setattr(request, "from", _bytes(from_))
        if user is not None:
            request.user = user
        return self._client._call(self._client._fs.Rename, request)

    def realpath(self, machine: str, path: str, *, user: str | None = None) -> bytes:
        request = fs_pb2.RealpathRequest(machine=ids.machine(machine), path=_bytes(path))
        if user is not None:
            request.user = user
        answer = self._client._call(self._client._fs.Realpath, request)
        return answer.path


class DiskOperations(_Group):
    """Disks: standalone block storage that outlives its machines."""

    def create(
        self,
        size: int,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
        wait: bool = False,
        timeout: float | None = None,
    ) -> models.Disk:
        answer = self._client._call(
            self._client._disk.Create,
            disk_pb2.CreateRequest(size=size, described=_common.described(name, labels, tags)),
        )
        disk = models.Disk.from_proto(answer)
        return self.ready(disk.id, timeout=timeout) if wait else disk

    def from_image(
        self,
        image: str,
        *,
        name: str | None = None,
        architecture: str | None = None,
        credential: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> models.Disk:
        """Make a boot disk from an OCI image. It may still be making: see :meth:`ready`."""
        request = disk_pb2.FromImageRequest(
            image=image, described=_common.described(name, labels, tags)
        )
        if architecture is not None:
            request.architecture = _common.one_of(
                machine_model.Architecture, "ARCHITECTURE_", architecture, "architecture"
            )
        if credential is not None:
            request.credential = credential
        return models.Disk.from_proto(self._client._call(self._client._disk.FromImage, request))

    def from_url(
        self,
        url: str,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> models.Disk:
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.FromUrl,
                disk_pb2.FromUrlRequest(url=url, described=_common.described(name, labels, tags)),
            )
        )

    def copy(self, disk: str, *, name: str | None = None) -> models.Disk:
        """An instant copy-on-write copy: no time and no space up front."""
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.Copy,
                disk_pb2.CopyRequest(disk=ids.disk(disk), described=_common.described(name)),
            )
        )

    def grow(self, disk: str, size: int) -> models.Disk:
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.Grow, disk_pb2.GrowRequest(disk=ids.disk(disk), size=size)
            )
        )

    def get(self, disk: str) -> models.Disk:
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.Get, disk_pb2.GetRequest(disk=ids.disk(disk))
            )
        )

    def list(
        self,
        *,
        frozen: bool | None = None,
        unused: bool | None = None,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> list[models.Disk]:
        request = disk_pb2.ListRequest(matching=_common.matching(name, labels, tags))
        if frozen is not None:
            request.frozen = frozen
        if unused is not None:
            request.unused = unused
        answer = self._client._call(self._client._disk.List, request)
        return [models.Disk.from_proto(each) for each in answer.disks]

    def update(self, disk: str, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.Update,
                disk_pb2.UpdateRequest(disk=ids.disk(disk), described=_common.described(name)),
            )
        )

    def ready(
        self, disk: str, timeout: float | None = None, *, strict: bool = False
    ) -> models.Disk:
        """Wait until the disk is ready (or can never be), and answer it.

        With ``strict=True``, a disk that can never be ready raises
        ``VirtaxError`` with ``code == "disk-failed"``.
        """
        answer = models.Disk.from_proto(
            self._client._call(
                self._client._disk.Ready,
                disk_pb2.ReadyRequest(disk=ids.disk(disk)),
                timeout=timeout,
            )
        )
        if strict and answer.failed:
            raise VirtaxError(
                Failure("conflict", "disk-failed", answer.failed, {"disk": answer.id})
            )
        return answer

    def remove(self, disk: str) -> disk_pb2.RemoveAnswer:
        return self._client._call(
            self._client._disk.Remove, disk_pb2.RemoveRequest(disk=ids.disk(disk))
        )

    def pin(self, disk: str, *, on: Iterable[str] | None = None) -> models.Disk:
        request = disk_pb2.PinRequest(disk=ids.disk(disk))
        if on:
            request.on.extend(on)
        return models.Disk.from_proto(self._client._call(self._client._disk.Pin, request))

    def unpin(self, disk: str) -> models.Disk:
        return models.Disk.from_proto(
            self._client._call(
                self._client._disk.Unpin, disk_pb2.UnpinRequest(disk=ids.disk(disk))
            )
        )


class PointOperations(_Group):
    """Points: a machine at one instant, memory and disks included."""

    def get(self, point: str) -> models.Point:
        return models.Point.from_proto(
            self._client._call(
                self._client._point.Get, point_pb2.GetRequest(point=ids.point(point))
            )
        )

    def list(
        self,
        *,
        of: str | None = None,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> list[models.Point]:
        request = point_pb2.ListRequest(matching=_common.matching(name, labels, tags))
        if of is not None:
            request.of = ids.machine(of)
        answer = self._client._call(self._client._point.List, request)
        return [models.Point.from_proto(each) for each in answer.points]

    def update(self, point: str, *, name: str | None = None) -> models.Point:
        return models.Point.from_proto(
            self._client._call(
                self._client._point.Update,
                point_pb2.UpdateRequest(point=ids.point(point), described=_common.described(name)),
            )
        )

    def ready(
        self, point: str, timeout: float | None = None, *, strict: bool = False
    ) -> models.Point:
        """Wait until the point is ready (or can never be).

        With ``strict=True``, a point that can never be ready raises
        ``VirtaxError`` with ``code == "point-failed"``.
        """
        answer = models.Point.from_proto(
            self._client._call(
                self._client._point.Ready,
                point_pb2.ReadyRequest(point=ids.point(point)),
                timeout=timeout,
            )
        )
        if strict and answer.failed:
            raise VirtaxError(
                Failure("conflict", "point-failed", answer.failed, {"point": answer.id})
            )
        return answer

    def remove(self, point: str) -> point_pb2.RemoveAnswer:
        return self._client._call(
            self._client._point.Remove, point_pb2.RemoveRequest(point=ids.point(point))
        )

    def pin(self, point: str, *, on: Iterable[str] | None = None) -> models.Point:
        request = point_pb2.PinRequest(point=ids.point(point))
        if on:
            request.on.extend(on)
        return models.Point.from_proto(self._client._call(self._client._point.Pin, request))

    def unpin(self, point: str) -> models.Point:
        return models.Point.from_proto(
            self._client._call(
                self._client._point.Unpin, point_pb2.UnpinRequest(point=ids.point(point))
            )
        )


class NetworkOperations(_Group):
    """Networks: which machines reach each other."""

    def create(
        self,
        *,
        name: str | None = None,
        range: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> models.Network:
        request = network_pb2.CreateRequest(described=_common.described(name, labels, tags))
        if range is not None:
            request.range = range
        return models.Network.from_proto(self._client._call(self._client._network.Create, request))

    def get(self, network: str) -> models.Network:
        return models.Network.from_proto(
            self._client._call(
                self._client._network.Get,
                network_pb2.GetRequest(network=ids.network(network)),
            )
        )

    def list(
        self,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> list[models.Network]:
        answer = self._client._call(
            self._client._network.List,
            network_pb2.ListRequest(matching=_common.matching(name, labels, tags)),
        )
        return [models.Network.from_proto(each) for each in answer.networks]

    def update(self, network: str, *, name: str | None = None) -> models.Network:
        return models.Network.from_proto(
            self._client._call(
                self._client._network.Update,
                network_pb2.UpdateRequest(
                    network=ids.network(network), described=_common.described(name)
                ),
            )
        )

    def remove(self, network: str) -> network_pb2.RemoveAnswer:
        return self._client._call(
            self._client._network.Remove,
            network_pb2.RemoveRequest(network=ids.network(network)),
        )


class RangeOperations(_Group):
    """The public address ranges the cluster operator configured."""

    def list(self) -> list[models.Range]:
        answer = self._client._call(self._client._range.List, range_pb2.ListRequest())
        return [models.Range.from_proto(each) for each in answer.ranges]

    def get(self, range: str) -> models.Range:
        return models.Range.from_proto(
            self._client._call(
                self._client._range.Get, range_pb2.GetRequest(range=range)
            )
        )


class PortOperations(_Group):
    """Public ports: one port of a public address, sent to a machine."""

    def allocate(
        self,
        range: str,
        protocol: str = "tcp",
        *,
        to: tuple[str, str, int] | None = None,
        address: str | None = None,
        port: int | tuple[int, int] | None = None,
        from_: Iterable[str] | None = None,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> models.PublicPort:
        """Take a free port. ``to=(machine_id, "eth0", 8080)`` forwards to it."""
        request = port_pb2.AllocateRequest(
            range=range,
            protocol=_common.one_of(
                ingress_model.Protocol, "PROTOCOL_", protocol, "protocol"
            ),
            described=_common.described(name, labels, tags),
        )
        if to is not None:
            machine, net, inside = to
            request.to.CopyFrom(
                ingress_model.Target(machine=ids.machine(machine), net=net, port=inside)
            )
        if address is not None:
            request.address = address
        if port is not None:
            if isinstance(port, tuple):
                request.port.CopyFrom(
                    model.PortOrRange(ports=model.PortRange(**{"from": port[0], "to": port[1]}))
                )
            else:
                request.port.CopyFrom(model.PortOrRange(port=port))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return models.PublicPort.from_proto(self._client._call(self._client._port.Allocate, request))

    def get(self, port: str) -> models.PublicPort:
        return models.PublicPort.from_proto(
            self._client._call(
                self._client._port.Get, port_pb2.GetRequest(port=ids.port(port))
            )
        )

    def list(
        self,
        *,
        range: str | None = None,
        machine: str | None = None,
        name: str | None = None,
    ) -> list[models.PublicPort]:
        request = port_pb2.ListRequest(matching=_common.matching(name))
        if range is not None:
            request.range = range
        if machine is not None:
            request.machine = ids.machine(machine)
        answer = self._client._call(self._client._port.List, request)
        return [models.PublicPort.from_proto(each) for each in answer.ports]

    def update(self, port: str, *, name: str | None = None) -> models.PublicPort:
        return models.PublicPort.from_proto(
            self._client._call(
                self._client._port.Update,
                port_pb2.UpdateRequest(port=ids.port(port), described=_common.described(name)),
            )
        )

    def point(self, port: str, *, to: tuple[str, str, int] | None = None) -> models.PublicPort:
        """Route the port to a machine, or drop its traffic with no target."""
        request = port_pb2.PointRequest(port=ids.port(port))
        if to is not None:
            machine, net, inside = to
            request.to.CopyFrom(
                ingress_model.Target(machine=ids.machine(machine), net=net, port=inside)
            )
        return models.PublicPort.from_proto(self._client._call(self._client._port.Point, request))

    def allow(self, port: str, from_: Iterable[str] | None = None) -> models.PublicPort:
        """Restrict callers to these blocks; with none, allow everyone."""
        request = port_pb2.AllowRequest(port=ids.port(port))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return models.PublicPort.from_proto(self._client._call(self._client._port.Allow, request))

    def release(self, port: str) -> port_pb2.ReleaseAnswer:
        return self._client._call(
            self._client._port.Release, port_pb2.ReleaseRequest(port=ids.port(port))
        )


class HostOperations(_Group):
    """Hosts: a domain with TLS, routed to a machine."""

    def create(
        self,
        hostname: str,
        *,
        to: tuple[str, int] | None = None,
        mode: str = "http",
        from_: Iterable[str] | None = None,
        wakes: bool = False,
        name: str | None = None,
    ) -> ingress_model.Host:
        request = host_pb2.CreateRequest(hostname=hostname, described=_common.described(name))
        request.mode = _common.one_of(ingress_model.Mode, "MODE_", mode, "mode")
        if to is not None:
            machine, port = to
            request.to.CopyFrom(
                ingress_model.HostTarget(machine=ids.machine(machine), port=port)
            )
        if from_:
            getattr(request, "from").blocks.extend(from_)
        if wakes:
            request.wakes = wakes
        return self._client._call(self._client._host.Create, request)

    def get(self, host: str) -> ingress_model.Host:
        return self._client._call(
            self._client._host.Get, host_pb2.GetRequest(host=ids.host(host))
        )

    def list(
        self, *, machine: str | None = None, certificate: str | None = None
    ) -> list[ingress_model.Host]:
        request = host_pb2.ListRequest()
        if machine is not None:
            request.machine = ids.machine(machine)
        if certificate is not None:
            request.certificate = certificate
        answer = self._client._call(self._client._host.List, request)
        return list(answer.hosts)

    def update(self, host: str, *, name: str | None = None) -> ingress_model.Host:
        return self._client._call(
            self._client._host.Update,
            host_pb2.UpdateRequest(host=ids.host(host), described=_common.described(name)),
        )

    def point(self, host: str, *, to: tuple[str, int] | None = None) -> ingress_model.Host:
        request = host_pb2.PointRequest(host=ids.host(host))
        if to is not None:
            machine, port = to
            request.to.CopyFrom(
                ingress_model.HostTarget(machine=ids.machine(machine), port=port)
            )
        return self._client._call(self._client._host.Point, request)

    def allow(self, host: str, from_: Iterable[str] | None = None) -> ingress_model.Host:
        request = host_pb2.AllowRequest(host=ids.host(host))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return self._client._call(self._client._host.Allow, request)

    def certify(self, host: str, *, issuer: str | None = None) -> ingress_model.Host:
        request = host_pb2.CertifyRequest(host=ids.host(host))
        if issuer is not None:
            request.certificate.issuer = issuer
        return self._client._call(self._client._host.Certify, request)

    def proxy_protocol(self, host: str, on: bool = True) -> ingress_model.Host:
        return self._client._call(
            self._client._host.ProxyProtocol,
            host_pb2.ProxyProtocolRequest(host=ids.host(host), on=on),
        )

    def ready(self, host: str, timeout: float | None = None) -> ingress_model.Host:
        return self._client._call(
            self._client._host.Ready, host_pb2.ReadyRequest(host=ids.host(host)), timeout=timeout
        )

    def remove(self, host: str) -> host_pb2.RemoveAnswer:
        return self._client._call(
            self._client._host.Remove, host_pb2.RemoveRequest(host=ids.host(host))
        )


class ClusterOperations(_Group):
    """The cluster itself: version, nodes, leader, events, totals."""

    def version(self) -> cluster_pb2.VersionAnswer:
        return self._client._call(self._client._cluster.Version, cluster_pb2.VersionRequest())

    def nodes(self) -> cluster_pb2.NodesAnswer:
        return self._client._call(self._client._cluster.Nodes, cluster_pb2.NodesRequest())

    def node(self, name: str) -> cluster_pb2.NodeAnswer:
        return self._client._call(
            self._client._cluster.Node, cluster_pb2.NodeRequest(node=name)
        )

    def join(self, name: str, kind: str, at: str) -> cluster_model.Member:
        """Add a node to the cluster, as its configuration names it."""
        learner = cluster_model.Learner()
        if kind == "worker":
            learner.worker.name = name
            learner.worker.at = at
        elif kind == "ingress":
            learner.ingress.name = name
            learner.ingress.at = at
        else:
            raise ValueError(f"a node is a worker or an ingress, not {kind!r}")
        return self._client._call(
            self._client._cluster.Join, cluster_pb2.JoinRequest(node=learner)
        )

    def drain(self, node: str) -> cluster_model.Member:
        """Move a node's machines elsewhere and stop placing new ones on it."""
        return self._client._call(
            self._client._cluster.Drain, cluster_pb2.DrainRequest(node=node)
        )

    def undrain(self, node: str) -> cluster_model.Member:
        return self._client._call(
            self._client._cluster.Undrain, cluster_pb2.UndrainRequest(node=node)
        )

    def exclude(self, node: str) -> cluster_model.Member:
        """Keep new machines off a node without moving what runs there."""
        return self._client._call(
            self._client._cluster.Exclude, cluster_pb2.ExcludeRequest(node=node)
        )

    def include(self, node: str) -> cluster_model.Member:
        return self._client._call(
            self._client._cluster.Include, cluster_pb2.IncludeRequest(node=node)
        )

    def leave(self, node: str) -> cluster_pb2.LeaveAnswer:
        return self._client._call(
            self._client._cluster.Leave, cluster_pb2.LeaveRequest(node=node)
        )

    def leadership(self) -> Iterator[cluster_pb2.LeadershipAnswer]:
        call = self._client._open(
            self._client._cluster.Leadership, cluster_pb2.LeadershipRequest(), timeout=None
        )
        try:
            yield from self._client._iter(call)
        finally:
            call.cancel()

    def leader(self, timeout: float | None = None) -> cluster_pb2.LeadershipAnswer:
        """The current leader, read from the stream of leader changes."""
        follower: Follower[cluster_pb2.LeadershipAnswer] = Follower(
            self._client._open(
                self._client._cluster.Leadership,
                cluster_pb2.LeadershipRequest(),
                timeout=None,
            )
        )
        try:
            try:
                first: cluster_pb2.LeadershipAnswer = follower.next(timeout=timeout)
            except _NoEvent:
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        f"no leader answer within {timeout}s",
                    )
                ) from None
            except StopIteration:
                raise VirtaxError(
                    Failure("unavailable", "no-leader", "the leadership stream ended")
                ) from None
            return first
        finally:
            follower.close()

    def events(
        self,
        *,
        machine: str | None = None,
        node: str | None = None,
        after: int | None = None,
        follow: bool = True,
        resume: bool = False,
        timeout: float | None = None,
    ) -> Iterator[cluster_pb2.Event]:
        """What happens in the cluster, as it happens.

        With ``resume=True`` and ``follow=True``, a stream that ends or fails
        with ``unavailable`` is opened again from the last event seen, so a
        control node restarting does not end the watch. ``timeout`` bounds the
        whole call, reopens included.
        """
        position = after
        first = True
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            request = cluster_pb2.EventsRequest(follow=follow)
            if machine is not None:
                request.machine = ids.machine(machine)
            if node is not None:
                request.node = node
            if position is not None:
                request.after = position
            elif not first:
                # A reopen with nothing consumed yet replays from the start.
                request.after = 0
            first = False
            remaining = None if deadline is None else deadline - time.monotonic()
            if remaining is not None and remaining <= 0:
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        f"the events did not end within {timeout}s",
                    )
                )
            try:
                call = self._client._open(
                    self._client._cluster.Events, request, timeout=remaining
                )
                try:
                    for event in self._client._iter(call):
                        position = event.at
                        yield event
                finally:
                    call.cancel()
            except VirtaxError as error:
                expired = deadline is not None and time.monotonic() >= deadline
                if expired and error.failure.class_ == "unavailable":
                    raise VirtaxError(
                        Failure(
                            "unavailable",
                            "timed-out",
                            f"the events did not end within {timeout}s",
                        )
                    ) from None
                if not (resume and follow and error.failure.class_ == "unavailable"):
                    raise
                time.sleep(0.1)
                continue
            if not (resume and follow):
                return
            time.sleep(0.1)

    def totals(self) -> cluster_pb2.Totals:
        return self._client._call(self._client._cluster.Totals, cluster_pb2.TotalsRequest())

    def pool(self) -> cluster_pb2.PoolAnswer:
        return self._client._call(self._client._cluster.Pool, cluster_pb2.PoolRequest())


class GuestServiceOperations(_Group):
    """The guest services the cluster defines."""

    def get(self, service: str) -> services_model.GuestService:
        return self._client._call(
            self._client._guest_service.Get, guest_service_pb2.GetRequest(service=service)
        )

    def list(self) -> list[services_model.GuestService]:
        answer = self._client._call(
            self._client._guest_service.List, guest_service_pb2.ListRequest()
        )
        return list(answer.guest_services)


class HostServiceOperations(_Group):
    """The host services the cluster defines."""

    def get(self, service: str) -> services_model.HostService:
        return self._client._call(
            self._client._host_service.Get, host_service_pb2.GetRequest(service=service)
        )

    def list(self) -> list[services_model.HostService]:
        answer = self._client._call(
            self._client._host_service.List, host_service_pb2.ListRequest()
        )
        return list(answer.host_services)


class AccessOperations(_Group):
    """Who you are, and the API keys you make."""

    def me(self) -> access_pb2.MeAnswer:
        return self._client._call(self._client._access.Me, access_pb2.MeRequest())

    def provider(self) -> access_pb2.ProviderAnswer:
        return self._client._call(
            self._client._access.Provider, access_pb2.ProviderRequest()
        )

    def begin(self) -> access_pb2.BeginAnswer:
        return self._client._call(self._client._access.Begin, access_pb2.BeginRequest())

    def finish(self, attempt: str, answer: str) -> access_pb2.Session:
        return self._client._call(
            self._client._access.Finish,
            access_pb2.FinishRequest(attempt=attempt, answer=answer),
        )

    def pair(self, what: str | None = None) -> access_pb2.PairAnswer:
        request = access_pb2.PairRequest()
        if what is not None:
            request.what = what
        return self._client._call(self._client._access.Pair, request)

    def pairing(self, code: str) -> access_pb2.PairingAnswer:
        return self._client._call(
            self._client._access.Pairing, access_pb2.PairingRequest(code=code)
        )

    def approve(self, code: str) -> access_pb2.ApproveAnswer:
        return self._client._call(
            self._client._access.Approve, access_pb2.ApproveRequest(code=code)
        )

    def paired(self, pairing: str) -> access_pb2.Session:
        return self._client._call(
            self._client._access.Paired, access_pb2.PairedRequest(pairing=pairing)
        )

    def sign_out(self) -> access_pb2.SignOutAnswer:
        return self._client._call(
            self._client._access.SignOut, access_pb2.SignOutRequest()
        )

    def get_key(self, key: str) -> cluster_access_model.ApiKey:
        return self._client._call(
            self._client._access.GetKey, access_pb2.GetKeyRequest(key=ids.key(key))
        )

    def update_key(
        self,
        key: str,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> cluster_access_model.ApiKey:
        return self._client._call(
            self._client._access.UpdateKey,
            access_pb2.UpdateKeyRequest(
                key=ids.key(key), described=_common.described(name, labels, tags)
            ),
        )

    def create_key(
        self, name: str | None = None, *, expires: datetime | None = None
    ) -> access_pb2.CreateKeyAnswer:
        request = access_pb2.CreateKeyRequest()
        if name is not None:
            request.described.name = name
        if expires is not None:
            request.expires.FromDatetime(expires)
        return self._client._call(self._client._access.CreateKey, request)

    def list_keys(self) -> access_pb2.ListKeysAnswer:
        return self._client._call(self._client._access.ListKeys, access_pb2.ListKeysRequest())

    def revoke_key(self, key: str) -> access_pb2.RevokeKeyAnswer:
        return self._client._call(
            self._client._access.RevokeKey, access_pb2.RevokeKeyRequest(key=ids.key(key))
        )


class SecretOperations(_Group):
    """Secret stores: values go in, and never come back out."""

    def ref(self, store: str, name: str) -> model.SecretRef:
        """A reference to inject as an environment variable or a file."""
        return model.SecretRef(store=ids.secret_store(store), name=name)

    def create_store(
        self, *, name: str | None = None, secrets: Mapping[str, str] | None = None
    ) -> Any:
        request = secret_pb2.CreateStoreRequest(described=_common.described(name))
        for key, value in (secrets or {}).items():
            request.secrets[key] = value.encode()
        return self._client._call(self._client._secret.CreateStore, request)

    def get_store(self, store: str) -> Any:
        return self._client._call(
            self._client._secret.GetStore,
            secret_pb2.GetStoreRequest(store=ids.secret_store(store)),
        )

    def update_store(self, store: str, *, name: str | None = None) -> Any:
        return self._client._call(
            self._client._secret.UpdateStore,
            secret_pb2.UpdateStoreRequest(
                store=ids.secret_store(store), described=_common.described(name)
            ),
        )

    def remove_store(self, store: str) -> Any:
        return self._client._call(
            self._client._secret.RemoveStore,
            secret_pb2.RemoveStoreRequest(store=ids.secret_store(store)),
        )

    def set_all(self, store: str, secrets: Mapping[str, str]) -> Any:
        return self._client._call(
            self._client._secret.SetAll,
            secret_pb2.SetAllRequest(
                store=ids.secret_store(store),
                secrets={name: value.encode() for name, value in secrets.items()},
            ),
        )

    def remove(self, store: str, name: str) -> Any:
        return self._client._call(
            self._client._secret.Remove,
            secret_pb2.RemoveRequest(secret=self.ref(store, name)),
        )

    def get(self, store: str, name: str) -> Any:
        return self._client._call(
            self._client._secret.Get, secret_pb2.GetRequest(secret=self.ref(store, name))
        )

    def list(self, store: str) -> Any:
        return self._client._call(
            self._client._secret.List, secret_pb2.ListRequest(store=ids.secret_store(store))
        )

    def list_stores(self) -> Any:
        return self._client._call(self._client._secret.ListStores, secret_pb2.ListStoresRequest())

    def set(self, store: str, name: str, value: str) -> Any:
        return self._client._call(
            self._client._secret.Set,
            secret_pb2.SetRequest(
                secret=model.SecretRef(store=ids.secret_store(store), name=name),
                value=value.encode(),
            ),
        )


class ImageOperations(_Group):
    """The boot disks a machine starts from, ready to boot."""

    def oci(
        self,
        image: str,
        *,
        name: str | None = None,
        architecture: str | None = None,
        timeout: float | None = None,
    ) -> models.Disk:
        """A ready boot disk from an OCI image."""
        disk = self._client.disk.from_image(image, name=name, architecture=architecture)
        return self._client.disk.ready(disk.id, timeout=timeout, strict=True)

    def efi(self, url: str, *, name: str | None = None, timeout: float | None = None) -> models.Disk:
        """A ready boot disk from a raw image URL, for an ``efi`` machine."""
        disk = self._client.disk.from_url(url, name=name)
        return self._client.disk.ready(disk.id, timeout=timeout)

    def point(self, point: str, *, name: str | None = None) -> models.Disk:
        """A ready copy of a point's boot disk, to start a machine from the point."""
        given = self._client.point.ready(point, strict=True)
        boot = given.disks.get("boot")
        if boot is None:
            raise VirtaxError(
                Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": given.id})
            )
        copy = self._client.disk.copy(boot, name=name or f"boot of {given.name or given.id}")
        return self._client.disk.ready(copy.id)


def _bytes(text: str | bytes) -> bytes:
    return text.encode() if isinstance(text, str) else text


class GatewayOperations(_Group):
    """SSH gateways: SSH into an oci machine with no sshd inside it."""

    def create(
        self,
        range: str,
        *,
        to: str | None = None,
        address: str | None = None,
        port: int | tuple[int, int] | None = None,
        from_: Iterable[str] | None = None,
        keys: Iterable[str | gateway_pb2.GatewayKey] = (),
        name: str | None = None,
    ) -> ingress_model.Gateway:
        request = gateway_pb2.CreateRequest(range=range, described=_common.described(name))
        if address is not None:
            request.address = address
        if port is not None:
            if isinstance(port, tuple):
                request.port.CopyFrom(
                    model.PortOrRange(ports=model.PortRange(**{"from": port[0], "to": port[1]}))
                )
            else:
                request.port.CopyFrom(model.PortOrRange(port=port))
        if to is not None:
            request.to = ids.machine(to)
        if from_:
            getattr(request, "from").blocks.extend(from_)
        for key in keys:
            request.keys.append(
                key if isinstance(key, gateway_pb2.GatewayKey) else gateway_pb2.GatewayKey(key=key)
            )
        return self._client._call(self._client._gateway.Create, request)

    def get(self, gateway: str) -> ingress_model.Gateway:
        return self._client._call(
            self._client._gateway.Get, gateway_pb2.GetRequest(gateway=ids.gateway(gateway))
        )

    def list(
        self,
        *,
        range: str | None = None,
        machine: str | None = None,
        name: str | None = None,
    ) -> list[ingress_model.Gateway]:
        request = gateway_pb2.ListRequest(matching=_common.matching(name))
        if range is not None:
            request.range = range
        if machine is not None:
            request.machine = ids.machine(machine)
        answer = self._client._call(self._client._gateway.List, request)
        return list(answer.gateways)

    def update(self, gateway: str, *, name: str | None = None) -> ingress_model.Gateway:
        return self._client._call(
            self._client._gateway.Update,
            gateway_pb2.UpdateRequest(
                gateway=ids.gateway(gateway), described=_common.described(name)
            ),
        )

    def point(self, gateway: str, *, to: str | None = None) -> ingress_model.Gateway:
        request = gateway_pb2.PointRequest(gateway=ids.gateway(gateway))
        if to is not None:
            request.to = ids.machine(to)
        return self._client._call(self._client._gateway.Point, request)

    def allow(self, gateway: str, from_: Iterable[str] | None = None) -> ingress_model.Gateway:
        request = gateway_pb2.AllowRequest(gateway=ids.gateway(gateway))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return self._client._call(self._client._gateway.Allow, request)

    def authorize(
        self,
        gateway: str,
        key: str,
        *,
        users: Iterable[str] = (),
        name: str | None = None,
    ) -> ingress_model.SshKey:
        request = gateway_pb2.AuthorizeRequest(
            gateway=ids.gateway(gateway), key=key, described=_common.described(name)
        )
        request.users.extend(users)
        return self._client._call(self._client._gateway.Authorize, request)

    def revoke(self, gateway: str, key: str) -> gateway_pb2.RevokeAnswer:
        return self._client._call(
            self._client._gateway.Revoke,
            gateway_pb2.RevokeRequest(gateway=ids.gateway(gateway), key=key),
        )

    def remove(self, gateway: str) -> gateway_pb2.RemoveAnswer:
        return self._client._call(
            self._client._gateway.Remove, gateway_pb2.RemoveRequest(gateway=ids.gateway(gateway))
        )


class ZoneOperations(_Group):
    """DNS zones the cluster answers for, and their records."""

    def create(self, domain: str, *, name: str | None = None) -> ingress_model.Zone:
        return self._client._call(
            self._client._zone.Create,
            zone_pb2.CreateRequest(domain=domain, described=_common.described(name)),
        )

    def get(self, zone: str) -> ingress_model.Zone:
        return self._client._call(
            self._client._zone.Get, zone_pb2.GetRequest(zone=ids.zone(zone))
        )

    def list(self) -> list[ingress_model.Zone]:
        answer = self._client._call(self._client._zone.List, zone_pb2.ListRequest())
        return list(answer.zones)

    def update(self, zone: str, *, name: str | None = None) -> ingress_model.Zone:
        return self._client._call(
            self._client._zone.Update,
            zone_pb2.UpdateRequest(zone=ids.zone(zone), described=_common.described(name)),
        )

    def set(
        self,
        zone: str,
        name: str,
        kind: str,
        values: Iterable[str],
        *,
        ttl: int = 0,
    ) -> ingress_model.Zone:
        request = zone_pb2.SetRequest(
            zone=ids.zone(zone),
            name=name,
            kind=_common.one_of(ingress_model.RecordKind, "RECORD_KIND_", kind, "kind"),
            ttl=ttl,
        )
        request.values.extend(values)
        return self._client._call(self._client._zone.Set, request)

    def unset(self, zone: str, name: str, kind: str) -> ingress_model.Zone:
        return self._client._call(
            self._client._zone.Unset,
            zone_pb2.UnsetRequest(
                zone=ids.zone(zone),
                name=name,
                kind=_common.one_of(ingress_model.RecordKind, "RECORD_KIND_", kind, "kind"),
            ),
        )

    def remove(self, zone: str) -> zone_pb2.RemoveAnswer:
        return self._client._call(
            self._client._zone.Remove, zone_pb2.RemoveRequest(zone=ids.zone(zone))
        )


class CertificateOperations(_Group):
    """Certificates hosts show: given from secrets, or issued."""

    def given(
        self,
        certificate: model.SecretRef,
        key: model.SecretRef,
        *,
        name: str | None = None,
    ) -> ingress_model.Certificate:
        return self._client._call(
            self._client._certificate.Given,
            certificate_pb2.GivenRequest(
                certificate=certificate, key=key, described=_common.described(name)
            ),
        )

    def issue(
        self,
        hostnames: Iterable[str],
        issuer: str,
        *,
        name: str | None = None,
    ) -> ingress_model.Certificate:
        request = certificate_pb2.IssueRequest(
            issuer=issuer, described=_common.described(name)
        )
        request.hostnames.extend(hostnames)
        return self._client._call(self._client._certificate.Issue, request)

    def get(self, certificate: str) -> ingress_model.Certificate:
        return self._client._call(
            self._client._certificate.Get,
            certificate_pb2.GetRequest(certificate=ids.certificate(certificate)),
        )

    def list(
        self, *, issuer: str | None = None, covering: str | None = None
    ) -> list[ingress_model.Certificate]:
        request = certificate_pb2.ListRequest()
        if issuer is not None:
            request.issuer = issuer
        if covering is not None:
            request.covering = covering
        answer = self._client._call(self._client._certificate.List, request)
        return list(answer.certificates)

    def update(self, certificate: str, *, name: str | None = None) -> ingress_model.Certificate:
        return self._client._call(
            self._client._certificate.Update,
            certificate_pb2.UpdateRequest(
                certificate=ids.certificate(certificate), described=_common.described(name)
            ),
        )

    def ready(self, certificate: str, timeout: float | None = None) -> ingress_model.Certificate:
        return self._client._call(
            self._client._certificate.Ready,
            certificate_pb2.ReadyRequest(certificate=ids.certificate(certificate)),
            timeout=timeout,
        )

    def renew(self, certificate: str) -> ingress_model.Certificate:
        return self._client._call(
            self._client._certificate.Renew,
            certificate_pb2.RenewRequest(certificate=ids.certificate(certificate)),
        )

    def remove(self, certificate: str) -> certificate_pb2.RemoveAnswer:
        return self._client._call(
            self._client._certificate.Remove,
            certificate_pb2.RemoveRequest(certificate=ids.certificate(certificate)),
        )


class IssuerOperations(_Group):
    """Who can issue certificates."""

    def get(self, issuer: str) -> issuer_pb2.GetAnswer:
        return self._client._call(
            self._client._issuer.Get, issuer_pb2.GetRequest(issuer=issuer)
        )

    def list(self) -> issuer_pb2.ListAnswer:
        return self._client._call(self._client._issuer.List, issuer_pb2.ListRequest())


class RegistryOperations(_Group):
    """Sign-ins for private image registries."""

    def create(
        self,
        registry: str,
        username: str,
        *,
        password: str | None = None,
        secret: model.SecretRef | None = None,
        name: str | None = None,
    ) -> model.RegistryCredential:
        request = registry_pb2.CreateRequest(
            registry=registry, username=username, described=_common.described(name)
        )
        if secret is not None:
            request.secret.CopyFrom(secret)
        elif password is not None:
            request.text = password
        return self._client._call(self._client._registry.Create, request)

    def get(self, credential: str) -> model.RegistryCredential:
        return self._client._call(
            self._client._registry.Get,
            registry_pb2.GetRequest(credential=ids.registry_credential(credential)),
        )

    def list(self, *, registry: str | None = None) -> list[model.RegistryCredential]:
        request = registry_pb2.ListRequest()
        if registry is not None:
            request.registry = registry
        answer = self._client._call(self._client._registry.List, request)
        return list(answer.credentials)

    def update(
        self,
        credential: str,
        *,
        username: str | None = None,
        password: str | None = None,
        secret: model.SecretRef | None = None,
        name: str | None = None,
    ) -> model.RegistryCredential:
        request = registry_pb2.UpdateRequest(
            credential=ids.registry_credential(credential), described=_common.described(name)
        )
        if username is not None:
            request.username = username
        if secret is not None:
            request.secret.CopyFrom(secret)
        elif password is not None:
            request.text = password
        return self._client._call(self._client._registry.Update, request)

    def remove(self, credential: str) -> registry_pb2.RemoveAnswer:
        return self._client._call(
            self._client._registry.Remove,
            registry_pb2.RemoveRequest(credential=ids.registry_credential(credential)),
        )


class LicenseOperations(_Group):
    """The cluster's license: the text goes in, and never comes back out."""

    def install(self, text: str) -> license_pb2.LicenseSeen:
        return self._client._call(
            self._client._license.Install, license_pb2.InstallRequest(text=text)
        )

    def get(self) -> license_pb2.LicenseSeen:
        return self._client._call(self._client._license.Get, license_pb2.GetRequest())

    def remove(self) -> license_pb2.LicenseSeen:
        return self._client._call(self._client._license.Remove, license_pb2.RemoveRequest())


class UsageOperations(_Group):
    """The usage report the cluster sends boxd, and whether it sends it."""

    def get(self) -> usage_reports_pb2.Reporting:
        return self._client._call(self._client._usage.Get, usage_reports_pb2.GetRequest())


def _pieces(input: bytes | Iterable[bytes] | None) -> Iterator[bytes]:
    if input is None:
        return
    data = input.read() if hasattr(input, "read") else input
    if isinstance(data, bytes):
        yield from _common.chunks(data)
    else:
        yield from data


def _read_written(call, client: Client) -> models.ExecResult:
    output, errors = bytearray(), bytearray()
    code: int | None = None
    signal: str | None = None
    for written in client._iter(call):
        which = written.WhichOneof("written")
        if which == "output":
            output += written.output
        elif which == "errors":
            errors += written.errors
        elif which == "exited":
            if written.exited.WhichOneof("exited") == "code":
                code = written.exited.code
            else:
                signal = written.exited.signal
    return models.ExecResult(bytes(output), bytes(errors), code, signal)
