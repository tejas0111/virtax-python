"""Request builders shared by the sync and async clients."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ._pb.virtax.machine import machine_pb2 as machine_model
from ._pb.virtax.machine import model_pb2 as model

GiB = 1024**3
MiB = 1024**2
# A pause before reopening an ended event stream, so a flapping control node
# cannot turn a wait into a tight loop (the official SDK uses 250 ms).
REOPEN_PAUSE = 0.25
# A wait reads the machine again this often even when the event stream is
# silent, in case an event was lost (the official SDK uses 3 s).
RECHECK = 3.0


def whole_seconds(timeout: float) -> int:
    """A timeout in the API's whole seconds, rounded up (and never 0)."""
    return max(1, math.ceil(timeout))


def command_words(command: Sequence[str]) -> list[str]:
    """A command's words, refusing one string that would split into letters."""
    if isinstance(command, str):
        raise ValueError("a command is a sequence of arguments, not one string")
    return list(command)


_CALLED_OFF_TO_PHASE = {
    "start": "running",
    "hibernation": "hibernated",
    "move": "running",
}


def called_off_toward(machine: Any, phase: str) -> bool:
    """Whether the machine's last called-off operation was toward ``phase``."""
    return (
        machine.called_off is not None
        and _CALLED_OFF_TO_PHASE.get(machine.called_off) == phase
    )


def one_of(enum: Any, prefix: str, value: str, what: str) -> Any:
    """The enum's value for ``value``, or a ValueError naming what is allowed."""
    try:
        return getattr(enum, f"{prefix}{value.upper()}")
    except AttributeError:
        allowed = sorted(
            name.removeprefix(prefix).lower()
            for name in enum.keys()  # noqa: SIM118 - an EnumTypeWrapper is not a dict
            if name.startswith(prefix)
        )
        raise ValueError(f"{what} is one of {', '.join(allowed)}, not {value!r}") from None

_WHEN_IT_ENDS = {
    "stop": model.WhenItEnds.WHEN_IT_ENDS_STOP,
    "restart": model.WhenItEnds.WHEN_IT_ENDS_RESTART,
    "restart-on-failure": model.WhenItEnds.WHEN_IT_ENDS_RESTART_ON_FAILURE,
}

_PROTOCOLS = {
    "tcp": model.Rule.PROTOCOL_TCP,
    "udp": model.Rule.PROTOCOL_UDP,
    "icmp": model.Rule.PROTOCOL_ICMP,
}


def described(
    name: str | None = None,
    labels: Mapping[str, str] | None = None,
    tags: Iterable[str] | None = None,
) -> model.Described:
    """A name, labels and tags, as every create and update takes them."""
    out = model.Described()
    if name is not None:
        out.name = name
    if labels:
        out.labels.labels.update(labels)
    if tags:
        out.tags.tags.extend(tags)
    return out


def matching(
    name: str | None = None,
    labels: Mapping[str, str] | None = None,
    tags: Iterable[str] | None = None,
) -> model.Matching:
    out = model.Matching()
    if name is not None:
        out.name = name
    if labels:
        out.labels.update(labels)
    if tags:
        out.tags.extend(tags)
    return out


def size(
    cpus: int | None = None,
    memory: int | None = None,
    most_cpus: int | None = None,
    most_memory: int | None = None,
) -> model.Size:
    # The API requires a full start size; official SDK defaults are 1 CPU and 1 GiB.
    out = model.Size(cpus=1 if cpus is None else cpus, memory=GiB if memory is None else memory)
    if most_cpus is not None or most_memory is not None:
        if most_cpus is not None:
            out.most.cpus = most_cpus
        if most_memory is not None:
            out.most.memory = most_memory
    return out


def run(
    command: Sequence[str] | None = None,
    args: Sequence[str] | None = None,
    workdir: str | None = None,
    user: str | None = None,
    when_it_ends: str | None = None,
) -> model.Run:
    out = model.Run()
    if command:
        out.command.extend(command)
    if args:
        out.args.extend(args)
    if workdir is not None:
        out.workdir = workdir
    if user is not None:
        out.user = user
    if when_it_ends is not None:
        try:
            out.when_it_ends = _WHEN_IT_ENDS[when_it_ends]
        except KeyError:
            raise ValueError(
                f"when_it_ends is one of {', '.join(_WHEN_IT_ENDS)}, not {when_it_ends!r}"
            ) from None
    return out


def environment(
    env: Mapping[str, str | model.SecretRef] | None = None,
    env_from: Iterable[str] | None = None,
    files: Iterable[Mapping[str, Any]] | None = None,
) -> model.Environment:
    out = model.Environment()
    for name, value in (env or {}).items():
        if isinstance(value, model.SecretRef):
            out.env[name].secret.CopyFrom(value)
        else:
            out.env[name].value = value
    if env_from:
        out.env_from.extend(env_from)
    for file in files or ():
        given = model.SecretFile(path=file["path"], secret=file["secret"])
        if file.get("mode") is not None:
            given.mode = int(file["mode"])
        if file.get("user") is not None:
            given.user = file["user"]
        out.files.append(given)
    return out


def services(
    given: Iterable[tuple[str, Mapping[str, Any] | None]] | None,
) -> list[model.UsesService]:
    out = []
    for name, config in given or ():
        out.append(
            model.UsesService(
                service=name,
                config=json.dumps(config) if config is not None else None,
            )
        )
    return out


def inside(
    command: Sequence[str] | None = None,
    args: Sequence[str] | None = None,
    workdir: str | None = None,
    user: str | None = None,
    when_it_ends: str | None = None,
    env: Mapping[str, str | model.SecretRef] | None = None,
    env_from: Iterable[str] | None = None,
    files: Iterable[Mapping[str, Any]] | None = None,
    service_list: Iterable[tuple[str, Mapping[str, Any] | None]] | None = None,
) -> model.Inside:
    out = model.Inside()
    if any(x is not None for x in (command, args, workdir, user, when_it_ends)):
        out.run.CopyFrom(run(command, args, workdir, user, when_it_ends))
    if env or env_from or files:
        out.environment.CopyFrom(environment(env, env_from, files))
    out.services.extend(services(service_list))
    return out


def oci_start(
    disk: str,
    cpus: int | None = None,
    memory: int | None = None,
    most_cpus: int | None = None,
    most_memory: int | None = None,
    interrupt_controller: str | None = None,
    **inside_kwargs: Any,
) -> model.Start:
    oci = model.FromOci(
        disk=disk,
        size=size(cpus, memory, most_cpus, most_memory),
    )
    if interrupt_controller is not None:
        oci.interrupt_controller = one_of(
            machine_model.InterruptController,
            "INTERRUPT_CONTROLLER_",
            interrupt_controller.replace("-", "_"),
            "interrupt_controller",
        )
    if inside_kwargs:
        oci.inside.CopyFrom(inside(**inside_kwargs))
    return model.Start(oci=oci)


def efi_start(
    disk: str,
    cpus: int | None = None,
    memory: int | None = None,
    architecture: str | None = None,
) -> model.Start:
    efi = model.FromEfi(disk=disk, size=size(cpus, memory))
    if architecture is not None:
        efi.architecture = one_of(
            machine_model.Architecture, "ARCHITECTURE_", architecture, "architecture"
        )
    return model.Start(efi=efi)


def point_start(point: str, disk: str) -> model.Start:
    return model.Start(point=model.FromPoint(point=point, disk=disk))


def point_devices(
    point: model.Point, point_disks: Mapping[str, str] | None = None
) -> list[model.Device]:
    """Devices a machine made from POINT needs: its nets and copies of its other blocks."""
    found: list[model.Device] = []
    for device in point.shape.devices:
        kind = device.WhichOneof("kind")
        if kind == "net":
            net = model.NetDevice()
            net.CopyFrom(device.net)
            net.ClearField("address")  # the new machine gets its own address
            found.append(model.Device(net=net))
        elif kind == "block" and device.block.name != "boot":
            name = device.block.name
            if not point_disks or name not in point_disks:
                raise ValueError(
                    f"point {point.id} has block device {name!r}: pass a copy in point_disks"
                )
            found.append(block_device(name, point_disks[name], device.block.mount_at or None))
    return found


def net_device(
    name: str,
    network: str,
    address: str | None = None,
    egress: str | model.Egress | None = None,
    names: Iterable[str] | None = None,
) -> model.Device:
    net = model.NetDevice(name=name, network=network)
    if address is not None:
        net.address = address
    if egress is not None:
        net.egress.CopyFrom(parse_egress(egress))
    if names:
        net.names.extend(names)
    return model.Device(net=net)


def block_device(name: str, disk: str, mount_at: str | None = None) -> model.Device:
    block = model.BlockDevice(name=name, disk=disk)
    if mount_at is not None:
        block.mount_at = mount_at
    return model.Device(block=block)


def _port(part: str) -> model.PortOrRange:
    if "-" in part:
        low, _, high = part.partition("-")
        return model.PortOrRange(ports=model.PortRange(**{"from": int(low), "to": int(high)}))
    return model.PortOrRange(port=int(part))


def _rule(spec: str) -> model.Rule:
    words = spec.split()
    if len(words) < 2:
        raise ValueError(f"a rule is 'allow|deny ADDRESS [tcp|udp|icmp [PORTS]]', not {spec!r}")
    action = {"allow": model.Rule.ACTION_ALLOW, "deny": model.Rule.ACTION_DENY}.get(words[0])
    if action is None:
        raise ValueError(f"a rule starts with allow or deny, not {words[0]!r}")
    rule = model.Rule(action=action, to=words[1])
    if len(words) > 2:
        try:
            rule.protocol = _PROTOCOLS[words[2]]
        except KeyError:
            raise ValueError(f"unknown protocol {words[2]!r}: use tcp, udp or icmp") from None
    if len(words) > 3:
        rule.ports.extend(_port(part) for part in words[3].split(","))
    return rule


def parse_egress(spec: str | model.Egress) -> model.Egress:
    """``all``, ``none`` or rules such as ``allow 10.0.0.0/8 tcp 5432,5433``."""
    if isinstance(spec, model.Egress):
        return spec
    text = spec.strip()
    if text == "all":
        return model.Egress(everything=True)
    if text == "none":
        return model.Egress(everything=False)
    rules = model.Rules()
    for part in text.split(";"):
        if part.strip():
            rules.rules.append(_rule(part.strip()))
    return model.Egress(rules=rules)


def chunks(data: bytes, size: int = 64 * 1024) -> Iterable[bytes]:
    for at in range(0, len(data), size):
        yield data[at : at + size]
