"""Client configuration: timeouts, retries, leader fallback and channel options."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Retry:
    """How a call is retried when the cluster cannot answer.

    By default only failures the API says changed nothing are retried:
    ``no-leader`` ("Nothing changed. Try again after a few seconds") and
    ``api-unreachable``. ``outcome-unknown`` is never retried, because a
    retried create can make a second machine.
    """

    attempts: int = 3
    base: float = 0.2
    factor: float = 2.0
    maximum: float = 2.0
    retry_on: frozenset[str] = frozenset({"no-leader", "api-unreachable"})

    def delay(self, attempt: int) -> float:
        """Seconds to wait before retry number ``attempt`` (0 is the first retry)."""
        return min(self.maximum, self.base * (self.factor**attempt))

    @classmethod
    def off(cls) -> Retry:
        return cls(attempts=1)


@dataclass(frozen=True)
class ClientConfig:
    """Everything :func:`virtax_flow.connect` needs, in one object.

    The defaults read ``VIRTAX_API``, ``VIRTAX_API_KEY`` and ``VIRTAX_CA``.
    """

    endpoint: str | None = None
    api_key: str | None = None
    ca: bytes | None = None
    timeout: float | None = 60.0
    retry: Retry = field(default_factory=Retry)
    follow_leader: bool = False
    user_agent: str | None = None
    channel_options: tuple[tuple[str, str], ...] = ()
    interceptors: tuple = ()
