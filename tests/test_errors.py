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
    def __init__(self, code, details="boom"):
        self._code = code
        self._details = details

    def code(self):
        return self._code

    def details(self):
        return self._details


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


def test_the_codes_match_the_official_sdk_names():
    for type_name, code in (
        ("virtax.machine.DiskHeld", "disk-held-by-point"),
        ("virtax.machine.Mismatch", "devices-do-not-line-up"),
        ("virtax.cluster.NotDrained", "node-not-drained"),
        ("virtax.machine.NoInit", "no-init-inside"),
        ("virtax.cluster.NotWorker", "not-a-worker"),
        ("virtax.ingress.Unneeded", "unneeded-certificate"),
    ):
        assert virtax.errors.code_of(type_name) == code


def test_a_grpc_deadline_is_timed_out():
    assert virtax.errors.from_rpc_error(_Rpc(grpc.StatusCode.DEADLINE_EXCEEDED)).code == "timed-out"


def test_a_cancelled_call_is_named_cancelled():
    assert virtax.errors.from_rpc_error(_Rpc(grpc.StatusCode.CANCELLED)).code == "cancelled"


def test_an_unimplemented_call_says_not_in_api():
    error = _Rpc(grpc.StatusCode.UNIMPLEMENTED, "Not yet implemented")
    assert virtax.errors.from_rpc_error(error).code == "not-in-api"
