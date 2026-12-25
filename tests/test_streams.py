"""The long-tail streams: logs, join, call, tunnel and console."""

import queue
import threading

import pytest

import virtax_flow
from virtax_flow._pb.virtax.control import inside_pb2
from virtax_flow.client import Process


def test_logs_show_what_the_command_wrote(client, machine):
    client.machine.exec(machine.id, ["echo", "hello"])
    client.machine.exec(machine.id, ["cat", "/nope"])
    lines = [each.line for each in client.machine.logs(machine.id)]
    assert "hello" in lines
    assert any(line.startswith("cat:") for line in lines)

    tail = list(client.machine.logs(machine.id, tail=1))
    assert len(tail) == 1


def test_logs_follows_new_lines(client, machine):
    from contextlib import suppress

    from virtax_flow.errors import VirtaxError

    stream = client.machine.logs(machine.id, follow=True)

    def later():
        # The timer may fire after fixture teardown under heavy CPU load.
        with suppress(VirtaxError):
            client.machine.exec(machine.id, ["echo", "later"])

    timer = threading.Timer(0.2, later)
    timer.start()
    try:
        assert next(stream).line == "later"
    finally:
        stream.close()
        timer.join(timeout=2.0)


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

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.join(machine.id, "missing")
    assert caught.value.code == "no-such-exec"


def test_console_round_trip(client, machine):
    with client.machine.console(machine.id) as console:
        console.write(b"hello serial\n")
        assert next(iter(console.read())) == b"hello serial\n"


async def test_the_async_long_tail(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    await aclient.machine.exec(machine.id, ["echo", "async hello"])
    lines = [line.line async for line in aclient.machine.logs(machine.id)]
    assert "async hello" in lines

    assert await aclient.machine.call(machine.id, "echo", "/virtax.echo.Echo/Say", b"hi") == b"hi"
    assert await aclient.machine.tunnel(machine.id, port=5432, input=b"ping") == b"ping"

    await aclient.machine.exec(machine.id, ["sleep", "60"], keep=True, as_name="job")
    joined = await aclient.machine.join(machine.id, "job")
    assert joined.ok
    assert "joined job" in joined.text

    updated = await aclient.machine.environment(machine.id, env={"A": "b"})
    assert updated.raw.inside.environment.env["A"].value == "b"
    served = await aclient.machine.services(machine.id, [("echo", None)])
    assert served.raw.inside.services[0].service == "echo"

    console = await aclient.machine.console(machine.id)
    async with console:
        await console.write(b"serial\n")
        assert await anext(console.read()) == b"serial\n"


def test_environment_and_services(client, machine):
    updated = client.machine.environment(
        machine.id,
        env={"LOG_LEVEL": "debug", "TOKEN": client.secret.ref("sto_0123456789", "token")},
        files=[{"path": "/run/token", "secret": client.secret.ref("sto_0123456789", "token"), "mode": 0o600}],
    )
    assert updated.id == machine.id
    environment = updated.raw.inside.environment
    assert environment.env["LOG_LEVEL"].value == "debug"
    assert environment.env["TOKEN"].secret.name == "token"
    assert environment.files[0].mode == 0o600

    served = client.machine.services(machine.id, [("echo", {"greeting": "hi"})])
    assert served.raw.inside.services[0].service == "echo"
    assert served.raw.inside.services[0].config == '{"greeting": "hi"}'

    none = client.machine.services(machine.id)
    assert list(none.raw.inside.services) == []


async def test_async_environment_and_services(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    updated = await aclient.machine.environment(machine.id, env={"A": "b"})
    assert updated.raw.inside.environment.env["A"].value == "b"
    served = await aclient.machine.services(machine.id, [("echo", None)])
    assert served.raw.inside.services[0].service == "echo"


def test_a_finished_command_stops_its_input_feeder(client):
    class Call:
        def __iter__(self):
            yield inside_pb2.Written(exited=inside_pb2.Exited(code=0))

    outgoing: queue.Queue = queue.Queue()
    process = Process(Call(), outgoing, client)
    assert len(list(process.read())) == 1
    assert process._ended
    assert outgoing.get_nowait() is None


def test_a_stream_handler_echoes_stdin_before_it_closes(client, machine):
    from virtax_flow.testing import control

    def echo_stream(command, chunks, placed):
        for piece in chunks:
            yield {"output": b"echo:" + piece}
        yield {"code": 0}

    with control(stream_handler=echo_stream) as cluster:
        connected = virtax_flow.connect(cluster.endpoint, api_key="test")
        try:
            boot = connected.image.oci("docker.io/library/busybox:1.37")
            target = connected.machine.create(boot.id, wait=True)
            process = connected.machine.spawn(target.id, ["interactive"])
            reader = process.read()
            process.write(b"one\n")
            first = next(reader)
            assert first.output == b"echo:one\n"
            process.write(b"two\n")
            second = next(reader)
            assert second.output == b"echo:two\n"
            process.end()
            assert process.wait().ok
        finally:
            connected.close()
