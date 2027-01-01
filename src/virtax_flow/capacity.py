"""Read-only N-1 placement proofs for full-RAM, simultaneous forks.

Consistent partial point pins confirm only the workers in ``on``. Duplicates,
unknown workers, out-of-target copies or a count differing from the explicit
targets (all same-architecture workers if implicit) make the entire point's
reported copies possible-only. Pool eligibility ignores pins.

For rules 13/15, nonzero or missing existing RAM commitments cannot establish
a positive slot lower bound: public inventory omits existing underlying layers.
Such workers remain possible-only (``existing_layer_accounting_unavailable``),
so an otherwise apparent fit is unknown rather than a placement proof.
"""

from __future__ import annotations

import json
import math
import struct
import sys
import time
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from pathlib import Path
from typing import Any, NoReturn

from . import ids
from ._capacity_flow import solve
from ._pb.virtax.cluster import cluster_pb2 as cluster
from ._pb.virtax.control import cluster_pb2 as control
from ._pb.virtax.machine import model_pb2 as model
from ._pb.virtax.machine.machine_pb2 import ARCHITECTURE_ARM64 as ARM
from ._pb.virtax.machine.machine_pb2 import ARCHITECTURE_X86_64 as X86
from ._pb.virtax.machine.machine_pb2 import INTERRUPT_CONTROLLER_GIC_V2 as V2
from ._pb.virtax.machine.machine_pb2 import INTERRUPT_CONTROLLER_GIC_V3 as V3
from .client import Client
from .config import Retry
from .endpoint import BadEndpoint
from .errors import VirtaxError

MAX_BYTES = 1 << 20
MAX_REPORT_BYTES = 16 << 20  # Conservative canonical JSON budget, checked before solving.
MAX_FORKS = (1 << 31) - 1
# Keep older reviewed generations; do not infer support from a lower bound.
# Rules 14 stays unvalidated; rules 15 includes carried-hibernation layers.
SUPPORTED_RULES = frozenset((*range(1, 14), 15))
SHARED_LAYER_RULES = frozenset((13, 15))
EXIT_CODES = {"fit": 0, "deficit": 1, "invalid": 2, "unknown": 3}
Report = dict[str, Any]
Pair = tuple[str, str]


class ManifestError(Exception):
    """Only stable, non-sensitive codes are used as messages."""


class _OutputTooLarge(ManifestError):
    """Discard accumulated diagnostics as they too may exceed the budget."""


@dataclass(frozen=True)
class Manifest:
    points: tuple[tuple[str, int], ...]
    safety_margin_bytes: int = 0
    arm_compatible: frozenset[Pair] = frozenset()


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ManifestError("duplicate_key")
    return obj


def _bad_number(_: str) -> NoReturn:
    raise ManifestError("invalid_number")


def _name(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and not any(c.isspace() or unicodedata.category(c) in {"Cc", "Cs"} for c in value)
    )


def _integer(value: Any, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def parse_manifest(data: bytes | str) -> Manifest:
    try:
        raw = data.encode() if isinstance(data, str) else data
        if len(raw) > MAX_BYTES:
            raise ManifestError("manifest_too_large")
        obj = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_bad_number,
            parse_float=_bad_number,
        )
    except (ValueError, RecursionError) as exc:
        raise ManifestError("invalid_json") from exc
    if not isinstance(obj, dict) or obj.keys() - {
        "version",
        "points",
        "safety_margin_bytes",
        "arm_compatible",
    }:
        raise ManifestError("invalid_manifest")
    if not _integer(obj.get("version"), 1, 1):
        raise ManifestError("invalid_version")
    margin = obj.get("safety_margin_bytes", 0)
    if not _integer(margin, 0, (1 << 64) - 1):
        raise ManifestError("invalid_margin")
    entries = obj.get("points")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 128:
        raise ManifestError("invalid_points")
    demand: dict[str, int] = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.keys() != {"point", "forks"}:
            raise ManifestError("invalid_point_entry")
        p = entry["point"]
        if not _name(p):
            raise ManifestError("invalid_point")
        try:
            ids.point(p)
        except ids.InvalidId:
            raise ManifestError("invalid_point") from None
        if p in demand:
            raise ManifestError("duplicate_point")
        if not _integer(entry["forks"], 1, MAX_FORKS):
            raise ManifestError("invalid_forks")
        demand[p] = entry["forks"]
    if sum(demand.values()) > MAX_FORKS:
        raise ManifestError("too_many_forks")
    attestations = obj.get("arm_compatible", [])
    if not isinstance(attestations, list):
        raise ManifestError("invalid_arm_compatible")
    pairs: set[Pair] = set()
    for item in attestations:
        if not isinstance(item, dict) or item.keys() != {"point", "worker", "evidence"}:
            raise ManifestError("invalid_attestation")
        p, w, ref = item["point"], item["worker"], item["evidence"]
        if (
            not _name(p)
            or p not in demand
            or not _name(w)
            or not isinstance(ref, str)
            or not ref.strip()
            or any(unicodedata.category(c) == "Cs" for c in ref)
        ):
            raise ManifestError("invalid_attestation")
        if (p, w) in pairs:
            raise ManifestError("duplicate_attestation")
        pairs.add((p, w))
    return Manifest(tuple(sorted(demand.items())), margin, frozenset(pairs))


def load_manifest(path: str | Path) -> Manifest:
    try:
        with Path(path).open("rb") as stream:
            return parse_manifest(stream.read(MAX_BYTES + 1))
    except (OSError, ValueError):
        raise ManifestError("manifest_unreadable") from None


@dataclass(frozen=True)
class Pin:
    on: tuple[str, ...]
    to: tuple[str, ...]
    workers: int
    waiting: bool


@dataclass(frozen=True)
class Member:
    name: str
    build: str | None
    membership: int
    health: int
    placement: int | None
    cpus: int | None
    total: int | None
    used: int | None
    given: int | None
    policy: str | None
    multiplier: bytes | None  # IEEE-754 binary64, including NaN sign and payload
    disabled: bool
    arch: int | None
    controllers: tuple[int, ...]
    puts_away: bool = False


@dataclass(frozen=True)
class Point:
    id: str
    cpus: int
    memory: int
    most: tuple[int, int] | None
    kind: int
    blocks: tuple[str, ...]
    disks: tuple[Pair, ...]
    arch: int | None
    controller: int | None
    pin: Pin | None
    blockers: tuple[str, ...]


@dataclass(frozen=True)
class Disk:
    id: str
    arch: int | None
    pin: Pin | None
    blockers: tuple[str, ...]


@dataclass(frozen=True)
class Version:
    build: str
    rules: int
    differing: tuple[str, ...]
    pending: tuple[int, tuple[Pair, ...], bytes | None] | None


@dataclass(frozen=True)
class Inventory:
    version: Version
    workers: tuple[Member, ...]
    # Missing entries represent only a corresponding typed no-such-* result.
    points: tuple[Point, ...]
    disks: tuple[Disk, ...]


@dataclass(frozen=True)
class Snapshot:
    started_at: str
    finished_at: str
    inventory: Inventory | None
    error: str | None = None


class _Malformed(Exception):
    pass


def _version(v: control.VersionAnswer) -> Version:
    pending = None
    if v.HasField("raise"):
        proposal = getattr(v, "raise")
        waits = tuple(
            sorted(
                (x.node, x.applies.SerializeToString().hex() if x.HasField("applies") else "-")
                for x in proposal.waits_for
            )
        )
        pending = (
            proposal.to,
            waits,
            proposal.due.SerializeToString() if proposal.HasField("due") else None,
        )
    return Version(v.build, v.rules, tuple(sorted(v.differing)), pending)


def _optional(msg: Any, name: str) -> Any:
    return getattr(msg, name) if msg.HasField(name) else None


def _counter(msg: cluster.Member, name: str, bits: int = 64) -> int | None:
    value = _optional(msg, name)
    if value is not None and not _integer(value, 0, (1 << bits) - 1):
        raise _Malformed("invalid_telemetry")
    return value


def _members(nodes: control.NodesAnswer, rules: int) -> tuple[Member, ...]:
    result: dict[str, Member] = {}
    for m in nodes.members:
        kind = m.node.WhichOneof("kind")
        if kind == "ingress":
            continue
        name = m.node.worker.name
        if kind != "worker" or not _name(name) or name in result:
            raise _Malformed("invalid_worker")
        if len(result) >= 128:
            raise _Malformed("worker_limit")
        policy = m.overcommit.WhichOneof("most") if m.HasField("overcommit") else "absent"
        result[name] = Member(
            name,
            _optional(m, "build"),
            m.membership,
            m.health,
            _optional(m, "placement"),
            _counter(m, "cpus", 32),
            _counter(m, "memory_total"),
            _counter(m, "memory_in_use"),
            _counter(m, "memory_given"),
            policy,
            struct.pack(">d", m.overcommit.times) if policy == "times" else None,
            m.overcommit.disabled,
            m.has.architecture if m.HasField("has") else None,
            tuple(sorted(m.has.interrupt_controllers)),
            rules == 15 and m.HasField("put_away_room"),
        )
    return tuple(result[k] for k in sorted(result))


def _pin(obj: model.Point | model.Disk) -> Pin | None:
    if not obj.HasField("pinned"):
        return None
    pin = obj.pinned
    return Pin(tuple(sorted(pin.on)), tuple(sorted(pin.to)), pin.workers, pin.HasField("waiting"))


def _flags(obj: model.Point | model.Disk, kind: str) -> list[str]:
    result = [] if obj.ready else [kind + "_not_ready"]
    return result + [kind + "_" + f for f in ("failed", "doubtful") if obj.HasField(f)]


def _point(raw: model.Point) -> Point:
    mapping = tuple(sorted((d.name, d.disk) for d in raw.disks))
    names = {n for n, _ in mapping}
    if len(names) != len(mapping) or any(not n.strip() for n in names):
        raise _Malformed("invalid_disk_mapping")
    for _, disk in mapping:
        try:
            ids.disk(disk)
        except ids.InvalidId:
            raise _Malformed("invalid_disk_id") from None
        if not _name(disk):
            raise _Malformed("invalid_disk_id")
    shape = raw.shape
    if not raw.HasField("shape"):
        raise _Malformed("missing_shape")
    blocks: set[str] = set()
    for device in shape.devices:
        kind = device.WhichOneof("kind")
        if kind == "net":
            continue
        name = device.block.name
        if kind != "block" or not name.strip() or name in blocks:
            raise _Malformed("invalid_device")
        blocks.add(name)
    blocked = _flags(raw, "point")
    if "boot" not in names:
        blocked.append("missing_boot")
    if blocks - names:
        blocked.append("missing_block")
    return Point(
        raw.id,
        shape.cpus,
        shape.memory,
        (shape.most.cpus, shape.most.memory) if shape.HasField("most") else None,
        shape.kind,
        tuple(sorted(blocks)),
        mapping,
        raw.needs.architecture if raw.HasField("needs") else None,
        _optional(raw.needs, "interrupt_controller"),
        _pin(raw),
        tuple(blocked),
    )


def _disk(raw: model.Disk) -> Disk:
    blocked = _flags(raw, "disk")
    if not raw.frozen:
        blocked.append("disk_unfrozen")
    if raw.HasField("waiting"):
        blocked.append("disk_waiting")
    # Rules 12: a disk whose worker lost its newest writes is refused for copies,
    # captures and starts from a point (DiskLost) until that worker finds it.
    if raw.HasField("lost"):
        blocked.append("disk_lost")
    return Disk(raw.id, _optional(raw, "architecture"), _pin(raw), tuple(blocked))


@dataclass(frozen=True)
class _Reads:
    version: Callable[[], control.VersionAnswer]
    nodes: Callable[[], control.NodesAnswer]
    point: Callable[[str], Any]
    disk: Callable[[str], Any]


def _get(read: Callable[[str], Any], key: str, kind: str) -> Any:
    try:
        raw = read(key).raw
    except VirtaxError as exc:
        if (
            exc.class_ == "missing"
            and exc.code == "no-such-" + kind
            and kind in exc.failure.fields
            and exc.failure.fields[kind] == key
        ):
            return None
        raise
    if raw.id != key:
        raise _Malformed("wrong_" + kind + "_id")
    return raw


def _read(reads: _Reads, manifest: Manifest) -> Inventory:
    version = _version(reads.version())
    workers = _members(reads.nodes(), version.rules)
    points = tuple(
        _point(raw)
        for p, _ in sorted(manifest.points)
        if (raw := _get(reads.point, p, "point")) is not None
    )
    refs = {d for point in points for _, d in point.disks}
    if len(refs) > 512:
        raise _Malformed("disk_limit")
    disks = tuple(
        _disk(raw) for d in sorted(refs) if (raw := _get(reads.disk, d, "disk")) is not None
    )
    return Inventory(version, workers, points, disks)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _valid_timeout(timeout: float) -> bool:
    return type(timeout) in (float, int) and 0 < timeout <= sys.float_info.max


def collect(
    client: Client,
    manifest: Manifest,
    *,
    timeout: float = 5.0,
    clock: Callable[[], datetime] = _now,
) -> Snapshot:
    """The SDK sets unary deadlines on Client construction, not on individual Gets.

    Callers supplying a client must configure it with this timeout and retries off.
    """
    if not _valid_timeout(timeout):
        raise ManifestError("invalid_timeout")
    start = _timestamp(clock())
    inventory = None
    error = None
    try:
        reads = _Reads(
            client.cluster.version, client.cluster.nodes, client.point.get, client.disk.get
        )
        first = _read(reads, manifest)
        if first != _read(reads, manifest):
            error = "snapshot_drift"
        else:
            inventory = first
    except _Malformed as exc:
        error = str(exc)
    except VirtaxError as exc:
        error = {"unavailable": "rpc_unavailable", "forbidden": "rpc_forbidden"}.get(
            exc.class_, "rpc_error"
        )
    except Exception:
        # Includes conversion errors in the SDK; never publish exception prose.
        error = "read_failed"
    return Snapshot(start, _timestamp(clock()), inventory, error)


def canonical_json(report: Report) -> str:
    return (
        json.dumps(
            report, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
        + "\n"
    )


class _Issues:
    def __init__(self) -> None:
        self.items: set[tuple[str, ...]] = set()

    def add(
        self, code: str, *, point: str = "", disk: str = "", worker: str = "", field: str = ""
    ) -> None:
        self.items.add((code, point, disk, worker, field))

    def render(self) -> list[dict[str, str | None]]:
        return [
            dict(code=c, point=p or None, disk=d or None, worker=w or None, field=f or None)
            for c, p, d, w, f in sorted(self.items)
        ]


def _empty(
    decision: str,
    issues: _Issues,
    manifest: Manifest | None = None,
    snapshot: Snapshot | None = None,
) -> Report:
    version = snapshot.inventory.version if snapshot and snapshot.inventory else None
    return dict(
        version=1,
        decision=decision,
        started_at=snapshot.started_at if snapshot else None,
        finished_at=snapshot.finished_at if snapshot else None,
        build=(version.build or None) if version else None,
        rules=version.rules if version else None,
        memory_bytes=None,
        safety_margin_bytes=str(manifest.safety_margin_bytes) if manifest else None,
        demand=sum(n for _, n in manifest.points) if manifest else None,
        warm_status=None,
        pool_status=None,
        points=[],
        workers=[],
        issues=issues.render(),
        scenarios=[],
        advice=None,
    )


def invalid_report(code: str = "invalid_invocation") -> Report:
    issues = _Issues()
    issues.add(code)
    return _empty("invalid", issues)


class _Match(IntEnum):
    NO = 0
    MAYBE = 1
    YES = 2


def _status(m: Member, issues: _Issues) -> _Match:
    result = _Match.YES
    checks: tuple[tuple[str, int | None, dict[int, str]], ...] = (
        (
            "membership",
            m.membership,
            {cluster.MEMBERSHIP_DRAINING: "draining", cluster.MEMBERSHIP_DRAINED: "drained"},
        ),
        ("health", m.health, {cluster.HEALTH_DEAD: "dead"}),
        ("placement", m.placement, {cluster.PLACEMENT_EXCLUDED: "excluded"}),
    )
    for field, value, rejected in checks:
        if value == 0:
            continue
        if value is not None and value in rejected:
            issues.add(rejected[value], worker=m.name, field=field)
            result = _Match.NO
        else:
            issues.add(
                field + ("_absent" if value is None else "_unknown"), worker=m.name, field=field
            )
            result = min(result, _Match.MAYBE)
    return result


def _slots(
    m: Member, memory: int | None, margin: int, demand: int, issues: _Issues
) -> tuple[int | None, int, int, bool]:
    missing = []
    if not m.total:
        missing.append("memory_total")
    if m.used is None:
        missing.append("memory_in_use")
    times = struct.unpack(">d", m.multiplier)[0] if m.multiplier is not None else 0.0
    valid_times = math.isfinite(times) and times > 0
    if valid_times:
        if m.given is None:
            missing.append("memory_given")
    elif not (m.policy == "disabled" and m.disabled):
        missing.append("overcommit")
    ram_complete = not missing
    if m.cpus is None:
        missing.append("cpus")
    for field in missing:
        issues.add("capacity_incomplete", worker=m.name, field=field)
    if memory is None:
        return None, 0, 0, bool(missing)
    if not m.total:
        return None, 0, demand, True
    bound = m.total - (m.used or 0)
    if valid_times:
        n, d = times.as_integer_ratio()
        bound = min(bound, m.total * n // d - (m.given or 0))
    slots = max(0, bound - margin) // memory
    upper = min(slots, demand)
    return (slots if ram_complete else None, upper if ram_complete else 0, upper, bool(missing))


def _compatible(p: Point, m: Member, attested: bool, issues: _Issues) -> _Match:
    result = _Match.YES

    def reason(code: str, match: _Match) -> None:
        nonlocal result
        issues.add(code, point=p.id, worker=m.name)
        result = min(result, match)

    if m.cpus is None:
        reason("cpu_absent", _Match.MAYBE)
    elif m.cpus < p.cpus:
        reason("cpu_too_small", _Match.NO)
    need, host = p.arch or X86, m.arch or X86
    if need == ARM and p.controller == V2 and max(p.cpus, p.most[0] if p.most else 0) > 8:
        reason("gic_cpu_limit", _Match.NO)
    if need not in (X86, ARM) or host not in (X86, ARM):
        reason("arch_unknown", _Match.MAYBE)
    elif need != host:
        reason("arch_mismatch", _Match.NO)
    elif need == X86:
        if p.controller is not None or m.controllers:
            reason("x86_controller", _Match.MAYBE)
    else:
        gic = p.controller or V3
        have = m.controllers or (V3,)
        if gic not in (V3, V2) or (gic not in have and any(c not in (V3, V2) for c in have)):
            reason("gic_unknown", _Match.MAYBE)
        elif gic not in have:
            reason("gic_mismatch", _Match.NO)
        if not attested:
            reason("arm_model_unverified", _Match.MAYBE)
        elif result != _Match.NO:
            reason("arm_attested", _Match.YES)
    return result


def _whole(
    p: Point, workers: dict[str, Member], rules: int, issues: _Issues
) -> tuple[set[str], bool]:
    """Return reported inventory workers and whether their pin evidence is consistent."""
    pin = p.pin
    if rules < 9 or pin is None:
        return set(), False
    on, targets = set(pin.on), set(pin.to)
    duplicate = len(on) != len(pin.on) or len(targets) != len(pin.to)
    orphan = bool((on | targets) - workers.keys())
    if duplicate:
        issues.add("duplicate_pin", point=p.id)
    if orphan:
        issues.add("orphan_pin", point=p.id)
    if not targets:
        targets = {w for w, m in workers.items() if (m.arch or X86) == (p.arch or X86)}
    inconsistent = duplicate or orphan or pin.workers != len(targets) or not on <= targets
    if inconsistent:
        issues.add("pin_inconsistent", point=p.id)
    if pin.waiting:
        issues.add("pin_waiting", point=p.id)
    return on & workers.keys(), not inconsistent


def _blocked(p: Point, disks: dict[str, Disk], issues: _Issues) -> bool:
    for reason in p.blockers:
        issues.add(reason, point=p.id)
    blocked = bool(p.blockers)
    for name, ref in p.disks:
        disk = disks.get(ref)
        if disk and name == "boot" and disk.arch is not None and disk.arch != (p.arch or X86):
            raise _Malformed("boot_arch_conflict")
        for reason in disk.blockers if disk else ("disk_missing",):
            blocked = True
            issues.add(reason, point=p.id, disk=ref)
    if not blocked and (not p.memory or not p.cpus):
        raise _Malformed("invalid_shape")
    return blocked


@dataclass
class _Bounds:
    known: set[Pair]
    possible: set[Pair]

    def scenario(self, demand: dict[str, int], low: dict[str, int], high: dict[str, int]) -> Report:
        known = solve(demand, low, self.known)
        possible = solve(demand, high, self.possible)
        total = sum(demand.values())
        lower, upper = known["flow"], possible["flow"]
        assert 0 <= lower <= upper <= total
        status = "fit" if lower == total else "deficit" if upper < total else "unknown"
        return dict(
            status=status,
            missing_min=total - upper,
            missing_max=total - lower,
            known=known,
            possible=possible,
        )


def _summary(scenarios: list[Report], mode: str) -> str:
    statuses = {s[mode]["status"] for s in scenarios}
    return "deficit" if "deficit" in statuses else "unknown" if "unknown" in statuses else "fit"


def _projected_bytes(
    demand: dict[str, int], candidates: dict[str, int], report: Report, issues: _Issues
) -> int:
    """Bound UTF-8 JSON without expanding repeated identifiers or individual forks."""
    sizes: dict[str, int] = {}

    def size(name: str) -> int:
        if name not in sizes:
            # Six bytes per code point covers UTF-8 and JSON control escapes.
            sizes[name] = 6 * len(name) + 3  # quotes and separator
        return sizes[name]

    # Fixed allowances cover keys, punctuation, bounded numbers and status codes.
    base = 1024 + size(report["build"] or "")
    base += sum(160 + size(row["worker"]) for row in report["workers"])
    base += sum(
        64 + size(row["point"]) + sum(map(size, row["whole_on"])) for row in report["points"]
    )
    base += sum(160 + size(p) + size(d) + size(w) for _, p, d, w, _ in issues.items)

    # A cut lists each vertex at most once. Each positive assignment consumes
    # at least one fork and each (point, worker) appears at most once per proof.
    names = sorted(map(size, candidates), reverse=True)
    # Advice is compact: it repeats at most the requested points and worker names.
    base += 512 + 4 * sum(names)
    proof = 256 + sum(map(size, demand)) + sum(names)
    for p, forks in demand.items():
        count = min(forks, len(names))
        proof += count * (64 + size(p)) + sum(names[:count])
    # Baseline plus each loss, warm and pool, known and possible.
    return base + sum(names) + (1 + len(names)) * (256 + 4 * proof)


def _advice(
    report: Report,
    demand: dict[str, int],
    lower: dict[str, int],
    scenarios: list[Report],
    known_pairs: set[Pair],
    blocked: set[str],
) -> Report:
    """Turn the baseline proof into compact, model-relative next steps.

    ``additional_workers`` assumes each added worker matches the largest
    confirmed slot count, is eligible for every point, and holds whole copies
    for warm placement. It is a sizing hint under the same model, not a
    reservation; ``copy_points_for_warm`` lists the baseline warm-cut points.

    Points blocked by a failed, doubtful or lost disk are left out of the
    actionable fields: they cannot be copied or started from and no added
    worker rescues them. Their demand still counts in ``slots_needed_min`` and
    their blocker is reported in ``issues``.
    """
    baseline = scenarios[0]
    warm_missing = max(row["warm"]["missing_min"] for row in scenarios)
    pool_missing = max(row["pool"]["missing_min"] for row in scenarios)
    usable = {point: count for point, count in demand.items() if point not in blocked}
    total = sum(usable.values())
    slots = [n for n in lower.values() if n > 0]
    max_slots = max(slots, default=None)
    additional: int | None = None
    if max_slots is not None and max_slots > 0:
        existing_total = sum(lower.values())
        existing_max = max(lower.values(), default=0)
        need_after_loss = total
        additional = 0
        while additional <= 128:
            if (
                existing_total + additional * max_slots - max(existing_max, max_slots)
                >= need_after_loss
            ):
                break
            additional += 1
        if additional > 128:
            additional = None
    warm_cut = baseline["warm"]["possible"].get("cut")
    copy_points = (
        sorted(point for point in warm_cut["points"] if point not in blocked)
        if baseline["warm"]["missing_min"] > 0 and warm_cut
        else []
    )
    copy_targets = {
        point: sorted(worker for p, worker in known_pairs if p == point) for point in copy_points
    }
    drain_safe = sorted(
        row["lost"]
        for row in scenarios
        if row["lost"] is not None
        and row["warm"]["status"] == "fit"
        and row["pool"]["status"] == "fit"
    )
    return dict(
        slots_needed_min=dict(warm=warm_missing, pool=pool_missing),
        max_confirmed_slots_per_worker=max_slots,
        additional_workers=additional,
        copy_points_for_warm=copy_points,
        warm_copy_targets=copy_targets,
        warm_copies_for_added_workers=sorted(usable) if additional else [],
        drain_safe_workers=drain_safe,
    )


def _evaluate(manifest: Manifest, inventory: Inventory, issues: _Issues, report: Report) -> None:
    version = inventory.version
    # v0.1.27 apply/place.rs retains rules-13 layer reckoning, including
    # carried hibernations from rules 15. Unreviewed generations fail closed.
    if not version.build.strip() or version.rules not in SUPPORTED_RULES:
        raise _Malformed("unsupported_version")
    if version.rules < 8 and (
        any(p.arch not in (None, X86) for p in inventory.points)
        or any(m.arch not in (None, X86) for m in inventory.workers)
    ):
        raise _Malformed("legacy_arch_conflict")
    if version.differing:
        issues.add("differing_builds")
    if version.pending:
        issues.add("pending_raise")
    if version.rules < 9:
        issues.add("pin_reporting_unsupported")
    workers = {m.name: m for m in inventory.workers}
    points = {p.id: p for p in inventory.points}
    disks = {d.id: d for d in inventory.disks}
    demand = dict(sorted(manifest.points))
    total = sum(demand.values())
    blocked = {p.id for p in inventory.points if _blocked(p, disks, issues)}
    sizes = {p.memory for p in inventory.points if p.memory}
    if len(sizes) > 1:
        raise ManifestError("mixed_memory")
    memory = next(iter(sizes), None)
    report["memory_bytes"] = str(memory) if memory else None
    status = {w: _status(m, issues) for w, m in workers.items()}
    # Since rules 14, put-away placement uses memory_kept + the put-away
    # file, not free host RAM. Cluster.Nodes deliberately redacts memory_kept;
    # neither a fit nor a deficit can be proved from this inventory for these
    # candidates. Presence of put_away_room (even zero) identifies the mode.
    if version.rules == 15 and any(
        m.puts_away and status[w] != _Match.NO for w, m in workers.items()
    ):
        raise _Malformed("put_away_accounting_unavailable")
    for pid, w in sorted(manifest.arm_compatible):
        if w not in workers or (
            status[w] != _Match.NO
            and (workers[w].arch != ARM or (pid in points and points[pid].arch != ARM))
        ):
            raise ManifestError("invalid_attestation_reference")

    lower: dict[str, int] = {}
    upper: dict[str, int] = {}
    incomplete = False
    # For reviewed shared-layer rules, apply conservative accounting:
    # each distinct demanded point on a worker contributes a shared layer M,
    # so we subtract the number of distinct points P from each worker's slot count.
    # This reserve is sufficient only for an otherwise empty worker. Existing
    # hidden layer commitments below invalidate any positive lower bound.
    shared_layers = version.rules in SHARED_LAYER_RULES
    P = len(demand)  # distinct demanded points
    for w in sorted(workers):
        candidate = status[w] != _Match.NO
        exact = None
        low = high = 0
        if candidate:
            exact, low, high, missing = _slots(
                workers[w], memory, manifest.safety_margin_bytes, total, issues
            )
            incomplete |= missing
            if shared_layers and exact is not None:
                # Shared-layer accounting: subtract the distinct demanded
                # points from the physical slot count, then cap at demand.
                # For rules <= 12, or when exact is None (incomplete RAM; keep
                # _slots' optimistic upper bound), the numbers are unchanged.
                exact = max(0, exact - P)
                low = high = min(exact, total)
            if shared_layers and (workers[w].given != 0 or workers[w].used != 0):
                # Public telemetry omits existing machines' underlying layers.
                # The demanded-point reserve alone cannot prove a lower bound.
                issues.add("existing_layer_accounting_unavailable", worker=w)
                exact, low = None, 0
                incomplete = True
            lower[w], upper[w] = low, high
        report["workers"].append(
            dict(
                worker=w,
                candidate=candidate,
                slots_exact=exact,
                slots_known=low,
                slots_possible=high,
            )
        )

    pool, warm = _Bounds(set(), set()), _Bounds(set(), set())
    for pid, forks in demand.items():
        point = points.get(pid)
        whole, consistent = (
            _whole(point, workers, version.rules, issues) if point else (set(), False)
        )
        report["points"].append(dict(point=pid, forks=forks, whole_on=sorted(whole)))
        if point is None:
            issues.add("point_missing", point=pid)
            continue
        if pid in blocked:
            continue
        for w in lower:
            pair = (pid, w)
            match = min(
                status[w], _compatible(point, workers[w], pair in manifest.arm_compatible, issues)
            )
            if match == _Match.YES:
                pool.known.add(pair)
                if consistent and w in whole:
                    warm.known.add(pair)
            if match != _Match.NO:
                pool.possible.add(pair)
                if w in whole or version.rules < 9:
                    warm.possible.add(pair)
    if _projected_bytes(demand, lower, report, issues) > MAX_REPORT_BYTES:
        raise _OutputTooLarge("output_too_large")
    scenarios: list[Report] = []
    losses: list[str | None] = [None, *lower]
    for lost in losses:
        lo = {w: n for w, n in lower.items() if w != lost}
        hi = {w: n for w, n in upper.items() if w != lost}
        scenarios.append(
            dict(lost=lost, warm=warm.scenario(demand, lo, hi), pool=pool.scenario(demand, lo, hi))
        )
    verdict = _summary(scenarios, "warm")
    decision = "unknown" if incomplete and verdict == "fit" else verdict
    report.update(
        scenarios=scenarios,
        warm_status=verdict,
        pool_status=_summary(scenarios, "pool"),
        decision=decision,
        issues=issues.render(),
        layer_accounting="conservative_shared_layers" if shared_layers else None,
    )
    report["advice"] = _advice(report, demand, lower, scenarios, pool.known, blocked)


def evaluate(manifest: Manifest, snapshot: Snapshot) -> Report:
    issues = _Issues()
    if snapshot.error or snapshot.inventory is None:
        issues.add(snapshot.error or "incomplete_snapshot")
        return _empty("unknown", issues, manifest, snapshot)
    report = _empty("unknown", issues, manifest, snapshot)
    try:
        _evaluate(manifest, snapshot.inventory, issues, report)
    except _OutputTooLarge as exc:
        return invalid_report(str(exc))
    except (ManifestError, _Malformed) as exc:
        issues.add(
            str(exc),
            field="build_nonblank_and_rules_1_to_13_or_15"
            if str(exc) == "unsupported_version"
            else "",
        )
        # A failed validation can also have accumulated many disk diagnostics.
        if _projected_bytes({}, {}, report, issues) > MAX_REPORT_BYTES:
            return invalid_report("output_too_large")
        return _empty(
            "invalid" if isinstance(exc, ManifestError) else "unknown", issues, manifest, snapshot
        )
    return report


def _point_memory(model: Any) -> int | None:
    raw = getattr(model, "raw", None)
    shape = getattr(raw, "shape", None)
    memory = getattr(shape, "memory", None)
    return int(memory) if isinstance(memory, int) and memory > 0 else None


def discover_manifest(
    client: Client,
    *,
    forks: int,
    points: Iterable[str] | None = None,
    safety_margin_bytes: int = 0,
) -> tuple[Manifest, dict[str, Any]]:
    """Build a capacity manifest from ready points (read-only Point/Disk.List).

    With ``points`` given, every named point must be ready, usable and share
    one positive memory size. Without it, the largest group of ready usable
    points sharing the same positive memory size is selected (ties: smaller
    memory, then point id), sorted by id so the generated manifest is
    deterministic. Failed and doubtful points (rules 5: a disk that cannot be
    vouched for) are unusable and skipped; naming one raises ``point_not_ready``.

    Under rules 12 a disk whose worker lost its newest writes carries ``lost``
    and its point cannot be copied or started from (``DiskLost``). Discovery
    skips such points; naming one explicitly raises ``point_disk_lost``.
    """
    if not _integer(forks, 1, MAX_FORKS):
        raise ManifestError("invalid_forks")
    if not _integer(safety_margin_bytes, 0, (1 << 64) - 1):
        raise ManifestError("invalid_margin")
    listed = list(client.point.list())
    lost_disks = {
        str(disk.id) for disk in client.disk.list() if getattr(disk, "lost", None)
    }

    def unusable(model: Any) -> bool:
        return (
            not bool(getattr(model, "ready", False))
            or bool(getattr(model, "failed", None))
            or bool(getattr(model, "doubtful", None))
        )

    def has_lost_disk(model: Any) -> bool:
        refs = getattr(model, "disks", None)
        if isinstance(refs, dict):
            return any(str(ref) in lost_disks for ref in refs.values())
        raw = getattr(model, "raw", None)
        return any(str(each.disk) in lost_disks for each in getattr(raw, "disks", ()))

    by_id = {str(p.id): p for p in listed}
    if points is not None:
        if isinstance(points, (str, bytes)):
            # A single point id is a common mistake: iterating it would treat
            # each character as a point name.
            raise ManifestError("invalid_points")
        names = list(points)
        if not names:
            raise ManifestError("invalid_points")
        chosen = []
        sizes: set[int] = set()
        for name in names:
            model = by_id.get(name)
            if model is None:
                raise ManifestError("point_missing")
            if unusable(model):
                raise ManifestError("point_not_ready")
            if has_lost_disk(model):
                raise ManifestError("point_disk_lost")
            memory = _point_memory(model)
            if memory is None:
                raise ManifestError("invalid_shape")
            sizes.add(memory)
            chosen.append(model)
        if len(sizes) != 1:
            raise ManifestError("mixed_memory")
        chosen_ids = sorted(str(p.id) for p in chosen)
    else:
        groups: dict[int, list[str]] = {}
        for model in listed:
            if unusable(model):
                continue
            if has_lost_disk(model):
                continue
            memory = _point_memory(model)
            if memory is not None:
                groups.setdefault(memory, []).append(str(model.id))
        if not groups:
            raise ManifestError("no_ready_points")
        memory = min(groups, key=lambda size: (-len(groups[size]), size))
        chosen_ids = sorted(groups[memory])
    spec: dict[str, Any] = {
        "version": 1,
        "points": [dict(point=pid, forks=forks) for pid in chosen_ids],
    }
    if safety_margin_bytes:
        spec["safety_margin_bytes"] = safety_margin_bytes
    manifest = parse_manifest(json.dumps(spec, sort_keys=True))
    return manifest, spec


def capacity_gate_auto(
    endpoint: str,
    *,
    forks: int,
    points: Iterable[str] | None = None,
    safety_margin_bytes: int = 0,
    api_key: str | None = None,
    timeout: float = 5.0,
    clock: Callable[[], datetime] = _now,
    manifest_out: str | Path | None = None,
    apply_copies: bool = False,
) -> tuple[int, Report]:
    """Discover a manifest, evaluate it and optionally apply warm-copy advice once."""
    try:
        if not _valid_timeout(timeout):
            raise ManifestError("invalid_timeout")
        if not endpoint.strip():
            raise ManifestError("invalid_endpoint")
        with Client(
            endpoint, api_key=api_key, timeout=timeout, retry=Retry.off(), follow_leader=False
        ) as client:
            manifest, spec = discover_manifest(
                client,
                forks=forks,
                points=points,
                safety_margin_bytes=safety_margin_bytes,
            )
            if manifest_out is not None:
                Path(manifest_out).write_text(json.dumps(spec, indent=2) + "\n")
            snapshot = collect(client, manifest, timeout=timeout, clock=clock)
            report = evaluate(manifest, snapshot)
            advice = report.get("advice") or {}
            targets = advice.get("warm_copy_targets") or {}
            if apply_copies and targets:
                # An entry with no confirmed compatible worker ({point: []}) is
                # not actionable; skip it instead of failing the whole run.
                actionable = {
                    point: list(workers)
                    for point, workers in targets.items()
                    if list(workers)
                }
                if actionable:
                    applied = apply_warm_copies(client, actionable, timeout=max(timeout, 60.0))
                    if applied["complete"]:
                        snapshot = collect(client, manifest, timeout=timeout, clock=clock)
                        report = evaluate(manifest, snapshot)
    except ManifestError as exc:
        return 2, invalid_report(str(exc))
    except (BadEndpoint, ValueError):
        return 2, invalid_report("invalid_endpoint")
    except OSError:
        return 2, invalid_report("manifest_write_failed")
    except Exception:
        issues = _Issues()
        issues.add("client_error")
        return 3, _empty("unknown", issues)
    return EXIT_CODES[report["decision"]], report


def apply_warm_copies(
    client: Client,
    targets: Mapping[str, Iterable[str]],
    *,
    timeout: float = 60.0,
    poll: float = 0.05,
) -> dict[str, Any]:
    """Apply ``advice.warm_copy_targets`` by pinning points to those workers.

    Calls ``Point.Pin`` for each point and waits for all requested workers to
    appear in ``pinned.on``. ``waiting`` is only an optional explanation.
    On timeout, ``missing_workers`` lists unconfirmed workers per pending point.
    This mutates point pins but never adds workers or changes a manifest.
    """
    if not isinstance(targets, Mapping):
        raise ManifestError("invalid_targets")
    if not _valid_timeout(timeout):
        raise ManifestError("invalid_timeout")
    if not _valid_timeout(poll):
        raise ManifestError("invalid_poll")
    applied: dict[str, list[str]] = {}
    for point, workers in targets.items():
        if not _name(point):
            raise ManifestError("invalid_point")
        # A single string is a common mistake ("worker-0" would otherwise be
        # read letter by letter as eight worker names).
        if isinstance(workers, (str, bytes)) or not isinstance(workers, Iterable):
            raise ManifestError("invalid_worker")
        names = list(workers)
        if (
            not names
            or not all(isinstance(name, str) and _name(name) for name in names)
            or len(set(names)) != len(names)
        ):
            raise ManifestError("invalid_worker")
        applied[point] = names
    # Exhaust all local validation (including one-shot worker iterables) before
    # issuing any mutating RPC. A bad later target must not change earlier pins.
    for point, names in applied.items():
        client.point.pin(point, on=names)
    remaining = applied.copy()
    deadline = time.monotonic() + timeout
    while remaining and time.monotonic() < deadline:
        for point in sorted(remaining):
            current = client.point.get(point)
            pinned = getattr(getattr(current, "raw", None), "pinned", None)
            confirmed = set(getattr(pinned, "on", ()))
            missing = [name for name in applied[point] if name not in confirmed]
            if missing:
                remaining[point] = missing
            else:
                del remaining[point]
        if remaining:
            time.sleep(min(poll, max(0.0, deadline - time.monotonic())))
    result: dict[str, Any] = {
        "applied": applied,
        "pending": sorted(remaining),
        "complete": not remaining,
    }
    if remaining:
        result["missing_workers"] = remaining
    return result


def capacity_gate(
    manifest_path: str | Path,
    *,
    endpoint: str | None = None,
    api_key: str | None = None,
    timeout: float = 5.0,
    clock: Callable[[], datetime] = _now,
) -> tuple[int, Report]:
    try:
        if not _valid_timeout(timeout):
            raise ManifestError("invalid_timeout")
        manifest = load_manifest(manifest_path)
        if endpoint is not None and not endpoint.strip():
            raise ManifestError("invalid_endpoint")
        with Client(
            endpoint, api_key=api_key, timeout=timeout, retry=Retry.off(), follow_leader=False
        ) as client:
            snapshot = collect(client, manifest, timeout=timeout, clock=clock)
    except ManifestError as exc:
        return 2, invalid_report(str(exc))
    except (BadEndpoint, ValueError):
        return 2, invalid_report("invalid_endpoint")
    except Exception:
        issues = _Issues()
        issues.add("client_error")
        return 3, _empty("unknown", issues)
    report = evaluate(manifest, snapshot)
    return EXIT_CODES[report["decision"]], report
