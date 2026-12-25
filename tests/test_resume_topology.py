import pytest

from virtax_flow.bisect import _aresume


@pytest.mark.asyncio
async def test_async_resume_preserves_running_error_when_stop_wait_times_out(
    aclient, machine, monkeypatch
):
    point = await aclient.machine.capture(machine.id, wait=True)
    disks = {disk.id for disk in await aclient.disk.list()}
    phases = []

    async def timeout_wait(mid, phase, timeout=None):
        phases.append(phase)
        raise TimeoutError(phase)

    monkeypatch.setattr(aclient.machine, "until", timeout_wait)
    with pytest.raises(TimeoutError, match="running"):
        await _aresume(aclient, point, "late", 2)
    assert phases == ["running", "stopped"]
    assert [m.id for m in await aclient.machine.list()] == [machine.id]
    assert {disk.id for disk in await aclient.disk.list()} == disks
