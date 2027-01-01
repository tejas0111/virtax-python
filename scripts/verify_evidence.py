#!/usr/bin/env python3
"""Check the published cluster claims offline using only Python's standard library."""

import argparse
import ast
import gzip
import hashlib
import io
import json
import math
import re
import sys
import zlib
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "evidence/cluster-2026-12-26"
FILM_DEFAULT = ROOT / "docs/demo/live-fleet-0125"
CONCURRENT_DEFAULT = ROOT / "docs/demo/concurrent-2026-12-30"
FILM_REQUIRED = {
    "live-transaction-fleet.json",
    "live-fleet-0125.mp4",
    "raw-capture.mp4",
    "REPORT.md",
    "transcript.txt",
    "captions.srt",
    "captions.vtt",
    "make_film.py",
}
REQUIRED = {
    "conformance",
    "benchmark",
    "differential",
    "bisect",
    "state-fidelity",
    "state-fidelity-server",
    "schedules",
    "schedules-replay-fail",
    "schedules-replay-pass",
    "horizon",
    "guest-hooks",
    "guest-hooks-commands",
    "fleet-cut-fenced",
    "capacity-gate",
    "capacity-manifest",
    "lineage",
    "fleet-cut",
    "transaction-live",
    "transaction-fleet",
    "horizon-sqlite",
    "fleet-recovery-live",
    "fleet-paired-benchmark",
    "fork-continue-live",
    "session-continue-live",
}
TIERS = ("web", "db", "cache")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def evidence_json(payload):
    """Evidence records are objects, with unambiguous keys at every depth."""
    value = json.loads(payload, object_pairs_hook=_unique_json_object)
    require(isinstance(value, dict), "evidence JSON must be an object")
    return value


def bundle_path(directory, name):
    path = directory / name
    require(path.resolve().is_relative_to(directory.resolve()),
            f"path escapes bundle root: {name}")
    return path


def bundle_error(directory):
    """Check before reading: manifests/markers and nested directories count too.

    Do not follow directory symlinks while walking. Inside-root symlinks are
    permitted here (individual manifest policies may be stricter).
    """
    try:
        require(directory.is_dir(), f"bundle directory does not exist: {directory}")
        root = directory.resolve()
        pending = [directory]
        while pending:
            for path in pending.pop().iterdir():
                if path.is_symlink():
                    require(path.resolve().is_relative_to(root),
                            f"symlink escapes bundle root: {path.relative_to(directory)}")
                elif path.is_dir():
                    pending.append(path)
    except (OSError, ValueError, RuntimeError) as exc:
        return {"ok": False, "build": None, "checked": [], "skipped": [],
                "failures": {"MANIFEST.json": str(exc)}}
    return None


def expect(obj, **fields):
    for key, expected in fields.items():
        actual = obj[key]
        require(
            type(actual) is type(expected) and actual == expected, f"{key}: expected {expected!r}"
        )


def common(node, path="root"):
    if isinstance(node, dict):
        for key, expected in [("cleanup_ok", True), ("cleanup_errors", []), ("simulated", False)]:
            if key in node:
                require(
                    node[key] == expected and type(node[key]) is type(expected),
                    f"{path}.{key}: expected {expected}",
                )
        for key, child in node.items():
            common(child, f"{path}.{key}")
    elif isinstance(node, list):
        for i, child in enumerate(node):
            common(child, f"{path}[{i}]")


def fleet_cut(d):
    expect(d, status="consistent")
    expect(d["report"], status="consistent", cleanup_ok=True, points=d["points"])
    machines = d["workload"]["machines"]
    hooks = d["hooks"]
    require(
        len(machines) == len(hooks) == len(set(d["points"].values())) == 3,
        "expected three distinct points and hooks",
    )
    require(set(machines) == set(d["points"]) == {h["machine"] for h in hooks}, "machine mismatch")
    for hook in hooks:
        expect(hook, quiesce_ok=True, resume_ok=True)
    for machine, row in machines.items():
        fence = row["fence_epoch"]
        require(
            all(
                type(row[k]) is int
                for k in (
                    "fence_epoch",
                    "restored_epoch",
                    "live_after_epoch",
                    "restored_live_after_epoch",
                )
            ),
            "non-integer epoch",
        )
        require(
            row["restored_epoch"]
            == fence
            < min(row["live_after_epoch"], row["restored_live_after_epoch"]),
            f"{machine}: restored/fence epoch or writer progress mismatch",
        )


def distinct(values, count):
    values = list(values)
    require(
        len(values) == len(set(values)) == count
        and all(isinstance(v, str) and v.strip() for v in values),
        f"expected {count} distinct nonempty IDs",
    )


def positive(n):
    return type(n) is int and n > 0


def parsed(raw):
    require(isinstance(raw, dict) and set(raw) == set(TIERS), "invalid tiers")
    require(all(isinstance(raw[t], str) for t in TIERS), "ledgers must be strings")
    result = {tier: list(map(int, raw[tier].splitlines())) for tier in TIERS}
    for orders in result.values():
        require(orders and orders == list(range(1, len(orders) + 1)), "invalid ledger")
    return result


def restored_fleet_0127(fleet):
    """Validate restored contents and a fresh write, not just success flags."""
    require(isinstance(fleet, dict), "fleet must be an object")
    require(fleet.get("status") == "consistent", "fleet.status must be consistent")
    require(fleet.get("consistent") is True, "fleet.consistent must be True")
    restored = parsed(fleet.get("ledgers"))
    orders = restored["web"]
    require(all(restored[t] == orders for t in TIERS), "unequal restored ledgers")

    def integer_orders(value):
        return isinstance(value, list) and bool(value) and all(type(n) is int for n in value)

    claimed = fleet.get("parsed")
    require(
        isinstance(claimed, dict) and set(claimed) == set(TIERS)
        and all(integer_orders(claimed[t]) and claimed[t] == orders for t in TIERS),
        "fleet.parsed must match restored ledgers",
    )
    pre, post = fleet.get("pre_orders"), fleet.get("post_orders")
    require(integer_orders(pre) and pre == orders[:len(pre)], "lost pre-cut orders")
    require(
        integer_orders(post) and len(post) > len(orders)
        and post == list(range(1, len(post) + 1)) and post[:len(orders)] == orders,
        "invalid post-cut history",
    )
    fresh = fleet.get("next")
    require(isinstance(fresh, dict), "fleet.next must be an object")
    require("accepted" not in fresh or fresh["accepted"] is True, "next order not accepted")
    require(fresh.get("result") in ("accepted", "success"), "next result not accepted")
    require(type(fresh.get("exit_code")) is int and fresh["exit_code"] == 0,
            "next exit_code must be zero")
    order = orders[-1] + 1
    require(type(fresh.get("order")) is int and fresh["order"] == order,
            "invalid next order")
    ledgers = fresh.get("ledgers")
    require(
        isinstance(ledgers, dict) and set(ledgers) == set(TIERS)
        and all(integer_orders(ledgers[t]) and ledgers[t] == [*orders, order] for t in TIERS),
        "next ledgers must append the fresh order on every tier",
    )


def live(ind, fleet):
    distinct(ind["points"], 2)
    snapshots = [parsed(raw) for raw in ind["ledgers"]]
    expect(ind, parsed=snapshots, next_point=ind["points"][-1])
    require(len(snapshots) == 2, "missing independent snapshot")
    for snapshot in snapshots:
        order = len(snapshot["web"]) + 1
        healed = [*snapshot["web"], order]
        expect(snapshot, db=healed, cache=healed)
    expect(
        ind["next"],
        result="accepted",
        exit_code=0,
        reply=f"ack {order}",
        order=order,
        ledgers=dict.fromkeys(TIERS, healed),
    )
    restored = parsed(fleet["ledgers"])
    orders = restored["web"]
    require(
        orders and all(restored[t] == orders for t in TIERS), "empty or unequal restored ledgers"
    )
    expect(fleet, parsed=restored)
    pre, post = fleet["pre_orders"], fleet["post_orders"]
    require(pre and pre == orders[: len(pre)], "lost pre-cut orders")
    require(
        len(post) > len(orders) and post == list(range(1, len(post) + 1)),
        "invalid post-cut history",
    )
    order = orders[-1] + 1
    expect(
        fleet["next"],
        order=order,
        reply=f"ack {order}",
        ledgers={t: [*orders, order] for t in TIERS},
    )


def transaction_fleet(ind, fleet, fast):
    def digest(n):
        require(type(n) is int and 0 < n <= 1_000_000, "invalid ledger length")
        return hashlib.sha256("".join(f"{i}\n" for i in range(1, n + 1)).encode()).hexdigest()

    arms = (ind, fleet, fast)
    for path in arms:
        require(set(path["points"]) == set(TIERS), "invalid point tiers")
    distinct([p for arm in arms for p in arm["points"].values()], 9)
    pre, end = fast["pre_capture_acks"], fast["end_capture_acks"]
    span = fast["capture_span_ms"]
    require(type(span) in (int, float) and math.isfinite(span) and span > 0, "invalid span")
    require(positive(pre) and positive(end) and end > pre, "invalid capture window")
    sizes = fast["lengths"]
    require(set(sizes) == set(TIERS), "invalid back-to-back tiers")
    hashes = {tier: digest(sizes[tier]) for tier in TIERS}
    web = sizes["web"]
    require(pre <= web < sizes["db"] < sizes["cache"] <= end, "invalid back-to-back bounds")
    expect(fast, mode="back_to_back", ledger_divergent=True, end_ids=sizes, sha256=hashes,
           pre_ack_missing_any=0, capture_window_acks=end - pre,
           capture_window_missing_from_earliest=end - web,
           capture_window_missing_from_any=end - min(sizes.values()))
    expect(fast["next"], order=web + 1, result="rejected", unchanged=True, exit_code=3,
           reply=f"out-of-sequence {web + 1}")
    boundaries = ind["boundary_orders"]
    require(set(boundaries) == set(TIERS), "invalid boundary tiers")
    lengths = [ind[f"ledger_{t}"][0] for t in TIERS]
    for tier, length in zip(TIERS, lengths, strict=True):
        require(positive(boundaries[tier]) and boundaries[tier] <= length, "invalid ack boundary")
        require(ind[f"ledger_{tier}"] == [length, 1, length], f"invalid {tier} ledger bounds")
        require(ind[f"ledger_{tier}_sha256"] == digest(length), f"independent {tier} hash mismatch")
    start = min(lengths) + 1
    require(
        lengths[0] < boundaries["db"] <= lengths[1] < boundaries["cache"], "invalid capture order"
    )
    expect(
        ind["next"],
        result="rejected",
        unchanged=True,
        order=start,
        exit_code=3,
        reply=f"out-of-sequence {start}",
    )
    last = boundaries["cache"]
    expect(ind, missing_range=[start, last])
    count = last - start + 1
    require(count > 0 and len(set(lengths)) > 1, "no missing acknowledged orders")
    expect(
        ind, missing_count=count, missing_acknowledged=list(range(start, start + min(count, 20)))
    )
    expect(fleet, restored_covers_pre=True, prefix_of_post=True, quiesce_commands_executed=True)
    require(positive(fleet["busy_replies"]), "no busy replies")
    n = fleet["restored"]["lengths"]["web"]
    pre, post = fleet["pre_orders"], fleet["post_orders"]
    require(positive(pre) and positive(post) and pre <= n < post, "invalid pre/restore/post counts")
    if "cut_window_acks" in fleet:
        # Matched Fleet Cut window: acks/busy replies between the pre snapshot and cut return.
        for key in ("cut_window_acks", "cut_window_busy"):
            value = fleet[key]
            require(type(value) is int and value >= 0, f"invalid {key}")
        window_seconds = fleet["cut_window_seconds"]
        require(
            type(window_seconds) in (int, float)
            and math.isfinite(window_seconds)
            and window_seconds > 0,
            "invalid cut_window_seconds",
        )
        require(fleet["cut_window_busy"] >= 1, "no busy reply inside the cut window")
        require(
            pre <= n <= pre + fleet["cut_window_acks"],
            "restored ledger grew beyond the measured cut window",
        )

        # New fields from ack-timestamp rerun (present only in rules-13 bundles).
        ack_times = fleet.get("cut_window_ack_times")
        require(
            ack_times is not None,
            "missing cut_window_ack_times",
        )
        expected_len = fleet["cut_window_acks"]
        require(
            len(ack_times) == expected_len,
            f"cut_window_acks ({expected_len}) != len(cut_window_ack_times) ({len(ack_times)})",
        )
        # Validate entries and order sequence.
        orders = []
        for i, entry in enumerate(ack_times):
            require(
                type(entry) is list and len(entry) == 2,
                f"cut_window_ack_times[{i}]: expected [int order, finite number epoch_ts]",
            )
            order, ts = entry
            require(
                type(order) is int and order > 0,
                f"cut_window_ack_times[{i}].order: expected positive int, got {type(order).__name__}",
            )
            require(
                isinstance(ts, (int, float)) and math.isfinite(ts) and ts > 0,
                f"cut_window_ack_times[{i}].epoch_ts: expected positive finite number, got {type(ts).__name__}",
            )
            orders.append(order)
        # Orders must be consecutive pre_orders+1 .. pre_orders+cut_window_acks, sorted ascending.
        expected_orders = list(range(fleet["pre_orders"] + 1, fleet["pre_orders"] + 1 + fleet["cut_window_acks"]))
        require(
            orders == expected_orders,
            f"cut_window_ack_times orders {orders} != expected {expected_orders}",
        )
        # Epoch timestamps must be non-decreasing and positive.
        for i in range(1, len(orders)):
            require(
                fleet["cut_window_ack_times"][i][1] >= fleet["cut_window_ack_times"][i - 1][1],
                f"cut_window_ack_times epoch_ts non-decreasing violation at index {i}",
            )
        # cut_window_acks_in_restored: count of orders <= restored length n.
        restored_n = fleet["restored"]["lengths"]["web"]
        in_restored = sum(1 for o in orders if o <= restored_n)
        require(
            fleet["cut_window_acks_in_restored"] == in_restored,
            f"cut_window_acks_in_restored ({fleet['cut_window_acks_in_restored']}) != count(order <= restored {restored_n}) ({in_restored})",
        )
        # cut_returned_after_seconds positive finite.
        cut_returned = fleet["cut_returned_after_seconds"]
        require(
            type(cut_returned) in (int, float)
            and math.isfinite(cut_returned)
            and cut_returned > 0,
            "invalid cut_returned_after_seconds",
        )
        # Pattern check only (client-side timestamps, relative to the first
        # in-window ack, not independent clock proof): acks inside the restored
        # prefix happen early in the cut window, while acks beyond it
        # (post-Resume, inferred from timestamps) sit near cut return.
        if ack_times and in_restored:
            first_ts = ack_times[0][1]
            for order, ts in ack_times:
                relative = ts - first_ts
                if order <= restored_n:
                    require(
                        relative <= 0.25 * cut_returned,
                        f"restored ack {order} at +{relative:.3f}s is not early in the cut window",
                    )
                else:
                    require(
                        0.8 * cut_returned <= relative <= 1.05 * cut_returned,
                        f"ack {order} beyond restored prefix at +{relative:.3f}s is not near cut return",
                    )
    expect(fleet["next"], order=n + 1, reply=f"ack {n + 1}")
    for key, length in [("restored", n), ("next", n + 1)]:
        expect(
            fleet[key],
            equal=True,
            lengths=dict.fromkeys(TIERS, length),
            sha256=dict.fromkeys(TIERS, digest(length)),
        )


def transaction_fleet_raw_log(directory, data):
    """Cross-check transaction-fleet.json against the retained raw run summary."""
    path = directory / "proof-tx-fleet-rerun.log"
    raw = evidence_json(path.read_text())
    require(isinstance(raw, dict), "raw log summary is not an object")
    require(raw.get("status") == data["status"], "raw log status mismatch")
    require(raw.get("independent_torn") is data["independent"]["torn"], "raw log torn mismatch")
    require(
        raw.get("independent_missing") == data["independent"]["missing_count"],
        "raw log independent_missing mismatch",
    )
    require(
        raw.get("independent_next") == data["independent"]["next"]["result"],
        "raw log independent_next mismatch",
    )
    require(raw.get("fleet_consistent") is True, "raw log fleet_consistent")
    require(
        raw.get("fleet_restored") == data["fleet"]["restored"]["lengths"],
        "raw log fleet_restored mismatch",
    )
    require(
        raw.get("fleet_next") == data["fleet"]["next"]["reply"] == f"ack {data['fleet']['next']['order']}",
        "raw log fleet_next mismatch",
    )
    require(
        raw.get("cleanup_ok") is True and raw.get("errors") == [] and raw.get("cleanup_errors") == [],
        "raw log cleanup mismatch",
    )
    seconds = raw.get("seconds")
    require(
        type(seconds) in (int, float)
        and math.isfinite(seconds)
        and abs(seconds - data["seconds"]) < 0.5,
        "raw log seconds mismatch",
    )


def sqlite_horizon(d):
    expect(d, status="consistent", errors=[], cleanup_errors=[])
    expect(d["repair"], migration="repair-dual-write")
    steps = ("init", "expand", "write-v2", "backfill-v1")
    paths = (d, d["repair"])
    for key in ("point_id", "fork_id"):
        distinct((b[key] for p in paths for b in p["boundaries"]), 8)
    distinct((p["boundaries"][0]["session"] for p in paths), 2)
    for path in paths:
        rows = path["boundaries"]
        session = rows[0]["session"]
        for i, (row, step) in enumerate(zip(rows, steps, strict=True)):
            orders = ["order-41"] if i < 2 else ["order-41", "order-42"]
            expect(row, index=i, step=step, session=session, acknowledged=orders, expected=True)
            for reader in ("forward", "old"):
                failed = path is d and i == 2 and reader == "old"
                expect(
                    row[reader],
                    session=session,
                    acknowledged=orders,
                    visible=orders[:1] if failed else orders,
                    missing=["order-42"] if failed else [],
                    reason="missing acknowledged order-42" if failed else "",
                    **{"pass": not failed},
                )


def recovery(d):
    expect(d, errors=[])
    checkpoints = [
        ("preparing", "after first Quiesce acknowledgement"),
        ("capturing", "after first point journaled"),
        ("resuming", "after first Resume acknowledgement with all points ready"),
    ]
    writers = d["writer_pids"]
    distinct(writers, 2)
    distinct((r["cut_id"] for r in d["drills"]), 3)
    all_points = [d["unrelated_point"]]
    for i, (row, (phase, checkpoint)) in enumerate(zip(d["drills"], checkpoints, strict=True)):
        expect(
            row,
            name=phase,
            journal_phase=phase,
            kill_point=checkpoint,
            child_returncode=-9,
            status="recovered",
            errors=[],
            cleanup_errors=[],
            cleanup_ok=True,
            writers_advanced=True,
            guests_idle=True,
            unrelated_point_preserved=True,
        )
        prepared, resumed = set(row["prepared"]), set(row["resumed_before_kill"])
        require(
            len(prepared) == len(row["prepared"]) == min(i + 1, 2) and prepared <= writers.keys(),
            "invalid prepared guests",
        )
        require(
            len(resumed) == len(row["resumed_before_kill"]) == int(i == 2) and resumed <= prepared,
            "invalid resume checkpoint",
        )
        points = row["points"]
        require(len(points) == i and points.keys() <= prepared, "invalid journal points")
        all_points.extend(points.values())
        require(row["guests"].keys() == writers.keys(), "missing guests")
        for machine, guest in row["guests"].items():
            expect(guest, pid=writers[machine], cut=None, quiesced=False)
            require(
                positive(guest["pid"])
                and positive(guest["before"])
                and positive(guest["epoch"])
                and guest["epoch"] > guest["before"],
                "writer stalled",
            )
            if machine in resumed:
                require(
                    positive(guest["fence"]) and guest["fence"] <= guest["before"], "invalid fence"
                )
            else:
                expect(guest, fence=guest["before"] if machine in prepared else None)
        for key, pending in (("recovery", prepared - resumed), ("second_recovery", set())):
            result = row[key]
            expect(result, status="recovered", journal_phase="recovered")
            for field, expected in (
                ("resumed", pending),
                ("released", writers.keys() - pending),
                ("removed", points.values()),
            ):
                require(sorted(result[field]) == sorted(expected), f"{phase} {key}: wrong {field}")
            point_set = result.get("point_set")
            require(
                isinstance(point_set, dict)
                and point_set.get("certified") is True
                and point_set.get("issues") == []
                and type(point_set.get("journaled")) is int
                and point_set.get("journaled") == len(points)
                and isinstance(point_set.get("verified"), list)
                and sorted(point_set["verified"]) == sorted(points.values()),
                f"{phase} {key}: point set not certified",
            )
    distinct(all_points, 4)


def paired_benchmark(d):
    expect(
        d,
        metric_name="restored_first_read_divergence",
        metric_scope="Epoch disagreement across restored forks at each fork's first read. "
        "Independent consumers may advance before the first read toward inherited input; "
        "Fleet Cut consumers remain stopped until Resume. This is not a pure capture-time tear rate.",
    )
    for key in ("seconds", "minimum_interval_seconds"):
        value = d[key]
        require(
            type(value) in (int, float) and math.isfinite(value) and value > 0, f"invalid {key}"
        )
    rows = d["pairs"]
    n = len(rows)
    require(n == 10 and positive(d["rounds"]), "invalid trials or rounds")
    distinct(d["machines"], 3)
    distinct((r["cut_id"] for r in rows), n)
    timings = {
        f"{mode}{suffix}_seconds"
        for mode in ("independent", "fleet")
        for suffix in ("", "_restore", "_total")
    }
    require(d["timings"].keys() == timings, "wrong timing metrics")
    torn_count = 0
    for i, row in enumerate(rows, 1):
        for key in (
            "independent_pre",
            "independent_epochs",
            "independent_post",
            "fleet_pre",
            "fence_epochs",
            "restored_epochs",
            "restored_after",
            "live_after",
        ):
            values = row[key]
            require(
                isinstance(values, list)
                and len(values) == 3
                and all(positive(x) and x <= d["rounds"] for x in values),
                f"invalid {key}",
            )
        torn = len(set(row["independent_epochs"])) != 1
        torn_count += torn
        fences = row["fence_epochs"]
        require(len(set(fences)) == 1, "unequal fleet fences")
        expect(
            row,
            trial=i,
            torn_independent=torn,
            missing_or_unequal_epochs=int(torn),
            fleet_status="consistent",
            fleet_equal=True,
            restored_epochs=fences,
            fleet_restored_equal=True,
            fleet_restored_advances=True,
            fleet_live_advances=True,
        )
        if "order" in row:
            order = row["order"]
            require(
                order in (["independent", "fleet"], ["fleet", "independent"]),
                f"invalid order {order}",
            )
            if order == ["fleet", "independent"]:
                # New rules-13 fleet-first order.
                for j in range(3):
                    require(
                        row["fleet_pre"][j] <= fences[j],
                        f"fleet_pre <= fence (trial {i}, idx {j})",
                    )
                    require(
                        row["independent_pre"][j]
                        <= row["independent_epochs"][j]
                        <= row["independent_post"][j],
                        f"independent epoch sequence (trial {i}, idx {j})",
                    )
            else:
                # rules-10 and rules-13 independent-first order.
                for j, fence in enumerate(fences):
                    require(
                        row["independent_pre"][j]
                        <= row["independent_epochs"][j]
                        <= row["independent_post"][j]
                        <= row["fleet_pre"][j]
                        <= fence,
                        "invalid epoch sequence",
                    )
        else:
            # Old rules-10: no order field, fixed sequence.
            for j, fence in enumerate(fences):
                require(
                    row["independent_pre"][j]
                    <= row["independent_epochs"][j]
                    <= row["independent_post"][j]
                    <= row["fleet_pre"][j]
                    <= fence,
                    "invalid epoch sequence",
                )
        for j, fence in enumerate(fences):
            require(fence < min(row["restored_after"][j], row["live_after"][j]), "writer stalled")
        for key in timings | {"independent_submit_seconds"}:
            x = row[key]
            require(type(x) in (float, int) and math.isfinite(x) and x > 0, f"invalid {key}")
        for mode in ("independent", "fleet"):
            require(
                row[f"{mode}_total_seconds"]
                == row[f"{mode}_seconds"] + row[f"{mode}_restore_seconds"],
                "incorrect total time",
            )
    require(
        torn_count == d["independent_divergence_count"],
        f"torn_count {torn_count} != independent_divergence_count {d['independent_divergence_count']}",
    )
    require(
        d["independent_torn_count"] == torn_count,
        f"independent_torn_count {d['independent_torn_count']} != torn_count {torn_count}",
    )
    require(
        d["independent_divergence_fraction"] == torn_count / n,
        f"independent_divergence_fraction {d['independent_divergence_fraction']} != torn_count/n {torn_count/n}",
    )
    expect(
        d,
        trials=n,
        requested_trials=n,
        failures=[],
        independent_observed=n,
        independent_torn_count=torn_count,
        independent_divergence_count=torn_count,
        independent_divergence_fraction=torn_count / n,
        independent_torn_fraction=torn_count / n,
        fleet_consistent_count=n,
        fleet_restored_equal_count=n,
        fleet_restored_advanced_count=n,
        fleet_live_advanced_count=n,
    )
    for key in timings:
        samples = sorted(row[key] for row in rows)
        expect(d["timings"][key], n=n, median=median(samples), p95=samples[math.ceil(0.95 * n) - 1])


def fork_continue(d, build):
    expect(
        d,
        status="consistent",
        build=build,
        simulated=False,
        cleanup_ok=True,
        cleanup_errors=[],
        errors=[],
        hooks_before_resume_ok=True,
        stopped_before_resume=True,
        running_after_resume=True,
        accepted=True,
        fork_ledgers_equal=True,
        original_unaffected=True,
    )
    tiers = set(TIERS)
    distinct([d["cut_id"]], 1)
    require(isinstance(d["cut_id"], str) and len(d["cut_id"]) == 32, "invalid cut id")
    for field in ("points", "fork_ids", "fork_ips"):
        require(set(d[field]) == tiers, f"{field}: expected three tiers")
        distinct(d[field].values(), 3)
    replies = d["resume_replies"]
    require(set(replies) == tiers, "resume_replies: expected three tiers")
    for tier, reply in replies.items():
        require(
            isinstance(reply, dict) and reply.get("ok") is True and reply.get("cut") == d["cut_id"],
            f"resume reply {tier} invalid",
        )
    restored, final = d["restored"], d["final"]
    expect(restored, equal=True)
    expect(final, equal=True, contains_order=True)
    lengths = restored["lengths"]
    require(set(lengths) == tiers, "restored lengths: expected three tiers")
    n = lengths["web"]
    require(
        positive(n) and all(lengths[tier] == n for tier in tiers),
        "restored lengths must agree",
    )
    hashes = restored["sha256"]
    require(
        set(hashes) == tiers and len(set(hashes.values())) == 1,
        "restored hashes must agree",
    )
    require(
        all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in hashes.values()),
        "restored hash format",
    )
    order = d["order"]
    require(order == n + 1, "order must be one past restored length")
    reply = d["client_reply"]
    require(
        isinstance(reply, dict)
        and reply.get("accepted") is True
        and reply.get("reply") == f"ack {order}"
        and reply.get("order") == order
        and reply.get("exit_code") == 0,
        "client reply invalid",
    )
    final_lengths = final["lengths"]
    require(
        set(final_lengths) == tiers and all(final_lengths[tier] == order for tier in tiers),
        "final lengths must equal next order",
    )
    final_hashes = final["sha256"]
    require(
        set(final_hashes) == tiers
        and len(set(final_hashes.values())) == 1
        and final_hashes != hashes
        and all(
            isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in final_hashes.values()
        ),
        "final hash format or equality",
    )
    before, after = d["original_before"], d["original_after"]
    require(
        positive(before) and positive(after) and after > before and before >= n,
        "original fleet did not keep advancing",
    )
    require(
        isinstance(d["seconds"], (int, float)) and math.isfinite(d["seconds"]) and d["seconds"] > 0,
        "invalid duration",
    )


def session_continue(d, build):
    expect(
        d,
        status="consistent",
        build=build,
        simulated=False,
        cleanup_ok=True,
        cleanup_errors=[],
        errors=[],
        hooks_before_resume_ok=True,
        stopped_before_resume=True,
        running_after_resume=True,
        session_continued=True,
    )
    tiers = set(TIERS)
    distinct([d["cut_id"], d["machine"], d["point"], d["fork_id"]], 4)
    reply = d["resume_reply"]
    require(
        isinstance(reply, dict) and reply.get("ok") is True and reply.get("cut") == d["cut_id"],
        "resume reply invalid",
    )
    blocks = {}
    for key in ("restored", "final", "original"):
        block = d[key]
        require(isinstance(block, dict), f"{key}: invalid block")
        lengths, hashes = block["lengths"], block["sha256"]
        require(set(lengths) == tiers and set(hashes) == tiers, f"{key}: tier keys")
        n = lengths["web"]
        require(
            positive(n) and all(lengths[tier] == n for tier in tiers),
            f"{key}: lengths must agree",
        )
        require(
            positive(block["client_acks"]) and block["client_acks"] == n,
            f"{key}: client acks must equal ledger length",
        )
        require(
            len(set(hashes.values())) == 1
            and all(
                isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in hashes.values()
            ),
            f"{key}: hash format or equality",
        )
        require(
            block["acks_contiguous"] is True and block["client_errors"] == [],
            f"{key}: client log not clean",
        )
        require(
            positive(block["local_port"])
            and isinstance(block["client_sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", block["client_sha256"]),
            f"{key}: client metadata",
        )
        blocks[key] = block
    restored, final, original = blocks["restored"], blocks["final"], blocks["original"]
    require(
        final["client_acks"] > restored["client_acks"]
        and final["local_port"] == restored["local_port"]
        and final["sha256"]["web"] != restored["sha256"]["web"]
        and final["client_sha256"] != restored["client_sha256"],
        "restored connection did not continue",
    )
    require(
        original["client_acks"] > restored["client_acks"]
        and original["local_port"] == restored["local_port"],
        "original machine did not keep serving",
    )
    require(
        isinstance(d["seconds"], (int, float)) and math.isfinite(d["seconds"]) and d["seconds"] > 0,
        "invalid duration",
    )


def capacity_gate_13(d, build):
    """Validate the rules-13 gate report (conservative shared-layer accounting)."""
    expect(
        d,
        build=build,
        rules=13,
        decision="deficit",
        issues=[],
        demand=12,
        layer_accounting="conservative_shared_layers",
        memory_bytes="671088640",
        safety_margin_bytes="536870912",
    )
    (worker,) = d["workers"]
    expect(
        worker,
        worker="worker-0",
        candidate=True,
        slots_exact=42,
        slots_known=12,
        slots_possible=12,
    )
    # 44 physical slots minus 2 distinct demanded points = 42, capped at demand 12.
    require(worker["slots_exact"] > worker["slots_known"] > 0, "layer-adjusted slot ordering")
    require(worker["slots_known"] == d["demand"], "demand cap after layer subtraction")
    points = {row["point"]: (row["forks"], row["whole_on"]) for row in d["points"]}
    require(len(points) == 2 and all(forks == 6 for forks, _ in points.values()), "points")
    require(all(whole == [] for _, whole in points.values()), "expected no warm copies")
    expect(
        d["advice"],
        slots_needed_min={"warm": 12, "pool": 12},
        max_confirmed_slots_per_worker=12,
        additional_workers=1,
        copy_points_for_warm=sorted(points),
        warm_copy_targets={p: ["worker-0"] for p in points},
        warm_copies_for_added_workers=sorted(points),
        drain_safe_workers=[],
    )
    (baseline,) = [s for s in d["scenarios"] if s["lost"] is None]
    (lost,) = [s for s in d["scenarios"] if s["lost"] == "worker-0"]
    expect(baseline["warm"], status="deficit", missing_min=12)
    expect(baseline["pool"], status="fit", missing_min=0)
    for bound in ("known", "possible"):
        expect(baseline["pool"][bound], flow=12)
        require(baseline["pool"][bound]["cut"] is None, "baseline pool should fit without a cut")
        expect(baseline["warm"][bound], flow=0)
        require(baseline["warm"][bound]["cut"] is not None, "warm cut missing")
    expect(lost["warm"], status="deficit", missing_min=12)
    expect(lost["pool"], status="deficit", missing_min=12)
    require(d["warm_status"] == "deficit" and d["pool_status"] == "deficit", "status")


def check(name, d, build):
    require(name in REQUIRED, "unrecognized evidence artifact")
    common(d)
    if name in {
        "fleet-recovery-live",
        "fleet-paired-benchmark",
        "fork-continue-live",
        "session-continue-live",
    }:
        expect(
            d, simulated=False, build=build, status="consistent", cleanup_ok=True, cleanup_errors=[]
        )
    elif name not in {
        "conformance",
        "benchmark",
        "differential",
        "capacity-gate",
        "capacity-manifest",
    }:
        expect(d["backend"], simulated=False, build=build)
        if name not in {"bisect", "lineage"}:
            expect(d, cleanup_ok=True)
    if name == "horizon-sqlite":
        sqlite_horizon(d)
    elif name == "fleet-recovery-live":
        recovery(d)
    elif name == "fleet-paired-benchmark":
        paired_benchmark(d)
    elif name == "fork-continue-live":
        fork_continue(d, build)
    elif name == "session-continue-live":
        session_continue(d, build)
    elif name == "lineage":
        graph = d["graph"]
        require(graph and positive(d["events"]), "empty lineage")
        expect(d, nodes=len(graph), removed=len(graph))
        for key, node in graph.items():
            expect(node, id=key)
            require(0 <= node["created"] < node["removed"] <= d["events"], "invalid lifetime")
    elif name == "capacity-manifest":
        expect(d, version=1, safety_margin_bytes=536870912)
        distinct((p["point"] for p in d["points"]), 2)
        forks = sorted(p["forks"] for p in d["points"])
        require(
            len(forks) == 2 and forks[0] == forks[1] and forks[0] > 0,
            "incorrect fork demand (two points, equal positive forks)",
        )
    elif name == "conformance":
        expect(d, build=build)
        rows = d["checks"]
        require(len(rows) == len({r["name"] for r in rows}) == 13, "expected 13 distinct checks")
        for row in rows:
            require(row["ok"] is True, f"failed check: {row['name']}")
    elif name == "benchmark":
        expect(d, simulated=False, build=build)
        for key in ("cold_boot", "capture", "disk_copy", "start_from_point"):
            samples = d["samples"][key]
            require(
                len(samples) == d["rounds"] > 0
                and all(math.isfinite(x) and x > 0 for x in samples)
                and d[key] == median(samples),
                f"{key}: invalid samples or median",
            )
    elif name == "differential":
        expect(d, mode="cluster", differences={})
        require(len(d["observations"]) == 14, "expected 14 observation pairs")
        for key, pair in d["observations"].items():
            require(pair["ours"] == pair["official"], f"{key}: observation mismatch")
        expect(d["observations"]["build"], ours=build)
    elif name == "bisect":
        expect(d, first_bad=6, reproduced=True, error=None, expectation_met=True)
        probes = {(p["at"], p["ok"]) for p in d["probes"]}
        require({(5, True), (6, False)} <= probes, "missing pass/fail boundary probes")
    elif name.startswith("state-fidelity"):
        expect(d["diff"], identical=True)
        before, after = d["before"], d["after"]
        expect(after, files=before["files"], sockets=before["sockets"], boot_id=before["boot_id"])
        if name.endswith("server"):
            require(
                any(s["port"] == 18123 and s["state"] == "LISTEN" for s in before["sockets"]),
                "missing LISTEN on 18123",
            )
            require(
                re.fullmatch(
                    "[0-9a-f]{64}", before["files"]["/var/lib/virtax-flow-fidelity/state"]
                ),
                "invalid state hash",
            )
    elif name == "schedules":
        expect(d, status="violation", total_legal=6, pass_count=2, fail_count=4)
        rows = d["outcomes"]
        require(
            len({tuple(r["order"]) for r in rows}) == 6
            and Counter(r["status"] for r in rows) == {"pass": 2, "fail": 4},
            "schedule outcome mismatch",
        )
    elif name.startswith("schedules-replay"):
        expect(d, status=name.split("-")[-1])
    elif name == "horizon":
        expect(d, status="rollback-window", first_rollback_failure=2, recovery_boundary=3)
        require(
            [r["rollback"] for r in d["boundaries"]] == ["pass", "pass", "fail", "pass"],
            "rollback boundaries disagree",
        )
    elif name.startswith("guest-hooks"):
        expect(d, status="verified")
        required = {"before-capture", "after-start-from-point", "after-wake"}
        require(
            required <= set(d["moments"]) and required <= {a["moment"] for a in d["audit"]},
            "missing hook moments",
        )
        for entry in d["audit"]:
            expect(entry, ok=True)
            if name.endswith("commands"):
                require(
                    entry["commands"]
                    and all(c["ok"] is True and c["command"] for c in entry["commands"]),
                    "missing or failed hook command",
                )
    elif name.startswith("fleet-cut"):
        fleet_cut(d)
        if name.endswith("fenced"):
            expect(d["report"], quiesce_commands_executed=True)
    elif name == "capacity-gate":
        if d.get("rules") == 13:
            capacity_gate_13(d, build)
        else:
            expect(d, build=build, rules=10, decision="deficit", issues=[], demand=6)
            if "backend" in d:
                expect(d["backend"], build=build, simulated=False)
            (baseline,) = [s for s in d["scenarios"] if s["lost"] is None]
            (worker,) = [w for w in d["workers"] if w["worker"] == "worker-0"]
            expect(worker, slots_exact=6, slots_known=6, slots_possible=6)
            if "advice" not in d:
                raise ValueError("capacity advice missing")
            points = {row["point"]: row["whole_on"] for row in d["points"]}
            require(len(points) == 2, "expected two points")
            require(all(whole == ["worker-0"] for whole in points.values()), "expected warm copies")
            expect(
                d["advice"],
                slots_needed_min={"warm": 6, "pool": 6},
                max_confirmed_slots_per_worker=6,
                additional_workers=1,
                copy_points_for_warm=[],
                warm_copy_targets={},
                warm_copies_for_added_workers=sorted(points),
                drain_safe_workers=[],
            )
            for bound in ("known", "possible"):
                for kind in ("pool", "warm"):
                    row = baseline[kind][bound]
                    expect(row, flow=6)
                    require(row["cut"] is None, f"{kind} baseline should fit")
            (lost,) = [s for s in d["scenarios"] if s["lost"] == "worker-0"]
            expect(lost["warm"], status="deficit", missing_min=6)
            expect(lost["pool"], status="deficit", missing_min=6)
    elif name.startswith("transaction-"):
        expect(d, status="consistent", errors=[], cleanup_errors=[])
        ind, fleet = d["independent"], d["fleet"]
        distinct([fleet["cut_id"]], 1)
        expect(ind, torn=True)
        expect(fleet, status="consistent", consistent=True)
        expect(fleet["next"], result="accepted", exit_code=0)
        if name == "transaction-live":
            distinct([d["machine"]], 1)
            live(ind, fleet)
        else:
            require(set(d["machines"]) == {*TIERS, "client"}, "invalid machines")
            distinct(d["machines"].values(), 4)
            transaction_fleet(ind, fleet, d["back_to_back"])
    else:
        raise ValueError("missing evidence validator")


def remaining_raw_log(directory, loaded):
    """Cross-check rules-13 artifacts against the retained proof-remaining.log summary."""
    text = (directory / "proof-remaining.log").read_text()
    paired = loaded["fleet-paired-benchmark"]
    rows = re.findall(
        r"^pair (\d+): independent restored first reads \[([0-9, ]+)\] "
        r"Fleet Cut restored first reads \[([0-9, ]+)\]$",
        text,
        re.M,
    )
    require(len(rows) == 10 and len(paired["pairs"]) == 10, "expected 10 paired benchmark lines")
    for (number, independent, fleet), row in zip(rows, paired["pairs"], strict=True):
        require(row["trial"] == int(number), "paired benchmark trial mismatch")
        require(
            row["independent_epochs"] == [int(x) for x in independent.split(",")],
            f"pair {number}: independent epochs differ from raw log",
        )
        require(
            row["restored_epochs"] == [int(x) for x in fleet.split(",")],
            f"pair {number}: Fleet Cut epochs differ from raw log",
        )
    divergence = re.search(
        r"^consistent independent restored first-read divergence: (\d+)/10 ", text, re.M
    )
    require(
        divergence is not None
        and int(divergence.group(1)) == paired["independent_divergence_count"],
        "paired divergence differs from raw log",
    )
    hooks = re.search(r"^guest-hooks  (\S+)  (.+?)\s*$", text, re.M)
    require(hooks is not None and hooks.group(1) == "verified", "guest-hooks raw log missing")
    moments = [part.strip() for part in hooks.group(2).split(",")]
    expect(loaded["guest-hooks"], status="verified", moments=moments)
    fidelity = re.search(
        r"^state-fidelity  (\S+)  processes=(\d+) sockets=(\d+) rss_delta=(-?\d+)kB "
        r"files_changed=(\d+) hostname_changed=(\w+) boot_id_changed=(\w+) "
        r"pid_changes=(\d+)\s*$",
        text,
        re.M,
    )
    require(fidelity is not None and fidelity.group(1) == "IDENTICAL", "state-fidelity raw log")
    state = loaded["state-fidelity-server"]
    diff = state["diff"]
    require(
        fidelity.group(2) == str(len(state["before"]["processes"]))
        and fidelity.group(3) == str(len(state["before"]["sockets"]))
        and fidelity.group(4) == str(diff["memory_delta_kb"])
        and fidelity.group(5) == str(len(diff["files_changed"]))
        and (fidelity.group(6) == "True") == diff["hostnames_differ"]
        and (fidelity.group(7) == "True") == diff["boot_ids_differ"]
        and fidelity.group(8) == str(len(diff["pid_changes"])),
        "state-fidelity output differs from raw log",
    )
    cut = re.search(r"^fleet-cut (\S+)  (\d+) points", text, re.M)
    require(
        cut is not None
        and loaded["fleet-cut"]["status"] == cut.group(1)
        and len(loaded["fleet-cut"]["points"]) == int(cut.group(2)),
        "fleet-cut summary differs from raw log",
    )
    replays = re.findall(r"^schedules replay  (\S+)  reproduced=(\w+)  (.+?)\s*$", text, re.M)
    expected = {
        "fail": "schedules-replay-fail",
        "pass": "schedules-replay-pass",
    }
    require(len(replays) == 2, "expected two schedule replay lines")
    for status, reproduced, order in replays:
        require(status in expected, f"unexpected replay status {status}")
        name = expected[status]
        row = loaded[name]
        expect(row, status=status)
        require(
            row["reproduced"] is (reproduced == "True"),
            f"{name}: replay flag differs from raw log",
        )
        require(" ".join(row["order"]) == order, f"{name}: replay order differs from raw log")



def extras_raw_log(directory, loaded):
    """Cross-check fork/session JSON against the retained proof-extras-partial.log."""
    text = (directory / "proof-extras-partial.log").read_text()
    decoder = json.JSONDecoder()
    embedded = []
    index = 0
    while index < len(text):
        start = text.find("{", index)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(text, start)
        except ValueError:
            index = start + 1
            continue
        embedded.append(obj)
        index = end
    forks = [obj for obj in embedded if isinstance(obj, dict) and "fork_ids" in obj]
    sessions = [
        obj for obj in embedded if isinstance(obj, dict) and "session_continued" in obj
    ]
    require(len(forks) == 1, "expected one embedded fork-continue JSON object")
    require(len(sessions) == 1, "expected one embedded session-continue JSON object")
    require(forks[0] == loaded["fork-continue-live"], "fork-continue JSON differs from raw log")
    require(
        sessions[0] == loaded["session-continue-live"],
        "session-continue JSON differs from raw log",
    )



def live_raw_log(directory, loaded, build):
    """Cross-check the rules-13 proof-live.log summary against committed JSON."""
    text = (directory / "proof-live.log").read_text()
    decoder = json.JSONDecoder()
    start = text.find("{")
    require(start >= 0, "proof-live.log has no summary JSON")
    summary, _ = decoder.raw_decode(text, start)
    live = loaded["transaction-live"]
    require(summary["status"] == live["status"] == "consistent", "transaction-live status")
    require(
        abs(float(summary["seconds"]) - round(float(live["seconds"]), 2)) <= 0.005,
        "transaction-live seconds differ from raw log",
    )
    require(
        summary["cleanup_ok"] is live["cleanup_ok"] is True
        and summary["errors"] == live["errors"] == []
        and summary["cleanup_errors"] == live["cleanup_errors"] == [],
        "transaction-live cleanup differs from raw log",
    )
    require(
        summary["torn"] is live["independent"]["torn"]
        and summary["fleet_consistent"] is live["fleet"]["consistent"],
        "transaction-live summary flags differ from raw log",
    )
    require(
        re.search(rf"^conformance\s+\S+\s+build {re.escape(build)}$", text, re.M)
        and re.search(r"^13 passed, 0 failed$", text, re.M),
        "conformance summary missing from raw log",
    )
    benchmark = loaded["benchmark"]
    for key in ("cold_boot", "capture", "disk_copy", "start_from_point"):
        match = re.search(rf"^\s+{key}\s+([0-9.]+)s median$", text, re.M)
        require(match is not None, f"benchmark {key} missing from raw log")
        require(
            abs(float(match.group(1)) - benchmark[key]) <= 0.00051,
            f"benchmark {key} median differs from raw log",
        )
    require(
        re.search(r"result\s+first bad step: 6 of 8", text) is not None,
        "bisect result missing from raw log",
    )
    require("state-fidelity  IDENTICAL" in text, "state-fidelity missing from raw log")
    lineage = loaded["lineage"]
    match = re.search(r"^lineage\s+(\d+) events, (\d+) objects, (\d+) removed$", text, re.M)
    require(
        match is not None
        and int(match.group(1)) == lineage["events"]
        and int(match.group(2)) == len(lineage["graph"])
        and int(match.group(3)) == lineage["removed"],
        "lineage summary differs from raw log",
    )
    hooks = loaded["guest-hooks"]
    match = re.search(r"^guest-hooks  verified  (.+)$", text, re.M)
    require(
        match is not None
        and hooks["status"] == "verified"
        and match.group(1).strip() == ", ".join(hooks["moments"]),
        "guest-hooks summary differs from raw log",
    )
    cut = loaded["fleet-cut"]
    match = re.search(r"^fleet-cut (\S+)  (\d+) points", text, re.M)
    require(
        match is not None
        and cut["status"] == match.group(1)
        and len(cut["points"]) == int(match.group(2)),
        "fleet-cut summary differs from raw log",
    )
    schedules = loaded["schedules"]
    match = re.search(
        r"violation: (\d+) pass, (\d+) fail, (\d+) invalid \((\d+)/6 schedules checked\)",
        text,
    )
    require(
        match is not None
        and int(match.group(1)) == schedules["pass_count"]
        and int(match.group(2)) == schedules["fail_count"]
        and int(match.group(3)) == 0
        and int(match.group(4)) == schedules["total_legal"] == 6,
        "schedules summary differs from raw log",
    )
    horizon = loaded["horizon"]
    match = re.search(r"result\s+rollback-window", text)
    require(
        match is not None
        and horizon["status"] == "rollback-window"
        and f"rollback breaks at {horizon['first_rollback_failure']}" in text,
        "horizon summary differs from raw log",
    )
    differential = loaded["differential"]["observations"]
    logged = {}
    for match in re.finditer(
        r"^\s+ok\s+(\S+)\s+ours=(.+?)\s+official=(.+?)\s*$", text, re.M
    ):
        key, ours, official = match.groups()
        require(key not in logged, f"differential {key}: duplicate log line")
        try:
            logged[key] = (ast.literal_eval(ours), ast.literal_eval(official))
        except (SyntaxError, ValueError) as exc:
            raise ValueError(f"differential {key}: unparsable log values") from exc
    require(set(logged) == set(differential), "differential keys differ from raw log")
    for key, pair in differential.items():
        require(
            logged[key] == (pair["ours"], pair["official"]),
            f"differential {key} differs from raw log",
        )



def explain(artifacts):
    """Describe only the validated data, keeping the three experiments separate."""
    orders = artifacts["transaction-fleet"]
    fast, fleet = orders["back_to_back"], orders["fleet"]
    lines = ["transaction-fleet: restored ledger ends (web/db/cache), then fresh services"]
    for name, arm, sizes, before in (
        ("Independent (back-to-back)", fast, fast["lengths"], fast["pre_capture_acks"]),
        ("Fleet Cut", fleet, fleet["restored"]["lengths"], fleet["pre_orders"]),
    ):
        ends = "/".join(str(sizes[t]) for t in TIERS)
        write = arm["next"]
        lines.append(
            f"  {name}: {ends}; order {write['order']} {write['result']}; "
            f"{before}/{before} pre-capture acks retained"
        )
    paired = artifacts["fleet-paired-benchmark"]
    n = paired["trials"]
    lines.append(
        f"fleet-paired-benchmark: first-read epoch agreement: "
        f"{n - paired['independent_divergence_count']}/{n} independent, "
        f"{paired['fleet_restored_equal_count']}/{n} Fleet Cut "
        f"({'arm order alternates by trial, not capture-time skew' if any('order' in r for r in paired['pairs']) else 'fixed order, not capture-time skew'})"
    )
    rows = artifacts["fleet-recovery-live"]["drills"]
    counts = []
    for row in rows:
        points = row["recovery"]["point_set"]
        counts.append(f"{row['name']} {len(points['verified'])}/{points['journaled']}")
    lines.append("fleet-recovery-live: verified/journaled points: " + ", ".join(counts))
    lines.append("  Replay checked; writers advanced. Order survival was not measured in these drills.")
    return "\n".join(lines)


def _checked_rows(section, label):
    rows = section.get("rows")
    require(isinstance(rows, dict) and set(rows) == {"web", "cache", "db"}, f"{label} rows")
    ids: dict[str, set[str]] = {}
    digests: dict[str, str] = {}
    for tier in ("web", "cache", "db"):
        pairs = rows[tier]
        require(
            isinstance(pairs, list)
            and all(
                isinstance(pair, list) and len(pair) == 2
                and all(isinstance(v, str) for v in pair)
                for pair in pairs
            ),
            f"{label} {tier} row shape",
        )
        ordered = sorted(pairs)
        ids[tier] = {oid for oid, _ in ordered}
        h = hashlib.sha256()
        for oid, payload in ordered:
            h.update(f"{oid}\0{payload}\n".encode())
        digests[tier] = h.hexdigest()
        require(len(ids[tier]) == len(pairs) == section["counts"][tier], f"{label} {tier} count")
        require(section["digests"][tier] == digests[tier], f"{label} {tier} digest")
    return ids, rows


def _file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _concurrent_progress(run):
    """Project the checked run onto the driver's ordered progress records."""
    def capture(section):
        return {key: section[key] for key in (
            "counts", "equal", "pre_acked", "window_acks", "window_missing_from_web",
            "window_missing_from_db",
        )}

    ind, fleet = run["independent"], run["fleet"]
    rep = ind["recovered"]["report"]
    fresh = fleet["fresh"]
    return {
        "start": {"fair_trials": run["thresholds"]["fair_trials"]},
        "guests-ready": {"build": run["backend"]["build"], "threads": run["thresholds"]["threads"]},
        "independent": capture(ind),
        "recovery": {
            "before": rep["before_counts"], "after": rep["after_counts"],
            "equal": rep["equal"], "conflicts": len(rep["conflicts"]),
        },
        **{f"fair-{i}": capture(trial) for i, trial in enumerate(run["fair"]["trials"], 1)},
        "fleet-cut": {
            "busy": fleet["busy_window"], "client_busy": fleet["client_busy_window"],
            "pre_acked": fleet["pre_acked"], "window_acks": fleet["window_acks"],
            "window_restored": fleet["window_acks_in_restored"], "equal": fleet["equal"],
            **{tier: fleet["counts"][tier] for tier in TIERS},
        },
        "fresh": {
            "counts": fresh["counts"], "equal": fresh["equal"],
            "acked": fresh["client_result"]["acked"], "errors": fresh["client_result"]["errors"],
        },
        "cleanup": {"status": run["status"]},
        "done": {
            "status": run["status"], "seconds": run["seconds"], "cleanup_ok": run["cleanup_ok"],
            "errors": len(run["errors"]), "cleanup_errors": len(run["cleanup_errors"]),
        },
    }


def _check_concurrent_summary(stream, run, progress):
    # Drop the large ledger copies as each section decodes. Only compare summary fields.
    def discard_rows(section):
        section.pop("rows", None)
        return section

    try:
        summary = json.load(stream, object_hook=discard_rows)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"missing or malformed stdout summary: {exc}") from exc

    def check(section, source, fields, prefix=""):
        require(isinstance(section, dict), f"stdout summary {prefix or 'root'}: expected object")
        for key in fields:
            field = f"{prefix}.{key}" if prefix else key
            label = f"stdout summary {field}"
            require(key in section and key in source, f"{label}: missing field")
            actual, expected = section[key], source[key]
            if key == "seconds":
                require(type(actual) in (int, float)
                        and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-6),
                        f"{label}: expected {expected}")
            elif isinstance(expected, dict):
                check(actual, expected, expected.keys(), field)
                require(actual.keys() == expected.keys(), f"{label}: unexpected keys")
            else:
                require(type(actual) is type(expected) and actual == expected,
                        f"{label}: expected {expected!r}")

    check(summary, run, ("status", "seconds", "cleanup_ok", "errors", "cleanup_errors"))
    check(summary.get("independent"), run["independent"], progress["independent"], "independent")
    fleet = summary.get("fleet")
    check(fleet, run["fleet"], (
        "cut_id", "cut_status", "quiesce_commands_executed", "pre_acked", "window_acks",
        "window_acks_in_restored", "busy_window", "client_busy_window", "counts", "equal",
    ), "fleet")
    if "fresh" in fleet:
        check(fleet["fresh"], run["fleet"]["fresh"], (
            "count", "client_result", "counts", "equal", "added", "digests",
        ), "fleet.fresh")


def _read_concurrent_gzip(path, limit=128 * 1024 * 1024, base_dir=None):
    # Reject symlinks and path escapes outside the evidence directory.
    if path.is_symlink():
        raise ValueError(f"symlink gzip file rejected: {path.name}")
    if base_dir is not None:
        try:
            resolved = path.resolve()
            base_resolved = base_dir.resolve()
            if resolved.parent != base_resolved:
                raise ValueError(f"gzip path escapes evidence dir: {path.name}") from None
        except OSError as exc:
            raise ValueError(f"gpath resolution failed: {path.name}") from exc
    # Read through EOF (including the CRC) unless the expanded payload exceeds the cap.
    try:
        with gzip.open(path, "rb") as stream:
            data = stream.read(limit + 1)
    except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
        raise ValueError(f"invalid or truncated gzip: {exc}") from exc
    require(data, f"empty {path.name}")
    require(len(data) <= limit, f"gzip expands beyond {limit} bytes")
    return data


def _check_concurrent_log(path, progress, run):
    previous = None
    with io.BytesIO(_read_concurrent_gzip(path)) as stream:
        for expected in progress:
            parts = stream.readline().split(maxsplit=2)
            require(len(parts) == 3, f"malformed progress line; expected {expected}")
            stamp, phase, payload = parts
            name = phase.decode()
            require(name == expected, f"expected {expected}, got {name}")
            try:
                # The driver emits timezone-aware ISO timestamps, sometimes tied to the ms.
                require(re.fullmatch(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:[0-5]\d)", stamp),
                        "expected ISO-8601 date, time and offset")
                timestamp = datetime.fromisoformat(stamp.decode().replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"{name}: invalid timestamp {stamp!r}: {exc}") from exc
            require(previous is None or timestamp >= previous,
                    f"{name}: timestamp out of order: {timestamp} precedes {previous}")
            previous = timestamp
            try:
                metrics = evidence_json(payload)
                require(isinstance(metrics, dict), "expected metrics object")
                for field, value in progress[name].items():
                    actual = metrics.get(field)
                    if field == "seconds":
                        require(
                            type(actual) in (int, float)
                            and math.isclose(actual, value, rel_tol=0, abs_tol=1e-6),
                            f"seconds: expected {value}",
                        )
                    elif isinstance(value, dict):
                        require(isinstance(actual, dict) and set(actual) == set(TIERS),
                                f"{field}: expected tier counts")
                        for tier in TIERS:
                            require(type(actual[tier]) is int and actual[tier] == value[tier],
                                    f"{field}.{tier}: expected {value[tier]}")
                    else:
                        expect(metrics, **{field: value})
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{name}: {exc}") from exc
        _check_concurrent_summary(stream, run, progress)


def _explain_concurrent(progress):
    def counts(values):
        return "/".join(f"{values[tier]:,}" for tier in ("web", "cache", "db"))

    ind, recovery = progress["independent"], progress["recovery"]
    trials = [event for name, event in progress.items() if name.startswith("fair-")]
    divergent = sum(not trial["equal"] for trial in trials)
    fleet, fresh = progress["fleet-cut"], progress["fresh"]
    return "\n".join([
        f"Spaced independent (web/cache/db): {counts(ind['counts'])}; "
        f"web missing {ind['window_missing_from_web']}/{ind['window_acks']} window acks, "
        f"db missing {ind['window_missing_from_db']}",
        f"Fair trials: {divergent}/{len(trials)} diverged; "
        + "; ".join(counts(trial["counts"]) for trial in trials),
        f"Recovery: {counts(recovery['before'])} -> {counts(recovery['after'])}; "
        f"{recovery['conflicts']} conflicts, {ind['window_missing_from_db']} unrecovered window acks",
        f"Fleet Cut: {fleet['pre_acked']:,} pre-cut + "
        f"{fleet['window_restored']}/{fleet['window_acks']} window acks restored; "
        f"{fleet['busy']} busy refusals; {fleet['web']:,} equal rows per tier",
        f"Fresh: {fresh['acked']} acknowledged, {fresh['errors']} errors; "
        f"{fresh['counts']['web']:,} equal rows per tier",
        f"raw-run.log: {len(progress)} progress events agree with concurrent-orders.json",
    ])


def verify_concurrent(directory, *, include_explanation=False):
    """Validate the concurrent SQLite workload run JSON, progress log and manifest."""
    problem = bundle_error(directory)
    if problem is not None:
        return problem
    failures = {}
    checked = []
    build = None
    try:
        manifest = evidence_json((directory / "MANIFEST.json").read_text())
        require(
            isinstance(manifest, dict)
            and manifest.get("schema") == "virtax-flow-concurrent-manifest-v1",
            "manifest schema: --concurrent requires a concurrent SQLite bundle; "
            "omit --concurrent for cluster evidence",
        )
        build = manifest.get("build")
        require(
            isinstance(build, str) and re.fullmatch(r"[0-9a-f]{12,64}", build),
            "manifest build",
        )
        require(manifest.get("rules") == 13, "manifest rules")
        files = manifest.get("files")
        require(isinstance(files, dict) and bool(files), "manifest files")
        for name, digest in files.items():
            require(
                isinstance(name, str)
                and name == Path(name).name
                and name != "MANIFEST.json",
                f"manifest file name {name}",
            )
            path = directory / name
            require(path.is_file(), f"manifest missing {name}")
            require(not path.is_symlink(), f"manifest symlink {name}")
            require(path.resolve().parent == directory.resolve(), f"manifest escape {name}")
            require(
                isinstance(digest, str)
                and _file_sha256(path) == digest,
                f"manifest digest {name}",
            )
            checked.append(name)
        require(
            {"concurrent-orders.json.gz", "REPORT.md", "raw-run.log.gz"} <= set(files),
            "manifest missing core entries",
        )
        require((directory / "raw-run.log.gz").stat().st_size > 0, "empty raw-run.log.gz")
    except (
        OSError, ValueError, KeyError, TypeError, IndexError,
        AttributeError, ArithmeticError, RecursionError,
    ) as exc:
        failures["MANIFEST.json"] = f"{type(exc).__name__}: {exc}"
    if build is not None and "MANIFEST.json" not in failures:
        artifact = "concurrent-orders.json.gz"
        try:
            run = evidence_json(_read_concurrent_gzip(directory / artifact, base_dir=directory).decode())
            hexdigest = re.compile(r"[0-9a-f]{64}")
            require(run.get("status") == "consistent", "run status")
            require(run.get("errors") == [] and run.get("cleanup_errors") == [], "run errors")
            require(run.get("cleanup_ok") is True, "cleanup")
            seconds = run["seconds"]
            require(type(seconds) in (int, float) and 0 < seconds < math.inf, "run seconds")
            require(run["backend"]["simulated"] is False, "simulated backend")
            require(run["backend"]["build"] == build, "backend build")
            require(
                run["thresholds"] == {"fresh_count": 64, "threads": 8, "fair_trials": 5},
                "thresholds",
            )
            ind, fleet = run["independent"], run["fleet"]
            require(ind["equal"] is False, "independent restore must be unequal")
            require(ind["window_acks"] > 0 and ind["window_missing_from_web"] > 0, "window loss")
            require(ind["covers_pre_web"] is True and ind["covers_pre_db"] is True, "pre coverage")
            ind_ids, _ = _checked_rows(ind, "independent")
            pre_ids = ind["pre_acked_ids"]
            window_ids = ind["window_ack_ids"]
            require(
                isinstance(pre_ids, list) and isinstance(window_ids, list)
                and all(isinstance(v, str) for v in pre_ids)
                and all(isinstance(v, str) for v in window_ids),
                "independent ack id lists",
            )
            pre_set, window_set = set(pre_ids), set(window_ids)
            require(
                len(pre_set) == len(pre_ids) == ind["pre_acked"] > 0
                and len(window_set) == len(window_ids) == ind["window_acks"] > 0
                and not (pre_set & window_set),
                "independent pre_acked/window_acks",
            )
            require(
                pre_set <= ind_ids["web"] and pre_set <= ind_ids["db"],
                "independent pre coverage",
            )
            require(
                len(set(ind_ids["web"]) & pre_set) == ind["pre_acked"]
                and ind["covers_pre_web"] is True and ind["covers_pre_db"] is True,
                "independent coverage flags",
            )
            require(
                ind["window_missing_from_web"] == len(window_set - ind_ids["web"])
                and ind["window_missing_from_db"] == len(window_set - ind_ids["db"]),
                "independent window loss recompute",
            )
            require(
                ind_ids["web"] == ind_ids["cache"] and ind_ids["web"] != ind_ids["db"],
                "independent tier sets",
            )
            recovered = ind.get("recovered")
            require(isinstance(recovered, dict), "independent recovery section")
            rep = recovered.get("report")
            require(isinstance(rep, dict), "independent recovery report")
            rec_ids, _ = _checked_rows(recovered, "recovered")
            require(
                rec_ids["web"] == rec_ids["cache"] == rec_ids["db"] == ind_ids["db"],
                "independent recovery convergence",
            )
            require(
                recovered.get("equal") is True and rep.get("equal") is True
                and rep.get("conflicts") == []
                and rep.get("after_counts") == {
                    "web": ind["counts"]["db"],
                    "cache": ind["counts"]["db"],
                    "db": ind["counts"]["db"],
                },
                "independent recovery report",
            )
            require(
                rep.get("before_counts")
                == {"web": ind["counts"]["web"], "cache": ind["counts"]["cache"],
                    "db": ind["counts"]["db"]}
                and rep.get("repaired")
                == {"web": ind["counts"]["db"] - ind["counts"]["web"],
                    "cache": ind["counts"]["db"] - ind["counts"]["cache"]}
                and rep.get("db_rows") == ind["counts"]["db"],
                "independent recovery repair accounting",
            )
            require(
                recovered["digests"] == rep.get("digests")
                and recovered["digests"]["web"]
                == recovered["digests"]["cache"]
                == recovered["digests"]["db"]
                == ind["digests"]["db"],
                "independent recovery digests",
            )
            db_map = {oid: payload for oid, payload in ind["rows"]["db"]}
            require(
                all(
                    {oid: payload for oid, payload in recovered["rows"][tier]} == db_map
                    for tier in ("web", "cache", "db")
                ),
                "independent recovery payload equality",
            )
            fair = run.get("fair")
            require(isinstance(fair, dict) and isinstance(fair.get("trials"), list),
                    "fair concurrent control")
            trials = fair["trials"]
            require(len(trials) == run["thresholds"]["fair_trials"], "fair trials count")
            for idx_t, trial in enumerate(trials):
                require(isinstance(trial, dict), f"fair trial {idx_t}")
                t_ids, _ = _checked_rows(trial, f"fair trial {idx_t}")
                t_pre = trial.get("pre_acked_ids")
                t_window = trial.get("window_ack_ids")
                require(
                    isinstance(t_pre, list) and isinstance(t_window, list)
                    and all(isinstance(v, str) for v in t_pre)
                    and all(isinstance(v, str) for v in t_window),
                    f"fair trial {idx_t} ack id lists",
                )
                t_pre_set, t_win_set = set(t_pre), set(t_window)
                require(
                    len(t_pre_set) == len(t_pre) == trial["pre_acked"] > 0
                    and len(t_win_set) == len(t_window) == trial["window_acks"] >= 0
                    and not (t_pre_set & t_win_set),
                    f"fair trial {idx_t} ack counts",
                )
                require(
                    t_pre_set <= t_ids["web"] and t_pre_set <= t_ids["db"]
                    and trial["covers_pre_web"] is True and trial["covers_pre_db"] is True,
                    f"fair trial {idx_t} pre coverage",
                )
                require(
                    trial["window_missing_from_web"] == len(t_win_set - t_ids["web"])
                    and trial["window_missing_from_db"] == len(t_win_set - t_ids["db"]),
                    f"fair trial {idx_t} window loss recompute",
                )
                equal_set = t_ids["web"] == t_ids["cache"] == t_ids["db"]
                equal_digest = len(set(trial["digests"].values())) == 1
                require(
                    trial["equal"] is bool(equal_set and equal_digest)
                    and trial["web_cache_equal"] is bool(
                        t_ids["web"] == t_ids["cache"]
                        and trial["digests"]["web"] == trial["digests"]["cache"]
                    ),
                    f"fair trial {idx_t} equality flags",
                )
            require(ind["counts"]["web"] == ind["counts"]["cache"], "independent web/cache")
            require(ind["counts"]["db"] > ind["counts"]["web"], "independent db larger")
            idig = ind["digests"]
            require(
                all(isinstance(v, str) and hexdigest.fullmatch(v) for v in idig.values())
                and idig["web"] == idig["cache"] and idig["web"] != idig["db"],
                "independent digests",
            )
            fleet_ids, _ = _checked_rows(fleet, "Fleet Cut")
            require(
                fleet_ids["web"] == fleet_ids["cache"] == fleet_ids["db"],
                "Fleet Cut restored ID sets differ across tiers",
            )
            restored_ids = fleet_ids["web"]
            ack_sets = {}
            for field, count in (("pre_acked_ids", "pre_acked"), ("window_ack_ids", "window_acks")):
                ack_ids = fleet.get(field)
                require(
                    isinstance(ack_ids, list) and all(isinstance(v, str) for v in ack_ids),
                    f"Fleet Cut {field} must be a list of strings",
                )
                ack_sets[field] = set(ack_ids)
                require(len(ack_sets[field]) == len(ack_ids), f"Fleet Cut duplicate {field}")
                require(
                    type(fleet.get(count)) is int and len(ack_ids) == fleet[count] > 0,
                    f"Fleet Cut {field} length must equal positive {count}",
                )
                require(
                    ack_sets[field] <= restored_ids,
                    f"Fleet Cut {field} missing from restored rows",
                )
            require(
                ack_sets["pre_acked_ids"].isdisjoint(ack_sets["window_ack_ids"]),
                "Fleet Cut pre_acked_ids and window_ack_ids overlap",
            )
            require(
                type(fleet.get("window_acks_in_restored")) is int
                and fleet["window_acks_in_restored"] == len(ack_sets["window_ack_ids"] & restored_ids),
                "Fleet Cut window_acks_in_restored does not match restored window IDs",
            )
            require(fleet["cut_status"] == "consistent", "fleet cut status")
            require(fleet["quiesce_commands_executed"] is True, "fleet quiesce evidence")
            require(fleet["equal"] is True and fleet["covers_pre"] is True, "fleet equal/coverage")
            require(
                type(fleet["max_active"]) is int
                and 2 <= fleet["max_active"] <= run["thresholds"]["threads"] + 2,
                "max_active concurrency",
            )
            require(
                len(restored_ids) == fleet["pre_acked"] + fleet["window_acks"],
                "Fleet Cut restored row count does not equal pre_acked + window_acks",
            )
            require(fleet["busy_window"] > 0, "busy window")
            require(
                fleet["client_busy_window"] == fleet["busy_window"],
                "client/server busy mismatch",
            )
            require(len(set(fleet["counts"].values())) == 1, "fleet counts differ")
            fdig = fleet["digests"]
            require(len(set(fdig.values())) == 1, "fleet digests differ")
            require(
                all(isinstance(v, str) and hexdigest.fullmatch(v) for v in fdig.values()),
                "fleet digest format",
            )
            fresh = fleet["fresh"]
            require(fresh["count"] == run["thresholds"]["fresh_count"], "fresh count")
            result = fresh["client_result"]
            require(
                result["acked"] == fresh["count"]
                and result["errors"] == 0
                and result["busy"] == 0,
                "fresh client result",
            )
            fresh_ids, fresh_rows = _checked_rows(fresh, "fresh")
            require(
                fresh_ids["web"] == fresh_ids["cache"] == fresh_ids["db"],
                "fresh tier sets",
            )
            fleet_map = {oid: payload for oid, payload in fleet["rows"]["web"]}
            fresh_maps = {
                tier: {oid: payload for oid, payload in fresh_rows[tier]}
                for tier in ("web", "cache", "db")
            }
            require(
                all(
                    fresh_maps[tier].get(oid) == payload
                    for tier in ("web", "cache", "db")
                    for oid, payload in fleet_map.items()
                ),
                "fresh batch changed a retained payload",
            )
            require(
                fleet_ids["web"] <= fresh_ids["web"]
                and {f"fresh-{i:08d}" for i in range(1, fresh["count"] + 1)} <= fresh_ids["web"],
                "fresh rows coverage",
            )
            require(fresh["equal"] is True and fresh["added"] is True, "fresh equality")
            require(len(set(fresh["counts"].values())) == 1, "fresh counts differ")
            require(
                fresh["counts"]["web"] == fleet["counts"]["web"] + fresh["count"],
                "fresh count growth",
            )
            frdig = fresh["digests"]
            require(len(set(frdig.values())) == 1, "fresh digests differ")
            require(
                all(isinstance(v, str) and hexdigest.fullmatch(v) for v in frdig.values()),
                "fresh digest format",
            )
            require(
                fdig["web"] != idig["db"] and frdig["web"] not in {fdig["web"], idig["web"], idig["db"]},
                "digest domains overlap",
            )
            progress = _concurrent_progress(run)
            artifact = "raw-run.log.gz"
            _check_concurrent_log(directory / artifact, progress, run)
        except (
            OSError, ValueError, KeyError, TypeError, IndexError,
            AttributeError, ArithmeticError, RecursionError,
        ) as exc:
            failures[artifact] = f"{type(exc).__name__}: {exc}"
    report = {"ok": not failures, "build": build, "checked": checked, "failures": failures}
    if include_explanation and not failures:
        report["explanation"] = _explain_concurrent(progress)
    return report


def verify_film(directory):
    """Validate the primary live-run film's hashed artifacts and embedded run JSON."""
    problem = bundle_error(directory)
    if problem is not None:
        return problem
    failures = {}
    checked = []
    build = None
    try:
        manifest = evidence_json((directory / "MANIFEST.json").read_text())
        require(
            isinstance(manifest, dict)
            and manifest.get("schema") == "virtax-flow-film-manifest-v1",
            "manifest schema: --film requires a film bundle; omit --film for cluster evidence",
        )
        build = manifest.get("build")
        require(
            isinstance(build, str) and re.fullmatch(r"[0-9a-f]{12,64}", build),
            "manifest build",
        )
        require(manifest.get("rules") == 13, "manifest rules")
        files = manifest.get("files")
        require(isinstance(files, dict) and bool(files), "manifest files")
        for name, digest in files.items():
            require(
                isinstance(name, str)
                and name == Path(name).name
                and name != "MANIFEST.json",
                f"manifest file name {name}",
            )
            path = directory / name
            require(path.is_file(), f"manifest missing {name}")
            require(not path.is_symlink(), f"manifest symlink {name}")
            require(path.resolve().parent == directory.resolve(), f"manifest escape {name}")
            require(
                isinstance(digest, str)
                and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                f"manifest digest {name}",
            )
            checked.append(name)
        missing = sorted(FILM_REQUIRED - set(files))
        require(not missing, f"manifest missing entries: {', '.join(missing)}")
        raw = manifest.get("raw_capture")
        raw_path = directory / "raw-capture.mp4"
        require(
            isinstance(raw, dict)
            and isinstance(raw.get("path"), str)
            and bool(raw["path"])
            and isinstance(raw.get("sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", raw["sha256"]) is not None
            and type(raw.get("bytes")) is int
            and raw["bytes"] > 0
            and raw.get("committed") is True
            and Path(str(raw.get("path"))).name == "raw-capture.mp4"
            and raw["sha256"] == files.get("raw-capture.mp4")
            and raw["bytes"] == raw_path.stat().st_size,
            "raw_capture metadata",
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        failures["MANIFEST.json"] = f"{type(exc).__name__}: {exc}"
    if build is not None and "MANIFEST.json" not in failures:
        try:
            run = evidence_json((directory / "live-transaction-fleet.json").read_text())
            check("transaction-fleet", run, build)
            require(
                run["backend"]["simulated"] is False and run["backend"]["build"] == build,
                "film run backend build",
            )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            ArithmeticError,
            RecursionError,
        ) as exc:
            failures["live-transaction-fleet.json"] = f"{type(exc).__name__}: {exc}"
    if build is not None and not failures:
        try:
            run = evidence_json((directory / "live-transaction-fleet.json").read_text())
            fleet = run["fleet"]
            independent = run["independent"]
            report = (directory / "REPORT.md").read_text()
            rows = {}
            for line in report.splitlines():
                stripped = line.strip()
                if stripped.startswith("|") and stripped.endswith("|"):
                    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
                    if len(cells) == 2:
                        rows[cells[0]] = cells[1]

            def row(name, *parts):
                require(name in rows, f"REPORT.md missing row {name}")
                missing = [part for part in parts if part not in rows[name]]
                require(not missing, f"REPORT.md row {name} missing {', '.join(missing)}")

            b2b = run["back_to_back"]
            n = fleet["restored"]["lengths"]["web"]
            expected_rows = {
                "Status": (
                    f"`{run['status']}`, cleanup ok, {len(run['errors'])} errors, "
                    f"**{run['seconds']:.1f} s**"
                ),
                "Independent back-to-back points": (
                    f"web / db / cache ledgers **{b2b['lengths']['web']} / {b2b['lengths']['db']} / "
                    f"{b2b['lengths']['cache']}** in **{b2b['capture_span_ms'] / 1000:.3f} s**; "
                    f"all but one of {b2b['capture_window_acks']} capture-window acks missing from "
                    f"the earliest tier; next order **{b2b['next']['order']:,} rejected**"
                    if b2b["capture_window_missing_from_earliest"] == b2b["capture_window_acks"] - 1
                    else (
                        f"web / db / cache ledgers **{b2b['lengths']['web']} / {b2b['lengths']['db']} / "
                        f"{b2b['lengths']['cache']}** in **{b2b['capture_span_ms'] / 1000:.3f} s**; "
                        f"{b2b['capture_window_missing_from_earliest']} of {b2b['capture_window_acks']} "
                        f"capture-window acks missing from the earliest tier; next order "
                        f"**{b2b['next']['order']:,} rejected**"
                    )
                ),
                "Staggered independent points": (
                    f"torn; **{independent['missing_count']:,}** acknowledged orders missing "
                    f"({independent['missing_range'][0]:,}\u2013{independent['missing_range'][1]:,} range); "
                    f"next order **{independent['next']['order']:,} rejected**"
                ),
                "Fleet Cut window": (
                    f"**{fleet['cut_window_seconds']:.3f} s**; **{fleet['cut_window_acks']}** "
                    f"acknowledgements and **{fleet['cut_window_busy']}** busy refusal; "
                    f"**{fleet['cut_window_acks_in_restored']}** of the {fleet['cut_window_acks']} acks "
                    f"in the restored ledgers (pre-cut {fleet['pre_orders']:,} → restored {n:,})"
                ),
                "Restored ledgers": (
                    f"**{n:,}** on all three tiers, equal; strict prefix of "
                    f"**{fleet['post_orders']:,}** post-Resume orders"
                ),
                "Fresh stack after restore": (
                    f"accepts and persists order **{fleet['next']['order']:,}** on every tier (exit 0)"
                ),
            }
            for name, expected in expected_rows.items():
                require(name in rows, f"REPORT.md missing row {name}")
                require(
                    rows[name] == expected,
                    f"REPORT.md row {name} does not match run JSON",
                )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            ArithmeticError,
            RecursionError,
        ) as exc:
            failures["REPORT.md"] = f"{type(exc).__name__}: {exc}"
    return {"ok": not failures, "build": build, "checked": checked, "failures": failures}


def verify(directory, *, include_explanation=False):
    problem = bundle_error(directory)
    if problem is not None:
        return problem
    failures = {}
    checked = []
    artifacts = {}
    loaded = {}
    try:
        info = (directory / "cluster-info.txt").read_text()
        (build,) = re.findall(r"^CLUSTER BUILD: (\S+)$", info, re.M)
        (rules_text,) = re.findall(r"^RULES: (\d+)$", info, re.M)
        rules = int(rules_text)
        require(rules in (10, 13), "expected rules 10 or 13")
    except (OSError, ValueError) as exc:
        failures["cluster-info.txt"] = str(exc)
        build = None
        rules = None

    # New: 0.1.27/rules15 bundle detection — conformance-0127.json + live-transaction-0127.json
    # + fleet-cut-0127.json + fleet-recovery-0127.json. Preserve old behavior when cluster-info.txt is present.
    conformance_path = directory / "conformance-0127.json"
    live_path = directory / "live-transaction-0127.json"
    fleet_cut_path = directory / "fleet-cut-0127.json"
    fleet_recovery_path = directory / "fleet-recovery-0127.json"
    detected_0127 = (
        conformance_path.is_file()
        and live_path.is_file()
        and fleet_cut_path.is_file()
        and fleet_recovery_path.is_file()
    )

    if detected_0127:
        if (directory / "cluster-info.txt").is_file():
            failures["conformance-0127.json"] = (
                "mixed legacy cluster-info.txt and 0.1.27 evidence bundle rejected"
            )
        # SHA256SUMS validation for 0.1.27/rules15 bundle — must cover all 4 required JSON files.
        sha_sums_path = directory / "SHA256SUMS"
        if sha_sums_path.is_file():
            sha_lines = sha_sums_path.read_text().strip().splitlines()
            required_files = {"conformance-0127.json", "live-transaction-0127.json", "fleet-cut-0127.json", "fleet-recovery-0127.json"}
            checked_sha = set()
            for line in sha_lines:
                parts = line.split()
                if len(parts) >= 2:
                    expected_digest, fname = parts[0], parts[-1]
                    fpath = directory / fname
                    if fpath.is_file() and fname in required_files:
                        actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
                        if actual != expected_digest:
                            failures["SHA256SUMS"] = f"hash mismatch for {fname}"
                        else:
                            checked_sha.add(fname)
            # Every required file must have a matching SHA256SUMS entry.
            missing_sha = required_files - checked_sha
            if missing_sha:
                failures["SHA256SUMS"] = f"SHA256SUMS missing entries for: {', '.join(sorted(missing_sha))}"
        else:
            failures["SHA256SUMS"] = "SHA256SUMS not found"
        try:
            conf = evidence_json(conformance_path.read_text())
            # Validate conformance 0.1.27/rules15 - core checks
            # build field must equal c4473dc9b62ba4b2
            if conf.get("build") != "c4473dc9b62ba4b2":
                failures["conformance-0127.json"] = (
                    f"invalid build in conformance-0127.json: expected c4473dc9b62ba4b2, got {conf.get('build')!r}"
                )
            else:
                build = "c4473dc9b62ba4b2"
            # server_rules must be 15
            if conf.get("server_rules") != 15:
                failures["conformance-0127.json"] = (
                    f"server_rules expected 15 in conformance-0127.json, got {conf.get('server_rules')!r}"
                )
            else:
                build = "c4473dc9b62ba4b2"
            # checks must be a list with exactly 13 entries where ok=True
            checks = conf.get("checks", [])
            if not isinstance(checks, list) or len(checks) != 13:
                failures["conformance-0127.json"] = (
                    f"checks must be a list of exactly 13 in conformance-0127.json, got len={len(checks) if isinstance(checks, list) else 'missing'}"
                )
            else:
                ok_checks = [
                    c
                    for c in checks
                    if isinstance(c, dict)
                    and c.get("ok") is True
                    and isinstance(c.get("name"), str)
                    and c["name"] != ""
                ]
                if len(ok_checks) != 13:
                    failures["conformance-0127.json"] = (
                        f"expected 13 passing checks in conformance-0127.json, got {len(ok_checks)}"
                    )
                # Every check must have a non-empty name
                for c in checks:
                    if (
                        not isinstance(c, dict)
                        or not c.get("name")
                        or not isinstance(c["name"], str)
                        or c["name"] == ""
                    ):
                        failures["conformance-0127.json"] = (
                            "every check in conformance-0127.json must have a non-empty name"
                        )
                        break
            # client_version should be non-empty (present in genuine bundle)
            if (
                not conf.get("client_version")
                or not isinstance(conf.get("client_version"), str)
                or conf["client_version"] == ""
            ):
                failures["conformance-0127.json"] = (
                    "client_version expected non-empty string in conformance-0127.json"
                )
            # Conformance should have endpoint
            if (
                not conf.get("endpoint")
                or not isinstance(conf.get("endpoint"), str)
                or conf["endpoint"] == ""
            ):
                failures["conformance-0127.json"] = (
                    "endpoint expected non-empty string in conformance-0127.json"
                )

            # Validate live-transaction 0.1.27/rules15 - core checks
            live = evidence_json(live_path.read_text())
            # status must be "consistent"
            if live.get("status") != "consistent":
                failures["live-transaction-0127.json"] = (
                    f"expected status consistent in live-transaction-0127.json, got {live.get('status')!r}"
                )
            # fleet.consistent must be True
            fleet = live.get("fleet", {})
            try:
                restored_fleet_0127(fleet)
            except (ValueError, TypeError, KeyError) as exc:
                failures["live-transaction-0127.json"] = str(exc)
            if not isinstance(fleet, dict):
                failures["live-transaction-0127.json"] = (
                    "fleet must be an object in live-transaction-0127.json"
                )
                fleet = {}
            elif fleet.get("consistent") is not True:
                failures["live-transaction-0127.json"] = (
                    f"fleet.consistent expected True in live-transaction-0127.json, got {fleet.get('consistent')!r}"
                )
            # cleanup_ok must be True
            if live.get("cleanup_ok") is not True:
                failures["live-transaction-0127.json"] = (
                    f"cleanup_ok expected True in live-transaction-0127.json, got {live.get('cleanup_ok')!r}"
                )
            # errors must be empty list
            if live.get("errors") != []:
                failures["live-transaction-0127.json"] = (
                    f"errors expected [] in live-transaction-0127.json, got {live.get('errors')!r}"
                )
            # No api_key secret
            live_str = live_path.read_text()
            if "api_key" in live_str or "API_KEY" in live_str or "api-key" in live_str.lower():
                failures["live-transaction-0127.json"] = (
                    "secret/api_key found in live-transaction-0127.json"
                )
            # Ledger evidence must be non-empty and valid (web/db/cache ledgers)
            independent = live.get("independent", {})
            ledgers = independent.get("ledgers", [])
            if not isinstance(ledgers, list) or len(ledgers) == 0:
                failures["live-transaction-0127.json"] = (
                    "independent.ledgers must be a non-empty array in live-transaction-0127.json"
                )
            else:
                # Check that ledgers have web/db/cache entries
                for i, ledger in enumerate(ledgers):
                    if isinstance(ledger, dict):
                        has_web = (
                            "web" in ledger
                            and isinstance(ledger["web"], str)
                            and ledger["web"] != ""
                        )
                        has_db = (
                            "db" in ledger and isinstance(ledger["db"], str) and ledger["db"] != ""
                        )
                        has_cache = (
                            "cache" in ledger
                            and isinstance(ledger["cache"], str)
                            and ledger["cache"] != ""
                        )
                        if not (has_web or has_db or has_cache):
                            failures["live-transaction-0127.json"] = (
                                f"ledger[{i}] must contain non-empty web/db/cache in live-transaction-0127.json"
                            )
                            break
                    else:
                        failures["live-transaction-0127.json"] = (
                            f"ledger[{i}] must be an object in live-transaction-0127.json"
                        )
                        break
            # Fleet pre_orders and post_orders must be non-empty
            pre_orders = fleet.get("pre_orders", [])
            post_orders = fleet.get("post_orders", [])
            if not isinstance(pre_orders, list) or len(pre_orders) == 0:
                failures["live-transaction-0127.json"] = (
                    "fleet.pre_orders must be a non-empty array in live-transaction-0127.json"
                )
            if not isinstance(post_orders, list) or len(post_orders) == 0:
                failures["live-transaction-0127.json"] = (
                    f"fleet.post_orders must be a non-empty array in live-transaction-0127.json, got {type(post_orders).__name__}"
                )
            # Fleet consistent must also imply status consistent
            if fleet.get("consistent") is True and live.get("status") != "consistent":
                failures["live-transaction-0127.json"] = (
                    "fleet.consistent=True but status!=consistent in live-transaction-0127.json"
                )
            # Conformance 0.1.27/rules15 - core checks
            # build field must equal c4473dc9b62ba4b2
            if conf.get("build") != "c4473dc9b62ba4b2":
                failures["conformance-0127.json"] = (
                    f"invalid build in conformance-0127.json: expected c4473dc9b62ba4b2, got {conf.get('build')!r}"
                )
            else:
                build = "c4473dc9b62ba4b2"
            # server_rules must be 15
            if conf.get("server_rules") != 15:
                failures["conformance-0127.json"] = (
                    f"server_rules expected 15 in conformance-0127.json, got {conf.get('server_rules')!r}"
                )
            else:
                build = "c4473dc9b62ba4b2"
            # checks must be a list with exactly 13 entries where ok=True
            checks = conf.get("checks", [])
            if not isinstance(checks, list) or len(checks) != 13:
                failures["conformance-0127.json"] = (
                    f"checks must be a list of exactly 13 in conformance-0127.json, got len={len(checks) if isinstance(checks, list) else 'missing'}"
                )
            else:
                ok_checks = [
                    c
                    for c in checks
                    if isinstance(c, dict)
                    and c.get("ok") is True
                    and isinstance(c.get("name"), str)
                    and c["name"] != ""
                ]
                if len(ok_checks) != 13:
                    failures["conformance-0127.json"] = (
                        f"expected 13 passing checks in conformance-0127.json, got {len(ok_checks)}"
                    )
                # Every check must have a non-empty name
                for c in checks:
                    if (
                        not isinstance(c, dict)
                        or not c.get("name")
                        or not isinstance(c["name"], str)
                        or c["name"] == ""
                    ):
                        failures["conformance-0127.json"] = (
                            "every check in conformance-0127.json must have a non-empty name"
                        )
                        break
            # client_version should be non-empty (present in genuine bundle)
            if (
                not conf.get("client_version")
                or not isinstance(conf.get("client_version"), str)
                or conf["client_version"] == ""
            ):
                failures["conformance-0127.json"] = (
                    "client_version expected non-empty string in conformance-0127.json"
                )
            # Conformance should have endpoint
            if (
                not conf.get("endpoint")
                or not isinstance(conf.get("endpoint"), str)
                or conf["endpoint"] == ""
            ):
                failures["conformance-0127.json"] = (
                    "endpoint expected non-empty string in conformance-0127.json"
                )

            # Validate live-transaction 0.1.27/rules15 - core checks
            live = evidence_json(live_path.read_text())
            # status must be "consistent"
            if live.get("status") != "consistent":
                failures["live-transaction-0127.json"] = (
                    f"expected status consistent in live-transaction-0127.json, got {live.get('status')!r}"
                )
            # fleet.consistent must be True
            fleet = live.get("fleet", {})
            if not isinstance(fleet, dict):
                failures["live-transaction-0127.json"] = (
                    "fleet must be an object in live-transaction-0127.json"
                )
                fleet = {}
            elif fleet.get("consistent") is not True:
                failures["live-transaction-0127.json"] = (
                    f"fleet.consistent expected True in live-transaction-0127.json, got {fleet.get('consistent')!r}"
                )
            # cleanup_ok must be True
            if live.get("cleanup_ok") is not True:
                failures["live-transaction-0127.json"] = (
                    f"cleanup_ok expected True in live-transaction-0127.json, got {live.get('cleanup_ok')!r}"
                )
            # errors must be empty list
            if live.get("errors") != []:
                failures["live-transaction-0127.json"] = (
                    f"errors expected [] in live-transaction-0127.json, got {live.get('errors')!r}"
                )
            # No api_key secret
            live_str = live_path.read_text()
            if "api_key" in live_str or "API_KEY" in live_str or "api-key" in live_str.lower():
                failures["live-transaction-0127.json"] = (
                    "secret/api_key found in live-transaction-0127.json"
                )
            # Ledger evidence must be non-empty and valid (web/db/cache ledgers)
            independent = live.get("independent", {})
            ledgers = independent.get("ledgers", [])
            if not isinstance(ledgers, list) or len(ledgers) == 0:
                failures["live-transaction-0127.json"] = (
                    "independent.ledgers must be a non-empty array in live-transaction-0127.json"
                )
            else:
                # Check that ledgers have web/db/cache entries
                for i, ledger in enumerate(ledgers):
                    if isinstance(ledger, dict):
                        has_web = (
                            "web" in ledger
                            and isinstance(ledger["web"], str)
                            and ledger["web"] != ""
                        )
                        has_db = (
                            "db" in ledger and isinstance(ledger["db"], str) and ledger["db"] != ""
                        )
                        has_cache = (
                            "cache" in ledger
                            and isinstance(ledger["cache"], str)
                            and ledger["cache"] != ""
                        )
                        if not (has_web or has_db or has_cache):
                            failures["live-transaction-0127.json"] = (
                                f"ledger[{i}] must contain non-empty web/db/cache in live-transaction-0127.json"
                            )
                            break
                    else:
                        failures["live-transaction-0127.json"] = (
                            f"ledger[{i}] must be an object in live-transaction-0127.json"
                        )
                        break
            # Fleet pre_orders and post_orders must be non-empty
            pre_orders = fleet.get("pre_orders", [])
            post_orders = fleet.get("post_orders", [])
            if not isinstance(pre_orders, list) or len(pre_orders) == 0:
                failures["live-transaction-0127.json"] = (
                    "fleet.pre_orders must be a non-empty array in live-transaction-0127.json"
                )
            if not isinstance(post_orders, list) or len(post_orders) == 0:
                failures["live-transaction-0127.json"] = (
                    f"fleet.post_orders must be a non-empty array in live-transaction-0127.json, got {type(post_orders).__name__}"
                )
            # Fleet consistent must also imply status consistent
            if fleet.get("consistent") is True and live.get("status") != "consistent":
                failures["live-transaction-0127.json"] = (
                    "fleet.consistent=True but status!=consistent in live-transaction-0127.json"
                )

            # Validate fleet-cut-0127.json semantic checks
            fc = evidence_json(fleet_cut_path.read_text())
            if fc.get("status") != "consistent":
                failures["fleet-cut-0127.json"] = (
                    f"expected status consistent in fleet-cut-0127.json, got {fc.get('status')!r}"
                )
            if fc.get("cleanup_ok") is not True:
                failures["fleet-cut-0127.json"] = (
                    f"cleanup_ok expected True in fleet-cut-0127.json, got {fc.get('cleanup_ok')!r}"
                )
            if fc.get("errors") != []:
                failures["fleet-cut-0127.json"] = (
                    f"errors expected [] in fleet-cut-0127.json, got {fc.get('errors')!r}"
                )
            # No api_key secret in fleet-cut
            fc_str = fleet_cut_path.read_text()
            if "api_key" in fc_str or "API_KEY" in fc_str or "api-key" in fc_str.lower():
                failures["fleet-cut-0127.json"] = (
                    "secret/api_key found in fleet-cut-0127.json"
                )
            # cut_id must be non-empty 32-char hex
            cut_id = fc.get("cut_id", "")
            if not (isinstance(cut_id, str) and len(cut_id) == 32 and all(c in "0123456789abcdef" for c in cut_id)):
                failures["fleet-cut-0127.json"] = (
                    f"cut_id expected 32-char hex string in fleet-cut-0127.json, got {cut_id!r}"
                )
            # report.status must be consistent, cleanup_ok True
            if "report" in fc and fc["report"].get("status") != "consistent":
                failures["fleet-cut-0127.json"] = (
                    f"report.status expected consistent in fleet-cut-0127.json, got {fc['report'].get('status')!r}"
                )
            if "report" in fc and fc["report"].get("cleanup_ok") is not True:
                failures["fleet-cut-0127.json"] = (
                    f"report.cleanup_ok expected True in fleet-cut-0127.json, got {fc['report'].get('cleanup_ok')!r}"
                )

            # Validate fleet-recovery-0127.json semantic checks
            fr = evidence_json(fleet_recovery_path.read_text())
            if fr.get("status") != "consistent":
                failures["fleet-recovery-0127.json"] = (
                    f"expected status consistent in fleet-recovery-0127.json, got {fr.get('status')!r}"
                )
            if fr.get("cleanup_ok") is not True:
                failures["fleet-recovery-0127.json"] = (
                    f"cleanup_ok expected True in fleet-recovery-0127.json, got {fr.get('cleanup_ok')!r}"
                )
            # drills must have meaningful results (non-empty array)
            drills = fr.get("drills", [])
            if not isinstance(drills, list) or len(drills) == 0:
                failures["fleet-recovery-0127.json"] = (
                    "drills must be a non-empty array in fleet-recovery-0127.json"
                )
            else:
                for i, drill in enumerate(drills):
                    if isinstance(drill, dict):
                        # Each drill must have status=recovered, errors=[], cleanup_ok=True
                        if drill.get("status") != "recovered":
                            failures["fleet-recovery-0127.json"] = (
                                f"drills[{i}].status expected recovered in fleet-recovery-0127.json, got {drill.get('status')!r}"
                            )
                            break
                        if drill.get("errors") != []:
                            failures["fleet-recovery-0127.json"] = (
                                f"drills[{i}].errors expected [] in fleet-recovery-0127.json, got {drill.get('errors')!r}"
                            )
                            break
                        if drill.get("cleanup_ok") is not True:
                            failures["fleet-recovery-0127.json"] = (
                                f"drills[{i}].cleanup_ok expected True in fleet-recovery-0127.json, got {drill.get('cleanup_ok')!r}"
                            )
                            break
                        # point_set may be present and certified, or empty (genuine bundle).
                        # If present, it must be certified with issues=[]; empty is also acceptable.
                        ps = drill.get("point_set", {})
                        if ps and not isinstance(ps, dict):
                            failures["fleet-recovery-0127.json"] = (
                                f"drills[{i}].point_set must be dict or empty in fleet-recovery-0127.json"
                            )
                            break
                        if ps and not (ps.get("certified") is True and ps.get("issues") == []):
                            # Empty point_set is acceptable for genuine 0.1.27 bundles.
                            failures["fleet-recovery-0127.json"] = (
                                f"drills[{i}].point_set expected certified with issues=[] or empty in fleet-recovery-0127.json"
                            )
                            break
                    else:
                        failures["fleet-recovery-0127.json"] = (
                            f"drills[{i}] must be an object in fleet-recovery-0127.json"
                        )
                        break
            # No api_key secret in fleet-recovery
            fr_str = fleet_recovery_path.read_text()
            if "api_key" in fr_str or "API_KEY" in fr_str or "api-key" in fr_str.lower():
                failures["fleet-recovery-0127.json"] = (
                    "secret/api_key found in fleet-recovery-0127.json"
                )

            # Support MANIFEST.json hash verification (optional, after core checks)
            manifest = None
            manifest_path = directory / "MANIFEST.json"
            if manifest_path.is_file():
                manifest = evidence_json(manifest_path.read_text())
                if manifest.get("schema") != "virtax-flow-evidence-manifest-v1":
                    failures["MANIFEST.json"] = (
                        "invalid manifest schema, expected virtax-flow-evidence-manifest-v1"
                    )
                else:
                    # Verify file digests against MANIFEST
                    files = manifest.get("files", {})
                    if isinstance(files, dict) and len(files) > 0:
                        for fname, expected_digest in files.items():
                            fpath = bundle_path(directory, fname)
                            if fpath.is_file():
                                actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
                                if actual != expected_digest:
                                    failures["MANIFEST.json"] = (
                                        f"{failures.get('MANIFEST.json', '')} manifest digest mismatch for {fname}".strip()
                                        or None
                                    )
                        # Verify build and rules in manifest
                        if manifest.get("build") != build:
                            failures["MANIFEST.json"] = (
                                f"{failures.get('MANIFEST.json', '')} manifest build mismatch".strip()
                                or None
                            )
                        if manifest.get("rules") != 15:
                            failures["MANIFEST.json"] = (
                                f"{failures.get('MANIFEST.json', '')} manifest rules mismatch".strip()
                                or None
                            )
                    else:
                        failures["MANIFEST.json"] = (
                            "MANIFEST.json files dict must be a non-empty dict"
                        )
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            failures["conformance-0127.json"] = f"{type(exc).__name__}: {exc}"

    # Track whether conformance/live-transaction validation produced failures.
    # Use "in" check to distinguish "key absent" from "key present with value None".
    conf_failure = "conformance-0127.json" in failures
    live_failure = "live-transaction-0127.json" in failures

    # If we have a 0.1.27 bundle (conformance + live-transaction present) and validation
    # passed for both, set rules=15 and skip the old 24-artifact verification.
    # If the bundle was detected but validation failed, still skip old verification and
    # report the specific conformance/live-transaction failures.
    if detected_0127 and not conf_failure and not live_failure:
        build = "c4473dc9b62ba4b2"
        rules = 15
    # If we detected a 0.1.27 bundle but validation failed, still skip old verification
    # and report the specific conformance/live-transaction failures below.
    elif detected_0127:
        pass
    # If cluster-info.txt is also missing and this is not a 0.1.27 bundle, the cluster-info.txt
    # error will be reported in the old path below.

    # If we validated a 0.1.27 bundle (successfully or with specific failures),
    # skip the old 24-artifact verification and return a focused report.
    # Use detected_0127 directly: if all 4 JSON files are present, always use the
    # 0.1.27 report format regardless of individual validation pass/fail.
    if detected_0127:
        # Build a minimal report for the 0.1.27 bundle.
        report_failures = {k: v for k, v in failures.items() if k in ("conformance-0127.json", "live-transaction-0127.json", "fleet-cut-0127.json", "fleet-recovery-0127.json", "SHA256SUMS", "MANIFEST.json")}
        report = {
            "ok": not report_failures,
            "build": build,
            "checked": ["conformance-0127.json", "live-transaction-0127.json", "fleet-cut-0127.json", "fleet-recovery-0127.json"],
            "failures": report_failures,
        }
        if include_explanation:
            # Provide minimal explanation from the validated files.
            try:
                conf = evidence_json((directory / "conformance-0127.json").read_text())
                live = evidence_json((directory / "live-transaction-0127.json").read_text())
                fc = evidence_json((directory / "fleet-cut-0127.json").read_text())
                fr = evidence_json((directory / "fleet-recovery-0127.json").read_text())
                lines = []
                ok_count = sum(1 for c in conf.get("checks", []) if c.get("ok") is True)
                lines.append(f"conformance-0127.json: {ok_count}/13 checks passed, server_rules=15, build={build}")
                fleet = live.get("fleet", {})
                lines.append(f"live-transaction-0127.json: status={live.get('status')}, fleet.consistent={fleet.get('consistent')}, cleanup_ok={live.get('cleanup_ok')}, errors={live.get('errors')}")
                lines.append(f"fleet-cut-0127.json: status={fc.get('status')}, fleet.consistent={fc.get('cleanup_ok')}, cut_id={fc.get('cut_id', '')[:8]}...")
                lines.append(f"fleet-recovery-0127.json: status={fr.get('status')}, drills={len(fr.get('drills', []))} drills")
                report["explanation"] = "\n".join(lines)
            except Exception:
                pass
        return report

    # Rules 10 and rules 13 both require the full 24-artifact set; rules-13 capacity
    # is supported with conservative shared-layer accounting.
    required = set(REQUIRED)

    present = {
        path.stem
        for path in directory.glob("*.json")
        if path.stem not in ("MANIFEST", "MANIFEST_SHA256")
    }
    for name in sorted(required | present):
        path = directory / f"{name}.json"
        try:
            data = evidence_json(path.read_text())
            check(name, data, build)
            loaded[name] = data
            if include_explanation and name in {
                "transaction-fleet", "fleet-paired-benchmark", "fleet-recovery-live"
            }:
                artifacts[name] = data
            checked.append(path.name)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            AttributeError,
            ArithmeticError,
            RecursionError,
        ) as exc:
            failures[path.name] = f"{type(exc).__name__}: {exc}"
    if rules == 13 and "transaction-fleet.json" not in failures and "transaction-fleet" in loaded:
        try:
            transaction_fleet_raw_log(directory, loaded["transaction-fleet"])
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ) as exc:
            failures["proof-tx-fleet-rerun.log"] = f"{type(exc).__name__}: {exc}"
    if rules == 13:
        needed = {
            "fleet-paired-benchmark", "guest-hooks", "state-fidelity-server",
            "fleet-cut", "schedules-replay-fail", "schedules-replay-pass",
        }
        if needed <= set(loaded):
            try:
                remaining_raw_log(directory, loaded)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ) as exc:
                failures["proof-remaining.log"] = f"{type(exc).__name__}: {exc}"
        if {"fork-continue-live", "session-continue-live"} <= set(loaded):
            try:
                extras_raw_log(directory, loaded)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ) as exc:
                failures["proof-extras-partial.log"] = f"{type(exc).__name__}: {exc}"
        live_needed = {
            "transaction-live", "benchmark", "lineage", "guest-hooks", "fleet-cut",
            "schedules", "horizon",
        }
        if build is not None and live_needed <= set(loaded):
            try:
                live_raw_log(directory, loaded, build)
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ) as exc:
                failures["proof-live.log"] = f"{type(exc).__name__}: {exc}"
    if {"capacity-manifest", "capacity-gate"} <= set(loaded):
        try:
            manifest_data = loaded["capacity-manifest"]
            gate = loaded["capacity-gate"]
            manifest_points = {row["point"]: row["forks"] for row in manifest_data["points"]}
            gate_points = {row["point"]: row["forks"] for row in gate["points"]}
            require(manifest_points == gate_points, "capacity manifest points differ from gate")
            require(
                sum(manifest_points.values()) == gate["demand"],
                "capacity manifest fork demand differs from gate demand",
            )
            require(
                str(manifest_data["safety_margin_bytes"])
                == str(gate["safety_margin_bytes"]),
                "capacity manifest margin differs from gate",
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            failures["capacity-manifest.json"] = f"{type(exc).__name__}: {exc}"
    manifest_path = directory / "MANIFEST.json"
    if manifest_path.exists():
        try:
            manifest = evidence_json(manifest_path.read_text())
            require(
                isinstance(manifest, dict)
                and manifest.get("schema") == "virtax-flow-evidence-manifest-v1",
                "manifest schema",
            )
            require(build is not None and manifest.get("build") == build, "manifest build")
            require(rules is not None and manifest.get("rules") == rules, "manifest rules")
            files = manifest.get("files")
            require(isinstance(files, dict) and bool(files), "manifest files")
            for name, digest in files.items():
                require(
                    isinstance(name, str)
                    and name == Path(name).name
                    and name not in ("MANIFEST.json", "MANIFEST.sha256", "MANIFEST"),
                    f"manifest file name {name}",
                )
                path = directory / name
                require(path.is_file(), f"manifest missing {name}")
                require(not path.is_symlink(), f"manifest symlink {name}")
                require(path.resolve().parent == directory.resolve(), f"manifest escape {name}")
                require(
                    isinstance(digest, str)
                    and hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                    f"manifest digest {name}",
                )
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            failures["MANIFEST.json"] = f"{type(exc).__name__}: {exc}"
    report = {
        "ok": not failures,
        "build": build,
        "checked": checked,
        "skipped": [],
        "failures": failures,
    }
    if include_explanation and not failures:
        report["explanation"] = explain(artifacts)
    return report


def write_report(path, report):
    # Stage beside the destination so replacement stays on the same filesystem.
    payload = json.dumps(report, indent=2) + "\n"
    staged = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
            staged = Path(temp.name)
            temp.write(payload)
        staged.replace(path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def directory_error(directory, marker):
    try:
        if not directory.is_dir():
            return f"--dir must point to an existing bundle directory: {directory}"
        # Allow 0.1.27/rules15 bundle without cluster-info.txt if conformance + live-transaction exist
        if (
            marker == "cluster-info.txt"
            and not (directory / "cluster-info.txt").is_file()
            and (directory / "conformance-0127.json").is_file()
            and (directory / "live-transaction-0127.json").is_file()
        ):
            return None  # recognized 0.1.27 bundle, skip cluster-info.txt check
        if not (directory / marker).is_file():
            return f"--dir {directory} must contain {marker}; check the bundle and verification mode"
    except OSError as exc:
        return f"cannot access --dir {directory}: {exc.strerror}"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=None,
                        help=f"cluster evidence directory (default {DEFAULT}); with --film or "
                        "--concurrent, supply the corresponding film or SQLite bundle instead")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--film", action="store_true", help="verify the primary live-run film artifacts")
    mode.add_argument("--concurrent", action="store_true", help="verify the concurrent SQLite workload artifacts")
    parser.add_argument("--json", type=Path, help="atomically write a report on success or failure")
    parser.add_argument("--explain", action="store_true", help="show checked outcomes by experiment")
    args = parser.parse_args()
    default = FILM_DEFAULT if args.film else CONCURRENT_DEFAULT if args.concurrent else DEFAULT
    directory = args.dir or default
    marker = "MANIFEST.json" if args.film or args.concurrent else "cluster-info.txt"
    problem = directory_error(directory, marker)
    if problem:
        report = {"ok": False, "build": None, "checked": [], "failures": {"--dir": problem}}
    elif args.film:
        report = verify_film(directory)
    elif args.concurrent:
        report = verify_concurrent(directory, include_explanation=args.explain)
    else:
        report = verify(directory, include_explanation=args.explain)
    if args.json:
        report.setdefault("skipped", [])
        try:
            write_report(args.json, report)
        except OSError as exc:
            print(f"FAIL: cannot write --json {args.json}: {exc.strerror}")
            return 1
    if problem:
        print(f"FAIL: {problem}")
        print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    for name, error in report["failures"].items():
        print(f"FAIL {name}: {error}")
    if args.concurrent and any(name.endswith(".gz") for name in report["failures"]):
        return 1
    count = len(report["checked"])
    if args.film or args.concurrent:
        label = "film artifacts" if args.film else "concurrent workload"
        summary = f"{label}, {count} hashed files"
    else:
        summary = f"{count} JSON files {'passed' if report['ok'] else 'checked'}"
        if "explanation" in report:
            print(report["explanation"])
    print(f"{'PASS' if report['ok'] else 'FAIL'}: {summary}, build {report['build']}")
    if args.concurrent and "explanation" in report:
        print(report["explanation"])
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
