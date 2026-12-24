import pytest

from virtax_flow._common import GiB, parse_egress


def test_gib():
    assert GiB == 1024**3


def test_egress_all_and_none():
    assert parse_egress("all").everything is True
    assert parse_egress("none").WhichOneof("egress") == "everything"


def test_egress_rules():
    rules = parse_egress("allow 10.0.0.0/8 tcp 80,443; deny 0.0.0.0/0").rules
    assert len(rules.rules) == 2
    first = rules.rules[0]
    assert first.to == "10.0.0.0/8"
    assert [port.port for port in first.ports] == [80, 443]
    assert rules.rules[1].action == 1  # ACTION_DENY


def test_egress_rejects_nonsense():
    with pytest.raises(ValueError):
        parse_egress("maybe 10.0.0.0/8")


def test_one_of_names_what_is_allowed():
    import pytest

    from virtax_flow._common import one_of
    from virtax_flow._pb.virtax.machine import machine_pb2

    assert one_of(machine_pb2.Phase, "PHASE_", "running", "phase") == 1
    with pytest.raises(ValueError) as caught:
        one_of(machine_pb2.Phase, "PHASE_", "sleeping", "phase")
    assert "running" in str(caught.value)
    assert "sleeping" in str(caught.value)


def test_a_bad_interrupt_controller_is_a_value_error():
    import pytest

    from virtax_flow._common import oci_start

    with pytest.raises(ValueError):
        oci_start("dsk_1", interrupt_controller="gic-v9")
