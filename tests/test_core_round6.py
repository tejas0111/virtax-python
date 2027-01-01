"""Malformed evidence and compound-fault regressions; simulated control plane."""

import json
from types import SimpleNamespace

import pytest

from virtax_flow import Client, state
from virtax_flow.bisect import _aresume, _resume
from virtax_flow.capacity import ManifestError, apply_warm_copies
from virtax_flow.errors import Failure, VirtaxError
from virtax_flow.testing import Control


def observation():
    return {
        "schema": 1, "hostname": "guest", "boot_id": "boot",
        "processes": [{"comm": "init", "pid": 1, "rss_kb": 10}],
        "sockets": [], "memory": {"rss_kb": 10}, "files": {},
    }


@pytest.mark.parametrize("transport", ["guest", "exec"])
@pytest.mark.parametrize("payload", [
    {}, {"schema": 1}, [],
    *[{**observation(), key: value} for key, value in [
        ("boot_id", ""), ("processes", None), ("memory", {}), ("files", None),
    ]],
    *[{k: v for k, v in observation().items() if k != missing}
      for missing in ("processes", "sockets", "memory", "files", "boot_id")],
])
def test_inspection_rejects_absent_observations(transport, payload):
    raw = json.dumps(payload)
    machine = SimpleNamespace(
        call=lambda *a, **kw: raw.encode(),
        fs=SimpleNamespace(write=lambda *a: None),
        exec=lambda *a, **kw: SimpleNamespace(ok=True, text=raw),
    )
    with pytest.raises(RuntimeError, match="state evidence"):
        state.inspect_state(SimpleNamespace(machine=machine), "guest", transport=transport)


@pytest.mark.parametrize("transport", ["guest", "exec"])
@pytest.mark.parametrize("files", [
    {}, {"/important.db": ""}, {"/important.db": "ERROR: denied"},
])
def test_inspection_requires_requested_file_evidence(transport, files):
    raw = json.dumps({**observation(), "files": files})
    machine = SimpleNamespace(
        call=lambda *a, **kw: raw.encode(),
        fs=SimpleNamespace(write=lambda *a: None),
        exec=lambda *a, **kw: SimpleNamespace(ok=True, text=raw),
    )
    with pytest.raises(RuntimeError, match="state evidence"):
        state.inspect_state(
            SimpleNamespace(machine=machine), "guest", ["/important.db"], transport=transport,
        )


@pytest.mark.parametrize("transport", ["guest", "exec"])
@pytest.mark.parametrize("value", ["a" * 64, "MISSING"])
def test_requested_file_observation_can_be_a_hash_or_explicit_absence(transport, value):
    raw = json.dumps({**observation(), "files": {"/important.db": value}})
    machine = SimpleNamespace(
        call=lambda *a, **kw: raw.encode(),
        fs=SimpleNamespace(write=lambda *a: None),
        exec=lambda *a, **kw: SimpleNamespace(ok=True, text=raw),
    )
    snapshot = state.inspect_state(
        SimpleNamespace(machine=machine), "guest", ["/important.db"], transport=transport,
    )
    assert snapshot.files == {"/important.db": value}


@pytest.mark.parametrize("snapshot", [
    state.StateSnapshot(1, "", ""),
    state.StateSnapshot(1, "guest", "boot"),
    state.StateSnapshot.from_dict({**observation(), "processes": []}),
])
def test_empty_snapshots_never_compare_identical(snapshot):
    diff = state.compare_states(snapshot, snapshot)
    assert not diff.identical
    assert diff.to_dict()["evidence_errors"]


def test_schema_only_fidelity_repro_fails_before_capture():
    with (
        Control(exec_handler=lambda *_: {"output": b'{"schema":1}\n'}) as plane,
        Client(plane.endpoint, "test") as client,
    ):
        source = client.machine.create(client.image.oci("alpine").id, wait=True)
        with pytest.raises(RuntimeError, match="state evidence"):
            state.state_fidelity(client, source.id, paths=["/important.db"])
        assert not client.point.list()
        assert [machine.id for machine in client.machine.list()] == [source.id]


@pytest.mark.parametrize("fidelity", [False, True])
def test_startup_and_removal_failure_preserves_ownership(monkeypatch, fidelity):
    with Control() as plane, Client(plane.endpoint, "test") as client:
        source = client.machine.create(client.image.oci("alpine").id, wait=True)
        initial_disks = {disk.id for disk in client.disk.list()}
        until = client.machine.until

        def fail_running(mid, phase, **kwargs):
            if mid != source.id and phase == "running":
                raise RuntimeError("fork startup failed")
            return until(mid, phase, **kwargs)

        def fail_remove(*args, **kwargs):
            raise VirtaxError(Failure("unavailable", "unavailable", "remove outage"))

        monkeypatch.setattr(client.machine, "until", fail_running)
        monkeypatch.setattr(client.machine, "remove", fail_remove)
        monkeypatch.setattr(state, "inspect_state", lambda *a, **kw:
                            state.StateSnapshot.from_dict(observation()))
        copies, machines = [], []
        with pytest.raises(VirtaxError) as caught:
            if fidelity:
                state.state_fidelity(client, source.id)
            else:
                point = client.machine.capture(source.id, wait=True)
                _resume(client, point, "fork", None, copies, machines=machines)
        error = caught.value
        assert error.code == "cleanup-failed"
        fields = error.failure.fields
        assert any("remove outage" in item for item in fields["cleanup_errors"])
        retained_disks = {disk.id for disk in client.disk.list()} - initial_disks
        assert retained_disks and set(fields["copies"]) == retained_disks
        assert fields["point"] in {point.id for point in client.point.list()}
        assert fields["machine"] in {machine.id for machine in client.machine.list()}
        chain = []
        while error is not None:
            chain.append(str(error))
            error = error.__cause__ or error.__context__
        assert "fork startup failed" in chain
        if not fidelity:
            assert copies == list(retained_disks)
            assert machines == [fields["machine"]]


@pytest.mark.parametrize("invalid", [
    {"pnt_second": []}, {"pnt_second": ["bad worker"]},
    {"": ["worker-0"]}, {"bad point": ["worker-0"]},
])
@pytest.mark.parametrize("invalid_first", [False, True])
def test_warm_copy_validation_has_no_partial_mutation(invalid, invalid_first):
    with Control() as plane, Client(plane.endpoint, "test") as client:
        source = client.machine.create(client.image.oci("alpine").id, wait=True)
        point = client.machine.capture(source.id, wait=True)
        before = client.point.get(point.id).raw.SerializeToString(deterministic=True)
        valid = {point.id: iter(["worker-0"])}
        targets = {**invalid, **valid} if invalid_first else {**valid, **invalid}
        with pytest.raises(ManifestError):
            apply_warm_copies(client, targets)
        assert client.point.get(point.id).raw.SerializeToString(deterministic=True) == before


async def test_async_resume_retains_copies_and_chains_compound_failure(aclient, monkeypatch):
    image = await aclient.image.oci("alpine")
    source = await aclient.machine.create(image.id, wait=True)
    point = await aclient.machine.capture(source.id, wait=True)
    initial_disks = {disk.id for disk in await aclient.disk.list()}
    until = aclient.machine.until

    async def fail_running(mid, phase, **kwargs):
        if mid != source.id and phase == "running":
            raise RuntimeError("async startup failed")
        return await until(mid, phase, **kwargs)

    async def fail_remove(*args, **kwargs):
        raise VirtaxError(Failure("unavailable", "unavailable", "async remove outage"))

    monkeypatch.setattr(aclient.machine, "until", fail_running)
    monkeypatch.setattr(aclient.machine, "remove", fail_remove)
    copies = []
    with pytest.raises(VirtaxError) as caught:
        await _aresume(aclient, point, "fork", None, copies)
    fields = caught.value.failure.fields
    assert caught.value.code == "cleanup-failed"
    assert str(caught.value.__cause__) == "async startup failed"
    assert any("async remove outage" in item for item in fields["cleanup_errors"])
    assert set(copies) == set(fields["copies"])
    assert set(copies) == {disk.id for disk in await aclient.disk.list()} - initial_disks
    assert fields["machine"] in {machine.id for machine in await aclient.machine.list()}
