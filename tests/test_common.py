import pytest

from virtax._common import GiB, parse_egress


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
