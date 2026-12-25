"""SDK-native step actions and invariant checks shared by workflow engines.

Actions operate only through the control API (``Inside/Exec`` and ``Fs``), so
the same scenario runs unchanged against the fake and a real virtax cluster:

* ``{"cmd": [...]}`` — run a command in the guest (non-zero exit means failure);
* ``{"copy": [src, dst]}`` — copy a guest file;
* ``{"append": [path, text]}`` — append text to a guest file;
* ``{"write": [path, text]}`` — write a literal guest file;
* ``{"increment": [src, dst]}`` — read an integer from ``src``, write ``+1`` to ``dst``;
* ``{"seq": [action, ...]}`` — run actions in order inside one step.

Invariants return ``(passed, observation)``:

* ``{"cmd": [...]}`` — exit code 0 passes;
* ``{"equals": [path, expected]}`` — guest file text equals expected (stripped);
* ``{"fs_exists": path}`` — the guest file exists;
* ``{"contains": [path, text]}`` — guest file contains text;
* ``{"all": [invariant, ...]}`` / ``{"any": [invariant, ...]}`` — all/any pass;
* ``{"lines_present": {"list": path, "in": dir_or_dirs}}`` — every non-empty
  line of ``list`` has a file named after it in at least one directory
  (``in`` may be one directory string or a list of directories). An explicit
  ``expected`` list supplies the IDs instead of reading the file.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .bisect import _check_text
from .errors import VirtaxError

_MISSING_CODES = {"not-found", "no-such-file", "no-such-path", "missing"}


class EvidenceMissing(RuntimeError):
    """The ledger needed to determine acknowledged IDs is missing."""


def is_missing_error(error: BaseException) -> bool:
    """A missing machine also raises MissingError; only accept file lookup codes."""
    return isinstance(error, VirtaxError) and error.code in _MISSING_CODES


_ACTION_KEYS = ("cmd", "copy", "append", "write", "increment", "seq")
_INVARIANT_KEYS = ("cmd", "equals", "fs_exists", "contains", "all", "any", "lines_present")


def validate_action(action: Any, step_id: str = "") -> dict[str, Any]:
    label = f"step {step_id!r}" if step_id else "action"
    if not isinstance(action, Mapping):
        raise ValueError(f"{label} must be an object")
    keys = [key for key in _ACTION_KEYS if key in action]
    if len(keys) != 1:
        raise ValueError(f"{label} needs exactly one action key from {_ACTION_KEYS}")
    key = keys[0]
    value = action[key]
    if key == "cmd":
        if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
            raise ValueError(f"{label} cmd must be a non-empty list of strings")
        return {"cmd": list(value)}
    if key == "seq":
        if not isinstance(value, list) or not value:
            raise ValueError(f"{label} seq must be a non-empty list of actions")
        return {"seq": [validate_action(item, step_id) for item in value]}
    if key in ("copy", "append", "write", "increment"):
        if not isinstance(value, list) or len(value) != 2 or not all(
            isinstance(v, str) for v in value
        ):
            raise ValueError(f"{label} {key} must be [path, value]")
        return {key: [value[0], value[1]]}
    raise ValueError(f"{label} has an unknown action")


def run_action(
    client, machine: str, action: Mapping[str, Any], timeout: float | None
) -> tuple[bool, str]:
    """Execute one validated action in ``machine``; return ``(ok, detail)``."""
    if "seq" in action:
        details: list[str] = []
        for item in action["seq"]:
            ok, detail = run_action(client, machine, item, timeout)
            if not ok:
                return False, detail
            if detail:
                details.append(detail)
        return True, "\n".join(details)
    if "cmd" in action:
        outcome = client.machine.exec(machine, list(action["cmd"]), timeout=timeout)
        ok = bool(getattr(outcome, "ok", outcome))
        return ok, _check_text(outcome).strip()
    if "copy" in action:
        source, target = action["copy"]
        try:
            data = b"".join(client.machine.fs.read(machine, source))
            client.machine.fs.write(machine, target, data)
        except VirtaxError as error:
            return False, str(error)
        return True, ""
    if "write" in action:
        path, text = action["write"]
        try:
            client.machine.fs.write(machine, path, text)
        except VirtaxError as error:
            return False, str(error)
        return True, ""
    if "append" in action:
        path, text = action["append"]
        try:
            try:
                existing = client.machine.fs.read_text(machine, path)
            except VirtaxError as error:
                if not is_missing_error(error):
                    return False, f"append read {path}: {error}"
                existing = ""
            client.machine.fs.write(machine, path, existing + text)
        except VirtaxError as error:
            return False, str(error)
        return True, ""
    if "increment" in action:
        source, target = action["increment"]
        try:
            value = client.machine.fs.read_text(machine, source).strip()
        except VirtaxError as error:
            return False, f"increment: {error}"
        try:
            number = int(value)
        except ValueError:
            return False, f"increment: {source} is not an integer: {value!r}"
        try:
            client.machine.fs.write(machine, target, str(number + 1))
        except VirtaxError as error:
            return False, str(error)
        return True, ""
    raise ValueError(f"unknown action: {dict(action)}")


def validate_invariant(invariant: Any) -> None:
    if not isinstance(invariant, Mapping):
        raise ValueError("invariant must be an object")
    keys = [key for key in _INVARIANT_KEYS if key in invariant]
    if len(keys) != 1:
        raise ValueError(f"invariant needs exactly one key from {_INVARIANT_KEYS}")
    key = keys[0]
    value = invariant[key]
    if key == "cmd":
        if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
            raise ValueError("invariant cmd must be a non-empty list of strings")
    elif key in ("equals", "contains"):
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            raise ValueError(f"invariant {key} must be [path, value]")
    elif key == "fs_exists":
        if not isinstance(value, str) or not value:
            raise ValueError("invariant fs_exists must be a path string")
    elif key in ("all", "any"):
        if not isinstance(value, list) or not value:
            raise ValueError(f"invariant {key} must be a non-empty list")
        for item in value:
            validate_invariant(item)
    elif key == "lines_present":
        if not isinstance(value, Mapping) or "list" not in value or "in" not in value:
            raise ValueError("invariant lines_present needs 'list' and 'in'")
        if not isinstance(value["list"], str):
            raise ValueError("lines_present list must be a path string")
        if "expected" in value and (
            not isinstance(value["expected"], list)
            or not all(isinstance(item, str) for item in value["expected"])
        ):
            raise ValueError("lines_present expected must be a list of strings")
        dirs = value["in"]
        if isinstance(dirs, str):
            pass
        elif not isinstance(dirs, list) or not all(isinstance(d, str) for d in dirs):
            raise ValueError("lines_present in must be a path or list of paths")
    else:
        raise ValueError(f"invariant has an unknown key {key!r}")


def _expected_ids(client, machine: str, spec: Mapping[str, Any]) -> list[str]:
    if "expected" in spec:
        return list(spec["expected"])
    try:
        lines = client.machine.fs.read_text(machine, spec["list"]).splitlines()
    except VirtaxError as error:
        if not is_missing_error(error):
            raise
        raise EvidenceMissing(f"missing acknowledgement ledger: {spec['list']}") from error
    return [line.strip() for line in lines if line.strip()]


def snapshot_invariant(
    client, machine: str, invariant: Mapping[str, Any], timeout: float | None,
    *, cumulative: Mapping[str, set[str]] | None = None,
) -> dict[str, Any]:
    """Freeze acknowledged IDs, leaving visibility checks for evaluation time."""
    frozen = dict(invariant)
    for key in ("all", "any"):
        if key in invariant:
            frozen[key] = [
                snapshot_invariant(client, machine, item, timeout, cumulative=cumulative)
                for item in invariant[key]
            ]
    if "lines_present" in invariant:
        spec = invariant["lines_present"]
        if cumulative is None:
            expected = _expected_ids(client, machine, spec)
        else:
            path = spec["list"]
            if path not in cumulative and "expected" not in spec:
                raise EvidenceMissing(f"missing acknowledgement ledger: {path}")
            expected = sorted(cumulative.get(path, set()).union(spec.get("expected", [])))
        frozen["lines_present"] = {**spec, "expected": expected}
    return frozen


def evaluate_invariant(
    client, machine: str, invariant: Mapping[str, Any], timeout: float | None
) -> tuple[bool, str]:
    """Evaluate an invariant in ``machine``; return ``(passed, observation)``."""
    if "cmd" in invariant:
        outcome = client.machine.exec(machine, list(invariant["cmd"]), timeout=timeout)
        ok = bool(getattr(outcome, "ok", outcome))
        return ok, _check_text(outcome).strip()
    if "equals" in invariant:
        path, expected = (str(item) for item in invariant["equals"])
        try:
            actual = client.machine.fs.read_text(machine, path).strip()
        except VirtaxError as error:
            if not is_missing_error(error):
                raise
            return False, f"{path} missing"
        return actual == expected.strip(), f"{path}={actual!r} expected {expected!r}"
    if "fs_exists" in invariant:
        path = str(invariant["fs_exists"])
        try:
            client.machine.fs.read_text(machine, path)
        except VirtaxError as error:
            if not is_missing_error(error):
                raise
            return False, f"{path} missing"
        return True, f"{path} exists"
    if "contains" in invariant:
        path, needle = (str(item) for item in invariant["contains"])
        try:
            actual = client.machine.fs.read_text(machine, path)
        except VirtaxError as error:
            if not is_missing_error(error):
                raise
            return False, f"{path} missing"
        return needle in actual, f"{path} contains {needle!r}: {needle in actual}"
    if "all" in invariant or "any" in invariant:
        all_mode = "all" in invariant
        items = invariant["all"] if all_mode else invariant["any"]
        results = [evaluate_invariant(client, machine, item, timeout) for item in items]
        passed = all(ok for ok, _ in results) if all_mode else any(ok for ok, _ in results)
        details = "; ".join(text for _, text in results if text)
        return passed, details[:400]
    if "lines_present" in invariant:
        spec = invariant["lines_present"]
        dirs = spec["in"]
        if isinstance(dirs, str):
            dirs = [dirs]
        ids = _expected_ids(client, machine, spec)
        missing: list[str] = []
        for item in ids:
            found = False
            for directory in dirs:
                path = f"{directory.rstrip('/')}/{item}"
                try:
                    client.machine.fs.read_text(machine, path)
                    found = True
                    break
                except VirtaxError as error:
                    if not is_missing_error(error):
                        raise
                    continue
            if not found:
                missing.append(item)
        ok = not missing
        detail = (
            f"all {len(ids)} acknowledged ids visible"
            if ok
            else f"missing {len(missing)}/{len(ids)}: {', '.join(missing[:5])}"
        )
        return ok, detail
    raise ValueError(f"unknown invariant: {dict(invariant)}")


__all__ = [
    "EvidenceMissing",
    "evaluate_invariant",
    "run_action",
    "snapshot_invariant",
    "validate_action",
    "validate_invariant",
]
