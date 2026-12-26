"""Unit tests for the pieces under the client: ids, endpoints, builders, errors."""

from __future__ import annotations

import grpc
import pytest

from virtax_flow import _common, ids
from virtax_flow.endpoint import BadEndpoint, Endpoint, resolve
from virtax_flow.errors import Failure, VirtaxError, code_of, from_rpc_error
from virtax_flow.ids import InvalidId, id


def test_every_id_helper_checks_its_prefix():
    for kind, prefix in ids.PREFIXES.items():
        value = prefix + "abc123"
        assert getattr(id, kind)(value) == value
        assert ids.kind(value) == kind
        with pytest.raises(InvalidId):
            getattr(id, kind)("mch_other" if kind != "machine" else "dsk_other")


def test_ids_reject_empty_bodies():
    with pytest.raises(InvalidId):
        id.machine("mch_")
    with pytest.raises(InvalidId):
        ids.kind("not-an-id")


def test_whole_seconds_rounds_up():
    assert _common.whole_seconds(0.1) == 1
    assert _common.whole_seconds(1.0) == 1
    assert _common.whole_seconds(1.1) == 2


def test_endpoint_forms():
    assert Endpoint.parse("https://api.example.com").secure
    assert Endpoint.parse("https://api.example.com").target == "api.example.com:443"
    assert not Endpoint.parse("api.example.com").secure
    assert Endpoint.parse("api.example.com").target == "api.example.com:7400"
    assert Endpoint.parse("http://127.0.0.1:9000") == Endpoint("127.0.0.1:9000", False)
    for bad in ("", "ftp://x", "https://x/path", "host:notaport", "a b"):
        with pytest.raises(BadEndpoint):
            Endpoint.parse(bad)


def test_resolve_reads_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("VIRTAX_API", "https://api.example.com")
    monkeypatch.setenv("VIRTAX_API_KEY", "secret")
    ca = tmp_path / "ca.pem"
    ca.write_bytes(b"cert")
    monkeypatch.setenv("VIRTAX_CA", str(ca))
    endpoint, key, certificate = resolve()
    assert endpoint.target == "api.example.com:443"
    assert key == "secret"
    assert certificate == b"cert"
    # What is passed wins.
    endpoint, key, _ = resolve("10.0.0.1", "other")
    assert endpoint.target == "10.0.0.1:7400"
    assert key == "other"


def test_resolve_without_an_api_says_so(monkeypatch):
    monkeypatch.delenv("VIRTAX_API", raising=False)
    with pytest.raises(BadEndpoint):
        resolve()


def test_sizes_and_chunks():
    assert _common.GiB == 1024**3 and _common.MiB == 1024**2
    assert list(_common.chunks(b"abcdef", 2)) == [b"ab", b"cd", b"ef"]


def test_described_and_matching():
    described = _common.described("web", {"team": "a"}, ["prod"])
    assert described.name == "web"
    assert described.labels.labels["team"] == "a"
    assert list(described.tags.tags) == ["prod"]
    matching = _common.matching("web", {"team": "a"}, ["prod"])
    assert matching.name == "web" and matching.tags == ["prod"]


def test_size_run_and_inside():
    size = _common.size(2, 1024, 4, 2048)
    assert (size.cpus, size.memory, size.most.cpus, size.most.memory) == (2, 1024, 4, 2048)
    default = _common.size()
    assert (default.cpus, default.memory) == (1, _common.GiB)
    run = _common.run(["sh"], ["-c", "true"], "/tmp", "root", "restart")
    assert run.command == ["sh"] and run.args == ["-c", "true"]
    assert run.when_it_ends == 1  # WHEN_IT_ENDS_RESTART
    with pytest.raises(ValueError):
        _common.run(when_it_ends="explode")
    inside = _common.inside(
        ["sh"], env={"A": "b", "S": _common.model.SecretRef(store="sto_x", name="n")},
        files=[{"path": "/k", "secret": _common.model.SecretRef(store="sto_x", name="n"), "mode": 0o600}],
        service_list=[("svc", {"x": 1}), ("plain", None)],
    )
    assert inside.environment.env["A"].value == "b"
    assert inside.environment.env["S"].secret.name == "n"
    assert inside.environment.files[0].mode == 0o600
    assert inside.services[0].config == '{"x": 1}'
    assert not inside.services[1].HasField("config")


def test_start_builders():
    oci = _common.oci_start("dsk_1", 2, 1024, command=["sh"], args=["-c", "true"])
    assert oci.oci.disk == "dsk_1" and oci.oci.size.cpus == 2
    assert oci.oci.inside.run.command == ["sh"]
    oci = _common.oci_start("dsk_1", interrupt_controller="gic-v2")
    assert oci.oci.interrupt_controller == 1
    efi = _common.efi_start("dsk_2", architecture="arm64")
    assert efi.efi.architecture == 1
    point = _common.point_start("pnt_1", "dsk_3")
    assert point.point.point == "pnt_1" and point.point.disk == "dsk_3"


def test_devices():
    net = _common.net_device("eth0", "net_1", "10.0.0.2", "none", ["api"])
    assert net.net.address == "10.0.0.2" and list(net.net.names) == ["api"]
    assert net.net.egress.WhichOneof("egress") == "everything"
    block = _common.block_device("data", "dsk_1", "/data")
    assert block.block.mount_at == "/data"


def test_egress_ranges_and_protocols():
    egress = _common.parse_egress("allow 10.0.0.0/8 udp 53,6000-6010")
    rule = egress.rules.rules[0]
    assert rule.protocol == 1  # PROTOCOL_UDP
    assert getattr(rule.ports[1].ports, "from") == 6000
    assert rule.ports[1].ports.to == 6010
    with pytest.raises(ValueError):
        _common.parse_egress("allow 10.0.0.0/8 sctp")
    with pytest.raises(ValueError):
        _common.parse_egress("allow")


def test_failure_names_and_strings():
    assert code_of("virtax.machine.NoSuchMachine") == "no-such-machine"
    assert code_of("virtax.control.machine.RulesNotAgreed") == "rules-not-agreed"
    failure = Failure("missing", "no-such-machine", "no such machine", {"machine": "mch_1"})
    # A message that only repeats the code is left out.
    assert str(failure) == "no-such-machine"
    assert str(Failure("missing", "no-such-machine", "it is gone")) == "no-such-machine: it is gone"
    error = VirtaxError(failure)
    assert error.code == "no-such-machine" and error.class_ == "missing"


class _Down(grpc.RpcError):
    def code(self):
        return grpc.StatusCode.UNAVAILABLE

    def details(self):
        return "the cluster is down"


def test_from_rpc_error_maps_codes():
    error = from_rpc_error(_Down())
    assert error.failure.class_ == "unavailable"
    assert error.failure.code == "unavailable"
    plain = from_rpc_error(RuntimeError("boom"))
    assert plain.failure.class_ == "unavailable"
    assert plain.failure.code == "connection-lost"
    assert from_rpc_error(error) is error


def test_a_command_is_a_sequence_of_words():
    assert _common.command_words(["echo", "hi"]) == ["echo", "hi"]
    with pytest.raises(ValueError):
        _common.command_words("echo hi")
