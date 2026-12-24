"""gRPC interceptors, the hook a production caller uses for tracing and auth."""

import grpc

import virtax_flow


class Counter(grpc.UnaryUnaryClientInterceptor):
    def __init__(self):
        self.calls = 0

    def intercept_unary_unary(self, continuation, client_call_details, request):
        self.calls += 1
        return continuation(client_call_details, request)


class AsyncCounter(grpc.aio.UnaryUnaryClientInterceptor):
    def __init__(self):
        self.calls = 0

    async def intercept_unary_unary(self, continuation, client_call_details, request):
        self.calls += 1
        return await continuation(client_call_details, request)


def test_an_interceptor_sees_every_call(cluster):
    counter = Counter()
    client = virtax_flow.connect(cluster.endpoint, api_key="test", interceptors=[counter])
    try:
        client.cluster.version()
        client.network.create(name="x")
        assert counter.calls == 2
    finally:
        client.close()


async def test_an_interceptor_sees_every_async_call(cluster):
    counter = AsyncCounter()
    client = virtax_flow.AsyncClient(cluster.endpoint, api_key="test", interceptors=[counter])
    try:
        await client.cluster.version()
        assert counter.calls == 1
    finally:
        await client.close()


def test_a_config_carries_interceptors(cluster):
    counter = Counter()
    client = virtax_flow.connect(config=virtax_flow.ClientConfig(
        endpoint=cluster.endpoint, api_key="test", interceptors=(counter,)
    ))
    try:
        client.cluster.version()
        assert counter.calls == 1
    finally:
        client.close()
