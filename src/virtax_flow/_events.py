"""Following a gRPC server stream without blocking the caller forever."""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from typing import Generic, TypeVar

T = TypeVar("T")

_DONE = object()
_MAX_BUFFERED = 1024


class _NoEvent(TimeoutError):
    """The queue was still empty when the caller's deadline passed."""


class _Failed:
    """A stream error, kept apart from a message that happens to be an exception."""

    __slots__ = ("error",)

    def __init__(self, error: BaseException):
        self.error = error


class Follower(Generic[T]):
    """Reads a stream in a thread and hands out its messages with a timeout.

    ``machine.until`` follows the cluster's events while it also asks the
    machine's phase, as the Control API docs describe. A raw gRPC iterator
    cannot be abandoned on a deadline, so the iterator runs in a daemon
    thread and the caller reads from a queue.
    """

    def __init__(self, stream: Iterator[T]):
        self._stream = stream
        self._queue: queue.Queue[object] = queue.Queue(maxsize=_MAX_BUFFERED)
        self._ended = False
        self._closed = threading.Event()
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _offer(self, item: object) -> None:
        """Put an item, but give up if the follower is closed meanwhile."""
        while not self._closed.is_set():
            try:
                self._queue.put(item, timeout=0.1)
                return
            except queue.Full:
                continue

    def _pump(self) -> None:
        try:
            for message in self._stream:
                self._offer(message)
        except Exception as error:
            self._offer(_Failed(error))
        finally:
            # Whatever ended the pump, a waiting caller must wake. A
            # BaseException (a closed generator, say) has no error item, but
            # still ends the stream.
            self._offer(_DONE)

    def next(self, timeout: float | None = None) -> T:
        """The next message, or raise ``StopIteration`` when the stream has ended."""
        if self._ended:
            raise StopIteration
        try:
            item = self._queue.get(timeout=timeout)
        except queue.Empty:
            raise _NoEvent("no event before the deadline") from None
        if item is _DONE:
            self._ended = True
            raise StopIteration
        if isinstance(item, _Failed):
            raise item.error
        return item  # type: ignore[return-value]

    def started(self, timeout: float = 10.0) -> bool:
        """Wait until the server has started the stream, or say it did not.

        Control fixes where a stream begins when it starts it, so a waiter
        should not ask anything before this is true. A non-gRPC iterator
        counts as started.
        """
        ask = getattr(self._stream, "initial_metadata", None)
        if ask is None:
            return True
        reader = threading.Thread(target=ask, daemon=True)
        reader.start()
        reader.join(timeout)
        if reader.is_alive():
            # Cancel the stalled call so the probe thread can finish rather
            # than linger for the lifetime of the process.
            self.close()
            reader.join(1.0)
            return False
        return True

    def close(self) -> None:
        self._closed.set()
        cancel = getattr(self._stream, "cancel", None)
        if cancel is not None:
            cancel()
            # gRPC's cancel ends the iterator promptly; join so a caller that
            # closes many followers does not pile up daemon threads.
            self._thread.join(timeout=1.0)

    def __enter__(self) -> Follower:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
