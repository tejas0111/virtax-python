import pytest

import virtax


def test_a_missing_machine_is_typed(client):
    with pytest.raises(virtax.VirtaxError) as caught:
        client.machine.get("mch_0000000000000000000")
    failure = caught.value.failure
    assert failure.class_ == "missing"
    assert failure.code == "no-such-machine"
    assert failure.fields["machine"] == "mch_0000000000000000000"
    assert failure.type == "virtax.machine.NoSuchMachine"


def test_a_missing_disk_is_typed(client):
    with pytest.raises(virtax.VirtaxError) as caught:
        client.disk.get("dsk_0000000000000000000")
    assert caught.value.failure.code == "no-such-disk"
    assert caught.value.failure.class_ == "missing"


def test_a_wrong_id_fails_before_the_call(client):
    with pytest.raises(virtax.InvalidId):
        client.machine.get("dsk_0000000000000000000")
