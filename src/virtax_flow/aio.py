"""The async client.

``await connect()`` or ``AsyncClient(...)``; use ``async with``. The groups
and words match the sync client: ``client.machine.create(...)`` and so on,
each awaited, and streams read with ``async for``.
"""

from __future__ import annotations

import asyncio
import builtins
import logging
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from typing import Any, cast

import grpc

from . import _common, ids, models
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

try:  # grpcio 1.86+: send on a bidi call without ending the read side on a refused send.
    from grpc._cython import cygrpc as _cygrpc
except ImportError:  # pragma: no cover - another grpcio layout uses the generator fallback
    _cygrpc = None

_REFUSED_SEND: tuple[type[BaseException], ...] = tuple(
    found for found in (getattr(_cygrpc, "InternalError", None),) if isinstance(found, type)
)

_DEFAULT = object()
# How long a wait blocks on the event stream before asking the phase again
# lives in _common.RECHECK, shared with the sync client.


async def _started(call, timeout: float = 10.0) -> None:
    """Wait until the server has started a stream, so its cursor is fixed."""
    ask = getattr(call, "initial_metadata", None)
    if ask is None:
        return
    try:
        await asyncio.wait_for(ask(), timeout)
    except asyncio.TimeoutError:
        call.cancel()
        raise VirtaxError(
            Failure(
                "unavailable",
                "timed-out",
                f"the cluster's events did not start within {timeout} s",
            )
        ) from None
    except grpc.RpcError as error:
        call.cancel()
        raise from_rpc_error(error) from None
    except BaseException:
        call.cancel()
        raise


class AsyncClient:
    """A connection to one Virtax cluster, for ``asyncio`` programs."""

    def __init__(
        self,
        endpoint: str | None = None,
        api_key: str | None = None,
        ca: bytes | None = None,
        *,
        channel: grpc.aio.Channel | None = None,
        timeout: float | None = 60.0,
        retry: Retry | None = None,
        follow_leader: bool = False,
        user_agent: str | None = None,
        channel_options: Iterable[tuple[str, str]] = (),
        interceptors: Sequence[grpc.aio.ClientInterceptor] = (),
    ):
        self._endpoint, key, ca_bytes = resolve(endpoint, api_key, ca)
        self._ca = ca_bytes
        self._retry = retry or Retry()
        self._follow_leader = follow_leader
        self._user_agent = user_agent or f"virtax-python/{__version__}"
        self._log = logging.getLogger("virtax")
        self._lock = asyncio.Lock()
        self._interceptors = tuple(interceptors)
        self._channel_options = tuple(channel_options)
        self._older: list[grpc.aio.Channel] = []
        if channel is None:
            channel = _make_channel(
                self._endpoint, ca_bytes, channel_options, self._interceptors
            )
        self._channel = channel
        self._metadata: tuple[tuple[str, str], ...] = (("user-agent", self._user_agent),)
        if key:
            self._metadata = (("authorization", f"Bearer {key}"), *self._metadata)
        self._timeout = timeout
        self._bind()
        self.machine = AsyncMachineOperations(self)
        self.disk = AsyncDiskOperations(self)
        self.point = AsyncPointOperations(self)
        self.network = AsyncNetworkOperations(self)
        self.port = AsyncPortOperations(self)
        self.range = AsyncRangeOperations(self)
        self.cluster = AsyncClusterOperations(self)
        self.guest_service = AsyncGuestServiceOperations(self)
        self.host_service = AsyncHostServiceOperations(self)
        self.host = AsyncHostOperations(self)
        self.secret = AsyncSecretOperations(self)
        self.access = AsyncAccessOperations(self)
        self.gateway = AsyncGatewayOperations(self)
        self.zone = AsyncZoneOperations(self)
        self.certificate = AsyncCertificateOperations(self)
        self.issuer = AsyncIssuerOperations(self)
        self.registry = AsyncRegistryOperations(self)
        self.license = AsyncLicenseOperations(self)
        self.usage = AsyncUsageOperations(self)
        self.image = AsyncImageOperations(self)

    @property
    def endpoint(self) -> Endpoint:
        """Where this client connects."""
        return self._endpoint

    def _bind(self) -> None:
        channel = self._channel
        self._machine = machine_pb2_grpc.MachineStub(channel)
        self._disk = disk_pb2_grpc.DiskStub(channel)
        self._point = point_pb2_grpc.PointStub(channel)
        self._network = network_pb2_grpc.NetworkStub(channel)
        self._port = port_pb2_grpc.PortStub(channel)
        self._range = range_pb2_grpc.RangeStub(channel)
        self._cluster = cluster_pb2_grpc.ClusterStub(channel)
        self._guest_service = guest_service_pb2_grpc.GuestServiceStub(channel)
        self._host_service = host_service_pb2_grpc.HostServiceStub(channel)
        self._inside = inside_pb2_grpc.InsideStub(channel)
        self._fs = fs_pb2_grpc.FsStub(channel)
        self._host = host_pb2_grpc.HostStub(channel)
        self._secret = secret_pb2_grpc.SecretStub(channel)
        self._access = access_pb2_grpc.AccessStub(channel)
        self._gateway = gateway_pb2_grpc.GatewayStub(channel)
        self._zone = zone_pb2_grpc.ZoneStub(channel)
        self._certificate = certificate_pb2_grpc.CertificateStub(channel)
        self._issuer = issuer_pb2_grpc.IssuerStub(channel)
        self._registry = registry_pb2_grpc.RegistryCredentialStub(channel)
        self._license = license_pb2_grpc.LicenseStub(channel)
        self._usage = usage_reports_pb2_grpc.UsageReportsStub(channel)
        # As in the sync client: stub methods are callable objects, so keep a
        # map from each to its (stub attribute, name) for a retry after a
        # leader switch.
        names: dict = getattr(self, "_method_names", {})
        for stub_name in (
            "_machine", "_disk", "_point", "_network", "_port", "_range", "_cluster",
            "_guest_service", "_host_service", "_inside", "_fs", "_host", "_secret",
            "_access", "_gateway", "_zone", "_certificate", "_issuer", "_registry",
            "_license", "_usage",
        ):
            stub = getattr(self, stub_name)
            for attribute in dir(stub):
                if attribute.startswith("_"):
                    continue
                value = getattr(stub, attribute)
                if callable(value):
                    names[value] = (stub_name, attribute)
        self._method_names = names

    def _fresh(self, method):
        found = getattr(self, "_method_names", {}).get(method)
        if found is None:
            return method
        stub_name, attribute = found
        return getattr(getattr(self, stub_name), attribute)

    async def _retrying(self, method, attempt, retry: bool = True, await_result: bool = True):
        tries = 0
        followed = False
        while True:
            try:
                answer = attempt(method)
                return await answer if await_result else answer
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
                        switched = await self.follow_leader() is not None
                    except VirtaxError as leader_error:
                        self._log.warning("leader fallback failed: %s", leader_error)
                    if switched:
                        method = self._fresh(method)
                if (
                    not retry
                    or tries + 1 >= self._retry.attempts
                    or failure.code not in self._retry.retry_on
                ):
                    raise failure from None
                delay = self._retry.delay(tries)
                self._log.info("retrying after %s in %.2fs", failure.code, delay)
                await asyncio.sleep(delay)
                tries += 1

    async def _call(self, method, request, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        return await self._retrying(
            method,
            lambda current: current(request, metadata=self._metadata, timeout=given),
        )

    async def _open(self, method, request, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        return await self._retrying(
            method,
            lambda current: current(request, metadata=self._metadata, timeout=given),
            await_result=False,
        )

    async def _stream(self, method, request, timeout: Any = _DEFAULT) -> AsyncIterator[Any]:
        call = await self._open(method, request, timeout)
        try:
            async for message in call:
                yield message
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None
        finally:
            call.cancel()

    async def _bidi(self, method, requests, timeout: Any = _DEFAULT):
        given = self._timeout if timeout is _DEFAULT else timeout
        return await self._retrying(
            method,
            lambda current: current(requests, metadata=self._metadata, timeout=given),
            retry=False,
            await_result=False,
        )

    async def wait_for_ready(self, resource: str, timeout: float | None = None):
        """Wait for a disk or a point, by its id, and answer it."""
        kind = ids.kind(resource)
        if kind == "disk":
            return await self.disk.ready(resource, timeout=timeout)
        if kind == "point":
            return await self.point.ready(resource, timeout=timeout)
        raise ids.InvalidId(f"not something that becomes ready: {resource!r}")

    async def follow_leader(self, timeout: float = 5.0) -> str | None:
        """Ask the cluster which control node leads, and connect to it.

        The leader's address is read from ``Cluster/Leadership`` (a stream
        that needs no key), and the client reconnects to it. Returns the new
        gRPC target, or ``None`` if the cluster named no leader.

        The leader is a control node, so the new channel is plaintext even
        when the first endpoint was an https ingress: that is the same
        control-node channel a bare ``host:7400`` endpoint uses, and the key
        travels there as it does on any such endpoint.
        """
        async def leadership():
            call = self._cluster.Leadership(
                cluster_pb2.LeadershipRequest(), metadata=self._metadata, timeout=timeout
            )
            try:
                return await call.read()
            finally:
                call.cancel()

        try:
            answer = await leadership()
        except (grpc.RpcError, ValueError):
            fresh = _make_channel(
                self._endpoint, self._ca, self._channel_options, self._interceptors
            )
            try:
                self._cluster = cluster_pb2_grpc.ClusterStub(fresh)
                answer = await leadership()
            except grpc.RpcError as error:
                raise from_rpc_error(error) from None
            finally:
                self._cluster = cluster_pb2_grpc.ClusterStub(self._channel)
                await fresh.close()
        if not isinstance(answer, cluster_pb2.LeadershipAnswer):
            return None
        leader = answer.leader.at
        if not leader:
            return None
        target = leader if ":" in leader else f"{leader}:7400"
        async with self._lock:
            if target != self._endpoint.target:
                endpoint = Endpoint(target, False)
                channel = _make_channel(
                    endpoint, self._ca, self._channel_options, self._interceptors
                )
                self._older.append(self._channel)
                self._channel = channel
                self._endpoint = endpoint
                self._bind()
                self._log.info("now connected to the leader at %s", target)
        return target

    async def close(self) -> None:
        await self._channel.close()
        for channel in self._older:
            await channel.close()

    async def __aenter__(self) -> AsyncClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()


def _make_channel(
    endpoint: Endpoint,
    ca: bytes | None,
    options: Iterable[tuple[str, str]],
    interceptors: Sequence[grpc.aio.ClientInterceptor] = (),
) -> grpc.aio.Channel:
    given = list(options)
    if endpoint.authority:
        given.append(("grpc.ssl_target_name_override", endpoint.authority))
    credentials = endpoint.credentials(ca)
    hooks = list(interceptors) or None
    if credentials is None:
        return grpc.aio.insecure_channel(
            endpoint.target, options=given or None, interceptors=hooks
        )
    return grpc.aio.secure_channel(
        endpoint.target, credentials, options=given or None, interceptors=hooks
    )


async def connect(
    endpoint: str | None = None,
    api_key: str | None = None,
    ca: bytes | None = None,
    *,
    timeout: float | object | None = _DEFAULT,
    retry: Retry | None = None,
    follow_leader: bool | None = None,
    user_agent: str | None = None,
    interceptors: Sequence[grpc.aio.ClientInterceptor] = (),
    channel_options: Iterable[tuple[str, str]] = (),
    config: ClientConfig | None = None,
) -> AsyncClient:
    """An async client for the cluster at ``endpoint`` (or ``VIRTAX_API``).

    Takes the same configuration as the sync :func:`virtax_flow.connect`.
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
    return AsyncClient(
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


class _AsyncGroup:
    def __init__(self, client: AsyncClient):
        self._client = client


class AsyncMachineOperations(_AsyncGroup):
    class Device:
        net = staticmethod(_common.net_device)
        block = staticmethod(_common.block_device)

    device = Device

    @property
    def fs(self) -> AsyncFsOperations:
        """Files inside machines, through the API."""
        return AsyncFsOperations(self._client)

    async def create(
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
        if from_ is None and point is None:
            raise ValueError("give from_ (a disk or point id) or point=")
        if from_ is not None and ids.kind(from_) == "point" and point is None:
            point, from_ = from_, None
        if point is not None and any(
            given is not None for given in (cpus, memory, most_cpus, most_memory)
        ):
            raise ValueError("a machine from a point takes the point's size: no cpus or memory")
        if point is not None and from_ is None:
            from_ = point_disk or (await self._client.image.point(point)).id
        if from_ is None:
            raise ValueError("a machine from a point needs the point's boot disk copy")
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
            point_info = await self._client.point.get(point)
            devices = _common.point_devices(point_info.raw, point_disks)
            derived_devices = True
        request = machine_pb2.CreateRequest(
            start=start, described=_common.described(name, labels, tags)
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
        placed = await self._client._call(self._client._machine.Create, request)
        machine = models.Machine.from_proto(placed)
        if wait:
            return await self.until(machine.id, "running", timeout=timeout)
        return machine

    async def _get(self, machine: str, timeout: Any = _DEFAULT) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Get,
            machine_pb2.GetRequest(machine=ids.machine(machine)),
            timeout=timeout,
        )
        return models.Machine.from_proto(answer)

    async def get(self, machine: str) -> models.Machine:
        return await self._get(machine)

    async def list(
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
        answer = await self._client._call(self._client._machine.List, request)
        return [models.Machine.from_proto(each) for each in answer.machines]

    async def start(self, machine: str):
        return await self._client._call(
            self._client._machine.Start, machine_pb2.StartRequest(machine=ids.machine(machine))
        )

    async def stop(
        self, machine: str, *, force: bool = False, grace: float | None = None
    ):
        request = machine_pb2.StopRequest(machine=ids.machine(machine), force=force)
        if grace is not None:
            request.grace = int(grace)
        return await self._client._call(self._client._machine.Stop, request)

    async def remove(self, machine: str, *, disks: str | None = None):
        if disks not in (None, "none", "boot", "all"):
            raise ValueError("disks is 'boot', 'all' or 'none'")
        answer = await self._client._call(
            self._client._machine.Remove,
            machine_pb2.RemoveRequest(machine=ids.machine(machine)),
        )
        if disks in (None, "none"):
            return answer
        wanted = list(answer.left)
        failures: list[VirtaxError] = []
        for index, disk in reversed(list(enumerate(wanted))):
            if disks == "boot" and index != 0:
                continue
            try:
                await self._client.disk.remove(disk)
            except VirtaxError as error:
                failures.append(error)
        if failures:
            raise failures[0]
        return answer

    async def until(
        self, machine: str, phase: str, timeout: float | None = None
    ) -> models.Machine:
        """Wait until a machine is in ``phase``, following events then asking."""
        given = ids.machine(machine)
        deadline = None if timeout is None else asyncio.get_running_loop().time() + timeout

        def left() -> float | None:
            if deadline is None:
                return None
            remaining = deadline - asyncio.get_running_loop().time()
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

        async def following(after: int | None):
            request = cluster_pb2.EventsRequest(machine=given, follow=True)
            if after is not None:
                request.after = after
            remaining = left()
            call = await self._client._open(
                self._client._cluster.Events, request, timeout=remaining
            )
            try:
                remaining = left()
                await _started(call, 10 if remaining is None else min(10, remaining))
                left()
            except VirtaxError:
                call.cancel()
                left()  # Normalize an RPC deadline racing the local timer.
                raise
            except BaseException:
                call.cancel()
                raise
            return call

        after: int | None = None
        events = await following(after)
        # Fix the stream cursor before reading the machine's phase.
        pending = asyncio.ensure_future(events.read())

        try:
            while True:
                remaining = left()
                try:
                    now = await (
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
                    raise VirtaxError(
                        Failure(
                            "conflict",
                            "called-off",
                            f"the cluster called off the {now.called_off}",
                            {"machine": given, "doing": now.called_off},
                        )
                    )
                remaining = left()
                done, _ = await asyncio.wait(
                    {pending},
                    timeout=_common.RECHECK if remaining is None else min(remaining, _common.RECHECK),
                )
                if not done:
                    continue
                try:
                    event = pending.result()
                except grpc.RpcError as error:
                    failure = from_rpc_error(error)
                    if failure.failure.class_ != "unavailable":
                        raise failure from None
                    events.cancel()
                    remaining = left()
                    await asyncio.sleep(_common.REOPEN_PAUSE if remaining is None else min(
                        remaining, _common.REOPEN_PAUSE
                    ))
                    events = await following(after)
                    pending = asyncio.ensure_future(events.read())
                    continue
                pending = None
                if not isinstance(event, cluster_pb2.Event):
                    # The stream ended (aio answers an _EOF sentinel): follow
                    # again from the last event.
                    events.cancel()
                    remaining = left()
                    await asyncio.sleep(_common.REOPEN_PAUSE if remaining is None else min(
                        remaining, _common.REOPEN_PAUSE
                    ))
                    events = await following(after)
                    pending = asyncio.ensure_future(events.read())
                    continue
                after = event.at
                pending = asyncio.ensure_future(events.read())
        finally:
            if pending is not None:
                pending.cancel()
                with suppress(asyncio.CancelledError, grpc.RpcError):
                    await pending
            events.cancel()

    async def watch(
        self, machine: str, timeout: float | None = None
    ) -> AsyncIterator[models.Machine]:
        """Follow a machine, yielding it each time it changes.

        Close it when you are done, so its event stream is cancelled: use
        ``async with contextlib.aclosing(client.machine.watch(m)) as changes``.
        With a ``timeout`` it ends when the time is up.
        """
        given = ids.machine(machine)

        async def following(after: int | None):
            request = cluster_pb2.EventsRequest(machine=given, follow=True)
            if after is not None:
                request.after = after
            call = await self._client._open(
                self._client._cluster.Events, request, timeout=None
            )
            await _started(call)
            return call

        # The read starts before the first snapshot: grpc.aio may open the RPC
        # only then, and the server takes its starting cursor at that point.
        deadline = None if timeout is None else asyncio.get_running_loop().time() + timeout
        call = await following(None)
        pending = asyncio.ensure_future(call.read())
        try:
            remaining = None if deadline is None else deadline - asyncio.get_running_loop().time()
            if remaining is not None and remaining <= 0:
                return
            try:
                seen = (
                    await self.get(given)
                    if remaining is None
                    else await self._get(given, timeout=remaining)
                )
            except VirtaxError as error:
                if remaining is not None and error.code in (
                    "deadline-exceeded",
                    "timed-out",
                ):
                    return
                raise
            yield seen
            after: int | None = None
            while True:
                remaining = None if deadline is None else deadline - asyncio.get_running_loop().time()
                if remaining is not None and remaining <= 0:
                    return
                try:
                    now = (
                        await self.get(given)
                        if remaining is None
                        else await self._get(given, timeout=remaining)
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
                    continue
                remaining = None
                if deadline is not None:
                    remaining = deadline - asyncio.get_running_loop().time()
                    if remaining <= 0:
                        return
                done, _ = await asyncio.wait(
                    {pending},
                    timeout=_common.RECHECK if remaining is None else min(remaining, _common.RECHECK),
                )
                if not done:
                    continue
                try:
                    event = pending.result()
                except grpc.RpcError as error:
                    failure = from_rpc_error(error)
                    if failure.failure.class_ != "unavailable":
                        raise failure from None
                    call.cancel()
                    await asyncio.sleep(_common.REOPEN_PAUSE)
                    call = await following(after)
                    pending = asyncio.ensure_future(call.read())
                    continue
                pending = None
                if not isinstance(event, cluster_pb2.Event):
                    # grpc.aio answers an _EOF sentinel at the end: reopen.
                    call.cancel()
                    # With no cursor yet, the reopened stream starts now;
                    # the loop's next state read covers the gap.
                    await asyncio.sleep(_common.REOPEN_PAUSE)
                    call = await following(after)
                    pending = asyncio.ensure_future(call.read())
                    continue
                after = event.at
                pending = asyncio.ensure_future(call.read())
        finally:
            if pending is not None:
                pending.cancel()
                with suppress(asyncio.CancelledError, grpc.RpcError):
                    await pending
            call.cancel()

    async def update(self, machine: str, *, name: str | None = None) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Update,
            machine_pb2.UpdateRequest(
                machine=ids.machine(machine), described=_common.described(name)
            ),
        )
        return models.Machine.from_proto(answer)

    async def _wanted(self, method, request, machine: str):
        return await self._client._call(method, request(machine=ids.machine(machine)))

    async def pause(self, machine: str):
        return await self._wanted(self._client._machine.Pause, machine_pb2.PauseRequest, machine)

    async def resume(self, machine: str):
        return await self._wanted(self._client._machine.Resume, machine_pb2.ResumeRequest, machine)

    async def hibernate(self, machine: str):
        return await self._wanted(
            self._client._machine.Hibernate, machine_pb2.HibernateRequest, machine
        )

    async def wake(self, machine: str):
        return await self._wanted(self._client._machine.Wake, machine_pb2.WakeRequest, machine)

    async def fork(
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
        """A copy of a running machine, memory included: capture, copy, start.

        Pass ``keep_point=True`` and ``point_out`` to retain the source point
        until the fork is stopped if a real cluster shares its memory pages.
        """
        source = await self.get(machine)
        if devices is not None:
            devices = list(devices)
        point = await self.capture(
            source.id, name=name or f"fork of {source.name}", wait=True, timeout=timeout
        )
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
                copy = await self._client.disk.copy(
                    disk_id, name=f"{name or source.name}-{disk_name}"
                )
                copies.append(copy.id)
                ready = await self._client.disk.ready(
                    copy.id, timeout=timeout, strict=True
                )
                if disk_name == "boot":
                    boot_copy = ready.id
                else:
                    branch_disks[disk_name] = ready.id
            forked = await self.create(
                point=point.id,
                point_disk=boot_copy,
                devices=devices,
                point_disks=branch_disks or None,
                name=name or f"{source.name}-fork",
                wait=False,
                timeout=timeout,
            )
            answer = (
                await self.until(forked.id, "running", timeout=timeout) if wait else forked
            )
            if point_out is not None:
                point_out.append(point)
            if not keep_point:
                with suppress(VirtaxError):
                    await self._client.point.remove(point.id)
            return answer
        except BaseException:
            if forked is not None:
                with suppress(VirtaxError):
                    await self.stop(forked.id)
                with suppress(VirtaxError):
                    await self.until(forked.id, "stopped", timeout=60)
                with suppress(VirtaxError):
                    await self.remove(forked.id, disks="all")
            for copy_id in copies:
                with suppress(VirtaxError):
                    await self._client.disk.remove(copy_id)
            with suppress(VirtaxError):
                await self._client.point.remove(point.id)
            raise

    async def capture(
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
        answer = await self._client._call(
            self._client._machine.Capture,
            machine_pb2.CaptureRequest(
                machine=ids.machine(machine),
                described=_common.described(name, labels, tags),
            ),
        )
        point = models.Point.from_proto(answer)
        if wait:
            try:
                return await self._client.point.ready(
                    point.id, timeout=timeout, strict=True
                )
            except BaseException:
                with suppress(VirtaxError):
                    await self._client.point.remove(point.id)
                raise
        return point

    async def exec(
        self,
        machine: str,
        command: Sequence[str],
        *,
        input: bytes | None = None,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        user: str | None = None,
        terminal: tuple[int, int] | None = None,
        timeout: float | None = None,
        keep: bool = False,
        as_name: str | None = None,
    ) -> models.ExecResult:
        """Run a command in an ``oci`` machine and collect what it wrote."""
        started = inside_pb2.Exec(command=_common.command_words(command))
        if cwd is not None:
            started.cwd = cwd
        if env:
            started.env.update(env)
        if user is not None:
            started.user = user
        if terminal is not None:
            started.terminal.CopyFrom(
                inside_pb2.Terminal(columns=terminal[0], rows=terminal[1])
            )
        if timeout is not None:
            # Whole seconds on the wire: round up, never down to "no limit".
            started.timeout = _common.whole_seconds(timeout)
        if keep:
            started.keep = keep
        if as_name is not None:
            setattr(started, "as", as_name)

        start = inside_pb2.ExecStart(machine=ids.machine(machine), exec=started)

        async def requests() -> AsyncIterator[inside_pb2.ExecRequest]:
            yield inside_pb2.ExecRequest(
                start=start
            )
            for piece in _common.chunks(input or b""):
                yield inside_pb2.ExecRequest(typed=inside_pb2.Typed(bytes=piece))
            yield inside_pb2.ExecRequest(typed=inside_pb2.Typed(end=True))

        output, errors = bytearray(), bytearray()
        code: int | None = None
        signal: str | None = None
        try:
            call = self._client._inside.Exec(
                requests(), metadata=self._client._metadata, timeout=None
            )
            async for written in call:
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
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None
        return models.ExecResult(bytes(output), bytes(errors), code, signal)


    async def resize(
        self, machine: str, *, cpus: int | None = None, memory: int | None = None
    ) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Resize,
            machine_pb2.ResizeRequest(machine=ids.machine(machine), cpus=cpus, memory=memory),
        )
        return models.Machine.from_proto(answer)

    async def move(
        self, machine: str, *, to: str | None = None, held_still_at_most: float | None = None
    ) -> models.Machine:
        request = machine_pb2.MoveRequest(machine=ids.machine(machine))
        if to is not None:
            request.to = to
        if held_still_at_most is not None:
            # Milliseconds, as the API field (and the TypeScript SDK) counts it.
            request.held_still_at_most = int(held_still_at_most)
        return models.Machine.from_proto(await self._client._call(self._client._machine.Move, request))

    async def back(self, machine: str, *, silent: bool = False) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Back,
            machine_pb2.BackRequest(machine=ids.machine(machine), silent=silent),
        )
        return models.Machine.from_proto(answer)

    async def moving(self, machine: str) -> AsyncIterator[machine_pb2.MoveProgress]:
        """The progress of a live migration, until it is done or fails."""
        request = machine_pb2.MovingRequest(machine=ids.machine(machine))
        async for progress in self._client._stream(
            self._client._machine.Moving, request, timeout=None
        ):
            yield progress

    async def plug(self, machine: str, device: model.Device) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Plug,
            machine_pb2.PlugRequest(machine=ids.machine(machine), device=device),
        )
        return models.Machine.from_proto(answer)

    async def unplug(self, machine: str, name: str) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Unplug,
            machine_pb2.UnplugRequest(machine=ids.machine(machine), name=name),
        )
        return models.Machine.from_proto(answer)

    async def egress(self, machine: str, net: str, rules: str | model.Egress) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Egress,
            machine_pb2.EgressRequest(
                machine=ids.machine(machine), net=net, egress=_common.parse_egress(rules)
            ),
        )
        return models.Machine.from_proto(answer)

    async def names(self, machine: str, net: str, names: Iterable[str]) -> models.Machine:
        answer = await self._client._call(
            self._client._machine.Names,
            machine_pb2.NamesRequest(
                machine=ids.machine(machine), net=net, names=list(names)
            ),
        )
        return models.Machine.from_proto(answer)

    async def fork_many(
        self,
        machine: str,
        count: int = 3,
        *,
        name: str | None = None,
        devices: Iterable[model.Device] | None = None,
        timeout: float | None = None,
        keep_point: bool = False,
        point_out: builtins.list[models.Point] | None = None,
    ) -> Sequence[models.Machine]:
        """Fork one point into ``count`` machines that share its memory.

        With ``keep_point=True`` the point is left alive for the caller to
        remove (needed when branches may still share its memory pages);
        ``point_out`` receives the captured point.
        """
        if count < 1:
            raise ValueError("count is at least 1")
        if devices is not None:
            devices = list(devices)
        source = await self.get(machine)
        label = name or source.name or source.id
        point = await self.capture(
            source.id, name=f"branches of {label}", wait=True, timeout=timeout
        )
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
                    copy = await self._client.disk.copy(
                        disk_id, name=f"{label}-{index}-{disk_name}"
                    )
                    copies.append(copy.id)
                    ready = await self._client.disk.ready(
                        copy.id, timeout=timeout, strict=True
                    )
                    if disk_name == "boot":
                        boot_copy = ready.id
                    else:
                        branch_disks[disk_name] = ready.id
                placed = await self.create(
                    point=point.id,
                    point_disk=boot_copy,
                    devices=devices,
                    point_disks=branch_disks or None,
                    name=f"{label}-{index}",
                    wait=False,
                    timeout=timeout,
                )
                made.append(placed)
                made[-1] = await self.until(placed.id, "running", timeout=timeout)
        except BaseException as setup_error:
            async def cleanup() -> None:
                failures: list[str] = []
                retained = False
                for one in made:
                    for action in (
                        lambda one=one: self.stop(one.id),
                        lambda one=one: self.until(one.id, "stopped", timeout=60),
                    ):
                        try:
                            await action()
                        except VirtaxError as error:
                            if error.code != "no-such-machine":
                                failures.append(f"{one.id}: {error}")
                    try:
                        await self.remove(one.id, disks="all")
                    except VirtaxError as error:
                        if error.code != "no-such-machine":
                            retained = True
                            failures.append(f"remove {one.id}: {error}")
                for disk in copies:
                    try:
                        await self._client.disk.remove(disk)
                    except VirtaxError as error:
                        if error.code != "no-such-disk":
                            failures.append(f"remove {disk}: {error}")
                if not retained:
                    try:
                        await self._client.point.remove(point.id)
                    except VirtaxError as error:
                        if error.code != "no-such-point":
                            failures.append(f"remove {point.id}: {error}")
                if failures:
                    raise VirtaxError(Failure(
                        "unavailable", "cleanup-incomplete", "; ".join(failures),
                        {"machines": [one.id for one in made], "disks": copies,
                         "points": [point.id]},
                    ))

            teardown = asyncio.create_task(cleanup())
            cancelled: asyncio.CancelledError | None = None
            while not teardown.done():
                try:
                    await asyncio.shield(teardown)
                except asyncio.CancelledError as error:
                    cancelled = error
                except Exception:
                    break
            try:
                teardown.result()
            except BaseException as cleanup_error:
                if cancelled is not None:
                    raise cancelled from cleanup_error
                raise setup_error from cleanup_error
            if cancelled is not None:
                raise cancelled from setup_error
            raise
        if point_out is not None:
            point_out.append(point)
        if not keep_point:
            with suppress(VirtaxError):
                await self._client.point.remove(point.id)
        return made

    @asynccontextmanager
    async def branches(
        self,
        machine: str,
        count: int = 3,
        *,
        name: str | None = None,
        devices: Iterable[model.Device] | None = None,
        timeout: float | None = None,
        keep: set[str] | None = None,
    ) -> AsyncIterator[Sequence[models.Machine]]:
        """Fork, hand the branches to the block, and remove them after it.

        The point made for them is removed too, unless ``keep`` leaves a winner
        running: a real cluster may share the point's memory pages with it, so
        the caller must remove the winner and then the point. Ids in ``keep``
        are left running for the caller to remove.
        """
        held_points: builtins.list[models.Point] = []
        made = await self.fork_many(
            machine, count, name=name, devices=devices, timeout=timeout,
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
            async def cleanup() -> None:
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
                            await action()
                        except VirtaxError as error:
                            if error.code != "no-such-machine":
                                failures.append(f"{one.id}: {error}")
                    try:
                        await self.remove(one.id, disks="all")
                    except VirtaxError as error:
                        if error.code != "no-such-machine":
                            retained.append(one.id)
                            failures.append(f"remove {one.id} and its disks: {error}")
                if not retained:
                    for point in reversed(held_points):
                        try:
                            await self._client.point.remove(point.id)
                        except VirtaxError as error:
                            if error.code != "no-such-point":
                                failures.append(f"remove {point.id}: {error}")
                if failures:
                    raise VirtaxError(Failure(
                        "unavailable", "cleanup-incomplete", "; ".join(failures),
                        {"machines": [one.id for one in made], "points": branch_set.points},
                    ))

            # Shield AND join: cancellation (even repeated cancellation) must
            # not abandon the task that owns the disposable resources.
            teardown = asyncio.create_task(cleanup())
            cancelled: asyncio.CancelledError | None = None
            while not teardown.done():
                try:
                    await asyncio.shield(teardown)
                except asyncio.CancelledError as error:
                    cancelled = error
                except Exception:
                    break  # Retrieve and report the cleanup failure below.
            try:
                teardown.result()
            except BaseException as error:
                if cancelled is not None:
                    raise cancelled from error
                if body_error is not None:
                    raise body_error from error
                raise
            if cancelled is not None:
                raise cancelled

    async def spawn(
        self,
        machine: str,
        command: Sequence[str],
        *,
        cwd: str | None = None,
        env: Mapping[str, str] | None = None,
        user: str | None = None,
        terminal: tuple[int, int] | None = None,
        timeout: float | None = None,
    ) -> AsyncProcess:
        """Start a command and keep the stream open to write and read it."""
        started = inside_pb2.Exec(command=_common.command_words(command))
        if cwd is not None:
            started.cwd = cwd
        if env:
            started.env.update(env)
        if user is not None:
            started.user = user
        if terminal is not None:
            started.terminal.CopyFrom(
                inside_pb2.Terminal(columns=terminal[0], rows=terminal[1])
            )
        if timeout is not None:
            started.timeout = _common.whole_seconds(timeout)
        outgoing: asyncio.Queue[inside_pb2.ExecRequest | None] = asyncio.Queue()
        start = inside_pb2.ExecRequest(
            start=inside_pb2.ExecStart(machine=ids.machine(machine), exec=started)
        )
        factory = self._client._channel.stream_stream(
            "/virtax.control.inside.Inside/Exec",
            request_serializer=inside_pb2.ExecRequest.SerializeToString,
            response_deserializer=inside_pb2.Written.FromString,
        )
        try:
            call = factory(metadata=self._client._metadata, timeout=None)
        except Exception:
            call = None
        if call is not None and _can_send_direct(call):
            process = AsyncProcess(call, outgoing)

            async def feed_direct() -> None:
                try:
                    await _send_direct(call, start)
                    while True:
                        item = await outgoing.get()
                        if item is None:
                            break
                        process._ending = True
                        if not await _send_direct(call, item):
                            break
                    with suppress(Exception):
                        await _let_fall(call.done_writing())
                except asyncio.CancelledError:
                    raise
                except Exception:
                    # A send the closed API refused is ordinary; keep the response side readable.
                    pass

            process._feeder = asyncio.create_task(feed_direct())
            return process
        if call is not None:
            call.cancel()
        process_holder: list[AsyncProcess] = []

        async def feed() -> AsyncIterator[inside_pb2.ExecRequest]:
            try:
                yield start
                while True:
                    item = await outgoing.get()
                    if item is None:
                        return
                    if process_holder:
                        process_holder[0]._ending = True
                    yield item
            except (grpc.RpcError, RuntimeError, ValueError):
                # The command finished and the server closed its side before
                # the last queued input was sent: treat it as a clean EOF.
                if process_holder:
                    process_holder[0]._closed = True
                return

        call = self._client._inside.Exec(
            feed(), metadata=self._client._metadata, timeout=None
        )
        process = AsyncProcess(call, outgoing)
        process_holder.append(process)
        return process

    async def environment(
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
        answer = await self._client._call(self._client._inside.Environment, request)
        return models.Machine.from_proto(answer)

    async def services(
        self,
        machine: str,
        services: Iterable[tuple[str, Mapping[str, Any] | None]] = (),
    ) -> models.Machine:
        """Set the guest services a machine has (none when the list is empty)."""
        request = inside_pb2.ServicesRequest(
            machine=ids.machine(machine), services=_common.services(services)
        )
        answer = await self._client._call(self._client._inside.Services, request)
        return models.Machine.from_proto(answer)

    async def logs(
        self, machine: str, *, follow: bool = False, tail: int | None = None
    ) -> AsyncIterator[inside_pb2.Line]:
        """What the machine's command wrote, as lines (optionally following)."""
        request = inside_pb2.LogsRequest(machine=ids.machine(machine), follow=follow)
        if tail is not None:
            request.tail = tail
        async for line in self._client._stream(
            self._client._inside.Logs, request, timeout=None
        ):
            yield line

    async def join(
        self,
        machine: str,
        exec_name: str,
        *,
        input: bytes | None = None,
    ) -> models.ExecResult:
        """Join a command kept by spawn(keep=True, as_name="...")."""

        async def requests() -> AsyncIterator[inside_pb2.JoinRequest]:
            yield inside_pb2.JoinRequest(
                start=inside_pb2.JoinStart(machine=ids.machine(machine), exec=exec_name)
            )
            for piece in _common.chunks(input or b""):
                yield inside_pb2.JoinRequest(typed=inside_pb2.Typed(bytes=piece))
            yield inside_pb2.JoinRequest(typed=inside_pb2.Typed(end=True))

        call = self._client._inside.Join(
            requests(), metadata=self._client._metadata, timeout=None
        )
        return await _read_written(call)

    async def call(
        self, machine: str, service: str, method: str, request: bytes = b"",
        *, timeout: float | None = None,
    ) -> bytes:
        """Call a guest service's method and answer what it wrote."""

        async def requests() -> AsyncIterator[inside_pb2.CallRequest]:
            yield inside_pb2.CallRequest(
                start=inside_pb2.CallStart(
                    machine=ids.machine(machine), service=service, method=method
                )
            )
            # The API reads exactly one request message, even an empty one.
            yield inside_pb2.CallRequest(chunk=inside_pb2.Chunk(bytes=request))

        call = self._client._inside.Call(
            requests(), metadata=self._client._metadata, timeout=timeout
        )
        answer = bytearray()
        try:
            async for chunk in call:
                answer += chunk.bytes
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None
        finally:
            call.cancel()
        return bytes(answer)

    async def tunnel(
        self,
        machine: str,
        *,
        port: int | None = None,
        socket: str | None = None,
        input: bytes | None = None,
    ) -> bytes:
        """Open a tunnel to a port or socket inside the machine, send bytes, answer bytes."""
        start = inside_pb2.TunnelStart(machine=ids.machine(machine))
        if port is not None:
            start.port.port = port
        else:
            start.socket = socket or ""

        async def requests() -> AsyncIterator[inside_pb2.TunnelRequest]:
            yield inside_pb2.TunnelRequest(start=start)
            for piece in _common.chunks(input or b""):
                yield inside_pb2.TunnelRequest(chunk=inside_pb2.Chunk(bytes=piece))

        call = self._client._inside.Tunnel(
            requests(), metadata=self._client._metadata, timeout=None
        )
        answer = bytearray()
        try:
            async for chunk in call:
                answer += chunk.bytes
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None
        finally:
            call.cancel()
        return bytes(answer)

    async def console(self, machine: str) -> AsyncConsole:
        """The serial console: write input, read output, close when done."""
        outgoing: asyncio.Queue[bytes | None] = asyncio.Queue()

        async def feed() -> AsyncIterator[machine_pb2.ConsoleRequest]:
            yield machine_pb2.ConsoleRequest(machine=ids.machine(machine))
            while True:
                item = await outgoing.get()
                if item is None:
                    return
                yield machine_pb2.ConsoleRequest(typed=machine_pb2.Chunk(bytes=item))

        call = self._client._machine.Console(
            feed(), metadata=self._client._metadata, timeout=None
        )
        return AsyncConsole(call, outgoing)


    async def connect(
        self,
        machine: str,
        *,
        command: Sequence[str] | None = None,
        columns: int = 80,
        rows: int = 24,
    ) -> AsyncProcess:
        """An interactive shell in a machine: a spawn with a terminal."""
        return await self.spawn(
            machine, command or ["/bin/sh"], terminal=(columns, rows)
        )


class AsyncFsOperations(_AsyncGroup):
    async def read(self, machine: str, path: str) -> bytes:
        request = fs_pb2.ReadRequest(machine=ids.machine(machine), path=path.encode())
        data = bytearray()
        async for each in self._client._stream(self._client._fs.Read, request, timeout=None):
            if each.WhichOneof("read") == "bytes":
                data += each.bytes
        return bytes(data)

    async def read_text(self, machine: str, path: str) -> str:
        return (await self.read(machine, path)).decode("utf-8", "replace")

    async def write(
        self, machine: str, path: str, data: bytes | str, *, mode: int | None = None
    ) -> fs_pb2.Entry:
        given = data.encode() if isinstance(data, str) else data
        start = fs_pb2.WriteStart(
            machine=ids.machine(machine), path=path.encode(), size=len(given)
        )
        if mode is not None:
            start.mode = mode

        async def requests() -> AsyncIterator[fs_pb2.WriteRequest]:
            yield fs_pb2.WriteRequest(start=start)
            for piece in _common.chunks(given):
                yield fs_pb2.WriteRequest(chunk=fs_pb2.Chunk(bytes=piece))

        try:
            return await self._client._fs.Write(
                requests(), metadata=self._client._metadata, timeout=self._client._timeout
            )
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None

    async def stat(self, machine: str, path: str) -> fs_pb2.Entry:
        return await self._client._call(
            self._client._fs.Stat,
            fs_pb2.StatRequest(machine=ids.machine(machine), path=path.encode()),
        )

    async def list(self, machine: str, path: str) -> list[fs_pb2.Entry]:
        request = fs_pb2.ListRequest(machine=ids.machine(machine), path=path.encode())
        return [entry async for entry in self._client._stream(self._client._fs.List, request, timeout=None)]

    async def mkdir(
        self, machine: str, path: str, *, mode: int | None = None, user: str | None = None
    ) -> fs_pb2.Entry:
        request = fs_pb2.MkdirRequest(machine=ids.machine(machine), path=path.encode())
        if mode is not None:
            request.mode = mode
        if user is not None:
            request.user = user
        return await self._client._call(self._client._fs.Mkdir, request)

    async def remove(
        self, machine: str, path: str, *, recursive: bool = False, user: str | None = None
    ) -> fs_pb2.RemoveAnswer:
        request = fs_pb2.RemoveRequest(
            machine=ids.machine(machine), path=path.encode(), recursive=recursive
        )
        if user is not None:
            request.user = user
        return await self._client._call(self._client._fs.Remove, request)

    async def rename(
        self,
        machine: str,
        from_: str,
        to: str,
        *,
        overwrite: bool = False,
        user: str | None = None,
    ) -> fs_pb2.Entry:
        request = fs_pb2.RenameRequest(
            machine=ids.machine(machine), to=to.encode(), overwrite=overwrite
        )
        setattr(request, "from", from_.encode())
        if user is not None:
            request.user = user
        return await self._client._call(self._client._fs.Rename, request)

    async def realpath(
        self, machine: str, path: str, *, user: str | None = None
    ) -> bytes:
        request = fs_pb2.RealpathRequest(machine=ids.machine(machine), path=path.encode())
        if user is not None:
            request.user = user
        answer = await self._client._call(self._client._fs.Realpath, request)
        return answer.path


class AsyncDiskOperations(_AsyncGroup):
    async def create(self, size: int, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.Create,
                disk_pb2.CreateRequest(size=size, described=_common.described(name)),
            )
        )

    async def from_image(self, image: str, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.FromImage,
                disk_pb2.FromImageRequest(image=image, described=_common.described(name)),
            )
        )

    async def copy(self, disk: str, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.Copy,
                disk_pb2.CopyRequest(disk=ids.disk(disk), described=_common.described(name)),
            )
        )

    async def get(self, disk: str) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.Get, disk_pb2.GetRequest(disk=ids.disk(disk))
            )
        )

    async def list(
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
        answer = await self._client._call(self._client._disk.List, request)
        return [models.Disk.from_proto(each) for each in answer.disks]

    async def from_url(self, url: str, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.FromUrl,
                disk_pb2.FromUrlRequest(url=url, described=_common.described(name)),
            )
        )

    async def grow(self, disk: str, size: int) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.Grow, disk_pb2.GrowRequest(disk=ids.disk(disk), size=size)
            )
        )

    async def update(self, disk: str, *, name: str | None = None) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(
                self._client._disk.Update,
                disk_pb2.UpdateRequest(disk=ids.disk(disk), described=_common.described(name)),
            )
        )

    async def ready(
        self, disk: str, timeout: float | None = None, *, strict: bool = False
    ) -> models.Disk:
        answer = models.Disk.from_proto(
            await self._client._call(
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

    async def remove(self, disk: str):
        return await self._client._call(
            self._client._disk.Remove, disk_pb2.RemoveRequest(disk=ids.disk(disk))
        )


    async def pin(self, disk: str, *, on: Iterable[str] | None = None) -> models.Disk:
        request = disk_pb2.PinRequest(disk=ids.disk(disk))
        if on:
            request.on.extend(on)
        return models.Disk.from_proto(await self._client._call(self._client._disk.Pin, request))

    async def unpin(self, disk: str) -> models.Disk:
        return models.Disk.from_proto(
            await self._client._call(self._client._disk.Unpin, disk_pb2.UnpinRequest(disk=ids.disk(disk)))
        )


class AsyncPointOperations(_AsyncGroup):
    async def get(self, point: str) -> models.Point:
        return models.Point.from_proto(
            await self._client._call(
                self._client._point.Get, point_pb2.GetRequest(point=ids.point(point))
            )
        )

    async def list(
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
        answer = await self._client._call(self._client._point.List, request)
        return [models.Point.from_proto(each) for each in answer.points]

    async def ready(
        self, point: str, timeout: float | None = None, *, strict: bool = False
    ) -> models.Point:
        answer = models.Point.from_proto(
            await self._client._call(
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

    async def remove(self, point: str):
        return await self._client._call(
            self._client._point.Remove, point_pb2.RemoveRequest(point=ids.point(point))
        )


    async def update(self, point: str, *, name: str | None = None) -> models.Point:
        answer = await self._client._call(
            self._client._point.Update,
            point_pb2.UpdateRequest(point=ids.point(point), described=_common.described(name)),
        )
        return models.Point.from_proto(answer)

    async def pin(self, point: str, *, on: Iterable[str] | None = None) -> models.Point:
        request = point_pb2.PinRequest(point=ids.point(point))
        if on:
            request.on.extend(on)
        return models.Point.from_proto(await self._client._call(self._client._point.Pin, request))

    async def unpin(self, point: str) -> models.Point:
        return models.Point.from_proto(
            await self._client._call(
                self._client._point.Unpin, point_pb2.UnpinRequest(point=ids.point(point))
            )
        )


class AsyncNetworkOperations(_AsyncGroup):
    async def create(self, *, name: str | None = None, range: str | None = None) -> models.Network:
        request = network_pb2.CreateRequest(described=_common.described(name))
        if range is not None:
            request.range = range
        return models.Network.from_proto(
            await self._client._call(self._client._network.Create, request)
        )

    async def get(self, network: str) -> models.Network:
        answer = await self._client._call(
            self._client._network.Get,
            network_pb2.GetRequest(network=ids.network(network)),
        )
        return models.Network.from_proto(answer)

    async def list(
        self,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> list[models.Network]:
        answer = await self._client._call(
            self._client._network.List,
            network_pb2.ListRequest(matching=_common.matching(name, labels, tags)),
        )
        return [models.Network.from_proto(each) for each in answer.networks]

    async def remove(self, network: str):
        return await self._client._call(
            self._client._network.Remove,
            network_pb2.RemoveRequest(network=ids.network(network)),
        )


    async def update(self, network: str, *, name: str | None = None) -> models.Network:
        answer = await self._client._call(
            self._client._network.Update,
            network_pb2.UpdateRequest(
                network=ids.network(network), described=_common.described(name)
            ),
        )
        return models.Network.from_proto(answer)


class AsyncRangeOperations(_AsyncGroup):
    async def list(self) -> list[models.Range]:
        answer = await self._client._call(self._client._range.List, range_pb2.ListRequest())
        return [models.Range.from_proto(each) for each in answer.ranges]

    async def get(self, range: str) -> models.Range:
        return models.Range.from_proto(
            await self._client._call(
                self._client._range.Get, range_pb2.GetRequest(range=range)
            )
        )


class AsyncPortOperations(_AsyncGroup):
    async def allocate(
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
                    model.PortOrRange(
                        ports=model.PortRange(**{"from": port[0], "to": port[1]})
                    )
                )
            else:
                request.port.CopyFrom(model.PortOrRange(port=port))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return models.PublicPort.from_proto(
            await self._client._call(self._client._port.Allocate, request)
        )

    async def get(self, port: str) -> models.PublicPort:
        answer = await self._client._call(
            self._client._port.Get, port_pb2.GetRequest(port=ids.port(port))
        )
        return models.PublicPort.from_proto(answer)

    async def update(self, port: str, *, name: str | None = None) -> models.PublicPort:
        answer = await self._client._call(
            self._client._port.Update,
            port_pb2.UpdateRequest(port=ids.port(port), described=_common.described(name)),
        )
        return models.PublicPort.from_proto(answer)

    async def list(self) -> list[models.PublicPort]:
        answer = await self._client._call(self._client._port.List, port_pb2.ListRequest())
        return [models.PublicPort.from_proto(each) for each in answer.ports]

    async def point(self, port: str, *, to: tuple[str, str, int] | None = None) -> models.PublicPort:
        """Route the port to a machine, or drop its traffic with no target."""
        request = port_pb2.PointRequest(port=ids.port(port))
        if to is not None:
            machine, net, inside = to
            request.to.CopyFrom(
                ingress_model.Target(machine=ids.machine(machine), net=net, port=inside)
            )
        return models.PublicPort.from_proto(
            await self._client._call(self._client._port.Point, request)
        )

    async def allow(
        self, port: str, from_: Iterable[str] | None = None
    ) -> models.PublicPort:
        """Restrict callers to these blocks; with none, allow everyone."""
        request = port_pb2.AllowRequest(port=ids.port(port))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return models.PublicPort.from_proto(
            await self._client._call(self._client._port.Allow, request)
        )

    async def release(self, port: str):
        return await self._client._call(
            self._client._port.Release, port_pb2.ReleaseRequest(port=ids.port(port))
        )


class AsyncClusterOperations(_AsyncGroup):
    async def version(self):
        return await self._client._call(
            self._client._cluster.Version, cluster_pb2.VersionRequest()
        )

    async def leader(self, timeout: float | None = None):
        """The current leader, from the leadership stream."""
        call = self._client._cluster.Leadership(
            cluster_pb2.LeadershipRequest(),
            metadata=self._client._metadata,
            timeout=None,
        )
        try:
            answer = await asyncio.wait_for(call.read(), timeout=timeout)
        except asyncio.TimeoutError:
            raise VirtaxError(
                Failure("unavailable", "timed-out", f"no leader answer within {timeout}s")
            ) from None
        except grpc.RpcError as error:
            raise from_rpc_error(error) from None
        finally:
            call.cancel()
        if not isinstance(answer, cluster_pb2.LeadershipAnswer):
            raise VirtaxError(
                Failure("unavailable", "no-leader", "the leadership stream ended")
            )
        return answer

    async def nodes(self):
        return await self._client._call(self._client._cluster.Nodes, cluster_pb2.NodesRequest())

    async def totals(self):
        return await self._client._call(self._client._cluster.Totals, cluster_pb2.TotalsRequest())

    async def pool(self):
        return await self._client._call(self._client._cluster.Pool, cluster_pb2.PoolRequest())

    async def events(
        self,
        *,
        machine: str | None = None,
        node: str | None = None,
        after: int | None = None,
        follow: bool = True,
        resume: bool = False,
        timeout: float | None = None,
    ) -> AsyncIterator[cluster_pb2.Event]:
        """What happens in the cluster, as it happens; the async form of events()."""
        position = after
        first = True
        loop = asyncio.get_running_loop()
        deadline = None if timeout is None else loop.time() + timeout
        while True:
            request = cluster_pb2.EventsRequest(follow=follow)
            if machine is not None:
                request.machine = ids.machine(machine)
            if node is not None:
                request.node = node
            if position is not None:
                request.after = position
            elif not first:
                request.after = 0
            first = False
            remaining = None if deadline is None else deadline - loop.time()
            if remaining is not None and remaining <= 0:
                raise VirtaxError(
                    Failure(
                        "unavailable",
                        "timed-out",
                        f"the events did not end within {timeout}s",
                    )
                )
            try:
                async for event in self._client._stream(
                    self._client._cluster.Events, request, timeout=remaining
                ):
                    position = event.at
                    yield event
            except VirtaxError as error:
                expired = deadline is not None and loop.time() >= deadline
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
                await asyncio.sleep(0.1)
                continue
            if not (resume and follow):
                return
            await asyncio.sleep(0.1)


    async def node(self, name: str):
        return await self._client._call(
            self._client._cluster.Node, cluster_pb2.NodeRequest(node=name)
        )

    async def join(self, name: str, kind: str, at: str) -> cluster_model.Member:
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
        return await self._client._call(
            self._client._cluster.Join, cluster_pb2.JoinRequest(node=learner)
        )

    async def drain(self, node: str) -> cluster_model.Member:
        return await self._client._call(
            self._client._cluster.Drain, cluster_pb2.DrainRequest(node=node)
        )

    async def undrain(self, node: str) -> cluster_model.Member:
        return await self._client._call(
            self._client._cluster.Undrain, cluster_pb2.UndrainRequest(node=node)
        )

    async def exclude(self, node: str) -> cluster_model.Member:
        return await self._client._call(
            self._client._cluster.Exclude, cluster_pb2.ExcludeRequest(node=node)
        )

    async def include(self, node: str) -> cluster_model.Member:
        return await self._client._call(
            self._client._cluster.Include, cluster_pb2.IncludeRequest(node=node)
        )

    async def leave(self, node: str) -> cluster_pb2.LeaveAnswer:
        return await self._client._call(
            self._client._cluster.Leave, cluster_pb2.LeaveRequest(node=node)
        )

    async def leadership(self) -> AsyncIterator[cluster_pb2.LeadershipAnswer]:
        request = cluster_pb2.LeadershipRequest()
        async for answer in self._client._stream(
            self._client._cluster.Leadership, request, timeout=None
        ):
            yield answer


class AsyncHostOperations(_AsyncGroup):
    """Hosts: a domain with TLS, routed to a machine."""

    async def create(
        self,
        hostname: str,
        *,
        to: tuple[str, int] | None = None,
        mode: str = "http",
        name: str | None = None,
    ) -> ingress_model.Host:
        request = host_pb2.CreateRequest(hostname=hostname, described=_common.described(name))
        request.mode = _common.one_of(ingress_model.Mode, "MODE_", mode, "mode")
        if to is not None:
            machine, port = to
            request.to.CopyFrom(
                ingress_model.HostTarget(machine=ids.machine(machine), port=port)
            )
        return await self._client._call(self._client._host.Create, request)

    async def get(self, host: str) -> ingress_model.Host:
        return await self._client._call(
            self._client._host.Get, host_pb2.GetRequest(host=ids.host(host))
        )

    async def list(self) -> list[ingress_model.Host]:
        answer = await self._client._call(self._client._host.List, host_pb2.ListRequest())
        return list(answer.hosts)

    async def update(self, host: str, *, name: str | None = None) -> ingress_model.Host:
        return await self._client._call(
            self._client._host.Update,
            host_pb2.UpdateRequest(host=ids.host(host), described=_common.described(name)),
        )

    async def point(self, host: str, *, to: tuple[str, int] | None = None) -> ingress_model.Host:
        request = host_pb2.PointRequest(host=ids.host(host))
        if to is not None:
            machine, port = to
            request.to.CopyFrom(
                ingress_model.HostTarget(machine=ids.machine(machine), port=port)
            )
        return await self._client._call(self._client._host.Point, request)

    async def allow(self, host: str, from_: Iterable[str] | None = None) -> ingress_model.Host:
        request = host_pb2.AllowRequest(host=ids.host(host))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return await self._client._call(self._client._host.Allow, request)

    async def certify(self, host: str, *, issuer: str | None = None) -> ingress_model.Host:
        request = host_pb2.CertifyRequest(host=ids.host(host))
        if issuer is not None:
            request.certificate.issuer = issuer
        return await self._client._call(self._client._host.Certify, request)

    async def proxy_protocol(self, host: str, on: bool = True) -> ingress_model.Host:
        return await self._client._call(
            self._client._host.ProxyProtocol,
            host_pb2.ProxyProtocolRequest(host=ids.host(host), on=on),
        )

    async def ready(self, host: str, timeout: float | None = None) -> ingress_model.Host:
        return await self._client._call(
            self._client._host.Ready, host_pb2.ReadyRequest(host=ids.host(host)), timeout=timeout
        )

    async def remove(self, host: str):
        return await self._client._call(
            self._client._host.Remove, host_pb2.RemoveRequest(host=ids.host(host))
        )


class AsyncSecretOperations(_AsyncGroup):
    """Secret stores: values go in, and never come back out."""

    def ref(self, store: str, name: str) -> model.SecretRef:
        return model.SecretRef(store=ids.secret_store(store), name=name)

    async def create_store(
        self, *, name: str | None = None, secrets: Mapping[str, str] | None = None
    ):
        request = secret_pb2.CreateStoreRequest(described=_common.described(name))
        for key, value in (secrets or {}).items():
            request.secrets[key] = value.encode()
        return await self._client._call(self._client._secret.CreateStore, request)

    async def list_stores(self):
        return await self._client._call(
            self._client._secret.ListStores, secret_pb2.ListStoresRequest()
        )

    async def get_store(self, store: str):
        return await self._client._call(
            self._client._secret.GetStore,
            secret_pb2.GetStoreRequest(store=ids.secret_store(store)),
        )

    async def update_store(self, store: str, *, name: str | None = None):
        return await self._client._call(
            self._client._secret.UpdateStore,
            secret_pb2.UpdateStoreRequest(
                store=ids.secret_store(store), described=_common.described(name)
            ),
        )

    async def remove_store(self, store: str):
        return await self._client._call(
            self._client._secret.RemoveStore,
            secret_pb2.RemoveStoreRequest(store=ids.secret_store(store)),
        )

    async def set_all(self, store: str, secrets: Mapping[str, str]):
        return await self._client._call(
            self._client._secret.SetAll,
            secret_pb2.SetAllRequest(
                store=ids.secret_store(store),
                secrets={name: value.encode() for name, value in secrets.items()},
            ),
        )

    async def remove(self, store: str, name: str):
        return await self._client._call(
            self._client._secret.Remove,
            secret_pb2.RemoveRequest(secret=self.ref(store, name)),
        )

    async def get(self, store: str, name: str):
        return await self._client._call(
            self._client._secret.Get, secret_pb2.GetRequest(secret=self.ref(store, name))
        )

    async def list(self, store: str):
        return await self._client._call(
            self._client._secret.List, secret_pb2.ListRequest(store=ids.secret_store(store))
        )

    async def set(self, store: str, name: str, value: str):
        return await self._client._call(
            self._client._secret.Set,
            secret_pb2.SetRequest(secret=self.ref(store, name), value=value.encode()),
        )


class AsyncGuestServiceOperations(_AsyncGroup):
    async def get(self, service: str) -> services_model.GuestService:
        return await self._client._call(
            self._client._guest_service.Get, guest_service_pb2.GetRequest(service=service)
        )

    async def list(self) -> list[services_model.GuestService]:
        answer = await self._client._call(
            self._client._guest_service.List, guest_service_pb2.ListRequest()
        )
        return list(answer.guest_services)


class AsyncHostServiceOperations(_AsyncGroup):
    async def get(self, service: str) -> services_model.HostService:
        return await self._client._call(
            self._client._host_service.Get, host_service_pb2.GetRequest(service=service)
        )

    async def list(self) -> list[services_model.HostService]:
        answer = await self._client._call(
            self._client._host_service.List, host_service_pb2.ListRequest()
        )
        return list(answer.host_services)


class AsyncAccessOperations(_AsyncGroup):
    """Who you are, and the API keys you make."""

    async def me(self):
        return await self._client._call(self._client._access.Me, access_pb2.MeRequest())

    async def provider(self):
        return await self._client._call(
            self._client._access.Provider, access_pb2.ProviderRequest()
        )

    async def begin(self):
        return await self._client._call(
            self._client._access.Begin, access_pb2.BeginRequest()
        )

    async def finish(self, attempt: str, answer: str):
        return await self._client._call(
            self._client._access.Finish,
            access_pb2.FinishRequest(attempt=attempt, answer=answer),
        )

    async def pair(self, what: str | None = None):
        request = access_pb2.PairRequest()
        if what is not None:
            request.what = what
        return await self._client._call(self._client._access.Pair, request)

    async def pairing(self, code: str):
        return await self._client._call(
            self._client._access.Pairing, access_pb2.PairingRequest(code=code)
        )

    async def approve(self, code: str):
        return await self._client._call(
            self._client._access.Approve, access_pb2.ApproveRequest(code=code)
        )

    async def paired(self, pairing: str):
        return await self._client._call(
            self._client._access.Paired, access_pb2.PairedRequest(pairing=pairing)
        )

    async def sign_out(self):
        return await self._client._call(
            self._client._access.SignOut, access_pb2.SignOutRequest()
        )

    async def get_key(self, key: str) -> cluster_access_model.ApiKey:
        return await self._client._call(
            self._client._access.GetKey, access_pb2.GetKeyRequest(key=ids.key(key))
        )

    async def update_key(
        self,
        key: str,
        *,
        name: str | None = None,
        labels: Mapping[str, str] | None = None,
        tags: Iterable[str] | None = None,
    ) -> cluster_access_model.ApiKey:
        return await self._client._call(
            self._client._access.UpdateKey,
            access_pb2.UpdateKeyRequest(
                key=ids.key(key), described=_common.described(name, labels, tags)
            ),
        )

    async def create_key(self, name: str | None = None):
        request = access_pb2.CreateKeyRequest()
        if name is not None:
            request.described.name = name
        return await self._client._call(self._client._access.CreateKey, request)

    async def list_keys(self):
        return await self._client._call(
            self._client._access.ListKeys, access_pb2.ListKeysRequest()
        )

    async def revoke_key(self, key: str):
        return await self._client._call(
            self._client._access.RevokeKey, access_pb2.RevokeKeyRequest(key=ids.key(key))
        )


class AsyncImageOperations(_AsyncGroup):
    async def oci(self, image: str, *, name: str | None = None, timeout: float | None = None) -> models.Disk:
        disk = await self._client.disk.from_image(image, name=name)
        return await self._client.disk.ready(disk.id, timeout=timeout, strict=True)

    async def point(self, point: str, *, name: str | None = None) -> models.Disk:
        given = await self._client.point.ready(point, strict=True)
        boot = given.disks.get("boot")
        if boot is None:
            raise VirtaxError(
                Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": given.id})
            )
        copy = await self._client.disk.copy(boot, name=name or f"boot of {given.id}")
        return await self._client.disk.ready(copy.id, strict=True)

    async def efi(
        self, url: str, *, name: str | None = None, timeout: float | None = None
    ) -> models.Disk:
        """A ready boot disk from a raw image URL, for an ``efi`` machine."""
        disk = await self._client.disk.from_url(url, name=name)
        return await self._client.disk.ready(disk.id, timeout=timeout)


def _can_send_direct(call: Any) -> bool:
    cython = getattr(call, "_cython_call", None)
    metadata_sent = getattr(call, "_metadata_sent", None)
    return (
        bool(_REFUSED_SEND)
        and callable(getattr(cython, "send_serialized_message", None))
        and callable(getattr(metadata_sent, "is_set", None))
        and callable(getattr(metadata_sent, "wait", None))
        and callable(getattr(call, "_request_serializer", None))
        and isinstance(getattr(call, "_done_writing_flag", None), bool)
    )


async def _let_fall(sending: Any) -> None:
    task = asyncio.ensure_future(sending)
    try:
        await asyncio.wait({task})
    except asyncio.CancelledError:
        task.cancel()
        raise
    if not task.cancelled():
        task.exception()


async def _send_direct(call: Any, request: inside_pb2.ExecRequest) -> bool:
    """Send one request without ending the response side when the API closed the stream."""
    if call.done() or getattr(call, "_done_writing_flag", False):
        return False
    metadata_sent = getattr(call, "_metadata_sent", None)
    if metadata_sent is not None and not metadata_sent.is_set():
        await metadata_sent.wait()
        if call.done():
            return False
    try:
        await call._cython_call.send_serialized_message(call._request_serializer(request))
    except _REFUSED_SEND:
        return False
    except asyncio.CancelledError:
        if not call.cancelled():
            call.cancel()
        raise
    return True


class AsyncProcess:
    """A command kept open in an asyncio program."""

    def __init__(self, call, outgoing: asyncio.Queue):
        self._call = call
        self._outgoing = outgoing
        self._ended = False
        self._closed = False
        self._ending = False
        self._exit_code: int | None = None
        self._exit_signal: str | None = None
        self._saw_exit = False
        self._feeder: asyncio.Task[None] | None = None

    async def _send(self, request: inside_pb2.ExecRequest) -> None:
        """Queue input unless the server has already closed the stream.

        A short command can exit before a caller's resize/signal/end arrives;
        writing to an already-finished bidi stream makes gRPC's core raise an
        internal error instead of a clean EOF.
        """
        if self._closed or self._ended:
            return
        await self._outgoing.put(request)

    async def write(self, data: bytes | str) -> None:
        if isinstance(data, str):
            data = data.encode()
        await self._send(inside_pb2.ExecRequest(typed=inside_pb2.Typed(bytes=data)))

    async def end(self) -> None:
        """Close the command's standard input (once)."""
        if self._ended or self._closed:
            return
        self._ended = True
        await self._outgoing.put(inside_pb2.ExecRequest(typed=inside_pb2.Typed(end=True)))
        await self._outgoing.put(None)

    async def resize(self, columns: int, rows: int) -> None:
        await self._send(
            inside_pb2.ExecRequest(
                typed=inside_pb2.Typed(resize=inside_pb2.Resize(columns=columns, rows=rows))
            )
        )

    async def signal(self, name: str = "TERM") -> None:
        await self._send(
            inside_pb2.ExecRequest(
                typed=inside_pb2.Typed(
                    signal=getattr(inside_pb2.Signal, f"SIGNAL_{name.upper()}")
                )
            )
        )

    async def read(self) -> inside_pb2.Written | None:
        try:
            written = await self._call.read()
        except grpc.RpcError as error:
            # If input was queued while a short-lived command was finishing,
            # gRPC core can surface a send-after-close as an internal error on
            # the pending read. Treat only that exact race as a clean EOF.
            if self._closed or (self._ending and "Internal error from Core" in str(error)):
                self._closed = True
                return None
            raise from_rpc_error(error) from None
        if not isinstance(written, inside_pb2.Written):
            self._closed = True
            if not self._ended:
                self._ended = True
                await self._outgoing.put(None)
            return None
        if written.WhichOneof("written") == "exited":
            self._closed = True
            self._saw_exit = True
            if written.exited.WhichOneof("exited") == "code":
                self._exit_code = written.exited.code
            else:
                self._exit_signal = written.exited.signal
            if not self._ended:
                self._ended = True
                await self._outgoing.put(None)
        return written

    async def wait(self) -> models.ExecResult:
        """End the command's input, read the rest of its output, answer how it ended."""
        await self.end()
        if self._saw_exit:
            return models.ExecResult(b"", b"", self._exit_code, self._exit_signal)
        output, errors = bytearray(), bytearray()
        code: int | None = None
        signal: str | None = None
        while True:
            written = await self.read()
            if written is None:
                break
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
                break
        if code is None and signal is None and self._saw_exit:
            code, signal = self._exit_code, self._exit_signal
        return models.ExecResult(bytes(output), bytes(errors), code, signal)

    def cancel(self) -> None:
        # Unblock the request feeder too: cancelling the call alone can leave
        # it waiting on the queue forever.
        self._ended = True
        if self._feeder is not None:
            self._feeder.cancel()
        self._outgoing.put_nowait(None)
        self._call.cancel()

    async def __aenter__(self) -> AsyncProcess:
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.cancel()


async def _read_written(call) -> models.ExecResult:
    output, errors = bytearray(), bytearray()
    code: int | None = None
    signal: str | None = None
    try:
        async for written in call:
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
    except grpc.RpcError as error:
        raise from_rpc_error(error) from None
    finally:
        call.cancel()
    return models.ExecResult(bytes(output), bytes(errors), code, signal)


class AsyncConsole:
    """A serial console kept open in an asyncio program."""

    def __init__(self, call, outgoing: asyncio.Queue):
        self._call = call
        self._outgoing = outgoing

    async def write(self, data: bytes | str) -> None:
        await self._outgoing.put(data.encode() if isinstance(data, str) else data)

    async def read(self) -> AsyncIterator[bytes]:
        while True:
            try:
                chunk = await self._call.read()
            except grpc.RpcError as error:
                raise from_rpc_error(error) from None
            if not isinstance(chunk, machine_pb2.Chunk):
                return
            if chunk.bytes:
                yield chunk.bytes

    def close(self) -> None:
        self._outgoing.put_nowait(None)
        self._call.cancel()

    async def __aenter__(self) -> AsyncConsole:
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.close()


class AsyncGatewayOperations(_AsyncGroup):
    """SSH gateways, async."""

    async def create(
        self,
        range: str,
        *,
        to: str | None = None,
        address: str | None = None,
        port: int | None = None,
        from_: Iterable[str] | None = None,
        keys: Iterable[str] = (),
        name: str | None = None,
    ) -> ingress_model.Gateway:
        request = gateway_pb2.CreateRequest(range=range, described=_common.described(name))
        if address is not None:
            request.address = address
        if port is not None:
            request.port.port = port
        if to is not None:
            request.to = ids.machine(to)
        if from_:
            getattr(request, "from").blocks.extend(from_)
        for key in keys:
            request.keys.append(gateway_pb2.GatewayKey(key=key))
        return await self._client._call(self._client._gateway.Create, request)

    async def get(self, gateway: str) -> ingress_model.Gateway:
        return await self._client._call(
            self._client._gateway.Get, gateway_pb2.GetRequest(gateway=ids.gateway(gateway))
        )

    async def list(self) -> list[ingress_model.Gateway]:
        answer = await self._client._call(self._client._gateway.List, gateway_pb2.ListRequest())
        return list(answer.gateways)

    async def update(self, gateway: str, *, name: str | None = None) -> ingress_model.Gateway:
        return await self._client._call(
            self._client._gateway.Update,
            gateway_pb2.UpdateRequest(
                gateway=ids.gateway(gateway), described=_common.described(name)
            ),
        )

    async def point(self, gateway: str, *, to: str | None = None) -> ingress_model.Gateway:
        request = gateway_pb2.PointRequest(gateway=ids.gateway(gateway))
        if to is not None:
            request.to = ids.machine(to)
        return await self._client._call(self._client._gateway.Point, request)

    async def allow(self, gateway: str, from_: Iterable[str] | None = None) -> ingress_model.Gateway:
        request = gateway_pb2.AllowRequest(gateway=ids.gateway(gateway))
        if from_:
            getattr(request, "from").blocks.extend(from_)
        return await self._client._call(self._client._gateway.Allow, request)

    async def authorize(
        self, gateway: str, key: str, *, users: Iterable[str] = (), name: str | None = None
    ) -> ingress_model.SshKey:
        request = gateway_pb2.AuthorizeRequest(
            gateway=ids.gateway(gateway), key=key, described=_common.described(name)
        )
        request.users.extend(users)
        return await self._client._call(self._client._gateway.Authorize, request)

    async def revoke(self, gateway: str, key: str) -> gateway_pb2.RevokeAnswer:
        return await self._client._call(
            self._client._gateway.Revoke,
            gateway_pb2.RevokeRequest(gateway=ids.gateway(gateway), key=key),
        )

    async def remove(self, gateway: str) -> gateway_pb2.RemoveAnswer:
        return await self._client._call(
            self._client._gateway.Remove, gateway_pb2.RemoveRequest(gateway=ids.gateway(gateway))
        )


class AsyncZoneOperations(_AsyncGroup):
    """DNS zones and records, async."""

    async def create(self, domain: str, *, name: str | None = None) -> ingress_model.Zone:
        return await self._client._call(
            self._client._zone.Create,
            zone_pb2.CreateRequest(domain=domain, described=_common.described(name)),
        )

    async def get(self, zone: str) -> ingress_model.Zone:
        return await self._client._call(
            self._client._zone.Get, zone_pb2.GetRequest(zone=ids.zone(zone))
        )

    async def list(self) -> list[ingress_model.Zone]:
        answer = await self._client._call(self._client._zone.List, zone_pb2.ListRequest())
        return list(answer.zones)

    async def update(self, zone: str, *, name: str | None = None) -> ingress_model.Zone:
        return await self._client._call(
            self._client._zone.Update,
            zone_pb2.UpdateRequest(zone=ids.zone(zone), described=_common.described(name)),
        )

    async def set(
        self, zone: str, name: str, kind: str, values: Iterable[str], *, ttl: int = 0
    ) -> ingress_model.Zone:
        request = zone_pb2.SetRequest(
            zone=ids.zone(zone),
            name=name,
            kind=_common.one_of(ingress_model.RecordKind, "RECORD_KIND_", kind, "kind"),
            ttl=ttl,
        )
        request.values.extend(values)
        return await self._client._call(self._client._zone.Set, request)

    async def unset(self, zone: str, name: str, kind: str) -> ingress_model.Zone:
        return await self._client._call(
            self._client._zone.Unset,
            zone_pb2.UnsetRequest(
                zone=ids.zone(zone),
                name=name,
                kind=_common.one_of(ingress_model.RecordKind, "RECORD_KIND_", kind, "kind"),
            ),
        )

    async def remove(self, zone: str) -> zone_pb2.RemoveAnswer:
        return await self._client._call(
            self._client._zone.Remove, zone_pb2.RemoveRequest(zone=ids.zone(zone))
        )


class AsyncCertificateOperations(_AsyncGroup):
    """Certificates, async."""

    async def given(
        self, certificate: model.SecretRef, key: model.SecretRef, *, name: str | None = None
    ) -> ingress_model.Certificate:
        return await self._client._call(
            self._client._certificate.Given,
            certificate_pb2.GivenRequest(
                certificate=certificate, key=key, described=_common.described(name)
            ),
        )

    async def issue(
        self, hostnames: Iterable[str], issuer: str, *, name: str | None = None
    ) -> ingress_model.Certificate:
        request = certificate_pb2.IssueRequest(
            issuer=issuer, described=_common.described(name)
        )
        request.hostnames.extend(hostnames)
        return await self._client._call(self._client._certificate.Issue, request)

    async def get(self, certificate: str) -> ingress_model.Certificate:
        return await self._client._call(
            self._client._certificate.Get,
            certificate_pb2.GetRequest(certificate=ids.certificate(certificate)),
        )

    async def list(self) -> list[ingress_model.Certificate]:
        answer = await self._client._call(
            self._client._certificate.List, certificate_pb2.ListRequest()
        )
        return list(answer.certificates)

    async def update(self, certificate: str, *, name: str | None = None) -> ingress_model.Certificate:
        return await self._client._call(
            self._client._certificate.Update,
            certificate_pb2.UpdateRequest(
                certificate=ids.certificate(certificate), described=_common.described(name)
            ),
        )

    async def ready(self, certificate: str, timeout: float | None = None) -> ingress_model.Certificate:
        return await self._client._call(
            self._client._certificate.Ready,
            certificate_pb2.ReadyRequest(certificate=ids.certificate(certificate)),
            timeout=timeout,
        )

    async def renew(self, certificate: str) -> ingress_model.Certificate:
        return await self._client._call(
            self._client._certificate.Renew,
            certificate_pb2.RenewRequest(certificate=ids.certificate(certificate)),
        )

    async def remove(self, certificate: str) -> certificate_pb2.RemoveAnswer:
        return await self._client._call(
            self._client._certificate.Remove,
            certificate_pb2.RemoveRequest(certificate=ids.certificate(certificate)),
        )


class AsyncIssuerOperations(_AsyncGroup):
    """Certificate issuers, async."""

    async def get(self, issuer: str) -> issuer_pb2.GetAnswer:
        return await self._client._call(
            self._client._issuer.Get, issuer_pb2.GetRequest(issuer=issuer)
        )

    async def list(self) -> issuer_pb2.ListAnswer:
        return await self._client._call(self._client._issuer.List, issuer_pb2.ListRequest())


class AsyncRegistryOperations(_AsyncGroup):
    """Private registry sign-ins, async."""

    async def create(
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
        return await self._client._call(self._client._registry.Create, request)

    async def get(self, credential: str) -> model.RegistryCredential:
        return await self._client._call(
            self._client._registry.Get,
            registry_pb2.GetRequest(credential=ids.registry_credential(credential)),
        )

    async def list(self) -> list[model.RegistryCredential]:
        answer = await self._client._call(
            self._client._registry.List, registry_pb2.ListRequest()
        )
        return list(answer.credentials)

    async def update(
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
        return await self._client._call(self._client._registry.Update, request)

    async def remove(self, credential: str) -> registry_pb2.RemoveAnswer:
        return await self._client._call(
            self._client._registry.Remove,
            registry_pb2.RemoveRequest(credential=ids.registry_credential(credential)),
        )


class AsyncLicenseOperations(_AsyncGroup):
    """The cluster's license, async."""

    async def install(self, text: str) -> license_pb2.LicenseSeen:
        return await self._client._call(
            self._client._license.Install, license_pb2.InstallRequest(text=text)
        )

    async def get(self) -> license_pb2.LicenseSeen:
        return await self._client._call(self._client._license.Get, license_pb2.GetRequest())

    async def remove(self) -> license_pb2.LicenseSeen:
        return await self._client._call(
            self._client._license.Remove, license_pb2.RemoveRequest()
        )


class AsyncUsageOperations(_AsyncGroup):
    """The usage report, async."""

    async def get(self) -> usage_reports_pb2.Reporting:
        return await self._client._call(self._client._usage.Get, usage_reports_pb2.GetRequest())
