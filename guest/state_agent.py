#!/usr/bin/env python3
"""virtax_flow_state_agent: in-guest live-state inspector for memory points.

Stdlib-only so it runs inside any Python-capable OCI image on a real virtax
cluster. Uploaded via `Fs/Write` and invoked through `Inside/Exec`, or run as
a line-oriented JSON server for `Inside/Call` guest-service transport:

    python3 /tmp/virtax_flow_state.py inspect --paths /etc/app.conf
    python3 /tmp/virtax_flow_state.py --serve

`inspect` reads real /proc entries (processes, listening sockets, memory) and
hashes requested files with sha256. No timestamps or host-unique ids are
included in the default output so two snapshots of the same live state compare
equal, while a captured-and-resumed fork can be diffed honestly.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = 1


def _text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _processes() -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    try:
        entries = sorted(
            (int(name) for name in os.listdir("/proc") if name.isdigit()),
        )
    except OSError:
        return out
    for pid in entries:
        stat = _text(f"/proc/{pid}/stat")
        status = _text(f"/proc/{pid}/status")
        # comm is inside parentheses (which may contain spaces).
        end = stat.rfind(")")
        if end < 0:
            continue
        fields = stat[end + 2 :].split()
        comm = stat[stat.find("(") + 1 : end]
        state = fields[0] if fields else "?"
        ppid = int(fields[1]) if len(fields) > 1 and fields[1].isdigit() else 0
        rss_kb = 0
        for line in status.splitlines():
            if line.startswith("VmRSS:"):
                rss_kb = int(line.split()[1]) if len(line.split()) > 1 else 0
                break
        # Kernel threads have an empty /proc/<pid>/cmdline; user processes do not.
        try:
            kernel = not _text(f"/proc/{pid}/cmdline").strip("\x00")
        except OSError:
            kernel = False
        out.append({
            "pid": pid, "comm": comm, "state": state, "ppid": ppid,
            "rss_kb": rss_kb, "kernel": kernel,
        })
    return out


def _sockets() -> list[dict[str, object]]:
    """Listening TCP ports from /proc/net (hex local addresses).

    UDP has no LISTEN state: /proc/net/udp reports 07 for any bound
    unconnected socket, so including it would produce noisy false diffs.
    """
    out: list[dict[str, Any]] = []
    for proto, filename, listen_state in (
        ("tcp", "/proc/net/tcp", "0A"),
        ("tcp6", "/proc/net/tcp6", "0A"),
    ):
        for line in _text(filename).splitlines()[1:]:
            fields = line.split()
            if len(fields) < 4 or fields[3] != listen_state:
                continue
            try:
                port = int(fields[1].rsplit(":", 1)[1], 16)
            except ValueError:
                continue
            out.append({"proto": proto, "port": port, "state": "LISTEN"})
    return sorted(out, key=lambda item: (str(item["proto"]), int(item["port"])))


def _memory(procs: list[dict[str, Any]] | None = None) -> dict[str, int]:
    info: dict[str, int] = {}
    for line in _text("/proc/meminfo").splitlines():
        key, _, value = line.partition(":")
        parts = value.split()
        if parts and parts[0].isdigit():
            info[key] = int(parts[0])
    rss = 0
    for proc in (procs if procs is not None else _processes()):
        rss += int(str(proc.get("rss_kb", 0)))
    return {
        "mem_total_kb": info.get("MemTotal", 0),
        "mem_available_kb": info.get("MemAvailable", 0),
        "rss_kb": rss,
    }


def _files(paths: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in paths:
        try:
            data = Path(path).read_bytes()
        except OSError:
            hashes[path] = "MISSING"
        else:
            hashes[path] = hashlib.sha256(data).hexdigest()
    return hashes


def inspect(paths: list[str] | None = None) -> dict[str, object]:
    procs = _processes()  # one /proc scan so memory rss matches the process list
    return {
        "schema": SCHEMA,
        "hostname": os.uname().nodename,
        "boot_id": _text("/proc/sys/kernel/random/boot_id").strip(),
        "processes": procs,
        "sockets": _sockets(),
        "memory": _memory(procs),
        "files": _files(paths or []),
    }


def serve() -> int:
    """Line-delimited JSON over stdin/stdout for Inside/Call guest transport."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            op = request.get("op", "inspect")
            if op != "inspect":
                raise ValueError(f"unknown op: {op}")
            paths = request.get("paths") or []
            if not isinstance(paths, list):
                raise ValueError("paths must be a list")
            answer: dict[str, object] = {"ok": True, "state": inspect([str(p) for p in paths])}
        except Exception as error:
            answer = {"ok": False, "error": str(error)}
        sys.stdout.write(json.dumps(answer, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--serve":
        return serve()
    if not args or args[0] != "inspect":
        print("usage: state_agent.py inspect [--paths P ...] | --serve", file=sys.stderr)
        return 2
    paths: list[str] = []
    if "--paths" in args:
        at = args.index("--paths")
        paths = args[at + 1 :]
    print(json.dumps(inspect(paths), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
