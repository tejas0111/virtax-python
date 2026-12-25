"""Old-reader expectations come from the boundary, before rollback starts."""

import pytest

from virtax_flow import connect
from virtax_flow.actions import (
    EvidenceMissing,
    evaluate_invariant,
    snapshot_invariant,
    validate_invariant,
)
from virtax_flow.errors import Failure, VirtaxError
from virtax_flow.horizon import rollback_horizon
from virtax_flow.testing import Control

LEDGER = {"list": "/ack/ids", "in": "/db/v1"}


@pytest.fixture
def guest():
    with Control() as cluster, connect(cluster.endpoint, api_key="test") as client:
        boot = client.image.oci("python:3.13-slim")
        machine = client.machine.create(boot.id, wait=True)
        client.machine.fs.write(machine.id, "/db/v2/order-42", "ok")
        yield client, machine.id


def test_snapshot_requires_ledger(guest):
    client, machine = guest
    with pytest.raises(EvidenceMissing, match="/ack/ids"):
        snapshot_invariant(client, machine, {"lines_present": LEDGER}, None)


def test_nested_reader_freezes_empty_baseline_and_pre_undo_ids(guest):
    client, machine = guest
    client.machine.fs.write(machine, "/ack/ids", "")
    report = rollback_horizon(
        client,
        [{"do": [{"write": ["/ack/ids", "order-42\n"]}],
          "undo": [{"write": ["/ack/ids", ""]}]}],
        new_reader={"fs_exists": "/db/v2/order-42"},
        old_reader={"all": [{"any": [{"lines_present": LEDGER}]}]},
        downgrade=[{"write": ["/ack/ids", "other\n"]}],
        from_=machine,
    )
    assert [b.rollback for b in report.boundaries] == ["pass", "fail"]
    assert "order-42" in report.boundaries[1].rollback_text


def test_unavailable_snapshot_is_inconclusive_before_downgrade(guest, monkeypatch):
    client, machine = guest
    fs = type(client.machine.fs)
    read = fs.read_text

    def unavailable(self, branch, path):
        if path == "/ack/ids":
            raise VirtaxError(Failure("unavailable", "unavailable", "busy"))
        return read(self, branch, path)

    monkeypatch.setattr(fs, "read_text", unavailable)
    report = rollback_horizon(
        client, [{"do": [{"write": ["/schema", "v2"]}]}],
        new_reader={"fs_exists": "/db/v2/order-42"},
        old_reader={"lines_present": LEDGER},
        downgrade=[{"copy": ["/missing", "/x"]}], from_=machine,
    )
    assert report.status == "inconclusive"
    for boundary in report.boundaries:
        assert boundary.control == "pass" and boundary.rollback == "invalid"
        assert boundary.rollback_error_kind == "unavailable"


@pytest.mark.parametrize("expected", ["order-42", [42], None])
def test_invalid_expected_ids(expected):
    with pytest.raises(ValueError, match="expected"):
        validate_invariant({"lines_present": {**LEDGER, "expected": expected}})


def test_explicit_expected_ids_override_missing_ledger(guest):
    client, machine = guest
    reader = {"lines_present": {**LEDGER, "expected": ["order-42"]}}
    validate_invariant(reader)
    passed, detail = evaluate_invariant(client, machine, reader, None)
    assert not passed and "order-42" in detail
    client.machine.fs.write(machine, "/db/v1/order-42", "ok")
    assert evaluate_invariant(client, machine, reader, None)[0]
