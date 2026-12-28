"""Compare first-read epoch divergence after paired real-cluster restores.

Independent consumers can advance between restore and observation; Fleet Cut
consumers remain stopped until Resume. These reads do not isolate capture-time skew.
"""

import argparse
import json
import math
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from statistics import median
from threading import Event, Lock

import virtax_flow
from virtax_flow.bisect import _remove_disk_quietly
from virtax_flow.errors import ConflictError, ExhaustedError
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import (
    _CONFIG,
    _EPOCH,
    _FENCE,
    _WRITER,
    _configured,
    _remove_machine,
    _wait_epoch,
    _writer_source,
    fence_commands,
)

SERVICE = "virtax-flow"
IMAGE = "python:3.13-slim"
TIMEOUT = 60
GATE = "/run/admission"
INPUT = "/run/input"
INTERVAL = 0.05
TIMINGS = (
    "independent_seconds",
    "fleet_seconds",
    "independent_restore_seconds",
    "fleet_restore_seconds",
    "independent_total_seconds",
    "fleet_total_seconds",
)

# Reuse the workload's atomic publish operation. Apply numbered inputs instead
# of counting unsynchronised local timer ticks, which aren't comparable across VMs.
CONSUMER = b"""
from time import sleep
target = Path('/run/input')
publish(Path('/run/fleet.pid'), os.getpid())
epoch = 0
while True:
    value = target.read_bytes()
    if value.endswith(b'\\n') and int(value) > epoch:
        epoch += 1
        publish(Path('/run/fleet.epoch'), epoch)
    sleep(0.005)
"""


def feed(client, machines, done):
    fs = client.machine.fs
    n = 0
    # The control plane can reject guest I/O while a machine is capturing.
    # Each replica gets the latest high-water mark independently and replays
    # every intervening input. Read admission on a separate thread too.
    lock = Lock()
    closed = Event()

    def guest_io(fn, mid, *args):
        try:
            return fn(mid, *args)
        except ConflictError as exc:
            if exc.code != 'wrong-phase':
                raise
            # Running is reported while the capture still blocks FS RPCs.
            time.sleep(4)
            client.machine.until(mid, "running", timeout=TIMEOUT)
            return fn(mid, *args)

    def deliver(mid):
        sent = 0
        while not done.is_set():
            with lock:
                target = n
            if target > sent:
                guest_io(fs.write, mid, INPUT, f"{target}\n")
                sent = target
            done.wait(0.01)

    def admission():
        while not done.is_set():
            gate = guest_io(fs.read_text, machines[0], GATE).strip()
            if gate == "closed":
                with lock:
                    closed.set()
                    limit = n
                    for mid in machines:
                        _wait_epoch(client, mid, limit, TIMEOUT)
                    guest_io(fs.write, machines[0], "/run/drained", "ok")
                # n is now stable under the lock; the main loop's n += 1
                # cannot race because the lock was held through the epoch wait.
            elif gate == "open":
                closed.clear()
            done.wait(0.03)

    with ThreadPoolExecutor(4) as pool:
        tasks = [pool.submit(deliver, m) for m in machines] + [pool.submit(admission)]
        try:
            while not done.is_set():
                for task in tasks:
                    if task.done():
                        task.result()
                with lock:
                    if not closed.is_set():
                        n += 1
                done.wait(INTERVAL)
        finally:
            done.set()
    return n


def arm_order(i):
    """Alternate which arm runs first so a fixed order cannot favour either arm."""
    return ["independent", "fleet"] if i % 2 == 0 else ["fleet", "independent"]


def valid(values):
    return len(values) == 3 and all(type(v) is int and v > 0 for v in values)


def advanced(before, after):
    return valid(before) and valid(after) and all(b > a for a, b in zip(before, after, strict=True))


def score(row):
    independent, fences, restored = (
        row[k] for k in ("independent_epochs", "fence_epochs", "restored_epochs")
    )
    return dict(
        torn_independent=len(set(independent)) != 1 if valid(independent) else None,
        fleet_equal=valid(fences) and len(set(fences)) == 1,
        fleet_restored_equal=valid(restored) and fences == restored,
        fleet_restored_advances=advanced(restored, row["restored_after"]),
        fleet_live_advances=advanced(fences, row["live_after"]),
        missing_or_unequal_epochs=sum(
            len(v) != 3 or not valid(v) or len(set(v)) != 1 for v in (independent, fences, restored)
        ),
        independent_total_seconds=row["independent_seconds"] + row["independent_restore_seconds"],
        fleet_total_seconds=row["fleet_seconds"] + row["fleet_restore_seconds"],
    )


def summarize(rows, trials, failures, cleanup):
    pairs = [row | score(row) for row in rows]
    errors = list(failures)
    for i, r in enumerate(pairs, 1):
        if (
            r["torn_independent"] is None
            or r["fleet_status"] != "consistent"
            or not all(
                r[k]
                for k in (
                    "fleet_equal",
                    "fleet_restored_equal",
                    "fleet_restored_advances",
                    "fleet_live_advances",
                )
            )
        ):
            errors.append(f"pair {i}: incomplete epochs or failed Fleet Cut checks")
    timings = {}
    for key in TIMINGS:
        values = sorted(r[key] for r in pairs)
        if values:
            timings[key] = dict(
                n=len(values), median=median(values), p95=values[math.ceil(0.95 * len(values)) - 1]
            )
    observed = [r["torn_independent"] for r in pairs if r["torn_independent"] is not None]
    count = sum(observed)
    fraction = count / len(observed) if observed else None
    return dict(
        status="consistent" if trials == len(pairs) > 0 and not (errors or cleanup) else "failed",
        trials=len(pairs),
        requested_trials=trials,
        pairs=pairs,
        timings=timings,
        metric_name="restored_first_read_divergence",
        metric_scope=(
            "Epoch disagreement across restored forks at each fork's first read. "
            "Independent consumers may advance before the first read toward inherited input; "
            "Fleet Cut consumers remain stopped until Resume. This is not a pure capture-time tear rate."
        ),
        independent_observed=len(observed),
        independent_divergence_count=count,
        independent_divergence_fraction=fraction,
        # Legacy aliases for readers of the original paired report.
        independent_torn_count=count,
        independent_torn_fraction=fraction,
        fleet_consistent_count=sum(
            r["fleet_status"] == "consistent" and r["fleet_equal"] for r in pairs
        ),
        fleet_restored_equal_count=sum(r["fleet_restored_equal"] for r in pairs),
        fleet_restored_advanced_count=sum(r["fleet_restored_advances"] for r in pairs),
        fleet_live_advanced_count=sum(r["fleet_live_advances"] for r in pairs),
        failures=errors,
        cleanup_ok=not cleanup,
        cleanup_errors=cleanup,
    )


def retry(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except (ConflictError, ExhaustedError):
        time.sleep(1)
        return fn(*args, **kwargs)


class Run:
    def __init__(self, client):
        self.client = client
        self.machines, self.writers, self.cleanup = [], [], []
        self.owned = {kind: set() for kind in ("machine", "point", "disk")}

    def boot(self):
        c = self.client
        stop, resume = fence_commands()
        source = _writer_source().split(b"if __name__ ==")[0] + CONSUMER
        for i in range(3):
            config = {**_CONFIG, "quiesce": [stop], "resume": [resume]}
            if i == 0:
                # Acknowledge the last broadcast on all replicas before stopping any.
                config["quiesce"] = [
                    f"rm -f /run/drained && echo closed > {GATE} || exit 1\n"
                    "until test -s /run/drained; do sleep 0.01; done\n" + stop
                ]
                config["resume"] = [resume + f" && echo open > {GATE}"]
            disk = retry(c.disk.from_image, IMAGE).id
            self.owned["disk"].add(disk)
            c.disk.ready(disk, strict=True, timeout=TIMEOUT)
            mid = retry(
                c.machine.create,
                disk,
                args=["sleep", "3600"],
                services=[(SERVICE, config)],
                wait=False,
            ).id
            self.machines.append(mid)
            self.owned["machine"].add(mid)
            c.machine.until(mid, "running", timeout=TIMEOUT)
            _configured(c, mid, SERVICE, TIMEOUT, config)
            c.machine.fs.write(mid, GATE, "open")
            c.machine.fs.write(mid, INPUT, "0\n")
            c.machine.fs.write(mid, _WRITER, source)
            writer = c.machine.spawn(mid, ["python3", _WRITER], keep=True)
            self.writers.append(writer)
            writer.end()

    def restore(self, point, cut):
        c = self.client
        disk = retry(c.disk.copy, c.point.get(point).disks["boot"]).id
        self.owned["disk"].add(disk)
        c.disk.ready(disk, strict=True, timeout=TIMEOUT)
        fork = retry(c.machine.create, point=point, point_disk=disk, wait=False).id
        self.owned["machine"].add(fork)
        try:
            c.machine.until(fork, "running", timeout=TIMEOUT)
            epoch = int(c.machine.fs.read_text(fork, _EPOCH))
            read_at = time.monotonic()
            after = None
            if cut:
                hooks = json.loads(
                    c.machine.call(fork, SERVICE, "/virtax.flow.State/Hooks", timeout=TIMEOUT)
                )
                if hooks.get("cut") != cut or hooks.get("quiesced") is not True:
                    raise ValueError("fork did not inherit fence ownership")
                reply = c.machine.call(
                    fork,
                    SERVICE,
                    "/virtax.flow.State/Resume",
                    json.dumps({"cut": cut}).encode(),
                    timeout=TIMEOUT,
                )
                if json.loads(reply).get("ok") is not True:
                    raise ValueError("fork refused Resume")
                c.machine.fs.write(fork, INPUT, f"{epoch + 1}\n")
                after = _wait_epoch(c, fork, epoch + 1, TIMEOUT)
            return epoch, after, read_at
        finally:
            _remove_machine(c, fork, TIMEOUT, self.cleanup)

    def epochs(self, path=_EPOCH):
        return [int(self.client.machine.fs.read_text(mid, path)) for mid in self.machines]

    def arm(self, row, fleet):
        c = self.client
        points = []
        prefix = "fleet" if fleet else "independent"
        row[prefix + "_pre"] = self.epochs()
        cut = None
        try:
            start = time.monotonic()
            if fleet:
                report = fleet_cut(c, self.machines, service=SERVICE, timeout=TIMEOUT)
                points.extend(p for p in report.points.values() if p not in report.removed)
                self.cleanup.extend(report.cleanup_errors)
                cut = report.cut_id
                row.update(fleet_status=report.status, cut_id=cut, fleet_seconds=report.seconds)
                if (
                    report.status != "consistent"
                    or report.errors
                    or report.quiesce_commands_executed is not True
                ):
                    raise RuntimeError(f"{report.status}: {report.errors}")
                points[:] = [report.points[mid] for mid in self.machines]
                row["fence_epochs"] = self.epochs(_FENCE)
                row["live_after"] = [
                    _wait_epoch(c, m, e + 1, TIMEOUT)
                    for m, e in zip(self.machines, row["fence_epochs"], strict=True)
                ]
            else:
                for mid in self.machines:
                    points.append(c.machine.capture(mid, wait=False, timeout=TIMEOUT).id)
                row["independent_submit_seconds"] = time.monotonic() - start
                for point in points:
                    c.point.ready(point, strict=True, timeout=TIMEOUT)
                row["independent_seconds"] = time.monotonic() - start
                row["independent_post"] = self.epochs()
            restore_start = time.monotonic()
            with ThreadPoolExecutor(3) as pool:
                restored = list(pool.map(lambda p: self.restore(p, cut), points))
            row[prefix + "_restore_seconds"] = max(r[2] for r in restored) - restore_start
            row["restored_epochs" if fleet else "independent_epochs"] = [r[0] for r in restored]
            if fleet:
                row["restored_after"] = [r[1] for r in restored]
        finally:
            self.owned["point"].update(points)
            for point in points:
                try:
                    retry(c.point.remove, point)
                except Exception as exc:
                    self.cleanup.append(f"{point}: {exc}")

    def close(self):
        for writer in self.writers:
            with suppress(Exception):
                writer.cancel()
        for mid in self.machines:
            _remove_machine(self.client, mid, TIMEOUT, self.cleanup)
        counts = {}
        for kind, owned in self.owned.items():
            try:
                api = getattr(self.client, kind)
                ids = {r.id for r in api.list()}
                if kind == "disk" and ids & owned:
                    for disk in ids & owned:
                        retry(_remove_disk_quietly, self.client, disk)
                    ids = {r.id for r in api.list()}
                counts[kind] = len(ids)
                if ids & owned:
                    self.cleanup.append(f"{kind} remaining: {sorted(ids & owned)}")
            except Exception as exc:
                self.cleanup.append(f"{kind}: {exc}")
        return counts


def benchmark(client, trials):
    start = time.monotonic()
    build = client.cluster.version().build
    if (
        not build
        or build == "virtax-fake"
        or SERVICE not in {s.name for s in client.guest_service.list()}
    ):
        raise RuntimeError("requires real cluster with registered virtax-flow")
    run = Run(client)
    rows, failures = [], []
    rounds = None
    done = Event()
    try:
        run.boot()
        with ThreadPoolExecutor(1) as pool:
            driver = pool.submit(feed, client, run.machines, done)
            try:
                for mid in run.machines:
                    _wait_epoch(client, mid, 2, TIMEOUT)
                for i in range(trials):
                    row = {"trial": i + 1, "order": arm_order(i)}
                    for name in row["order"]:
                        run.arm(row, name == "fleet")
                    rows.append(row)
                    print(
                        f"pair {i + 1}: independent restored first reads",
                        row["independent_epochs"],
                        "Fleet Cut restored first reads",
                        row["restored_epochs"],
                        file=sys.stderr,
                        flush=True,
                    )
                    if run.cleanup or driver.done():
                        break
            finally:
                done.set()
                rounds = driver.result()
    except Exception as exc:
        traceback.print_exc()
        failures.append(f"pair {len(rows) + 1}: {type(exc).__name__}: {exc}")
    finally:
        counts = run.close()
    return dict(
        **summarize(rows, trials, failures, run.cleanup),
        build=build,
        simulated=False,
        machines=run.machines,
        image=IMAGE,
        service=SERVICE,
        rounds=rounds,
        minimum_interval_seconds=INTERVAL,
        cluster_after=counts,
        owned_counts={k: len(v) for k, v in run.owned.items()},
        note="Small sample on one trio; arm order alternates by trial (odd: independent then Fleet Cut; even: Fleet Cut then independent). Shared rounds; first quiesce drains admission. Both submit back-to-back then wait ready. Restore: parallel copies through last first epoch read; independent forks may consume pending inputs. Nearest-rank p95.",
        seconds=time.monotonic() - start,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    if args.trials < 1 or not os.getenv("VIRTAX_API") or not os.getenv("VIRTAX_API_KEY"):
        parser.error("requires positive trials, VIRTAX_API and VIRTAX_API_KEY")
    with virtax_flow.connect(
        os.environ["VIRTAX_API"], os.environ["VIRTAX_API_KEY"], timeout=TIMEOUT
    ) as client:
        result = benchmark(client, args.trials)
    args.json.write_text(json.dumps(result, separators=(",", ":")) + "\n")
    print(
        result["status"],
        "independent restored first-read divergence:",
        f"{result['independent_divergence_count']}/{result['independent_observed']}",
        result["failures"],
        result["cleanup_errors"],
        result["cluster_after"],
        file=sys.stderr,
    )
    return int(result["status"] != "consistent")


if __name__ == "__main__":
    raise SystemExit(main())
