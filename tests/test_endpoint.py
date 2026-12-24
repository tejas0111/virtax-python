import pytest

from virtax_flow.endpoint import BadEndpoint, Endpoint


def test_https_goes_to_ingress_on_443():
    endpoint = Endpoint.parse("https://api.example.com")
    assert endpoint == Endpoint("api.example.com:443", True)


def test_bare_name_goes_to_control_on_7400():
    assert Endpoint.parse("api.example.com") == Endpoint("api.example.com:7400", False)


def test_port_is_kept():
    assert Endpoint.parse("10.0.0.10:7400") == Endpoint("10.0.0.10:7400", False)
    assert Endpoint.parse("https://api.example.com:8443") == Endpoint("api.example.com:8443", True)


def test_a_path_is_refused():
    with pytest.raises(BadEndpoint):
        Endpoint.parse("https://api.example.com/v1")


def test_an_unknown_scheme_is_refused():
    with pytest.raises(BadEndpoint):
        Endpoint.parse("ftp://api.example.com")


def test_credentials_only_with_tls():
    assert Endpoint("api:7400", False).credentials() is None
    assert Endpoint("api:443", True).credentials() is not None
    assert Endpoint("api:443", True).credentials(b"a certificate") is not None


def test_an_ipv6_address_keeps_its_brackets():
    assert Endpoint.parse("[::1]:7400") == Endpoint("[::1]:7400", False)
    assert Endpoint.parse("[2001:db8::1]") == Endpoint("[2001:db8::1]:7400", False)


def test_ipv6_in_a_url_keeps_its_brackets():
    assert Endpoint.parse("https://[::1]") == Endpoint("[::1]:443", True)
    assert Endpoint.parse("https://[2001:db8::1]:8443") == Endpoint("[2001:db8::1]:8443", True)
