import threading
import time

import pytest

import virtax_flow
from virtax_flow._events import Follower
from virtax_flow.testing.fake import _machine_of


def test_a_stream_timeout_is_not_the_caller_deadline():
    def stream():
        raise TimeoutError("the socket timed out")
        yield

    follower = Follower(stream())
    with pytest.raises(TimeoutError) as caught:
        follower.next(timeout=1)
    assert type(caught.value) is TimeoutError, "not the follower's own deadline"
    with pytest.raises(StopIteration):
        follower.next(timeout=0.1)


def test_next_after_the_end_raises_stop_iteration():
    follower = Follower(iter([1]))
    assert follower.next(timeout=1) == 1
    with pytest.raises(StopIteration):
        follower.next(timeout=1)
    with pytest.raises(StopIteration):
        follower.next(timeout=0.1)


def test_close_joins_a_cancelled_stream():
    class Stream:
        def __init__(self):
            self.stop = threading.Event()

        def __iter__(self):
            return self

        def __next__(self):
            self.stop.wait(5)
            raise StopIteration

        def cancel(self):
            self.stop.set()

    follower = Follower(Stream())
    follower.close()
    assert not follower._thread.is_alive()


def test_closing_watch_after_the_first_state_closes_its_stream(client, machine, monkeypatch):
    closed = []
    real = Follower.close

    def counted(self):
        closed.append(True)
        real(self)

    monkeypatch.setattr(Follower, "close", counted)
    changes = client.machine.watch(machine.id)
    assert next(changes).phase == "running"
    changes.close()
    assert closed, "the stream must close even when the caller stops at the first state"


def test_events_history_and_follow(client, machine):
    history = list(client.cluster.events(machine=machine.id, after=0, follow=False))
    assert history
    assert all(event.at for event in history)


def test_until_waits_for_a_later_phase(client, machine):
    threading.Timer(0.2, lambda: client.machine.stop(machine.id)).start()
    stopped = client.machine.until(machine.id, "stopped", timeout=5)
    assert stopped.phase == "stopped"
    assert stopped.wanted == "stopped"


def test_until_times_out(client, machine):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.until(machine.id, "hibernated", timeout=0.3)
    assert caught.value.code == "timed-out"


def test_watch_sees_changes(client, machine):
    changes = client.machine.watch(machine.id, timeout=5)
    try:
        assert next(changes).phase == "running"
        client.machine.pause(machine.id)
        assert next(changes).phase == "paused"
    finally:
        changes.close()


def test_leader_reads_the_leadership_stream(client):
    leader = client.cluster.leader(timeout=5)
    assert leader.leader.name


def test_until_survives_the_event_stream_ending(client, cluster, machine):
    # The next stream ends before it sends anything, as a restarted node's would.
    cluster.cut_events_once(0)
    threading.Timer(0.2, lambda: client.machine.stop(machine.id)).start()
    stopped = client.machine.until(machine.id, "stopped", timeout=5)
    assert stopped.phase == "stopped"


def test_events_resumes_from_the_last_event_without_gaps(client, cluster, machine):
    history = client.cluster.events(machine=machine.id, after=0, follow=False)
    first = next(history)
    history.close()

    # End the first stream after one event; the client must reopen from it.
    cluster.cut_events_once(1)

    def later():
        client.machine.pause(machine.id)
        client.machine.resume(machine.id)
        finished.set()

    finished = threading.Event()
    threading.Timer(0.2, later).start()
    seen = []
    expected = None
    stream = client.cluster.events(machine=machine.id, after=first.at, resume=True, timeout=5)
    try:
        for event in stream:
            seen.append(event.at)
            if finished.is_set():
                if expected is None:
                    with cluster._lock:
                        expected = [
                            each.at
                            for each in cluster._events
                            if each.at > first.at and _machine_of(each) == machine.id
                        ]
                if len(seen) >= len(expected):
                    break
    finally:
        stream.close()
    with cluster._lock:
        if expected is None:
            expected = [
                event.at
                for event in cluster._events
                if event.at > first.at and _machine_of(event) == machine.id
            ]
    assert seen == expected, "the resumed stream matches the fake's event log, with no gap"
    assert seen == sorted(set(seen)), "events must arrive once, in order"
    assert seen[0] < seen[1]


def test_until_waits_through_a_scheduled_start(client, cluster, machine):
    client.machine.stop(machine.id)
    cluster.phase_delay = 0.3
    client.machine.start(machine.id)
    began = time.monotonic()
    running = client.machine.until(machine.id, "running", timeout=5)
    assert running.phase == "running"
    assert time.monotonic() - began >= 0.2, "it really waited for the event"


def test_until_reports_a_called_off_start(client, cluster, machine):
    client.machine.stop(machine.id)
    cluster.phase_delay = 2.0
    client.machine.start(machine.id)
    client.machine.stop(machine.id)          # calls the start off
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.until(machine.id, "running", timeout=5)
    assert caught.value.code == "called-off"
    assert caught.value.failure.fields["doing"] == "start"


def test_wake_after_hibernate_waits_for_the_event(client, cluster, machine):
    cluster.phase_delay = 0.25
    client.machine.hibernate(machine.id)
    assert client.machine.until(machine.id, "hibernated", timeout=5).phase == "hibernated"

    began = time.monotonic()
    client.machine.wake(machine.id)
    running = client.machine.until(machine.id, "running", timeout=5)
    assert running.phase == "running"
    assert time.monotonic() - began >= 0.15, "until waited for the wake event"


def test_waiting_says_why_the_phase_is_not_there(client, cluster, machine):
    client.machine.stop(machine.id)
    cluster.phase_delay = 0.3
    client.machine.start(machine.id)
    now = client.machine.get(machine.id)
    assert now.waiting, "the cluster says why it is not running yet"
    running = client.machine.until(machine.id, "running", timeout=5)
    assert running.phase == "running"
    assert running.waiting is None


def test_a_watch_keeps_up_with_changes_from_another_thread(client, machine):
    history = list(client.cluster.events(machine=machine.id, after=0, follow=False))
    after = history[-1].at

    def change():
        for _ in range(3):
            client.machine.pause(machine.id)
            client.machine.resume(machine.id)

    producer = threading.Thread(target=change)
    producer.start()
    seen = []
    try:
        for event in client.cluster.events(
            machine=machine.id, after=after, follow=True, resume=True
        ):
            seen.append(event.at)
            if len(seen) == 6:
                break
    finally:
        producer.join(10)
    assert seen == sorted(seen), "events arrive in order"
    assert len(set(seen)) == 6, "and once each"


def test_concurrent_creates(client):
    made = []
    lock = threading.Lock()

    def create():
        value = client.network.create(name="many").id
        with lock:
            made.append(value)

    threads = [threading.Thread(target=create) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert len(made) == 8
    assert len(set(made)) == 8, "every call got its own id"


def test_the_follower_buffer_is_bounded():
    class Endless:
        def __init__(self):
            self.stop = threading.Event()

        def __iter__(self):
            return self

        def __next__(self):
            if self.stop.is_set():
                raise StopIteration
            return 1

        def cancel(self):
            self.stop.set()

    follower = Follower(Endless())
    time.sleep(0.2)
    assert follower._queue.qsize() <= follower._queue.maxsize
    follower.close()
    assert not follower._thread.is_alive()


def test_events_timeout_bounds_the_resume(client, machine):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        list(
            client.cluster.events(
                machine=machine.id, follow=True, resume=True, timeout=0.3
            )
        )
    assert caught.value.code == "timed-out"


async def test_async_events_timeout_bounds_the_resume(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        [event async for event in aclient.cluster.events(
            machine=machine.id, follow=True, resume=True, timeout=0.3
        )]
    assert caught.value.code == "timed-out"


def test_closing_the_leadership_stream_cancels_it(client, monkeypatch):
    class Call:
        canceled = False

        def __iter__(self):
            yield object()

        def cancel(self):
            self.canceled = True

    call = Call()
    monkeypatch.setattr(client._cluster, "Leadership", lambda *args, **options: call)
    stream = client.cluster.leadership()
    next(stream)
    stream.close()
    assert call.canceled


def test_watch_does_not_drop_a_change_when_get_is_stale(client, machine, monkeypatch):
    changes = client.machine.watch(machine.id, timeout=1)
    try:
        running = next(changes)
        real = client.machine.get
        calls = 0

        def stale_once(machine_id):
            nonlocal calls
            calls += 1
            return running if calls == 1 else real(machine_id)

        # The next read after the event is stale; the loop must ask again.
        monkeypatch.setattr(client.machine, "get", stale_once)
        client.machine.pause(machine.id)
        assert next(changes).phase == "paused"
    finally:
        changes.close()


def test_a_called_off_for_another_phase_does_not_abort_a_wait(client, cluster, machine):
    client.machine.stop(machine.id)
    cluster.phase_delay = 0.3
    client.machine.start(machine.id)
    client.machine.stop(machine.id)          # calls the start off
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.until(machine.id, "running", timeout=2)
    assert caught.value.code == "called-off"

    # That called-off was about running; waiting for stopped is not it.
    assert client.machine.until(machine.id, "stopped", timeout=5).phase == "stopped"


def test_an_always_ending_stream_does_not_spin(client, machine, monkeypatch):
    opens = 0

    def empty(*args, **options):
        nonlocal opens
        opens += 1
        return iter(())

    monkeypatch.setattr(client._cluster, "Events", empty)
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.until(machine.id, "hibernated", timeout=0.3)
    assert caught.value.code == "timed-out"
    assert opens < 20, "a flapping stream is reopened with a pause, not in a hot loop"


def test_watch_timeout_covers_the_first_state(client, machine, monkeypatch):
    def slow(machine_id, timeout=None):
        raise virtax_flow.VirtaxError(
            virtax_flow.Failure("unavailable", "deadline-exceeded", "too late")
        )

    monkeypatch.setattr(client.machine, "_get", slow)
    assert list(client.machine.watch(machine.id, timeout=0.1)) == []


async def test_async_watch_timeout_covers_the_first_state(aclient, monkeypatch):
    async def slow(machine_id, timeout=None):
        raise virtax_flow.VirtaxError(
            virtax_flow.Failure("unavailable", "deadline-exceeded", "too late")
        )

    monkeypatch.setattr(aclient.machine, "_get", slow)
    seen = [each async for each in aclient.machine.watch("mch_0000000000000000000", timeout=0.1)]
    assert seen == []


def test_until_survives_an_aborted_event_stream(client, cluster, machine):
    # A crashed control node aborts the RPC; a restarted one ends it cleanly.
    cluster.abort_events_once(0)
    threading.Timer(0.2, lambda: client.machine.stop(machine.id)).start()
    stopped = client.machine.until(machine.id, "stopped", timeout=5)
    assert stopped.phase == "stopped"


def test_a_reopen_without_a_cursor_does_not_scan_history(
    client, cluster, machine, monkeypatch
):
    for _ in range(20):
        client.machine.pause(machine.id)
        client.machine.resume(machine.id)
    cluster.cut_events_once(0)

    calls = []
    real = client.machine._get

    def counted(*args, **options):
        calls.append(True)
        return real(*args, **options)

    monkeypatch.setattr(client.machine, "_get", counted)
    threading.Timer(0.2, lambda: client.machine.stop(machine.id)).start()
    assert client.machine.until(machine.id, "stopped", timeout=5).phase == "stopped"
    assert len(calls) < 10, "the reopen starts now; it does not replay the log"


def test_watch_timeout_bounds_a_later_state_read(client, machine, monkeypatch):
    calls = 0
    real = client.machine._get

    def slow(machine_id, timeout=None):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise virtax_flow.VirtaxError(
                virtax_flow.Failure("unavailable", "timed-out", "too late")
            )
        return real(machine_id, timeout=timeout)

    monkeypatch.setattr(client.machine, "_get", slow)
    changes = client.machine.watch(machine.id, timeout=5)
    try:
        assert next(changes).phase == "running"
        assert next(changes, None) is None
    finally:
        changes.close()
    assert calls == 2, "the later read was bounded by the same deadline"
