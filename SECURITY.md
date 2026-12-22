# Security

This SDK handles API keys, so report anything that could leak one, or that
could make a caller trust the wrong endpoint, privately.

- A private security advisory: <https://github.com/tejas0111/virtax-python/security/advisories/new>
- Do not open a public issue for a vulnerability.
- We answer within 72 hours and credit reporters unless they ask us not to.

Keep `VIRTAX_API_KEY` in the environment or a secret store. The fake control
plane is for tests and binds to `127.0.0.1`; it has no authentication and must
never be exposed to a network.
