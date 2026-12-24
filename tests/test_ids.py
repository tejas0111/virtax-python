import pytest

from virtax_flow import id, ids
from virtax_flow.ids import InvalidId


def test_each_helper_checks_its_prefix():
    assert id.machine("mch_abc") == "mch_abc"
    assert id.disk("dsk_abc") == "dsk_abc"
    assert id.point("pnt_abc") == "pnt_abc"
    assert id.network("net_abc") == "net_abc"
    with pytest.raises(InvalidId):
        id.machine("dsk_abc")
    with pytest.raises(InvalidId):
        id.disk("mch_")


def test_kind_names_the_resource():
    assert ids.kind("pnt_a83c0e6d27f14b59c6e2") == "point"
    assert ids.kind("sto_123") == "secret_store"
    with pytest.raises(InvalidId):
        ids.kind("nothing")
