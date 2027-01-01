"""Reusable transactional admission fence for Fleet Cut.

This module provides a small, stdlib-only reference adapter that turns the
arbitrary shell commands of Fleet Cut into an explicit, auditable protocol:

* close admission (new work is refused with an explicit busy/refused reply);
* drain in-flight work to zero within a deadline;
* run a durable flush / checkpoint callback;
* publish a monotonic fence token and the drained committed sequence;
* refuse all work while fenced;
* resume only when a quorum (default: all) of participant tokens and drained
  sequences agree;
* handle repeated cuts and tokens idempotently;
* return a structured failure on timeout instead of claiming success;
* stay thread-safe and recover state from disk.

The same object is usable inside a guest service command, a CLI invocation or
a unit test.  A directory-backed :class:`FenceStore` persists state as atomic,
fsynced JSON so shell-based guest services can wrap it.

State machine (per fence instance)::

    OPEN --quiesce--> CLOSING --drain ok + flush ok--> FENCED (token, seq)
      ^                                                  |
      |                                                  | resume (agreement)
      +--------------------------RESUMED------------------+

``OPEN`` admits work.  ``CLOSING`` has admission closed and is waiting for
in-flight operations to reach zero.  ``FENCED`` refuses all work and carries a
monotonic token plus the last durably committed sequence.  ``RESUMED`` re-opens
admission.  A timed-out quiesce leaves the fence ``CLOSING``/``FENCED`` without
a certified token and never reports success.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

__all__ = [
    "AdmissionClosedError",
    "AdmissionDecision",
    "AdmissionFence",
    "DrainResult",
    "Fence",
    "FenceProtocol",
    "FenceStatus",
    "FenceStore",
    "FlushResult",
    "QuiesceResult",
    "ResumeResult",
    "main",
]


class AdmissionClosedError(RuntimeError):
    """Raised when work is attempted on a closed admission gate."""




class _MappingMixin:
    """Allow result objects to be used like dictionaries."""

    def __getitem__(self: Any, key: str) -> Any:
        return asdict(self)[key]

    def get(self: Any, key: str, default: Any = None) -> Any:
        return asdict(self).get(key, default)

    def keys(self: Any) -> Any:
        return asdict(self).keys()

    def values(self: Any) -> Any:
        return asdict(self).values()

    def items(self: Any) -> Any:
        return asdict(self).items()

@dataclass
class AdmissionDecision(_MappingMixin):
    allowed: bool
    response: str
    reason: str = ""
    cut: str | None = None
    token: int | None = None
    drained_seq: int | None = None

    def __bool__(self) -> bool:
        return self.allowed


@dataclass
class DrainResult(_MappingMixin):
    ok: bool
    active: int = 0
    timed_out: bool = False
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FlushResult(_MappingMixin):
    ok: bool
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class QuiesceResult(_MappingMixin):
    ok: bool
    cut: str
    token: int | None = None
    drained_seq: int | None = None
    participants: tuple[str, ...] = ()
    active: int = 0
    flushed: bool = False
    timed_out: bool = False
    idempotent: bool = False
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["participants"] = list(self.participants)
        return data


@dataclass
class ResumeResult(_MappingMixin):
    ok: bool
    cut: str | None = None
    token: int | None = None
    drained_seq: int | None = None
    participants: tuple[str, ...] = ()
    agreed: int = 0
    error: str | None = None
    idempotent: bool = False

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["participants"] = list(self.participants)
        return data


@dataclass
class FenceStatus(_MappingMixin):
    fenced: bool
    admission_open: bool
    cut: str | None = None
    token: int | None = None
    drained_seq: int | None = None
    participants: tuple[str, ...] = ()
    active: int = 0
    released: tuple[str, ...] = ()
    token_counter: int = 0

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["participants"] = list(self.participants)
        data["released"] = list(self.released)
        return data


class FenceStore:
    """Directory-backed atomic JSON state with a lock file."""

    STATE_NAME = "state.json"
    LOCK_NAME = "fence.lock"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_path = self.root / self.STATE_NAME
        self.lock_path = self.root / self.LOCK_NAME
        self._thread_lock = threading.RLock()

    def _atomic_write(self, path: Path, data: dict[str, Any]) -> None:
        tmp = path.with_name(path.name + ".tmp")
        payload = json.dumps(data, sort_keys=True, indent=2) + "\n"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        try:
            directory_fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass

    @contextlib.contextmanager
    def lock(self) -> Iterator[None]:
        with self._thread_lock:
            fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT, 0o644)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def load(self) -> dict[str, Any]:
        with self.lock():
            if not self.state_path.exists():
                return {}
            try:
                with open(self.state_path, encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError(f"corrupt fence state in {self.state_path}: {error}") from error
            if not isinstance(data, dict):
                raise ValueError(f"invalid fence state in {self.state_path}")
            return data

    def save(self, state: dict[str, Any]) -> None:
        with self.lock():
            self._atomic_write(self.state_path, state)

    def clear(self) -> None:
        with self.lock(), contextlib.suppress(FileNotFoundError):
            self.state_path.unlink()


class AdmissionFence:
    """Thread-safe admission fence with optional durable state."""

    def __init__(
        self,
        *,
        participants: Sequence[str] | None = None,
        state_dir: str | Path | None = None,
        store: FenceStore | None = None,
        quorum: int | None = None,
        refusal_response: str = "busy",
        flush_callback: Callable[[], bool] | None = None,
        flush_timeout: float = 5.0,
        token_start: int = 0,
    ) -> None:
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._store = store or (FenceStore(state_dir) if state_dir is not None else None)
        self._participants: tuple[str, ...] = tuple(participants or ())
        self._participant_id: str | None = None
        self._quorum = quorum
        self._refusal_response = refusal_response
        self._flush_timeout = float(flush_timeout)
        self._flush_callback: Callable[[], bool] | None = flush_callback

        self._active: int = 0
        self._admission_open: bool = True
        self._fenced: bool = False
        self._cut: str | None = None
        self._token: int | None = None
        self._drained_seq: int | None = None
        self._quiesced_at: float | None = None
        self._released: set[str] = set()
        self._token_counter: int = int(token_start)
        self._idempotent_cuts: set[str] = set()
        self._quiescing: bool = False

        self._load_state()

    # ------------------------------------------------------------------ #
    # Construction helpers
    # ------------------------------------------------------------------ #
    def _load_state(self) -> None:
        if self._store is None:
            return
        try:
            exists = self._store.state_path.exists()
            state = self._store.load()
            if not state:
                if exists:
                    raise ValueError("empty fence state")
                return
            self._token_counter = int(state.get("token_counter", self._token_counter))
            released = state.get("released_cuts", [])
            if not isinstance(released, list):
                raise ValueError("released_cuts must be a list")
            self._released = {str(item) for item in released}
            participants = state.get("participants")
            if not isinstance(participants, list):
                raise ValueError("participants must be a list")
            # Stored participants take precedence over constructor participants
            # for idempotency and consistency with persisted state.
            self._participants = tuple(str(item) for item in participants)
            self._participant_id = state.get("participant_id")
            if self._participant_id is not None and not isinstance(self._participant_id, str):
                raise ValueError("invalid participant identity")
            fenced = state.get("fenced", False)
            if not isinstance(fenced, bool):
                raise ValueError("fenced must be a boolean")
            self._fenced = fenced
            cut = state.get("cut")
            self._cut = str(cut) if cut is not None else None
            token = state.get("token")
            self._token = None if token is None else int(token)
            seq = state.get("drained_seq")
            self._drained_seq = None if seq is None else int(seq)
            qa = state.get("quiesced_at")
            self._quiesced_at = None if qa is None else float(qa)
            self._admission_open = bool(state.get("admission_open", self._admission_open))
        except (OSError, TypeError, ValueError):
            # Unreadable or malformed durable state fails closed: refuse work
            # rather than silently reopening admission during a restore.
            self._admission_open = False
            self._fenced = True
            self._cut = None
            self._token = None
            self._drained_seq = None
            self._quiesced_at = None
            self._quiescing = False

    def _persist(self, **changes: Any) -> None:
        """Save a candidate transition before publishing it under the fence lock."""
        if self._store is None:
            return
        state = {
            "version": 1,
            "fenced": self._fenced,
            "admission_open": self._admission_open,
            "cut": self._cut,
            "token": self._token,
            "drained_seq": self._drained_seq,
            "participants": list(self._participants),
            "participant_id": self._participant_id,
            "quiesced_at": self._quiesced_at,
            "released_cuts": sorted(self._released),
            "token_counter": self._token_counter,
        }
        self._store.save({**state, **changes})

    # ------------------------------------------------------------------ #
    # Admission
    # ------------------------------------------------------------------ #
    def set_flush_callback(self, callback: Callable[[], bool] | None) -> None:
        with self._lock:
            self._flush_callback = callback

    @property
    def flush_callback(self) -> Callable[[], bool] | None:
        return self._flush_callback

    def close_admission(self) -> None:
        with self._lock:
            self._admission_open = False
            self._cond.notify_all()

    def open_admission(self) -> None:
        with self._lock:
            self._admission_open = True
            self._cond.notify_all()

    def admit(self, *args: Any, **kwargs: Any) -> AdmissionDecision:
        with self._lock:
            if self._fenced:
                return AdmissionDecision(
                    allowed=False,
                    response=self._refusal_response,
                    reason="fenced",
                    cut=self._cut,
                    token=self._token,
                    drained_seq=self._drained_seq,
                )
            if not self._admission_open:
                return AdmissionDecision(
                    allowed=False,
                    response=self._refusal_response,
                    reason="closed",
                    cut=self._cut,
                )
            return AdmissionDecision(allowed=True, response="ok", reason="ok")

    def begin(self) -> bool:
        with self._lock:
            if self._fenced or not self._admission_open:
                return False
            self._active += 1
            return True

    def end(self) -> None:
        with self._lock:
            if self._active > 0:
                self._active -= 1
            self._cond.notify_all()

    @contextlib.contextmanager
    def operation(self) -> Iterator[None]:
        if not self.begin():
            raise AdmissionClosedError("admission is closed")
        try:
            yield
        finally:
            self.end()

    @contextlib.contextmanager
    def admission(self) -> Iterator[None]:
        with self.operation():
            yield

    # ------------------------------------------------------------------ #
    # Drain / flush
    # ------------------------------------------------------------------ #
    def _normalize_deadline(self, deadline: Any, timeout: Any) -> float:
        now = time.monotonic()
        if deadline is not None:
            try:
                # `deadline` is an absolute monotonic timestamp; an expired
                # deadline means zero remaining budget, not a new relative wait.
                return float(deadline)
            except (TypeError, ValueError):
                return now + 5.0
        if timeout is not None:
            try:
                return now + max(0.0, float(timeout))
            except (TypeError, ValueError):
                return now + 5.0
        return now + 5.0

    def active_count(self) -> int:
        with self._lock:
            return self._active

    def drain(self, timeout: Any = None, *, deadline: Any = None) -> DrainResult:
        target = self._normalize_deadline(deadline, timeout)
        with self._lock:
            remaining = target - time.monotonic()
            if remaining <= 0:
                return DrainResult(ok=False, active=self._active, timed_out=True, error="deadline expired")
            if not self._cond.wait_for(lambda: self._active == 0, timeout=remaining):
                active = self._active
                return DrainResult(ok=False, active=active, timed_out=True, error="drain timeout")
            if time.monotonic() > target:
                return DrainResult(ok=False, active=0, timed_out=True, error="deadline expired")
            return DrainResult(ok=True, active=0, timed_out=False, error=None)

    def flush(
        self,
        callback: Callable[[], bool] | None = None,
        *,
        timeout: Any = None,
        deadline: Any = None,
    ) -> FlushResult:
        cb = callback if callback is not None else self._flush_callback
        if cb is None:
            return FlushResult(ok=True, error=None)
        target = self._normalize_deadline(deadline, timeout)
        remaining = max(0.0, target - time.monotonic())
        if remaining <= 0:
            return FlushResult(ok=False, error="flush timeout")
        result: dict[str, Any] = {"value": None, "error": None, "completed": False}

        def worker() -> None:
            try:
                result["value"] = cb()
                result["completed"] = True
            except BaseException as error:  # worker interruption is not durable completion
                result["error"] = f"{type(error).__name__}: {error}"

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        thread.join(remaining)
        if thread.is_alive():
            return FlushResult(ok=False, error="flush timeout")
        if result["error"] is not None:
            return FlushResult(ok=False, error=result["error"])
        if not result["completed"]:
            return FlushResult(ok=False, error="flush worker did not complete")
        value = result["value"]
        if value is False:
            return FlushResult(ok=False, error="flush returned false")
        return FlushResult(ok=True, error=None)

    # ------------------------------------------------------------------ #
    # Properties
    # ------------------------------------------------------------------ #
    @property
    def fenced(self) -> bool:
        with self._lock:
            return self._fenced

    @property
    def is_fenced(self) -> bool:
        return self.fenced

    @property
    def cut(self) -> str | None:
        with self._lock:
            return self._cut

    @property
    def token(self) -> int | None:
        with self._lock:
            return self._token

    @property
    def fence_token(self) -> int | None:
        return self.token

    @property
    def drained_seq(self) -> int | None:
        with self._lock:
            return self._drained_seq

    @property
    def drained_sequence(self) -> int | None:
        return self.drained_seq

    @property
    def participants(self) -> tuple[str, ...]:
        with self._lock:
            return self._participants

    # ------------------------------------------------------------------ #
    # Quiesce
    # ------------------------------------------------------------------ #
    def quiesce(
        self,
        cut: Any,
        drained_seq: Any = None,
        *,
        drained_sequence: Any = None,
        seq: Any = None,
        sequence: Any = None,
        deadline: Any = None,
        timeout: Any = None,
        participants: Sequence[str] | None = None,
        flush: Callable[[], bool] | None = None,
        token: int | None = None,
        **kwargs: Any,
    ) -> QuiesceResult:
        # Resolve aliases.
        if drained_seq is None:
            drained_seq = drained_sequence if drained_sequence is not None else (seq if seq is not None else sequence)
        if drained_seq is None:
            drained_seq = kwargs.get("drained") or kwargs.get("committed_seq") or kwargs.get("committed_sequence")
        if participants is None:
            participants = kwargs.get("participant_list") or kwargs.get("participant")
        if timeout is None and "timeout_seconds" in kwargs:
            timeout = kwargs.get("timeout_seconds")
        if cut is None:
            cut = kwargs.get("cut")
        if not isinstance(cut, str) or not cut.strip():
            return QuiesceResult(ok=False, cut=str(cut) if cut is not None else "", error="invalid cut")
        cut = cut.strip()
        try:
            drained_value = int(drained_seq)
        except (TypeError, ValueError):
            return QuiesceResult(ok=False, cut=cut, error="drained_seq must be an integer")
        if participants is not None:
            participants_tuple = tuple(str(item).strip() for item in participants if str(item).strip())
        else:
            participants_tuple = self._participants
        if not participants_tuple:
            participants_tuple = self._participants
        if len(set(participants_tuple)) != len(participants_tuple):
            return QuiesceResult(ok=False, cut=cut, error="duplicate participants")
        flush_cb = flush if flush is not None else self._flush_callback
        target_deadline = self._normalize_deadline(deadline, timeout)

        with self._lock:
            # Idempotent: already certified with this cut.
            if self._cut == cut and self._quiesced_at is not None and self._token is not None:
                return QuiesceResult(
                    ok=True,
                    cut=cut,
                    token=self._token,
                    drained_seq=self._drained_seq,
                    participants=self._participants,
                    active=self._active,
                    flushed=True,
                    timed_out=False,
                    idempotent=True,
                    error=None,
                )
            if cut in self._released:
                return QuiesceResult(
                    ok=False,
                    cut=cut,
                    participants=self._participants,
                    active=self._active,
                    error="cut already released",
                )
            if token is not None:
                try:
                    token = int(token)
                except (TypeError, ValueError, OverflowError):
                    return QuiesceResult(ok=False, cut=cut, error="token must be an integer")
                if token <= self._token_counter:
                    return QuiesceResult(
                        ok=False, cut=cut,
                        error="token must exceed the persisted token counter",
                    )
            if self._quiescing:
                return QuiesceResult(
                    ok=False,
                    cut=cut,
                    participants=self._participants,
                    active=self._active,
                    error="quiesce already in progress for a different cut",
                )
            # Different cut while closing/quiescing/fenced -> conflict.
            if self._cut is not None and self._cut != cut:
                return QuiesceResult(
                    ok=False,
                    cut=cut,
                    token=self._token,
                    drained_seq=self._drained_seq,
                    participants=self._participants,
                    active=self._active,
                    error="already closing or fenced with a different cut",
                )
            # Close admission and persist before draining so a crash during
            # quiesce cannot reopen admission on restart.
            self._admission_open = False
            self._participants = participants_tuple or self._participants
            if self._store is not None and self._participant_id is None:
                # Persist the identity at the source, not the position (or
                # destination path) of a possibly copied state file at resume.
                root = self._store.root.resolve()
                if len(self._participants) == 1:
                    self._participant_id = self._participants[0]
                elif root.name in self._participants:
                    self._participant_id = root.name
                elif not self._participants:
                    self._participant_id = str(root)
            # Remember cut for retry tracking.
            self._cut = cut
            self._cond.notify_all()
            self._persist()
            self._quiescing = True

        # Drain outside the lock wait (drain re-acquires lock internally).
        drain_result = self.drain(deadline=target_deadline)
        if not drain_result.ok:
            with self._lock:
                self._fenced = True
                self._quiescing = False
                # Preserve the last known token and drained_seq even on timeout.
                self._quiesced_at = time.time()  # mark timeout epoch
                self._persist()
            return QuiesceResult(
                ok=False,
                cut=cut,
                token=self._token,  # may be None if never set, but preserved
                drained_seq=self._drained_seq,  # may be None if never set
                participants=self._participants,
                active=drain_result.active,
                flushed=False,
                timed_out=True,
                error="drain timeout",
            )

        # Flush.
        flush_result = self.flush(flush_cb, deadline=target_deadline)
        if not flush_result.ok:
            with self._lock:
                self._fenced = True
                self._quiescing = False
                self._quiesced_at = None
                self._token = None
                self._drained_seq = None
                self._persist()
            return QuiesceResult(
                ok=False,
                cut=cut,
                token=None,
                drained_seq=None,
                participants=self._participants,
                active=0,
                flushed=False,
                timed_out=flush_result.error == "flush timeout",
                error=flush_result.error or "flush failed",
            )

        # Publish token.
        with self._lock:
            if not self._quiescing or self._cut != cut:
                return QuiesceResult(
                    ok=False, cut=cut, participants=self._participants,
                    error="fence ownership changed during quiesce",
                )
            self._quiescing = False
            new_token = self._token_counter + 1 if token is None else int(token)
            counter = max(self._token_counter, new_token)
            certified_at = time.time()
            self._persist(
                token=new_token, token_counter=counter, drained_seq=drained_value,
                fenced=True, quiesced_at=certified_at,
            )
            self._token_counter = counter
            self._token = new_token
            self._drained_seq = drained_value
            self._fenced = True
            self._quiesced_at = certified_at
            return QuiesceResult(
                ok=True,
                cut=cut,
                token=self._token,
                drained_seq=self._drained_seq,
                participants=self._participants,
                active=0,
                flushed=True,
                timed_out=False,
                idempotent=False,
                error=None,
            )

    # ------------------------------------------------------------------ #
    # Resume
    # ------------------------------------------------------------------ #
    def _collect_participant_values(
        self,
        participants: Sequence[str],
        tokens: Any,
        seqs: Any,
        state_dirs: Sequence[Any] | None,
        cut: str,
    ) -> tuple[dict[str, tuple[int, int]], str | None]:
        collected: dict[str, tuple[int, int]] = {}

        # State directories.
        if state_dirs:
            seen: set[str] = set()
            for directory in state_dirs:
                try:
                    store = FenceStore(directory)
                    state = store.load()
                except Exception as error:
                    return collected, f"could not read state dir {directory}: {error}"
                if not isinstance(state, dict):
                    return collected, f"invalid state in {directory}"
                if state.get("cut") != cut:
                    return collected, (
                        f"state dir {directory} belongs to cut {state.get('cut')}, not {cut}"
                    )
                pid = state.get("participant_id")
                # Legacy single-member records already identify their owner.
                members = state.get("participants")
                if pid is None and isinstance(members, list) and len(members) == 1:
                    pid = members[0]
                if not isinstance(pid, str) or not pid:
                    return collected, f"missing participant identity in {directory}"
                if pid in seen:
                    return collected, f"duplicate participant: {pid}"
                seen.add(pid)
                if participants and pid not in participants:
                    return collected, f"unknown participant: {pid}"
                token_value = state.get("token")
                seq_value = state.get("drained_seq")
                if token_value is None or seq_value is None:
                    continue
                try:
                    token_int = int(token_value)
                    seq_int = int(seq_value)
                except (TypeError, ValueError):
                    return collected, f"invalid token/seq in {directory}"
                collected[pid] = (token_int, seq_int)

        # Tokens mapping / sequence.
        token_map: dict[str, int] = {}
        seq_map: dict[str, int] = {}

        if isinstance(tokens, Mapping):
            for key, value in tokens.items():
                try:
                    token_map[str(key)] = int(value)
                except (TypeError, ValueError):
                    return collected, f"invalid token for {key}"
        elif isinstance(tokens, Sequence) and not isinstance(tokens, (str, bytes)):
            if participants:
                for index, value in enumerate(tokens):
                    if index >= len(participants):
                        break
                    try:
                        token_map[str(participants[index])] = int(value)
                    except (TypeError, ValueError):
                        return collected, f"invalid token at index {index}"
            else:
                for index, value in enumerate(tokens):
                    try:
                        token_map[f"p{index}"] = int(value)
                    except (TypeError, ValueError):
                        return collected, f"invalid token at index {index}"

        if isinstance(seqs, Mapping):
            for key, value in seqs.items():
                try:
                    seq_map[str(key)] = int(value)
                except (TypeError, ValueError):
                    return collected, f"invalid seq for {key}"
        elif isinstance(seqs, Sequence) and not isinstance(seqs, (str, bytes)):
            if participants:
                for index, value in enumerate(seqs):
                    if index >= len(participants):
                        break
                    try:
                        seq_map[str(participants[index])] = int(value)
                    except (TypeError, ValueError):
                        return collected, f"invalid seq at index {index}"
            else:
                for index, value in enumerate(seqs):
                    try:
                        seq_map[f"p{index}"] = int(value)
                    except (TypeError, ValueError):
                        return collected, f"invalid seq at index {index}"

        # Merge token_map + seq_map.
        # Only collect participants that have BOTH a token and a drained_seq.
        # Participants with only token or only seq are silently excluded so that
        # incomplete data does not silently skew quorum calculations.
        all_keys = set(token_map) | set(seq_map)
        for key in all_keys:
            if key in token_map and key in seq_map:
                collected[key] = (token_map[key], seq_map[key])

        # If tokens/seqs are aligned by position but keys mismatched, zip fallback.
        if not token_map and not seq_map and tokens is not None and seqs is not None:
            pass

        return collected, None

    def resume(
        self,
        cut: Any = None,
        participants: Sequence[str] | None = None,
        *,
        tokens: Any = None,
        seqs: Any = None,
        drained_seqs: Any = None,
        drained_seq: Any = None,
        state_dirs: Sequence[Any] | None = None,
        state_dir: Any = None,
        quorum: Any = None,
        timeout: Any = None,
        deadline: Any = None,
        **kwargs: Any,
    ) -> ResumeResult:
        # Aliases from kwargs.
        if cut is None:
            cut = kwargs.get("cut")
        if participants is None:
            for key in ("participant", "participant_list", "participants_list"):
                if key in kwargs:
                    participants = kwargs[key]
                    break
        if tokens is None:
            for key in (
                "participant_tokens",
                "participants_tokens",
                "partner_tokens",
                "partners_tokens",
                "token",
                "tokens_list",
            ):
                if key in kwargs:
                    tokens = kwargs[key]
                    break
        if seqs is None and drained_seqs is None and drained_seq is None:
            for key in (
                "participant_seqs",
                "participants_seqs",
                "partner_seqs",
                "partners_seqs",
                "partners_seq",
                "seq",
                "sequence",
                "seqs_list",
                "drained_seq_list",
            ):
                if key in kwargs:
                    seqs = kwargs[key]
                    break
        if drained_seqs is not None:
            seqs = drained_seqs
        if drained_seq is not None:
            seqs = drained_seq
        if state_dirs is None:
            if state_dir is not None:
                state_dirs = [state_dir]
            else:
                for key in ("state_dirs_list", "participant_state_dirs", "states", "dirs"):
                    if key in kwargs:
                        state_dirs = kwargs[key]
                        break
        if quorum is None:
            for key in ("quorum_size", "required", "min_participants"):
                if key in kwargs:
                    quorum = kwargs[key]
                    break

        # Resolve cut default.
        with self._lock:
            if cut is None:
                cut = self._cut
            if cut is None and self._released:
                # Maybe already resumed.
                cut = sorted(self._released)[-1]
        if not isinstance(cut, str) or not cut.strip():
            return ResumeResult(ok=False, error="invalid cut")
        cut = cut.strip()

        # Participants default.
        if participants is None:
            with self._lock:
                participants = self._participants
        participants_list = [str(item).strip() for item in (participants or []) if str(item).strip()]
        if not participants_list:
            with self._lock:
                participants_list = list(self._participants) if self._participants else []

        # Idempotent: already resumed.
        # Allow idempotent resume only when the cut was already released
        # (can resume any released cut without re-quiescing), or when the
        # fence was previously quiesced with this exact cut AND the stored
        # token/seq are still present (the later agreement checks will verify
        # participant data consistency, but the early return is safe because
        # the state is internally consistent).
        #
        # NOT allowed: fresh never-quiesced fence (self._fenced=False,
        # self._cut=None) resuming a new cut, which was the original bug.
        with self._lock:
            if cut in self._released:
                # Already released cut - idempotent resume always ok.
                token = self._token
                seq = self._drained_seq
                parts = self._participants or tuple(participants_list)
                return ResumeResult(
                    ok=True,
                    cut=cut,
                    token=token,
                    drained_seq=seq,
                    participants=parts,
                    agreed=len(parts) if parts else 0,
                    idempotent=True,
                    error=None,
                )
            if self._quiescing:
                return ResumeResult(ok=False, cut=cut, error="quiesce in progress")
            if not self._fenced:
                return ResumeResult(ok=False, cut=cut, error="not fenced")
            if self._cut != cut:
                return ResumeResult(ok=False, cut=cut, error="cut mismatch")
            if self._token is None or self._drained_seq is None:
                return ResumeResult(
                    ok=False, cut=cut, error="not certified: quiesce published no token"
                )
            stored_participants = self._participants

        # Membership is bound at quiesce: callers cannot shrink it at resume.
        if stored_participants and participants_list != list(stored_participants):
            return ResumeResult(
                ok=False, cut=cut,
                error="participant membership mismatch",
                participants=tuple(participants_list),
            )

        if state_dirs is not None and not isinstance(state_dirs, (list, tuple)):
            state_dirs = [state_dirs]

        collected, error = self._collect_participant_values(
            participants_list, tokens, seqs, state_dirs, cut
        )
        if error is not None:
            return ResumeResult(ok=False, cut=cut, error=error)

        # If no collected values but fence itself is fenced, use its own token/seq
        # as a participant entry when participants list is empty.
        with self._lock:
            if not collected and not state_dirs and not participants_list and self._fenced and self._token is not None and self._drained_seq is not None:
                collected.setdefault("self", (self._token, self._drained_seq))

        # Determine quorum.
        if quorum is None:
            with self._lock:
                quorum = self._quorum
        if quorum is None:
            quorum = len(participants_list) if participants_list else len(collected)
        try:
            quorum_value = int(quorum)
        except (TypeError, ValueError):
            return ResumeResult(ok=False, cut=cut, error="invalid quorum")
        if quorum_value < 1:
            quorum_value = 1

        if stored_participants:
            unknown = sorted(set(collected) - set(stored_participants))
            if unknown:
                return ResumeResult(
                    ok=False, cut=cut,
                    error=f"unknown participant(s): {', '.join(unknown)}",
                    participants=tuple(collected.keys()),
                )
        if len(collected) < quorum_value:
            return ResumeResult(
                ok=False,
                cut=cut,
                error=f"insufficient participants: {len(collected)} < {quorum_value}",
                agreed=len(collected),
            )

        distinct = {value for value in collected.values()}
        if len(distinct) != 1:
            return ResumeResult(
                ok=False,
                cut=cut,
                error="participant token/sequence mismatch",
                participants=tuple(collected.keys()),
                agreed=0,
            )

        agreed_token, agreed_seq = next(iter(distinct))

        # Local fence must agree when it carries a token.
        with self._lock:
            if self._fenced and self._token is not None and self._drained_seq is not None and (
                agreed_token, agreed_seq
            ) != (self._token, self._drained_seq):
                return ResumeResult(
                    ok=False,
                    cut=cut,
                    error="participant token/sequence mismatch",
                    agreed=0,
                )
            if not self._fenced or self._cut != cut or self._quiescing:
                return ResumeResult(ok=False, cut=cut, error="not fenced")

            # Keep validation, durable release and publication under one lock.
            members = tuple(participants_list) or self._participants
            self._persist(
                released_cuts=sorted(self._released | {cut}), fenced=False,
                admission_open=True, cut=None, token=None, drained_seq=None,
                quiesced_at=None, participants=list(members),
            )
            self._released.add(cut)
            self._fenced = False
            self._admission_open = True
            self._cut = None
            self._token = None
            self._drained_seq = None
            self._quiesced_at = None
            self._participants = members
            return ResumeResult(
                ok=True,
                cut=cut,
                token=agreed_token,
                drained_seq=agreed_seq,
                participants=self._participants if self._participants else tuple(collected.keys()),
                agreed=len(collected),
                idempotent=False,
                error=None,
            )

    # ------------------------------------------------------------------ #
    # Status
    # ------------------------------------------------------------------ #
    def status(self) -> FenceStatus:
        with self._lock:
            return FenceStatus(
                fenced=self._fenced,
                admission_open=self._admission_open,
                cut=self._cut,
                token=self._token,
                drained_seq=self._drained_seq,
                participants=self._participants,
                active=self._active,
                released=tuple(sorted(self._released)),
                token_counter=self._token_counter,
            )

    def reset(self, *, clear_store: bool = False) -> None:
        with self._lock:
            self._active = 0
            self._admission_open = True
            self._fenced = False
            self._cut = None
            self._token = None
            self._drained_seq = None
            self._quiesced_at = None
            self._released.clear()
            self._token_counter = 0
            self._quiescing = False
            if clear_store and self._store is not None:
                self._store.clear()
            self._persist()

    def close(self) -> None:
        # Alias for close_admission.
        self.close_admission()


# Backwards / alternate names.
FenceProtocol = AdmissionFence
Fence = AdmissionFence


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _parse_participants(value: Any) -> list[str] | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if "," in text:
        return [item.strip() for item in text.split(",") if item.strip()]
    if text.isdigit():
        count = int(text)
        return [f"p{i}" for i in range(count)]
    return [text]


def _parse_ints(value: Any) -> list[int] | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        try:
            return [int(item) for item in value]
        except (TypeError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    result: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            result.append(int(part))
        except ValueError:
            return None
    return result


def _parse_paths(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    text = str(value).strip()
    if not text:
        return None
    return [item.strip() for item in text.split(",") if item.strip()]


def _make_flush(command: str | None) -> Callable[[], bool] | None:
    if not command:
        return None

    def _flush() -> bool:
        try:
            completed = subprocess.run(
                command, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30
            )
            return completed.returncode == 0
        except Exception:
            return False

    return _flush


def _cli_quiesce(args: argparse.Namespace) -> int:
    state_dir = args.state
    cut = args.cut
    drained_seq = getattr(args, "drained_seq", None)
    if drained_seq is None:
        drained_seq = getattr(args, "drained_sequence", None)
    if drained_seq is None:
        drained_seq = getattr(args, "seq", None)
    if drained_seq is None:
        drained_seq = getattr(args, "sequence", None)
    if drained_seq is None:
        print("quiesce: --drained-seq is required", file=__import__("sys").stderr)
        return 2
    try:
        drained_value = int(drained_seq)
    except (TypeError, ValueError):
        print("quiesce: --drained-seq must be an integer", file=__import__("sys").stderr)
        return 2

    participants = _parse_participants(args.participants)
    FenceStore(state_dir)
    fence = AdmissionFence(participants=participants, state_dir=state_dir)
    timeout = args.timeout
    if timeout is None:
        timeout = 5.0
    try:
        timeout_value = float(timeout)
    except (TypeError, ValueError):
        print("quiesce: invalid timeout", file=__import__("sys").stderr)
        return 2
    deadline = time.monotonic() + max(0.0, timeout_value)
    flush_cmd = getattr(args, "flush", None)
    if flush_cmd is None:
        flush_cmd = getattr(args, "flush_cmd", None)
    if flush_cmd is None:
        flush_cmd = getattr(args, "checkpoint", None)
    flush_cb = _make_flush(flush_cmd)

    result = fence.quiesce(
        cut=cut,
        drained_seq=drained_value,
        participants=participants,
        deadline=deadline,
        flush=flush_cb,
    )
    print(json.dumps(result.as_dict(), sort_keys=True))
    return 0 if result.ok else 1


def _cli_resume(args: argparse.Namespace) -> int:
    state_dir = args.state
    cut = args.cut
    participants = _parse_participants(getattr(args, "participants", None))
    fence = AdmissionFence(participants=participants, state_dir=state_dir)

    tokens = None
    for attr in (
        "tokens",
        "participant_tokens",
        "participants_tokens",
        "partner_tokens",
        "partners_tokens",
        "token",
    ):
        value = getattr(args, attr, None)
        if value is not None:
            tokens = value
            break
    tokens = _parse_ints(tokens)

    seqs = None
    for attr in (
        "seqs",
        "participant_seqs",
        "participants_seqs",
        "partner_seqs",
        "partners_seqs",
        "partners_seq",
        "drained_seqs",
        "drained_seq_list",
    ):
        value = getattr(args, attr, None)
        if value is not None:
            seqs = value
            break
    seqs = _parse_ints(seqs)

    state_dirs = None
    for attr in ("state_dirs", "participant_state_dirs", "states"):
        value = getattr(args, attr, None)
        if value is not None:
            state_dirs = value
            break
    state_dirs = _parse_paths(state_dirs)

    quorum = getattr(args, "quorum", None)

    result = fence.resume(
        cut=cut,
        participants=participants,
        tokens=tokens,
        seqs=seqs,
        state_dirs=state_dirs,
        quorum=quorum,
    )
    print(json.dumps(result.as_dict(), sort_keys=True))
    return 0 if result.ok else 1


def _cli_status(args: argparse.Namespace) -> int:
    state_dir = args.state
    fence = AdmissionFence(state_dir=state_dir)
    status = fence.status()
    store = FenceStore(state_dir)
    try:
        raw_state: Any = store.load()
    except ValueError as error:
        raw_state = {"error": str(error)}
    data = {"state": raw_state, "status": status.as_dict()}
    print(json.dumps(data, sort_keys=True, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m virtax_flow.fence",
        description="Transactional admission fence for Fleet Cut.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    quiesce = sub.add_parser("quiesce", help="close admission, drain, flush, publish fence")
    quiesce.add_argument("--state", required=True, help="state directory")
    quiesce.add_argument("--cut", required=True, help="cut identifier")
    quiesce.add_argument("--participants", default=None, help="comma list or count")
    quiesce.add_argument("--drained-seq", "--drained-sequence", "--seq", "--sequence", dest="drained_seq", default=None)
    quiesce.add_argument("--timeout", type=float, default=5.0, help="seconds")
    for alias in ("--flush", "--flush-cmd", "--checkpoint"):
        quiesce.add_argument(alias, dest="flush", default=None)
    quiesce.set_defaults(func=_cli_quiesce)

    resume = sub.add_parser("resume", help="resume when participant tokens agree")
    resume.add_argument("--state", required=True, help="state directory")
    resume.add_argument("--cut", default=None, help="cut identifier")
    resume.add_argument("--participants", default=None, help="comma list or count")
    for alias in ("--tokens", "--token", "--participant-tokens", "--participants-tokens", "--partner-tokens", "--partners-tokens"):
        resume.add_argument(alias, dest="tokens", default=None)
    for alias in ("--seqs", "--participant-seqs", "--participants-seqs", "--partner-seqs", "--partners-seqs", "--partners-seq", "--drained-seqs", "--drained-seq-list"):
        resume.add_argument(alias, dest="seqs", default=None)
    for alias in ("--state-dirs", "--participant-state-dirs", "--states"):
        resume.add_argument(alias, dest="state_dirs", default=None)
    resume.add_argument("--quorum", type=int, default=None, help="required agreeing participants")
    resume.set_defaults(func=_cli_resume)

    status = sub.add_parser("status", help="show fence state")
    status.add_argument("--state", required=True, help="state directory")
    status.set_defaults(func=_cli_status)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 2
    try:
        return int(func(args))
    except SystemExit:
        raise
    except Exception as error:  # pragma: no cover - defensive
        print(f"fence: {error}", file=__import__("sys").stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
