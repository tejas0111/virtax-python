"""The production layer: typed errors, retries, leader fallback and config."""

import grpc
import pytest

import virtax
from virtax.testing import Control


def test_failures_come_back_typed(client):
    with pytest.raises(virtax.MissingError) as caught:
        client.machine.get("mch_0000000000000000000")
    assert caught.value.failure.class_ == "missing"
    assert caught.value.code == "no-such-machine"
    assert isinstance(caught.value, virtax.VirtaxError)


def test_a_retryable_failure_is_retried(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
    client = virtax.connect(
        cluster.endpoint,
        api_key="test",
        retry=virtax.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        made = client.network.create(name="retried")
        assert made.id.startswith("net_")
    finally:
        client.close()


def test_by_default_a_create_is_not_retried(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
    client = virtax.connect(cluster.endpoint, api_key="test")
    try:
        with pytest.raises(virtax.UnavailableError):
            client.network.create(name="once")
        # The fake failed once; the next call goes through.
        assert client.network.create(name="twice").id.startswith("net_")
    finally:
        client.close()


def test_follow_leader_connects_to_the_named_node():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        client = virtax.connect(first.endpoint, api_key="test")
        other = virtax.connect(second.endpoint, api_key="test")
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
        client = virtax.connect(first.endpoint, api_key="test", follow_leader=True)
        try:
            first.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
            with pytest.raises(virtax.UnavailableError):
                client.network.create(name="lost")
            # The failure moved the client to the leader.
            assert client.endpoint.target == second.endpoint
            assert client.network.create(name="found").id.startswith("net_")
        finally:
            client.close()


def test_config_object_and_precedence(cluster):
    config = virtax.ClientConfig(
        endpoint=cluster.endpoint,
        api_key="test",
        retry=virtax.Retry.off(),
        follow_leader=False,
    )
    client = virtax.connect(config=config)
    try:
        assert client.endpoint.target == cluster.endpoint
        assert client.cluster.version().build == "virtax-fake"
    finally:
        client.close()


def test_the_user_agent_is_sent_and_changeable(cluster):
    client = virtax.connect(cluster.endpoint, api_key="test", user_agent="my-app/1.2")
    try:
        assert ("user-agent", "my-app/1.2") in client._metadata
        assert client._metadata[0] == ("authorization", "Bearer test")
    finally:
        client.close()


def test_retries_stop_after_the_attempts(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE, times=3)
    client = virtax.connect(
        cluster.endpoint,
        api_key="test",
        retry=virtax.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        with pytest.raises(virtax.UnavailableError):
            client.network.create(name="never")
    finally:
        client.close()
