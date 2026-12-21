"""Following a gRPC server stream without blocking the caller forever."""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from typing import TypeVar

T = TypeVar("T")

_DONE = object()


class Follower:
    """Reads a stream in a thread and hands out its messages with a timeout.

    ``machine.until`` follows the cluster's events while it also asks the
    machine's phase, as the Control API docs describe. A raw gRPC iterator
    cannot be abandoned on a deadline, so the iterator runs in a daemon
    thread and the caller reads from a queue.
    """

    def __init__(self, stream: Iterator[T]):
        self._stream = stream
        self._queue: queue.Queue[object] = queue.Queue()
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self) -> None:
        try:
            for message in self._stream:
                self._queue.put(message)
            self._queue.put(_DONE)
        except Exception as error:
            self._queue.put(error)

    def next(self, timeout: float | None = None) -> T | None:
        """The next message, ``None`` when the stream has ended, or raise on error."""
        try:
            item = self._queue.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError("no event before the deadline") from None
        if item is _DONE:
            return None
        if isinstance(item, Exception):
            raise item
        return item  # type: ignore[return-value]

    def close(self) -> None:
        cancel = getattr(self._stream, "cancel", None)
        if cancel is not None:
            cancel()

    def __enter__(self) -> Follower:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
