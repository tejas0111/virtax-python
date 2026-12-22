import threading
import time

import pytest

import virtax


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
    with pytest.raises(virtax.VirtaxError) as caught:
        client.machine.until(machine.id, "hibernated", timeout=0.3)
    assert caught.value.code == "timed-out"


def test_watch_sees_changes(client, machine):
    threading.Timer(0.2, lambda: client.machine.pause(machine.id)).start()
    seen = []
    for now in client.machine.watch(machine.id, timeout=5):
        seen.append(now.phase)
        if now.phase == "paused":
            break
    assert seen[0] == "running"
    assert seen[-1] == "paused"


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

    threading.Timer(0.2, later).start()
    seen = []
    stream = client.cluster.events(machine=machine.id, after=first.at, resume=True)
    try:
        for event in stream:
            seen.append(event.at)
            if len(seen) == 2:
                break
    finally:
        stream.close()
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
    with pytest.raises(virtax.VirtaxError) as caught:
        client.machine.until(machine.id, "running", timeout=5)
    assert caught.value.code == "called-off"
    assert caught.value.failure.fields["doing"] == "start"


def test_wake_after_hibernate_waits_for_the_event(client, cluster, machine):
    cluster.phase_delay = 0.25
    client.machine.hibernate(machine.id)
    assert client.machine.until(machine.id, "hibernated", timeout=5).phase == "hibernated"

    client.machine.wake(machine.id)
    began = time.monotonic()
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
