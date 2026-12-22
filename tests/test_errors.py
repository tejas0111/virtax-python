import grpc
import pytest

import virtax
import virtax.errors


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


class _Rpc(grpc.RpcError):
    def __init__(self, code):
        self._code = code

    def code(self):
        return self._code

    def details(self):
        return "boom"


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (grpc.StatusCode.INVALID_ARGUMENT, virtax.InvalidError),
        (grpc.StatusCode.NOT_FOUND, virtax.MissingError),
        (grpc.StatusCode.FAILED_PRECONDITION, virtax.ConflictError),
        (grpc.StatusCode.RESOURCE_EXHAUSTED, virtax.ExhaustedError),
        (grpc.StatusCode.PERMISSION_DENIED, virtax.ForbiddenError),
        (grpc.StatusCode.UNAUTHENTICATED, virtax.ForbiddenError),
        (grpc.StatusCode.UNAVAILABLE, virtax.UnavailableError),
        (grpc.StatusCode.DEADLINE_EXCEEDED, virtax.UnavailableError),
        (grpc.StatusCode.CANCELLED, virtax.UnavailableError),
        (grpc.StatusCode.UNKNOWN, virtax.UnavailableError),
    ],
)
def test_every_grpc_code_maps_to_a_class(code, expected):
    assert isinstance(virtax.errors.from_rpc_error(_Rpc(code)), expected)
