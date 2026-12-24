"""The production layer: typed errors, retries, leader fallback and config."""

import grpc
import pytest

import virtax_flow
from virtax_flow.testing import Control


def test_failures_come_back_typed(client):
    with pytest.raises(virtax_flow.MissingError) as caught:
        client.machine.get("mch_0000000000000000000")
    assert caught.value.failure.class_ == "missing"
    assert caught.value.code == "no-such-machine"
    assert isinstance(caught.value, virtax_flow.VirtaxError)


def test_a_retryable_failure_is_retried(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
    client = virtax_flow.connect(
        cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        made = client.network.create(name="retried")
        assert made.id.startswith("net_")
    finally:
        client.close()


def test_by_default_a_create_is_not_retried(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
    client = virtax_flow.connect(cluster.endpoint, api_key="test")
    try:
        with pytest.raises(virtax_flow.UnavailableError):
            client.network.create(name="once")
        # The fake failed once; the next call goes through.
        assert client.network.create(name="twice").id.startswith("net_")
    finally:
        client.close()


def test_follow_leader_connects_to_the_named_node():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        client = virtax_flow.connect(first.endpoint, api_key="test")
        other = virtax_flow.connect(second.endpoint, api_key="test")
        try:
            assert client.follow_leader() == second.endpoint
            assert client.endpoint.target == second.endpoint
            made = client.network.create(name="on the leader")
            assert [each.id for each in other.network.list()] == [made.id]
        finally:
            client.close()
            other.close()


def test_a_failed_call_follows_the_leader_once():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        client = virtax_flow.connect(first.endpoint, api_key="test", follow_leader=True)
        try:
            first.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
            with pytest.raises(virtax_flow.UnavailableError):
                client.network.create(name="lost")
            # The failure moved the client to the leader.
            assert client.endpoint.target == second.endpoint
            assert client.network.create(name="found").id.startswith("net_")
        finally:
            client.close()


def test_config_object_and_precedence(cluster):
    config = virtax_flow.ClientConfig(
        endpoint=cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry.off(),
        follow_leader=False,
    )
    client = virtax_flow.connect(config=config)
    try:
        assert client.endpoint.target == cluster.endpoint
        assert client.cluster.version().build == "virtax-fake"
    finally:
        client.close()


def test_the_user_agent_is_sent_and_changeable(cluster):
    client = virtax_flow.connect(cluster.endpoint, api_key="test", user_agent="my-app/1.2")
    try:
        assert ("user-agent", "my-app/1.2") in client._metadata
        assert client._metadata[0] == ("authorization", "Bearer test")
    finally:
        client.close()


def test_retries_stop_after_the_attempts(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE, times=3)
    client = virtax_flow.connect(
        cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        with pytest.raises(virtax_flow.UnavailableError):
            client.network.create(name="never")
    finally:
        client.close()


def test_calls_need_a_key_but_leadership_does_not(cluster, monkeypatch):
    monkeypatch.delenv("VIRTAX_API_KEY", raising=False)
    client = virtax_flow.connect(cluster.endpoint)
    try:
        with pytest.raises(virtax_flow.ForbiddenError) as caught:
            client.cluster.version()
        assert caught.value.failure.class_ == "forbidden"
        # The one call that needs no key.
        assert client.cluster.leader(timeout=5).leader.name
    finally:
        client.close()


def test_config_does_not_override_explicit_values(cluster):
    config = virtax_flow.ClientConfig(endpoint=cluster.endpoint, timeout=1.0, follow_leader=True)
    client = virtax_flow.connect(config=config, timeout=None, follow_leader=False)
    try:
        assert client._timeout is None, "explicit None (no deadline) wins over the config"
        assert client._follow_leader is False, "explicit False wins over the config"
    finally:
        client.close()


def test_a_retry_after_switching_leader_uses_the_new_cluster():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        first.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
        client = virtax_flow.connect(
            first.endpoint,
            api_key="test",
            follow_leader=True,
            retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
        )
        try:
            made = client.network.create(name="after-switch")
        finally:
            client.close()
        on_second = virtax_flow.connect(second.endpoint, api_key="test")
        on_first = virtax_flow.connect(first.endpoint, api_key="test")
        try:
            assert [each.id for each in on_second.network.list()] == [made.id]
            assert on_first.network.list() == [], "the retry must not use the old cluster"
        finally:
            on_second.close()
            on_first.close()


def test_config_channel_options_reach_the_channel(cluster, monkeypatch):
    import virtax_flow.client

    seen = {}
    real = virtax_flow.client._make_channel

    def capture(endpoint, ca, options):
        seen["options"] = list(options)
        return real(endpoint, ca, options)

    monkeypatch.setattr(virtax_flow.client, "_make_channel", capture)
    client = virtax_flow.connect(
        config=virtax_flow.ClientConfig(
            endpoint=cluster.endpoint,
            api_key="test",
            channel_options=(("grpc.max_receive_message_length", "4096"),),
        )
    )
    try:
        assert ("grpc.max_receive_message_length", "4096") in seen["options"]
    finally:
        client.close()


def test_following_the_leader_reaches_the_control_node_plainly(client, monkeypatch):
    import virtax_flow.client
    from virtax_flow.endpoint import Endpoint

    answer = client.cluster.leader(timeout=5)
    answer.leader.at = "10.0.0.5"

    class Stream(list):
        def cancel(self):
            pass

    monkeypatch.setattr(
        client._cluster, "Leadership", lambda *args, **options: Stream([answer])
    )
    # An https client talks TLS to the ingress; the leader it is given is a
    # control node, reached on its own plain port.
    client._endpoint = Endpoint(client._endpoint.target, True)
    client._channel_options = (("grpc.max_receive_message_length", "4096"),)
    seen = {}
    real = virtax_flow.client._make_channel

    def capture(endpoint, ca, options):
        seen["endpoint"] = endpoint
        seen["options"] = list(options)
        return real(endpoint, ca, options)

    monkeypatch.setattr(virtax_flow.client, "_make_channel", capture)
    assert client.follow_leader() == "10.0.0.5:7400"
    assert seen["endpoint"].secure is False
    assert seen["endpoint"].target == "10.0.0.5:7400"
    assert ("grpc.max_receive_message_length", "4096") in seen["options"]


def test_outcome_unknown_is_never_retried(client, monkeypatch):
    import virtax_flow.client

    failure = virtax_flow.UnavailableError(
        virtax_flow.Failure("unavailable", "outcome-unknown", "the change may have happened")
    )
    monkeypatch.setattr(virtax_flow.client, "from_rpc_error", lambda error: failure)
    attempts = []

    def attempt(method):
        attempts.append(True)
        raise grpc.RpcError()

    client._retry = virtax_flow.Retry(
        attempts=3, base=0.001, retry_on=frozenset({"outcome-unknown"})
    )
    with pytest.raises(virtax_flow.UnavailableError):
        client._retrying(object(), attempt)
    assert len(attempts) == 1, "a retry could do the change twice"


@pytest.mark.parametrize(
    ("method", "call"),
    [
        ("Disk.Copy", lambda c, m: c.disk.copy("dsk_0000000000000000000")),
        ("Machine.Stop", lambda c, m: c.machine.stop(m.id)),
        ("Port.Allocate", lambda c, m: c.port.allocate("public", "tcp")),
    ],
)
def test_fail_next_injects_a_failure_beyond_create(cluster, client, machine, method, call):
    cluster.fail_next(method, grpc.StatusCode.UNAVAILABLE)
    with pytest.raises(virtax_flow.UnavailableError):
        call(client, machine)


def test_leader_fallback_works_on_a_dead_channel(cluster):
    first = virtax_flow.connect(cluster.endpoint, api_key="test")
    second = virtax_flow.connect(cluster.endpoint, api_key="test")
    try:
        # The first client's channel is closed; leader discovery must retry
        # on a fresh channel instead of silently doing nothing.
        first.close()
        assert first.follow_leader() == "10.255.255.251:7400"
    finally:
        second.close()
