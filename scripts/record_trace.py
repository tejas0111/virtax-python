#!/usr/bin/env python3
"""Record a real workflow run as a JSON trace for the interactive replay.

    python scripts/record_trace.py             # write site/assets/trace.json
    python scripts/record_trace.py --verify    # re-run and check the recording

Every event, id, diff and probe in the trace comes from an actual run of this
SDK against `virtax_flow.testing.control()` (a real gRPC socket, in-memory fake
control plane, stateful guest). No timings or results are invented: the
recording is labeled as a fake-plane run, not a real-cluster measurement.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import virtax_flow  # noqa: E402
from virtax_flow.testing import Control, StatefulGuest  # noqa: E402
from virtax_flow.testing.scenarios import migration_scenario  # noqa: E402

TARGET = ROOT / "site" / "assets" / "trace.json"


class Shortener:
    """Stable short display ids for the replay (prefix + 8 hex chars)."""

    def __init__(self) -> None:
        self.mapping: dict[str, str] = {}

    def short(self, value: Any) -> Any:
        if isinstance(value, str):
            if "_" in value and len(value) >= 14:
                if value not in self.mapping:
                    prefix, rest = value.split("_", 1)
                    self.mapping[value] = f"{prefix}_{rest[:8]}"
                return self.mapping[value]
            return value
        if isinstance(value, dict):
            return {key: self.short(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.short(item) for item in value]
        return value


def message_fields(message) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field, value in message.ListFields():
        if field.message_type is not None and field.is_map:
            out[field.name] = dict(value)
        elif field.message_type is not None and not field.is_repeated:
            out[field.name] = message_fields(value)
        elif field.message_type is not None:
            out[field.name] = [message_fields(item) for item in value]
        elif field.is_repeated:
            out[field.name] = list(value)
        else:
            out[field.name] = value
    return out


def events_since(cluster: Control, cursor: int, short: Shortener) -> tuple[int, list[dict[str, Any]]]:
    events = cluster._events[cursor:]
    packed: list[dict[str, Any]] = []
    for event in events:
        kind = event.WhichOneof("what")
        if kind is None:
            continue
        packed.append(
            {"kind": kind, "data": short.short(message_fields(getattr(event, kind)))}
        )
    return len(cluster._events), packed


def record() -> dict[str, Any]:
    short = Shortener()
    steps: list[dict[str, Any]] = []
    guest = StatefulGuest()
    scenario = migration_scenario(8, 6)
    cursor = 0

    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        with virtax_flow.connect(cluster.endpoint, api_key="test") as client:
            def capture_step(
                key: str,
                title: str,
                narration: str,
                code: str,
                action,
                *,
                call: str | None = None,
            ) -> None:
                nonlocal cursor
                buffer = io.StringIO()
                with redirect_stdout(buffer):
                    extra = action() or {}
                cursor, events = events_since(cluster, cursor, short)
                steps.append(
                    {
                        "id": key,
                        "title": title,
                        "narration": narration,
                        "code": code,
                        "output": buffer.getvalue().strip().splitlines(),
                        "call": call,
                        "events": events,
                        "detail": short.short(extra),
                    }
                )

            boot = client.image.oci("docker.io/library/busybox:1.37")

            def setup():
                machine = client.machine.create(boot.id, name="golden", wait=True)
                client.machine.exec(machine.id, ["set", "/etc/app.conf", "checkout v1"])
                print(f"boot disk   {boot.id}")
                print(f"machine     {machine.id}  {machine.name}  {machine.phase}")
                print("exec        set /etc/app.conf 'checkout v1'")
                return {"machine": machine.id, "boot": boot.id}

            state = {}
            capture_step(
                "01-boot",
                "A running machine",
                "Start one running machine with the state your workflow depends on.",
                "machine = client.machine.create(boot.id, name='golden', wait=True)\n"
                "client.machine.exec(machine.id, ['set', '/etc/app.conf', 'checkout v1'])",
                lambda: state.update(setup()) or state,
                call="Machine.Create → Cluster/Events → Inside/Exec",
            )
            machine_id = state["machine"]

            def explore_step():
                plans = {
                    # `a` is the sole success so the winner is deterministic
                    # even under heavy CPU load (thread timing cannot flip it).
                    "a": ["migrate", "1", "ok"],
                    "b": ["fail"],
                    "c": ["migrate", "1", "skip"],
                }
                with virtax_flow.explore(client, machine_id, plans) as run:
                    for outcome in run.outcomes:
                        print(
                            f"{outcome.plan:>8}  {'OK  ' if outcome.ok else 'FAIL'}  "
                            f"{outcome.branch.id}  "
                            f"{outcome.text.strip().splitlines()[-1] if outcome.text.strip() else ''}"
                        )
                    winner = run.best()
                    print(f"winner    {winner.plan}  ({winner.branch.id})")
                    return {
                        "plans": list(plans),
                        "outcomes": [
                            {"plan": o.plan, "ok": o.ok, "branch": o.branch.id}
                            for o in run.outcomes
                        ],
                        "winner": winner.plan,
                        "winner_branch": winner.branch.id,
                        "branches": [b.id for b in run.branches],
                    }

            captured = {}
            capture_step(
                "02-explore",
                "Fork one machine, try three futures",
                "Capture one memory point, fork three branches, keep the winner.",
                "with virtax_flow.explore(client, machine.id, plans) as run:\n"
                "    winner = run.best()",
                lambda: captured.update(explore_step()) or captured,
                call="Machine/Capture → Disk/Copy → Machine/Create \u00d73",
            )

            def compare_step():
                _ok_branch = next(
                    o["branch"] for o in captured["outcomes"] if o["plan"] == "a"
                )
                _bad_branch = next(
                    o["branch"] for o in captured["outcomes"] if o["plan"] == "b"
                )
                # explore cleaned the branches up; make two comparable forks.
                with client.machine.branches(machine_id, count=2) as (left, right):
                    client.machine.exec(left.id, ["migrate", "1", "ok"])
                    client.machine.exec(right.id, ["migrate", "1", "bad"])
                    seen = virtax_flow.compare(client, left.id, right.id)
                    print(f"left      {left.id}  migration 1 ok")
                    print(f"right     {right.id}  migration 1 bad")
                    for path in seen.changed:
                        print(f"changed   {path}")
                    print(f"same      {seen.same} files identical")
                    return {
                        "left": left.id,
                        "right": right.id,
                        "changed": list(seen.changed),
                        "same": seen.same,
                    }

            capture_step(
                "03-compare",
                "Diff the resulting states",
                "Compare two branches' file trees through the API, no SSH.",
                "seen = virtax_flow.compare(client, left.id, right.id)\n"
                "assert seen.changed == ('/etc/app.conf', '/etc/migrate/step-1')",
                compare_step,
                call="Fs/List → Fs/Read",
            )

            def bisect_step():
                result = virtax_flow.bisect(
                    client,
                    scenario["steps"],
                    scenario["check"],
                    from_=machine_id,
                    name="migration",
                )
                print(result.format())
                return {
                    "first_bad": result.first_bad,
                    "culprit": list(result.culprit) if result.culprit else None,
                    "steps": result.steps,
                    "checks_run": result.checks_run,
                    "naive_replay_steps": result.naive_replay_steps,
                    "probe_order": list(result.probe_order),
                    "probes": [p.as_dict() for p in result.probes],
                    "checkpoints": [p.id for p in result.checkpoints],
                }

            capture_step(
                "04-bisect",
                "Find the broken step in log₂(N) checks",
                "Execute each step once, save a memory point, binary-search the checkpoints.",
                "result = virtax_flow.bisect(client, steps, ['health'], from_=machine.id)\n"
                "assert result.first_bad == 6",
                bisect_step,
                call="Machine/Capture \u00d79 → Machine/Create from point → Inside/Exec",
            )

            def canary_step():
                network = client.network.create(name="web")
                source = client.machine.create(
                    boot.id,
                    name="prod",
                    devices=[client.machine.device.net("eth0", network.id)],
                    wait=True,
                )
                client.machine.exec(source.id, ["set", "/etc/app.conf", "v1"])
                fork = client.machine.fork(source.id, name="canary")
                port = client.port.allocate(
                    "public", "tcp", to=(source.id, "eth0", 8080)
                )
                print(f"network   {network.id}  {network.name}")
                print(f"prod      {source.id}  /etc/app.conf=v1")
                print(f"fork      {fork.id}  {fork.name}")
                print(f"port      {port.inside}:{port.port} -> prod:eth0:8080")
                client.port.point(port.id, to=(fork.id, "eth0", 8080))
                print(f"canary    {port.inside}:{port.port} -> {fork.name}:eth0:8080")
                client.port.point(port.id, to=(source.id, "eth0", 8080))
                print(f"rollback  {port.inside}:{port.port} -> prod:eth0:8080")
                return {
                    "port": port.id,
                    "address": f"{port.inside}:{port.port}",
                    "prod": source.id,
                    "canary": fork.id,
                }

            capture_step(
                "05-canary",
                "Promote a fork, or roll back",
                "Route a public port to the winning fork and flip it back on a failed probe.",
                "port.point(port.id, to=(fork.id, 'eth0', 8080))\n"
                "# probe fails\n"
                "port.point(port.id, to=(prod.id, 'eth0', 8080))",
                canary_step,
                call="Machine/Fork → Port/Allocate → Port/Point",
            )

            def warm_step():
                with client.machine.branches(machine_id, count=3, name="test") as forks:
                    for one in forks:
                        print(f"sandbox   {one.id}  {one.name}  warm fork of golden")
                    print("teardown  stop + remove all three branches and their disks")
                    return {"sandboxes": [one.id for one in forks]}

            capture_step(
                "06-warm",
                "A warm fork for every test",
                "One golden machine per session, a fresh fork per test, removed afterwards.",
                "with client.machine.branches(golden.id, count=3) as forks:\n"
                "    ...",
                warm_step,
                call="Machine/Capture → Disk/Copy → Machine/Create \u00d73 → cleanup",
            )

    return {
        "version": 1,
        "generated_by": "scripts/record_trace.py",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "oracle": "virtax_flow.testing.control() with StatefulGuest over a real gRPC socket",
        "disclaimer": (
            "Recorded against the in-memory fake control plane, not a real virtax "
            "cluster. Event names, protobuf messages, ids and workflow logic are "
            "real; timings are not KVM measurements."
        ),
        "counts": {
            "steps": len(steps),
            "events": sum(len(step["events"]) for step in steps),
        },
        "steps": steps,
    }


def summary(trace: dict[str, Any]) -> dict[str, Any]:
    bisect = next(step for step in trace["steps"] if step["id"] == "04-bisect")["detail"]
    explore = next(step for step in trace["steps"] if step["id"] == "02-explore")["detail"]
    compare = next(step for step in trace["steps"] if step["id"] == "03-compare")["detail"]
    return {
        "step_ids": [step["id"] for step in trace["steps"]],
        "event_kinds": [event["kind"] for step in trace["steps"] for event in step["events"]],
        "explore_ok": [outcome["ok"] for outcome in explore["outcomes"]],
        "explore_winner": explore["winner"],
        "compare_changed": compare["changed"],
        "bisect_first_bad": bisect["first_bad"],
        "bisect_probe_order": bisect["probe_order"],
        "bisect_checks_run": bisect["checks_run"],
    }


def normalized_events(trace: dict[str, Any]) -> list[dict[str, Any]]:
    """Full event stream with random ids replaced by first-seen order tokens.

    This lets `--verify` check every event's kind and payload for exact
    reproducibility, not just an aggregate summary.
    """
    ids: dict[str, str] = {}
    out: list[dict[str, Any]] = []

    def norm(value: Any) -> Any:
        if isinstance(value, str) and re.fullmatch(
            r"(mch|dsk|pnt|net|prt|sto|hst|gwy|rng|zon)_[0-9a-f]{8}", value
        ):
            if value not in ids:
                ids[value] = f"<{value.split('_')[0]}:{len(ids)}>"
            return ids[value]
        if isinstance(value, dict):
            return {key: norm(item) for key, item in value.items()}
        if isinstance(value, list):
            return [norm(item) for item in value]
        return value

    for step in trace["steps"]:
        for event in step["events"]:
            out.append({"step": step["id"], "kind": event["kind"], "data": norm(event["data"])})
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="re-record and check invariants")
    args = parser.parse_args()
    fresh = record()
    if args.verify:
        if not TARGET.exists():
            print(f"FAIL  recording missing: {TARGET}")
            return 1
        saved = json.loads(TARGET.read_text(encoding="utf-8"))
        left, right = summary(saved), summary(fresh)
        if left != right:
            print("FAIL  the recording does not match a fresh run")
            for key in left:
                if left[key] != right[key]:
                    print(f"  {key}: saved={left[key]}  fresh={right[key]}")
            return 1
        saved_events, fresh_events = normalized_events(saved), normalized_events(fresh)
        if saved_events != fresh_events:
            print(f"FAIL  normalized event streams differ ({len(saved_events)} vs {len(fresh_events)} events)")
            for index, (one, two) in enumerate(zip(saved_events, fresh_events, strict=False)):
                if one != two:
                    print(f"  first difference at event {index}: saved={one} fresh={two}")
                    break
            return 1
        print(f"VERIFIED {TARGET}  ({len(fresh['steps'])} steps, {fresh['counts']['events']} exact events)")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(fresh, indent=2) + "\n", encoding="utf-8")
    print(f"RECORDED {TARGET}  ({len(fresh['steps'])} steps, {fresh['counts']['events']} events)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
