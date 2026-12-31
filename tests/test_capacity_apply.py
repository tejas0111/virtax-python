"""Applying warm-copy targets through the public client API."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from virtax_flow._pb.virtax.machine import model_pb2 as model
from virtax_flow.capacity import ManifestError, apply_warm_copies


class PointAPI:
    def __init__(self, states: list[model.Point]) -> None:
        self.pin_calls: list[tuple[str, list[str]]] = []
        self.gets = 0
        self.states = states

    def pin(self, point: str, *, on: list[str]):
        self.pin_calls.append((point, list(on)))
        return None

    def get(self, point: str):
        state = self.states[min(self.gets, len(self.states) - 1)]
        self.gets += 1
        return SimpleNamespace(raw=state)


class Client:
    def __init__(self, states: list[model.Point]) -> None:
        self.point = PointAPI(states)


def test_apply_warm_copies_pins_and_waits_until_complete() -> None:
    client = Client(
        [
            model.Point(),
            model.Point(pinned=model.Pinned(on=["worker-1", "worker-2", "worker-0"])),
        ]
    )
    result = apply_warm_copies(client, {"pnt_a": ["worker-0", "worker-1"]}, timeout=1.0, poll=0.001)
    assert client.point.pin_calls == [("pnt_a", ["worker-0", "worker-1"])]
    assert client.point.gets == 2
    assert result == {
        "applied": {"pnt_a": ["worker-0", "worker-1"]},
        "pending": [],
        "complete": True,
    }


def test_apply_warm_copies_reports_pending_on_timeout() -> None:
    client = Client([model.Point(pinned=model.Pinned(waiting="copying"))])
    result = apply_warm_copies(client, {"pnt_a": ["worker-0"]}, timeout=0.005, poll=0.001)
    assert result["complete"] is False and result["pending"] == ["pnt_a"]


@pytest.mark.parametrize(
    ("state", "missing"),
    [
        (model.Point(), ["worker-0", "worker-1"]),
        (
            model.Point(
                pinned=model.Pinned(
                    on=["worker-0", "other"], workers=2, to=["worker-0", "worker-1"]
                )
            ),
            ["worker-1"],
        ),
    ],
)
def test_apply_warm_copies_requires_requested_workers_without_waiting(state, missing) -> None:
    targets = {"pnt_a": ["worker-0", "worker-1"]}
    result = apply_warm_copies(Client([state]), targets, timeout=0.01, poll=0.001)
    assert result["complete"] is False
    assert result["pending"] == ["pnt_a"]
    assert result["missing_workers"] == {"pnt_a": missing}
    assert result["applied"] == targets


def test_apply_warm_copies_empty_targets_is_noop() -> None:
    client = Client([])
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
        apply_warm_copies(Client([]), targets, timeout=timeout)


def test_apply_warm_copies_rejects_bad_poll() -> None:
    for poll in (0, -0.1, float("nan"), float("inf"), True):
        with pytest.raises(ManifestError, match="invalid_poll"):
            apply_warm_copies(Client([]), {"pnt_a": ["worker-0"]}, poll=poll)
