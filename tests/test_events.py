import threading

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
