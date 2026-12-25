#!/usr/bin/env python3
"""Differential conformance: our SDK and the official virtax SDK, same target.

    python scripts/differential.py                      # fake control plane
    python scripts/differential.py --api "$VIRTAX_API"   # live cluster (read-only)

In fake mode, this starts our fake control plane and runs the same semantic
scenario twice in isolated Python processes (once with this checkout's
`virtax_flow`, once with the official `virtax` wheel). In `--api` mode, both
SDKs talk directly to the same live cluster and read-only invariant facts are
compared; that mode produces `differential.json` in `live.yml` and is not
circular with respect to the fake.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OFFICIAL_VERSION = "0.1.19"

# Each SDK has its own ergonomics; this script normalises both to the same
# observation keys. Both run against the exact same fake control plane.
OUR_SCENARIO = """
import json, virtax_flow
with virtax_flow.connect(API, api_key="test") as client:
    baseline = len(list(client.cluster.events(after=0, follow=False)))
    net = client.network.create(name="diff-net")
    boot = client.image.oci("docker.io/library/busybox:1.37").id
    machine = client.machine.create(
        boot, args=["sleep", "300"], name="diff",
        devices=[client.machine.device.net("eth0", net.id)], wait=True,
    )
    out = {}
    out["build"] = client.cluster.version().build
    out["rules"] = client.cluster.version().rules
    out["nodes"] = len(client.cluster.nodes().members)
    out["hostname"] = client.machine.exec(machine.id, ["hostname"]).text.strip()
    out["exec_exit"] = client.machine.exec(machine.id, ["sh", "-c", "exit 7"]).code
    out["phase_running"] = client.machine.get(machine.id).phase
    client.machine.fs.write(machine.id, "/etc/hi", "hello\\n")
    out["file"] = client.machine.fs.read_text(machine.id, "/etc/hi")
    point = client.machine.capture(machine.id, name="diff", wait=True)
    out["point_ready"] = point.ready
    out["has_boot"] = "boot" in point.disks
    out["point_of"] = point.of == machine.id
    labelled = client.machine.capture(machine.id, name="labelled", labels={"k": "v"}, wait=True)
    out["point_labels"] = labelled.labels.get("k")
    client.point.remove(labelled.id)
    copy = client.image.point(point.id)
    fork = client.machine.create(
        point=point.id, point_disk=copy.id, name="diff-fork", wait=True
    )
    out["fork_phase"] = fork.phase
    out["fork_file"] = client.machine.fs.read_text(fork.id, "/etc/hi")
    out["until"] = client.machine.until(machine.id, "running").phase
    out["events"] = len(list(client.cluster.events(after=0, follow=False))) - baseline
    try:
        client.machine.get("mch_0000000000000000000")
    except virtax_flow.VirtaxError as error:
        out["missing_code"] = "NoSuchMachine" if error.code == "no-such-machine" else error.code
        out["missing_field"] = error.failure.fields.get("machine")
    out["leader"] = client.cluster.nodes().leader
    extra_net = client.network.create(name="diff-extra")
    out["network_get"] = client.network.get(extra_net.id).name
    client.network.remove(extra_net.id)
    extra_disk = client.disk.create(1024**3, name="diff-disk")
    out["disk_grow"] = client.disk.grow(extra_disk.id, 2 * 1024**3).size
    client.disk.remove(extra_disk.id)
    extra_port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    out["port_to"] = extra_port.to == machine.id
    out["port_inside"] = client.port.point(
        extra_port.id, to=(machine.id, "eth0", 8081)
    ).inside
    extra_disk = client.disk.create(1024**3, name="diff-disk")
    out["disk_ready"] = extra_disk.ready
    client.disk.remove(extra_disk.id)
    client.machine.hibernate(machine.id)
    out["hibernated"] = client.machine.until(machine.id, "hibernated").phase
    client.machine.wake(machine.id)
    out["woke"] = client.machine.until(machine.id, "running").phase
    client.port.release(extra_port.id)
    store = client.secret.create_store(name="diff-store", secrets={"K": "v"})
    out["secret_name"] = client.secret.get(store.id, "K").name
    client.secret.remove_store(store.id)
    try:
        client.disk.get("dsk_0000000000000000000")
    except virtax_flow.VirtaxError as error:
        out["missing_disk"] = "NoSuchDisk" if error.code == "no-such-disk" else error.code
    client.machine.stop(fork.id)
    client.machine.remove(fork.id, disks="all")
    client.point.remove(point.id)
    client.machine.stop(machine.id)
    client.machine.remove(machine.id, disks="all")
    print(json.dumps(out))
"""

OFFICIAL_SCENARIO = """
import json, virtax
from virtax._dial import dialing
dialing.port = PORT
with virtax.Client(API, proof="test") as client:
    baseline = len(list(client.cluster.events(after=0, follow=False)))
    net = client.network.create(name="diff-net")
    boot = client.image.oci("docker.io/library/busybox:1.37").disk
    arr = client.machine.create(
        virtax.FromOci(disk=boot), args=["sleep", "300"], name="diff",
        devices=[virtax.NetDevice(name="eth0", network=net.id)], wait=True,
    )
    mid = arr.machine.id
    out = {}
    out["build"] = client.cluster.version().build
    out["rules"] = client.cluster.version().rules
    out["nodes"] = len(client.cluster.nodes().members)
    with client.inside.exec(mid, ["hostname"]) as cmd:
        cmd.end()
        out["hostname"] = b"".join(
            part.bytes for part in cmd if isinstance(part, virtax.Output)
        ).decode().strip()
    with client.inside.exec(mid, ["sh", "-c", "exit 7"]) as cmd:
        cmd.end()
        out["exec_exit"] = next(
            (part.code for part in cmd if isinstance(part, virtax.Exited)), None
        )
    out["phase_running"] = str(client.machine.get(mid).phase)
    client.fs.write(mid, "/etc/hi", b"hello\\n")
    out["file"] = b"".join(
        part.bytes for part in client.fs.read(mid, "/etc/hi")
        if isinstance(part, virtax.Chunk)
    ).decode()
    p = client.machine.capture(mid)
    point = client.point.ready(p)
    out["point_ready"] = point.ready
    out["has_boot"] = any(one.name == "boot" for one in point.disks)
    out["point_of"] = str(point.of) == mid
    labelled = client.machine.capture(mid, name="labelled", labels={"k": "v"}, wait=True)
    out["point_labels"] = labelled.labels.get("k")
    client.point.remove(labelled)
    copy = client.image.point(point)
    arr2 = client.machine.create(copy, name="diff-fork", wait=True)
    fid = arr2.machine.id
    out["fork_phase"] = client.machine.get(fid).phase
    out["fork_file"] = b"".join(
        part.bytes for part in client.fs.read(fid, "/etc/hi")
        if isinstance(part, virtax.Chunk)
    ).decode()
    out["until"] = client.machine.until(mid, "running").phase
    out["events"] = len(list(client.cluster.events(after=0, follow=False))) - baseline
    try:
        client.machine.get("mch_0000000000000000000")
    except virtax.VirtaxError as error:
        out["missing_code"] = type(error.failure).__name__
        out["missing_field"] = error.failure.machine
    out["leader"] = client.cluster.nodes().leader
    extra_net = client.network.create(name="diff-extra")
    out["network_get"] = client.network.get(extra_net.id).name
    client.network.remove(extra_net.id)
    extra_disk = client.disk.create(1024**3, name="diff-disk", wait=True)
    out["disk_grow"] = client.disk.grow(extra_disk.id, 2 * 1024**3).size
    client.disk.remove(extra_disk.id)
    target = virtax.Target(machine=mid, net="eth0", port=8080)
    extra_port = client.port.allocate("public", "tcp", to=target)
    moved = client.port.point(
        extra_port.id, to=virtax.Target(machine=mid, net="eth0", port=8081)
    )
    out["port_to"] = extra_port.to.machine == mid
    out["port_inside"] = moved.to.port
    extra_disk = cli_disk = client.disk.create(1024**3, name="diff-disk", wait=True)
    out["disk_ready"] = extra_disk.ready
    client.disk.remove(extra_disk.id)
    client.machine.hibernate(mid)
    out["hibernated"] = str(client.machine.until(mid, "hibernated").phase)
    client.machine.wake(mid)
    out["woke"] = str(client.machine.until(mid, "running").phase)
    client.port.release(extra_port.id)
    store = client.secret.create_store(name="diff-store", secrets={"K": b"v"})
    out["secret_name"] = client.secret.get(virtax.SecretRef(store=store.id, name="K")).name
    client.secret.remove_store(store.id)
    try:
        client.disk.get("dsk_0000000000000000000")
    except virtax.VirtaxError as error:
        out["missing_disk"] = type(error.failure).__name__
    client.machine.stop(fid)
    client.machine.remove(fid, disks="all")
    client.point.remove(point)
    client.machine.stop(mid)
    client.machine.remove(mid, disks="all")
    print(json.dumps(out))
"""


def official_package(dest: Path, version: str) -> Path:
    target = dest / "pkg"
    if (target / "virtax" / "__init__.py").exists():
        return target
    wheel = dest / f"virtax-{version}-py3-none-any.whl"
    if not wheel.exists():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "download",
                "--no-deps",
                "-d",
                str(dest),
                f"virtax=={version}",
            ],
            check=True,
            capture_output=True,
        )
        wheel = next(dest.glob(f"virtax-{version}-*.whl"))
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(target)
    return target


def run_scenario(code: str, pythonpath: str, endpoint: str, port: int) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = pythonpath
    env["VIRTAX_API"] = endpoint
    env["VIRTAX_API_KEY"] = "test"
    text = code.replace("API", repr(endpoint)).replace("PORT", str(port))
    result = subprocess.run(
        [sys.executable, "-u", "-c", text],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"scenario failed:\n{result.stdout}\n{result.stderr}")
    return json.loads(result.stdout.strip().splitlines()[-1])


def cluster_differential(
    api: str, api_key: str, *, official_api: str | None = None
) -> dict[str, Any]:
    """Compare both SDKs on the same live cluster, using read-only observations.

    No private dialer internals are patched: both `virtax_flow` and the official
    `virtax` client talk to `api` directly. Only invariant, read-only facts are
    compared (node count, build, configured ranges, event kinds) so concurrent
    reads by the two clients do not create false differences.
    """
    import re

    import virtax

    import virtax_flow

    def snake(name: str) -> str:
        return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower().removesuffix("_event")

    def phase(value: Any) -> str:
        return snake(getattr(value, "name", str(value))).removeprefix("phase_")

    def ids(items: Any) -> list[str]:
        return sorted(str(item.id) for item in items)

    with virtax_flow.connect(api, api_key=api_key) as ours, virtax.Client(
        official_api or api, proof=api_key
    ) as official:
        ours_events = sorted({
            event.WhichOneof("what")
            for event in ours.cluster.events(after=0, follow=False)
        } - {None})
        theirs_events = sorted({
            snake(type(event).__name__)
            for event in official.cluster.events(after=0, follow=False)
        })
        a_totals, b_totals = ours.cluster.totals(), official.cluster.totals()
        a_pool, b_pool = ours.cluster.pool(), official.cluster.pool()
        a_machines, b_machines = list(ours.machine.list()), list(official.machine.list())
        a_disks, b_disks = list(ours.disk.list()), list(official.disk.list())
        a_points, b_points = list(ours.point.list()), list(official.point.list())
        observations = {
            "build": (ours.cluster.version().build, official.cluster.version().build),
            "rules": (ours.cluster.version().rules, official.cluster.version().rules),
            "nodes": (len(ours.cluster.nodes().members), len(official.cluster.nodes().members)),
            "ranges": (
                sorted(item.name for item in ours.range.list()),
                sorted(item.name for item in official.range.list()),
            ),
            "networks": (ids(ours.network.list()), ids(official.network.list())),
            "machines": (ids(a_machines), ids(b_machines)),
            "machine_phases": (
                [(str(m.id), phase(m.phase)) for m in sorted(a_machines, key=lambda x: str(x.id))],
                [(str(m.id), phase(m.phase)) for m in sorted(b_machines, key=lambda x: str(x.id))],
            ),
            "disks": (ids(a_disks), ids(b_disks)),
            "disk_sizes": (
                [(str(d.id), int(d.size), bool(d.frozen)) for d in sorted(a_disks, key=lambda x: str(x.id))],
                [(str(d.id), int(d.size), bool(d.frozen)) for d in sorted(b_disks, key=lambda x: str(x.id))],
            ),
            "points": (ids(a_points), ids(b_points)),
            "port_count": (len(list(ours.port.list())), len(list(official.port.list()))),
            "totals": (
                [int(getattr(a_totals, f)) for f in ("workers", "machines", "cpus", "memory")],
                [int(getattr(b_totals, f)) for f in ("workers", "machines", "cpus", "memory")],
            ),
            "pool_reserve": (int(a_pool.reserve), int(b_pool.reserve)),
            "event_kinds": (ours_events, theirs_events),
        }
    return {
        "mode": "cluster",
        "api": api,
        "observations": {key: {"ours": a, "official": b} for key, (a, b) in observations.items()},
        "differences": {
            key: {"ours": a, "official": b}
            for key, (a, b) in observations.items() if a != b
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official", default=None, help="extracted official virtax package dir")
    parser.add_argument("--version", default=OFFICIAL_VERSION)
    parser.add_argument("--json", dest="json_path", default=None)
    parser.add_argument(
        "--api", default=None,
        help="run read-only dual-SDK conformance against a live cluster (or VIRTAX_API)",
    )
    args = parser.parse_args(argv)

    api = args.api or os.environ.get("VIRTAX_API")
    if api:
        api_key = os.environ.get("VIRTAX_API_KEY", "")
        if not api_key:
            print("differential  FAIL  VIRTAX_API_KEY is required in --api mode")
            return 1
        report = cluster_differential(api, api_key)
        print("dual-SDK live-cluster conformance (read-only, both clients on the same API)")
        for key, pair in report["observations"].items():
            mark = "ok  " if pair["ours"] == pair["official"] else "DIFF"
            print(f"  {mark} {key:<14} ours={pair['ours']!r}  official={pair['official']!r}")
        if args.json_path:
            Path(args.json_path).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
        return 0 if not report["differences"] else 1

    from virtax_flow.testing import Control

    with tempfile.TemporaryDirectory(prefix="virtax-diff-") as scratch:
        official = Path(args.official) if args.official else official_package(
            Path(scratch), args.version
        )
        with Control() as cluster:
            port = int(cluster.endpoint.rsplit(":", 1)[1])
            ours = run_scenario(
                OUR_SCENARIO, str(ROOT / "src"), cluster.endpoint, port
            )
            theirs = run_scenario(
                OFFICIAL_SCENARIO, str(official), "127.0.0.1", port
            )
    differences = {
        key: {"ours": ours.get(key), "official": theirs.get(key)}
        for key in sorted(set(ours) | set(theirs))
        if ours.get(key) != theirs.get(key)
    }
    print("differential conformance (both SDKs against the same fake)")
    print(f"  official SDK: {args.version}")
    for key in sorted(set(ours) | set(theirs)):
        mark = "ok  " if ours.get(key) == theirs.get(key) else "DIFF"
        print(f"  {mark} {key:<14} ours={ours.get(key)!r}  official={theirs.get(key)!r}")
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(
                {"ours": ours, "official": theirs, "differences": differences},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0 if not differences else 1


if __name__ == "__main__":
    sys.exit(main())
