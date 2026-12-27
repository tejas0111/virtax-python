"""Applying warm-copy targets through the public client API."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from virtax_flow.capacity import ManifestError, apply_warm_copies


class Pinned:
    def __init__(self, waiting: bool) -> None:
        self.waiting = waiting

    def HasField(self, name: str) -> bool:
        assert name == "waiting"
        return self.waiting


class PointAPI:
    def __init__(self, waits: list[bool]) -> None:
        self.pin_calls: list[tuple[str, list[str]]] = []
        self.gets = 0
        self.waits = waits

    def pin(self, point: str, *, on: list[str]):
        self.pin_calls.append((point, list(on)))
        return None

    def get(self, point: str):
        waiting = self.waits[min(self.gets, len(self.waits) - 1)]
        self.gets += 1
        return SimpleNamespace(raw=SimpleNamespace(pinned=Pinned(waiting)))


class Client:
    def __init__(self, waits: list[bool]) -> None:
        self.point = PointAPI(waits)


def test_apply_warm_copies_pins_and_waits_until_complete() -> None:
    client = Client([True, False])
    result = apply_warm_copies(client, {"pnt_a": ["worker-0", "worker-1"]}, timeout=1.0, poll=0.001)
    assert client.point.pin_calls == [("pnt_a", ["worker-0", "worker-1"])]
    assert result == {
        "applied": {"pnt_a": ["worker-0", "worker-1"]},
        "pending": [],
        "complete": True,
    }


def test_apply_warm_copies_reports_pending_on_timeout() -> None:
    client = Client([True])
    result = apply_warm_copies(client, {"pnt_a": ["worker-0"]}, timeout=0.005, poll=0.001)
    assert result["complete"] is False and result["pending"] == ["pnt_a"]


def test_apply_warm_copies_empty_targets_is_noop() -> None:
    client = Client([False])
    result = apply_warm_copies(client, {})
    assert client.point.pin_calls == []
    assert result == {"applied": {}, "pending": [], "complete": True}


@pytest.mark.parametrize(
    ("targets", "timeout", "code"),
    [
        ({"pnt_a": []}, 1.0, "invalid_worker"),
        ({"pnt_a": ["bad worker"]}, 1.0, "invalid_worker"),
        ({"pnt_a": "worker-0"}, 1.0, "invalid_worker"),
        ({"pnt_a": [123]}, 1.0, "invalid_worker"),
        ({"pnt_a": None}, 1.0, "invalid_worker"),
        ({"pnt_a": ["worker-0", "worker-0"]}, 1.0, "invalid_worker"),
        ({"": ["worker-0"]}, 1.0, "invalid_point"),
        ({}, 0.0, "invalid_timeout"),
    ],
)
def test_apply_warm_copies_rejects_bad_inputs(targets, timeout, code) -> None:
    with pytest.raises(ManifestError, match=code):
        apply_warm_copies(Client([False]), targets, timeout=timeout)


def test_apply_warm_copies_rejects_bad_poll() -> None:
    for poll in (0, -0.1, float("nan"), float("inf"), True):
        with pytest.raises(ManifestError, match="invalid_poll"):
            apply_warm_copies(Client([False]), {"pnt_a": ["worker-0"]}, poll=poll)
