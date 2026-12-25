"""Find a dead worker behind a listening port on the fake control plane."""

from __future__ import annotations

from contextlib import ExitStack
from typing import Any

import virtax_flow
from virtax_flow.bisect import Probe
from virtax_flow.state import StateSnapshot, bisect_state, inspect_state
from virtax_flow.testing import Control, StatefulGuest


def describe(snap: StateSnapshot) -> str:
    worker = "running" if "worker" in snap.process_names else "absent"
    port = "LISTEN" if 8080 in snap.listening_ports else "closed"
    return f"worker={worker} tcp:8080={port}"


def run(client: virtax_flow.Client, guest: StatefulGuest) -> dict[str, Any]:
    def remove(machine: str) -> None:
        client.machine.stop(machine)
        client.machine.until(machine, "stopped", timeout=5)
        client.machine.remove(machine, disks="all")

    with ExitStack() as cleanup:
        boot = client.image.oci("docker.io/library/busybox:1.37")
        base = client.machine.create(boot.id, wait=True)
        cleanup.callback(remove, base.id)
        base_files = guest.files[base.id].copy()
        print(f"fake-plane: base files={sorted(base_files)}")
        client.machine.exec(base.id, ["spawn", "worker"])
        client.machine.exec(base.id, ["listen", "8080"])
        assert guest.files[base.id] == base_files == {}

        # fork captures a point. Boot a second copy of that same disk without the point.
        points: list[virtax_flow.Point] = []
        fork = client.machine.fork(base.id, keep_point=True, point_out=points)
        point, = points
        cleanup.callback(client.point.remove, point.id)
        cleanup.callback(remove, fork.id)
        disk = client.disk.copy(point.disks["boot"])
        client.disk.ready(disk.id, strict=True)
        reboot = client.machine.create(disk.id, wait=True)
        cleanup.callback(remove, reboot.id)

        # The exec transport writes its observer, so take inventories before inspection.
        warm_files = guest.files[fork.id].copy()
        cold_files = guest.files[reboot.id].copy()
        assert warm_files == cold_files == base_files
        cold = inspect_state(client, reboot.id)
        warm = inspect_state(client, fork.id)
        print(f"disk-only: {describe(cold)} files={sorted(cold_files)}")
        print(f"warm fork: {describe(warm)} files={sorted(warm_files)}")
        assert "worker" not in cold.process_names and 8080 not in cold.listening_ports
        assert "worker" in warm.process_names and 8080 in warm.listening_ports

        # Keep the inspected snapshots before bisect removes each probe machine.
        snapshots: dict[int, StateSnapshot] = {}
        pending: list[StateSnapshot] = []

        def healthy(snap: StateSnapshot) -> bool:
            pending.append(snap)
            return "worker" in snap.process_names and 8080 in snap.listening_ports

        def record(probe: Probe) -> None:
            if pending:
                # Confirmation repeats step 3; retain the original checkpoint probe.
                snapshots.setdefault(probe.at, pending.pop())

        result = bisect_state(
            client,
            from_=base.id,
            steps=[
                ["migrate", "1", "ok"],
                ["migrate", "2", "ok"],
                ["kill", "worker"],
                ["migrate", "4", "ok"],
            ],
            predicate=healthy,
            paths=["/etc/app.conf", "/etc/migrate/step-1", "/etc/migrate/step-2"],
            on_probe=record,
        )
        assert result.first_bad == 3 and result.confirmed, result.format()
        before, after = snapshots[2], snapshots[3]
        assert before.files == after.files and "MISSING" not in before.files.values()
        assert "worker" in before.process_names and "worker" not in after.process_names
        assert 8080 in before.listening_ports and 8080 in after.listening_ports
        print(f"step 2: {describe(before)}")
        print(f"step 3: {describe(after)} (all {len(after.files)} file hashes unchanged)")
        print(f"first_bad={result.first_bad} culprit={' '.join(result.culprit)} (confirmed)")
        return {
            "base_files": base_files, "warm_files": warm_files, "cold_files": cold_files,
            "warm": warm, "cold": cold, "before": before, "after": after, "result": result,
        }


def main() -> dict[str, Any]:
    guest = StatefulGuest()
    with (
        Control(exec_handler=guest.handler) as cluster,
        virtax_flow.connect(cluster.endpoint, api_key="demo") as client,
    ):
        guest.bind(cluster)
        return run(client, guest)


if __name__ == "__main__":
    main()
