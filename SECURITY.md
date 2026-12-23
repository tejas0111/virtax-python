# Security

This SDK handles API keys, so report anything that could leak one, or that
could make a caller trust the wrong endpoint, privately.

- A private security advisory: <https://github.com/tejas0111/virtax-python/security/advisories/new>
- Do not open a public issue for a vulnerability.
- We answer within 72 hours and credit reporters unless they ask us not to.

Keep `VIRTAX_API_KEY` in the environment or a secret store.

## Transport

A bare `host:7400` endpoint reaches control nodes plainly; `https://` is the
TLS form and goes through the ingress. The official SDKs use the same insecure
control-node channel. The key is a bearer token on that channel, so run control
traffic on a network you trust, or use the https ingress endpoint.
`follow_leader()` reconnects to a control node and therefore uses the plain
control-node channel too.

The fake control plane is for tests and binds to `127.0.0.1`; it checks no key
by default, or one given with `Control(api_key=...)`. Never expose it to a
network.
