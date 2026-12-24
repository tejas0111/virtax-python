"""Stateful guest models for the fake control plane.

The fake's default ``exec`` is stateless (hostname, echo, cat). Workflows that
mutate a machine across steps - migrations, config changes, bisects - need a
guest whose files survive a capture and travel with a fork. ``StatefulGuest``
is an ``exec_handler`` that keeps per-machine files in the fake's own file
table, so points, copies and resumes behave exactly as they do for real file
writes:

    from virtax_flow.testing import Control, StatefulGuest, migration_scenario

    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        ...

Commands understood by the model:

    set PATH VALUE     write a file
    append PATH VALUE  append a line to a file
    cat PATH           read a file (exit 1 if absent)
    migrate N ok|bad   apply migration step N, optionally poisoning state
    fail               exit 1 with a constraint error (a failed plan)
    health             exit 0 while the state is healthy, 1 if any value is BAD
    hostname, echo ... pass-through conveniences
"""

from __future__ import annotations

import time
from typing import Any


class StatefulGuest:
    """A tiny stateful guest sharing the fake control plane's file table."""

    def __init__(self, cluster=None) -> None:
        self.cluster = cluster

    def bind(self, cluster) -> None:
        """Attach to a running fake control plane."""
        self.cluster = cluster

    @property
    def files(self) -> dict[str, dict[bytes, bytes]]:
        if self.cluster is None:
            raise RuntimeError("bind the guest to a Control first")
        return self.cluster._files

    def handler(self, command: list[str], input_: bytes, machine) -> dict[str, Any]:
        state = self.files.setdefault(machine.id, {})
        if not command:
            return {"code": 2, "errors": b"empty command\n"}
        name, rest = command[0], command[1:]
        if name == "set" and len(rest) == 2:
            state[rest[0].encode()] = rest[1].encode()
            return {"output": f"set {rest[0]}={rest[1]}\n".encode(), "code": 0}
        if name == "append" and len(rest) == 2:
            key = rest[0].encode()
            state[key] = state.get(key, b"") + rest[1].encode() + b"\n"
            return {"output": b"appended\n", "code": 0}
        if name == "cat" and len(rest) == 1:
            data = state.get(rest[0].encode())
            if data is None:
                return {"errors": f"cat: {rest[0]}: no such file\n".encode(), "code": 1}
            return {"output": data + (b"" if data.endswith(b"\n") else b"\n"), "code": 0}
        if name == "migrate" and len(rest) == 2 and rest[1] in ("ok", "bad"):
            marker = "BAD" if rest[1] == "bad" else "ok"
            state[f"/etc/migrate/step-{rest[0]}".encode()] = marker.encode()
            state[b"/etc/app.conf"] = f"migration={rest[0]} status={marker}\n".encode()
            return {
                "output": f"migration {rest[0]}: {rest[1]}\n".encode(),
                "code": 0,
            }
        if name == "slow" and not rest:
            time.sleep(0.05)
            return {"output": b"slow plan: OK\n", "code": 0}
        if name == "fail" and not rest:
            return {"output": b"plan: FAILED\n", "errors": b"constraint\n", "code": 1}
        if name == "health" and not rest:
            broken = [key.decode() for key, value in state.items() if value == b"BAD"]
            if broken:
                return {
                    "output": b"health: FAILED\n",
                    "errors": ("bad state: " + ", ".join(sorted(broken)) + "\n").encode(),
                    "code": 1,
                }
            return {"output": b"health: OK\n", "code": 0}
        if name == "hostname":
            return {"output": (machine.name + "\n").encode(), "code": 0}
        if name == "echo":
            return {"output": (" ".join(rest) + "\n").encode(), "code": 0}
        # Fall through to the fake's default shell for ordinary commands
        # (hostname, cat, `sh -c "echo ok > /tmp/x"`, `test ! -f ...`).
        output, errors, code = self.cluster._default_exec(command, input_, machine)
        return {"output": output, "errors": errors, "code": code}


def migration_scenario(steps: int = 8, bad: int = 6) -> dict[str, Any]:
    """A JSON-ready scenario for ``python -m virtax_flow bisect`` and the examples."""
    if bad < 1 or bad > steps:
        raise ValueError("bad must be between 1 and steps")
    return {
        "name": "migration",
        "image": "docker.io/library/busybox:1.37",
        "steps": [
            ["migrate", str(index), "bad" if index == bad else "ok"]
            for index in range(1, steps + 1)
        ],
        "check": ["health"],
        "expected_first_bad": bad,
    }
