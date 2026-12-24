"""Points capture modelled processes and sockets, not only files."""

from virtax_flow import bisect, connect
from virtax_flow.testing import Control, StatefulGuest


def _setup():
    guest = StatefulGuest()
    cluster = Control(exec_handler=guest.handler)
    guest.bind(cluster)
    client = connect(cluster.endpoint, api_key="test")
    return cluster, guest, client


def test_a_point_captures_processes_and_sockets_and_fork_resumes_them():
    cluster, _guest, client = _setup()
    try:
        boot = client.image.oci("docker.io/library/busybox:1.37")
        base = client.machine.create(boot.id, wait=True)
        assert client.machine.exec(base.id, ["spawn", "worker"]).ok
        assert client.machine.exec(base.id, ["listen", "8080"]).ok
        point = client.machine.capture(base.id, wait=True)
        assert cluster._point_state[point.id]["processes"] == {"worker": "running"}
        assert cluster._point_state[point.id]["sockets"] == {8080: "listening"}

        fork = client.machine.fork(base.id)
        assert cluster._processes[fork.id] == {"worker": "running"}
        assert cluster._sockets[fork.id] == {8080: "listening"}
        assert client.machine.exec(fork.id, ["live", "worker"]).ok
        assert client.machine.exec(fork.id, ["listening", "8080"]).ok

        # Divergence on the fork does not affect the original.
        assert client.machine.exec(fork.id, ["kill", "worker"]).ok
        assert not client.machine.exec(fork.id, ["live", "worker"]).ok
        assert client.machine.exec(base.id, ["live", "worker"]).ok
    finally:
        client.close()
        cluster.close()


def test_bisect_finds_a_bad_step_in_process_and_socket_state():
    cluster, _guest, client = _setup()
    try:
        boot = client.image.oci("docker.io/library/busybox:1.37")
        base = client.machine.create(boot.id, wait=True)
        assert client.machine.exec(base.id, ["spawn", "worker"]).ok
        assert client.machine.exec(base.id, ["listen", "8080"]).ok
        steps = [
            ["spawn", "cache"],
            ["listen", "9090"],
            ["spawn", "reporter"],
            ["kill", "worker"],   # step 4 breaks the process/socket check
            ["close", "9090"],
            ["spawn", "logger"],
        ]
        result = bisect(
            client,
            steps,
            ["healthy-live"],
            from_=base.id,
        )
        assert result.first_bad == 4
        assert result.confirmed is True
    finally:
        client.close()
        cluster.close()
