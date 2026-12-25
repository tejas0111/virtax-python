"""Property-based tests for the parsing edge cases examples miss."""

import ipaddress
from contextlib import suppress

from hypothesis import given, settings
from hypothesis import strategies as st

from virtax_flow import ids
from virtax_flow._common import parse_egress
from virtax_flow.endpoint import BadEndpoint, Endpoint
from virtax_flow.errors import code_of

HOSTNAME = st.from_regex(
    r"[a-z]([a-z0-9-]{0,10}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,10}[a-z0-9])?)+",
    fullmatch=True,
)
IPV4 = st.builds(lambda value: str(ipaddress.IPv4Address(value)), st.integers(0, 2**32 - 1))
PORT = st.integers(1, 65535)


@settings(deadline=None)
@given(HOSTNAME)
def test_a_bare_name_is_plaintext_on_7400(host):
    endpoint = Endpoint.parse(host)
    assert endpoint.target == f"{host}:7400"
    assert not endpoint.secure


@settings(deadline=None)
@given(st.text())
def test_endpoint_parse_only_ever_refuses(text):
    with suppress(BadEndpoint):
        Endpoint.parse(text)


@settings(deadline=None)
@given(st.sampled_from(sorted(ids.PREFIXES)), st.text(min_size=1))
def test_every_id_helper_round_trips(kind, body):
    value = ids.PREFIXES[kind] + body
    assert getattr(ids.id, kind)(value) == value
    assert ids.kind(value) == kind


@settings(deadline=None)
@given(IPV4, PORT)
def test_an_egress_rule_keeps_its_address_and_port(address, port):
    egress = parse_egress(f"allow {address} tcp {port}")
    rule = egress.rules.rules[0]
    assert rule.to == address
    assert rule.ports[0].port == port


@settings(deadline=None)
@given(st.text())
def test_egress_only_ever_refuses(text):
    with suppress(ValueError):
        parse_egress(text)


@settings(deadline=None)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", min_size=1))
def test_a_failure_code_is_kebab_case(name):
    code = code_of(f"virtax.some.Where.{name}")
    assert code == code.lower()
    assert "_" not in code
    assert not code.startswith("-") and not code.endswith("-")
