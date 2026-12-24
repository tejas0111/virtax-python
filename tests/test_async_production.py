"""The async client's production layer: retries, leader fallback and config."""

import grpc
import pytest

import virtax_flow
from virtax_flow.testing import Control


async def test_async_a_retryable_failure_is_retried(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
    client = await virtax_flow.aconnect(
        cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        made = await client.network.create(name="retried")
        assert made.id.startswith("net_")
    finally:
        await client.close()


async def test_async_config_object_and_precedence(cluster):
    config = virtax_flow.ClientConfig(
        endpoint=cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry.off(),
        follow_leader=True,
    )
    client = await virtax_flow.aconnect(config=config, timeout=None, follow_leader=False)
    try:
        assert client.endpoint.target == cluster.endpoint
        assert client._timeout is None, "explicit None (no deadline) wins over the config"
        assert client._follow_leader is False, "explicit False wins over the config"
        assert (await client.cluster.version()).build == "virtax-fake"
    finally:
        await client.close()


async def test_async_the_user_agent_is_sent(cluster):
    client = await virtax_flow.aconnect(
        cluster.endpoint, api_key="test", user_agent="my-async-app/1.2"
    )
    try:
        assert ("user-agent", "my-async-app/1.2") in client._metadata
        assert client._metadata[0] == ("authorization", "Bearer test")
    finally:
        await client.close()


async def test_async_follow_leader_connects_to_the_named_node():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        client = await virtax_flow.aconnect(first.endpoint, api_key="test")
        other = await virtax_flow.aconnect(second.endpoint, api_key="test")
        try:
            assert await client.follow_leader() == second.endpoint
            assert client.endpoint.target == second.endpoint
            made = await client.network.create(name="on the leader")
            assert [each.id for each in await other.network.list()] == [made.id]
        finally:
            await client.close()
            await other.close()


async def test_async_a_retry_after_switching_leader_uses_the_new_cluster():
    with Control() as first, Control() as second:
        first.leader_at = second.endpoint
        first.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE)
        client = await virtax_flow.aconnect(
            first.endpoint,
            api_key="test",
            follow_leader=True,
            retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
        )
        try:
            made = await client.network.create(name="after-switch")
        finally:
            await client.close()
        on_second = virtax_flow.connect(second.endpoint, api_key="test")
        on_first = virtax_flow.connect(first.endpoint, api_key="test")
        try:
            assert [each.id for each in on_second.network.list()] == [made.id]
            assert on_first.network.list() == [], "the retry must not use the old cluster"
        finally:
            on_second.close()
            on_first.close()


async def test_async_config_channel_options_reach_the_channel(cluster, monkeypatch):
    import virtax_flow.aio

    seen = {}
    real = virtax_flow.aio._make_channel

    def capture(endpoint, ca, options, interceptors):
        seen["options"] = list(options)
        return real(endpoint, ca, options, interceptors)

    monkeypatch.setattr(virtax_flow.aio, "_make_channel", capture)
    client = await virtax_flow.aconnect(
        config=virtax_flow.ClientConfig(
            endpoint=cluster.endpoint,
            api_key="test",
            channel_options=(("grpc.max_receive_message_length", "4096"),),
        )
    )
    try:
        assert ("grpc.max_receive_message_length", "4096") in seen["options"]
    finally:
        await client.close()


async def test_async_retries_stop_after_the_attempts(cluster):
    cluster.fail_next("Network.Create", grpc.StatusCode.UNAVAILABLE, times=3)
    client = await virtax_flow.aconnect(
        cluster.endpoint,
        api_key="test",
        retry=virtax_flow.Retry(attempts=2, base=0.01, retry_on=frozenset({"unavailable"})),
    )
    try:
        with pytest.raises(virtax_flow.UnavailableError):
            await client.network.create(name="never")
    finally:
        await client.close()


async def test_async_following_the_leader_is_plain(aclient, monkeypatch):
    import virtax_flow.aio
    from virtax_flow.endpoint import Endpoint

    answer = await aclient.cluster.leader(timeout=5)
    answer.leader.at = "10.0.0.5"

    class Call:
        async def read(self):
            return answer

        def cancel(self):
            pass

    monkeypatch.setattr(aclient._cluster, "Leadership", lambda *args, **options: Call())
    aclient._endpoint = Endpoint(aclient._endpoint.target, True)
    aclient._channel_options = (("grpc.max_receive_message_length", "4096"),)
    seen = {}
    real = virtax_flow.aio._make_channel

    def capture(endpoint, ca, options, interceptors):
        seen["endpoint"] = endpoint
        seen["options"] = list(options)
        return real(endpoint, ca, options, interceptors)

    monkeypatch.setattr(virtax_flow.aio, "_make_channel", capture)
    assert await aclient.follow_leader() == "10.0.0.5:7400"
    assert seen["endpoint"].secure is False
    assert ("grpc.max_receive_message_length", "4096") in seen["options"]
