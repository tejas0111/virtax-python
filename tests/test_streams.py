"""The long-tail streams: logs, join, call, tunnel and console."""

import threading

import pytest

import virtax


def test_logs_show_what_the_command_wrote(client, machine):
    client.machine.exec(machine.id, ["echo", "hello"])
    client.machine.exec(machine.id, ["cat", "/nope"])
    lines = [each.line for each in client.machine.logs(machine.id)]
    assert "hello" in lines
    assert any(line.startswith("cat:") for line in lines)

    tail = list(client.machine.logs(machine.id, tail=1))
    assert len(tail) == 1


def test_logs_follows_new_lines(client, machine):
    stream = client.machine.logs(machine.id, follow=True)
    threading.Timer(0.2, lambda: client.machine.exec(machine.id, ["echo", "later"])).start()
    try:
        assert next(stream).line == "later"
    finally:
        stream.close()


def test_call_goes_to_a_guest_service(client, machine):
    answer = client.machine.call(machine.id, "echo", "/virtax.echo.Echo/Say", b"hello")
    assert answer == b"hello"


def test_tunnel_sends_and_answers_bytes(client, machine):
    assert client.machine.tunnel(machine.id, port=5432, input=b"ping") == b"ping"


def test_join_a_kept_exec(client, machine):
    client.machine.exec(machine.id, ["sleep", "60"], keep=True, as_name="job")
    result = client.machine.join(machine.id, "job")
    assert result.ok
    assert "joined job" in result.text

    with pytest.raises(virtax.VirtaxError) as caught:
        client.machine.join(machine.id, "missing")
    assert caught.value.code == "no-such-exec"


def test_console_round_trip(client, machine):
    console = client.machine.console(machine.id)
    try:
        console.write(b"hello serial\n")
        assert next(iter(console.read())) == b"hello serial\n"
    finally:
        console.close()
