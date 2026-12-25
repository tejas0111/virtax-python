"""End-to-end flows against the fake control plane, over real gRPC."""

import dataclasses
import time

import pytest

import virtax_flow
from virtax_flow.testing import Control


def test_the_quickstart_flow(client):
    network = client.network.create(name="web")
    assert network.id.startswith("net_")
    boot = client.image.oci("docker.io/library/busybox:1.37")
    assert boot.ready
    machine = client.machine.create(
        boot.id,
        args=["httpd", "-f", "-p", "8080"],
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    assert machine.phase == "running"
    assert machine.kind == "oci"
    assert client.machine.get(machine.id).name == machine.name
    assert machine.id in [each.id for each in client.machine.list()]

    port = client.port.allocate(
        "public", "tcp", to=(machine.id, "eth0", 8080), name="web"
    )
    assert port.to == machine.id
    assert port.net == "eth0"
    assert port.inside == 8080
    assert port.port >= 2000
    assert [each.id for each in client.port.list(machine=machine.id)] == [port.id]
    client.port.release(port.id)
    assert client.port.list() == []


def test_exec_and_exit_codes(client, machine):
    result = client.machine.exec(machine.id, ["echo", "hi"], input=b"ping")
    assert result.ok
    assert result.text == "hi\n"

    result = client.machine.exec(machine.id, ["cat", "/nope"])
    assert result.code == 1
    assert "No such file" in result.error_text


def test_files_round_trip(client, machine):
    client.machine.fs.write(machine.id, "/etc/app.conf", "port=8080\n", mode=0o600)
    assert client.machine.fs.read_text(machine.id, "/etc/app.conf") == "port=8080\n"
    assert b"".join(client.machine.fs.read(machine.id, "/etc/app.conf")) == b"port=8080\n"

    entry = client.machine.fs.stat(machine.id, "/etc/app.conf")
    assert entry.size == len("port=8080\n")
    assert entry.mode == 0o600
    assert [each.path for each in client.machine.fs.list(machine.id, "/etc")] == [
        b"/etc/app.conf"
    ]

    client.machine.fs.mkdir(machine.id, "/var/log/app")
    client.machine.fs.rename(machine.id, "/etc/app.conf", "/etc/app.old")
    assert client.machine.fs.read_text(machine.id, "/etc/app.old") == "port=8080\n"
    client.machine.fs.remove(machine.id, "/etc/app.old")
    assert list(client.machine.fs.list(machine.id, "/etc")) == []


def test_points_and_forking(client, machine):
    point = client.machine.capture(machine.id, name="before-change", wait=True)
    assert point.ready
    assert point.of == machine.id
    assert "boot" in point.disks
    assert point.id in [each.id for each in client.point.list(of=machine.id)]

    fork = client.machine.fork(machine.id, name="branch")
    assert fork.id != machine.id
    assert fork.phase == "running"
    # The fork has its own boot disk copy: a point of it freezes a different disk.
    fork_point = client.machine.capture(fork.id, wait=True)
    assert fork_point.disks["boot"] != point.disks["boot"]


def test_hibernate_and_wake(client, machine):
    client.machine.hibernate(machine.id)
    assert client.machine.get(machine.id).phase == "hibernated"
    client.machine.wake(machine.id)
    assert client.machine.get(machine.id).phase == "running"


def test_remove_leaves_disks_unless_asked(client, machine):
    client.machine.stop(machine.id)
    answer = client.machine.remove(machine.id)
    assert answer.removed == machine.id
    assert len(answer.left) == 1
    client.disk.remove(answer.left[0])


def test_spawn_writes_and_waits(client, machine):
    process = client.machine.spawn(machine.id, ["echo", "hi"])
    process.end()
    result = process.wait()
    assert result.ok
    assert result.text == "hi\n"


def test_grace_is_seconds(client, machine):
    # The API takes seconds (cli/src/machine.rs: Duration::from_secs).
    answer = client.machine.stop(machine.id, grace=10)
    assert answer.wanted == 0  # PHASE_STOPPED


def test_branches_fork_one_point_many_ways(client, machine):
    with client.machine.branches(machine.id, count=2, name="try") as branches:
        assert len(branches) == 2
        assert {each.id for each in branches}.isdisjoint({machine.id})
        client.machine.fs.write(branches[0].id, "/who", "a")
        client.machine.fs.write(branches[1].id, "/who", "b")
        assert client.machine.fs.read_text(branches[0].id, "/who") == "a"
        assert client.machine.fs.read_text(branches[1].id, "/who") == "b"
    for one in branches:
        with pytest.raises(virtax_flow.VirtaxError):
            client.machine.get(one.id)


def test_hotplug_egress_and_names(client, machine):
    data = client.disk.create(1024**3, name="data", wait=True)
    plugged = client.machine.plug(
        machine.id, client.machine.device.block("data", data.id, mount_at="/data")
    )
    assert plugged.id == machine.id
    assert client.machine.unplug(machine.id, "data").id == machine.id
    assert client.machine.egress(machine.id, "eth0", "deny 0.0.0.0/0 tcp 25").id == machine.id
    assert client.machine.names(machine.id, "eth0", ["api", "web"]).id == machine.id


def test_image_and_point_waits_under_real_timing(client, cluster):
    cluster.ready_delay = 0.25
    began = time.monotonic()
    disk = client.image.oci("docker.io/library/busybox:1.37")
    assert disk.ready
    assert time.monotonic() - began >= 0.15, "image.oci waited for Disk/Ready"

    machine = client.machine.create(disk.id, wait=True)
    began = time.monotonic()
    point = client.machine.capture(machine.id, name="timed", wait=True)
    assert point.ready
    assert time.monotonic() - began >= 0.15, "capture(wait=True) waited for Point/Ready"


def test_a_disk_that_cannot_be_ready_fails_the_wait(client, cluster):
    cluster.fail_next_disk("the image could not be fetched")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.image.oci("docker.io/library/nope:1")
    assert caught.value.code == "disk-failed"
    assert "could not be fetched" in str(caught.value)


def test_a_point_that_cannot_be_ready_fails_the_wait(client, cluster, machine):
    cluster.fail_next_point("no room in the pool")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.capture(machine.id, wait=True)
    assert caught.value.code == "point-failed"
    assert caught.value.failure.fields["point"].startswith("pnt_")


def test_move_takes_time_and_arrives(client, cluster, machine):
    cluster.move_delay = 0.3
    moved = client.machine.move(machine.id)
    assert moved.on == machine.on
    assert moved.raw.moving, "the move is under way, not done"
    assert moved.arriving == machine.on, "it says where it is arriving from"
    deadline = time.monotonic() + 5
    now = moved
    while time.monotonic() < deadline:
        now = client.machine.get(machine.id)
        if now.on != machine.on:
            break
        time.sleep(0.05)
    assert now.on != machine.on
    assert not now.raw.moving
    assert now.arriving is None


def test_hibernate_waits_for_its_phase(client, cluster, machine):
    cluster.phase_delay = 0.25
    client.machine.hibernate(machine.id)
    began = time.monotonic()
    saved = client.machine.until(machine.id, "hibernated", timeout=5)
    assert saved.phase == "hibernated"
    assert time.monotonic() - began >= 0.15, "until waited for the phase event"
    client.machine.wake(machine.id)


def test_remove_with_disks_boot_removes_the_boot_disk(client, machine):
    client.machine.stop(machine.id)
    answer = client.machine.remove(machine.id, disks="boot")
    assert answer.left
    with pytest.raises(virtax_flow.VirtaxError):
        client.disk.get(answer.left[0])


def test_moving_reports_the_steps(client, cluster, machine):
    cluster.move_delay = 0.4
    client.machine.move(machine.id)
    steps = [progress.step for progress in client.machine.moving(machine.id)]
    assert steps[0] == 0, "preparing"
    assert 1 in steps, "copying memory"
    assert steps[-1] == 3, "done"


def test_allocate_a_specific_port(client, machine):
    port = client.port.allocate(
        "public", "tcp", to=(machine.id, "eth0", 8080), port=25565, name="minecraft"
    )
    assert port.port == 25565
    with pytest.raises(virtax_flow.VirtaxError):
        client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080), port=25565)


def test_allocate_a_port_span(client, machine):
    first = client.port.allocate(
        "public", "tcp", to=(machine.id, "eth0", 80), port=(30000, 30010)
    )
    second = client.port.allocate(
        "public", "tcp", to=(machine.id, "eth0", 80), port=(30000, 30010)
    )
    assert 30000 <= first.port <= 30010
    assert 30000 <= second.port <= 30010
    assert first.port != second.port

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80), port=1)
    assert caught.value.failure.class_ == "conflict"


def test_move_records_the_held_still_span(client, cluster, machine):
    cluster.move_delay = 0.3
    moved = client.machine.move(machine.id, held_still_at_most=50)
    assert moved.raw.held_still_at_most == 50
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and client.machine.get(machine.id).on == machine.on:
        time.sleep(0.05)
    assert client.machine.get(machine.id).raw.held_still_at_most == 0


def test_a_command_that_ends_by_a_signal():
    def handler(command, input_, machine):
        return {"signal": "SIGKILL"}

    with Control(exec_handler=handler) as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="test")
        try:
            machine = client.machine.create(client.image.oci("busybox").id, wait=True)
            result = client.machine.exec(machine.id, ["sleep", "999"])
            assert result.code is None
            assert result.signal == "SIGKILL"
            assert not result.ok
        finally:
            client.close()


def test_a_port_span_that_is_full(client, machine):
    client.port.allocate("public", "tcp", port=(30500, 30501), to=(machine.id, "eth0", 80))
    client.port.allocate("public", "tcp", port=(30500, 30501), to=(machine.id, "eth0", 80))
    with pytest.raises(virtax_flow.ExhaustedError) as caught:
        client.port.allocate("public", "tcp", port=(30500, 30501), to=(machine.id, "eth0", 80))
    assert caught.value.code == "no-free-port"


def test_part_of_a_file_and_realpath(client, machine):
    client.machine.fs.write(machine.id, "/f", "hello world")
    assert b"".join(client.machine.fs.read(machine.id, "/f", offset=6, length=5)) == b"world"
    assert client.machine.fs.realpath(machine.id, "/f") == b"/f"


def test_rename_does_not_overwrite_by_default(client, machine):
    client.machine.fs.write(machine.id, "/a", "a")
    client.machine.fs.write(machine.id, "/b", "b")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.fs.rename(machine.id, "/a", "/b")
    assert caught.value.failure.code == "exists"
    assert client.machine.fs.read_text(machine.id, "/b") == "b"
    assert client.machine.fs.read_text(machine.id, "/a") == "a"

    client.machine.fs.rename(machine.id, "/a", "/b", overwrite=True)
    assert client.machine.fs.read_text(machine.id, "/b") == "a"


def test_remove_a_directory(client, machine):
    client.machine.fs.mkdir(machine.id, "/d")
    client.machine.fs.write(machine.id, "/d/f", "x")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.fs.remove(machine.id, "/d")
    assert caught.value.failure.code == "not-empty"

    client.machine.fs.remove(machine.id, "/d", recursive=True)
    assert list(client.machine.fs.list(machine.id, "/d")) == []


def test_wait_for_ready(client, machine):
    boot = client.image.oci("busybox")
    assert client.wait_for_ready(boot.id).ready
    point = client.machine.capture(machine.id, wait=True)
    assert client.wait_for_ready(point.id).ready
    with pytest.raises(virtax_flow.InvalidId):
        client.wait_for_ready(machine.id)


def test_connect_opens_a_terminal():
    def handler(command, input_, machine):
        return {"output": b"# ", "code": 0}

    with Control(exec_handler=handler) as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="test")
        try:
            machine = client.machine.create(client.image.oci("busybox").id, wait=True)
            process = client.machine.connect(machine.id)
            process.write("echo hi\n")
            process.end()
            assert process.wait().text == "# "
        finally:
            client.close()


def test_create_from_a_point_id_copies_its_boot_disk(client, machine):
    point = client.machine.capture(machine.id, wait=True)
    copy = client.machine.create(point.id, name="from-a-point", wait=True)
    assert copy.id != machine.id
    assert copy.phase == "running"


def test_an_efi_machine_and_image_efi(client):
    disk = client.image.efi("https://example.com/debian-12.raw", name="debian")
    assert disk.ready
    machine = client.machine.create(disk.id, efi=True, wait=True)
    assert machine.kind == "efi"
    assert machine.phase == "running"


def test_a_host_can_wake_and_allow(client, machine):
    host = client.host.create(
        "wake.example.com",
        to=(machine.id, 80),
        from_=["203.0.113.0/24"],
        wakes=True,
    )
    assert host.wakes
    assert list(getattr(host, "from")) == ["203.0.113.0/24"]


def test_port_list_filters_by_range(client, machine):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    assert [each.id for each in client.port.list(range="public")] == [port.id]
    assert client.port.list(range="web") == []


def test_a_point_disk_cannot_be_copied_before_the_point_is_ready(client, cluster, machine):
    cluster.ready_delay = 1.0
    point = client.machine.capture(machine.id, name="not ready yet")
    assert not point.ready
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.disk.copy(point.disks["boot"])
    assert caught.value.code == "not-ready"

    client.point.ready(point.id)
    copy = client.disk.copy(point.disks["boot"])
    assert client.disk.ready(copy.id).ready


def test_a_failed_branch_leaves_nothing(client, cluster, machine):
    machines_before = {each.id for each in client.machine.list()}
    disks_before = {each.id for each in client.disk.list()}
    cluster.fail_next("Machine.Create")
    with pytest.raises(virtax_flow.VirtaxError), client.machine.branches(machine.id, count=2):
        pass
    assert {each.id for each in client.machine.list()} == machines_before
    assert {each.id for each in client.disk.list()} == disks_before, "the boot-disk copy was cleaned"


def test_bad_enum_values_are_value_errors(client, machine):
    with pytest.raises(ValueError):
        client.machine.list(phase="sleeping")
    with pytest.raises(ValueError):
        client.machine.list(kind="container")
    with pytest.raises(ValueError):
        client.port.allocate("public", "sctp")
    with pytest.raises(ValueError):
        client.host.create("x.example.com", mode="carrier-pigeon")
    with pytest.raises(ValueError):
        client.disk.from_image("busybox", architecture="mips")
    zone = client.zone.create("example.com")
    with pytest.raises(ValueError):
        client.zone.set(zone.id, "www", "ptr", ["x"])


def test_a_machine_from_a_point_cannot_give_a_size(client, machine):
    point = client.machine.capture(machine.id, wait=True)
    with pytest.raises(ValueError):
        client.machine.create(point.id, cpus=4)


def test_a_running_machine_cannot_be_removed(client, machine):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.remove(machine.id)
    assert caught.value.failure.class_ == "conflict"
    assert caught.value.failure.fields["phase"] == "phase_running"
    client.machine.stop(machine.id)
    assert client.machine.remove(machine.id).removed == machine.id


def test_a_disk_in_use_or_held_cannot_be_removed(client, machine):
    boot = client.disk.list()[0].id
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.disk.remove(boot)
    assert caught.value.failure.class_ == "conflict"
    assert caught.value.failure.code == "disk-in-use"

    point = client.machine.capture(machine.id, wait=True)
    client.machine.stop(machine.id)
    client.machine.remove(machine.id)          # the boot disk stays
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.disk.remove(boot)
    assert caught.value.failure.code == "disk-held-by-point"

    client.point.remove(point.id)
    # Real virtax removes a point's frozen disks with the point; the boot
    # disk held only by this point is gone, so removing it again is missing.
    assert boot not in {disk.id for disk in client.disk.list()}
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.disk.remove(boot)
    assert caught.value.failure.code == "no-such-disk"


def test_a_network_in_use_cannot_be_removed(client):
    network = client.network.create(name="tenant")
    machine = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.network.remove(network.id)
    assert caught.value.failure.code == "network-in-use"

    client.machine.stop(machine.id)
    client.machine.remove(machine.id)
    client.network.remove(network.id)


def test_an_efi_machine_takes_nothing_of_virtax(client):
    disk = client.image.efi("https://example.com/debian-12.raw")
    machine = client.machine.create(disk.id, efi=True, wait=True)

    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.exec(machine.id, ["hostname"])
    assert "efi" in str(caught.value)
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.fs.write(machine.id, "/x", "y")
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.environment(machine.id, env={"A": "b"})
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.services(machine.id, [("echo", None)])


def test_a_port_target_must_exist(client):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.port.allocate("public", "tcp", to=("mch_0000000000000000000", "eth0", 80))
    assert caught.value.failure.class_ == "missing"
    assert caught.value.failure.code == "no-such-machine"


def test_a_host_target_must_exist(client):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.host.create("x.example.com", to=("mch_0000000000000000000", 80))
    assert caught.value.failure.code == "no-such-machine"


def test_a_host_cannot_be_pointed_at_a_missing_machine(client, machine):
    host = client.host.create("x.example.com", to=(machine.id, 80))
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.host.point(host.id, to=("mch_0000000000000000000", 80))
    assert caught.value.failure.code == "no-such-machine"


def test_a_gateway_target_must_exist(client):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.gateway.create("public", to="mch_0000000000000000000")
    assert caught.value.failure.code == "no-such-machine"


def test_move_to_a_missing_node_is_refused(client, machine):
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.move(machine.id, to="nowhere")


def test_a_machine_cannot_start_from_a_disk_that_is_not_ready(client, cluster):
    cluster.ready_delay = 0.3
    disk = client.disk.from_image("docker.io/library/busybox:1.37")
    assert not disk.ready
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.create(disk.id)
    assert caught.value.failure.class_ == "conflict"
    assert caught.value.failure.code == "not-ready"

    client.disk.ready(disk.id)
    assert client.machine.create(disk.id, wait=True).phase == "running"


def test_a_failed_fork_cleans_up(client, cluster, machine):
    machines_before = {each.id for each in client.machine.list()}
    disks_before = {each.id for each in client.disk.list()}
    points_before = {each.id for each in client.point.list()}
    cluster.fail_next("Machine.Create")
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.fork(machine.id, name="doomed")
    assert {each.id for each in client.machine.list()} == machines_before
    assert {each.id for each in client.disk.list()} == disks_before
    assert {each.id for each in client.point.list()} == points_before


def test_exec_timeout_is_enforced():
    def slow(command, input_, machine):
        time.sleep(1.5)
        return {"output": b"late\n", "code": 0}

    with Control(exec_handler=slow) as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="test")
        try:
            machine = client.machine.create(client.image.oci("busybox").id, wait=True)
            # The API's timeout is whole seconds.
            with pytest.raises(virtax_flow.VirtaxError):
                client.machine.exec(machine.id, ["sleep"], timeout=1)
            assert client.machine.exec(machine.id, ["sleep"], timeout=5).ok
        finally:
            client.close()


def test_a_machine_goes_only_on_a_worker(client):
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.create(client.image.oci("busybox").id, on="nowhere")
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.create(client.image.oci("busybox").id, on="ingress-0")
    placed = client.machine.create(client.image.oci("busybox").id, on="worker-1", wait=True)
    assert placed.on == "worker-1"


def test_a_move_goes_only_to_a_worker(client, machine):
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.move(machine.id, to="ingress-0")


def test_a_gateway_needs_a_real_range(client):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.gateway.create("nowhere")
    assert caught.value.failure.class_ == "missing"


def test_a_certificate_needs_a_real_issuer(client):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.certificate.issue(["app.example.com"], "nowhere")
    assert caught.value.failure.class_ == "missing"


def test_a_port_targets_a_net_the_machine_has(client, machine):
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.port.allocate("public", "tcp", to=(machine.id, "eth9", 80))
    assert caught.value.failure.code == "no-tap"


def test_a_host_certificate_needs_a_real_issuer(client, machine):
    host = client.host.create("cert.example.com", to=(machine.id, 80))
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.host.certify(host.id, issuer="nowhere")
    assert caught.value.failure.class_ == "missing"


def test_revoking_an_unknown_key_is_refused(client):
    gateway = client.gateway.create("public")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.gateway.revoke(gateway.id, "ssh_nope")
    assert caught.value.failure.class_ == "missing"


def test_an_unknown_disks_choice_is_refused_before_removing(client, machine):
    with pytest.raises(ValueError):
        client.machine.remove(machine.id, disks="bogus")
    assert client.machine.get(machine.id).id == machine.id


def test_wait_ends_the_command_input_by_itself(client, machine):
    process = client.machine.spawn(machine.id, ["echo", "hi"])
    result = process.wait()
    assert result.ok
    assert result.text == "hi\n"


def test_a_disk_from_a_url_is_ready(client):
    disk = client.disk.from_url("https://example.com/debian.raw", name="raw")
    assert disk.id.startswith("dsk_")
    assert disk.ready
    assert disk.name == "raw"


def test_a_terminal_size_reaches_the_start_request(client, machine):
    start = client.machine._exec_start(
        machine.id, ["/bin/sh"], None, None, None, (80, 24), None, False, None
    )
    assert start.exec.terminal.columns == 80
    assert start.exec.terminal.rows == 24


def test_process_resize_and_signal(client, machine):
    process = client.machine.spawn(machine.id, ["echo", "hi"])
    process.resize(80, 24)
    process.signal("TERM")
    result = process.wait()
    assert result.ok
    assert result.text == "hi\n"


def test_a_process_is_a_context_manager(client, machine, monkeypatch):
    from virtax_flow.client import Process

    canceled = []
    real = Process.cancel

    def counted(self):
        canceled.append(True)
        real(self)

    monkeypatch.setattr(Process, "cancel", counted)
    with client.machine.spawn(machine.id, ["echo", "hi"]) as process:
        assert process.wait().ok
    assert canceled


def test_fork_many_answers_what_the_wait_saw(client, machine, monkeypatch):
    placed = dataclasses.replace(
        machine, id="mch_0000000000000000000", phase="starting"
    )
    running = dataclasses.replace(placed, phase="running")
    monkeypatch.setattr(client.machine, "create", lambda *args, **options: placed)
    monkeypatch.setattr(client.machine, "until", lambda *args, **options: running)
    assert client.machine.fork_many(machine.id, count=1) == [running]


def test_compare_shows_what_two_forks_changed(client, machine):
    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/same", "x")
        client.machine.fs.write(right.id, "/same", "x")
        client.machine.fs.write(left.id, "/left-only", "l")
        client.machine.fs.write(right.id, "/right-only", "r")
        client.machine.fs.write(left.id, "/changed", "one")
        client.machine.fs.write(right.id, "/changed", "two")

        seen = virtax_flow.compare(client, left.id, right.id)
        assert seen.different
        assert "/left-only" in seen.only_left
        assert "/right-only" in seen.only_right
        assert "/changed" in seen.changed
        assert "/same" not in seen.changed
        assert seen.same >= 1


def test_compare_skips_pseudo_filesystems(client, machine, monkeypatch):
    from virtax_flow._pb.virtax.control import fs_pb2

    seen = []

    def listing(self, machine_id, path, **options):
        seen.append(path)
        if path == "/":
            return iter([
                fs_pb2.Entry(
                    path=b"/proc",
                    name=b"proc",
                    type=fs_pb2.ENTRY_TYPE_DIRECTORY,
                ),
                fs_pb2.Entry(path=b"/etc/hosts", name=b"hosts", type=fs_pb2.ENTRY_TYPE_FILE),
            ])
        return iter(())

    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/etc/hosts", "127.0.0.1 localhost\n")
        client.machine.fs.write(right.id, "/etc/hosts", "127.0.0.1 localhost\n")
        monkeypatch.setattr(virtax_flow.client.FsOperations, "list", listing)
        seen_diff = virtax_flow.compare(client, left.id, right.id)
        assert "/" in seen
        assert b"/proc" not in seen, "pseudo-filesystems are not walked"
        assert seen_diff.skipped >= 2


def test_compare_does_not_read_oversized_files(client, machine, monkeypatch):
    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/big", b"x" * 100)
        read = client.machine.fs.read

        def guarded(self, machine_id, path, **options):
            assert path != "/big", "oversized files must not be streamed over gRPC"
            return read(machine_id, path, **options)

        monkeypatch.setattr(virtax_flow.client.FsOperations, "read", guarded)
        seen = virtax_flow.compare(client, left.id, right.id, max_bytes=10)
        assert "/big" not in seen.only_left
        assert seen.skipped >= 1


def test_fork_copies_every_point_disk(client, machine, monkeypatch):
    import dataclasses

    data = client.disk.create(1024**3, name="fork-data")
    point = client.machine.capture(machine.id, wait=True)
    multi = dataclasses.replace(point, disks={**point.disks, "data": data.id})
    monkeypatch.setattr(client.machine, "capture", lambda *a, **k: multi)
    copies, creations = [], []

    real_copy = client.disk.copy
    real_create = client.machine.create

    def spy_copy(disk, **options):
        copies.append(disk)
        return real_copy(disk, **options)

    def spy_create(*args, **options):
        creations.append(options.get("point_disks"))
        return real_create(*args, **options)

    monkeypatch.setattr(client.disk, "copy", spy_copy)
    monkeypatch.setattr(client.machine, "create", spy_create)
    client.machine.fork(machine.id)
    assert len(copies) == len(multi.disks) and set(copies) == set(multi.disks.values())
    assert len(creations) == 1 and set(creations[0]) == {"data"}
    assert creations[0]["data"].startswith("dsk_") and creations[0]["data"] != data.id


def test_the_fake_runs_a_simple_sh_c_command(client, machine):
    assert client.machine.exec(machine.id, ["sh", "-c", "echo hello"]).text == "hello\n"


def test_compare_does_not_exclude_names_that_only_start_with_a_skip(client, machine):
    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/procurement", "plan\n")
        seen = virtax_flow.compare(client, left.id, right.id)
        assert "/procurement" in seen.only_left


def test_a_stopped_machine_cannot_be_captured(client, machine):
    client.machine.stop(machine.id)
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        client.machine.capture(machine.id, wait=True)
    assert caught.value.failure.class_ == "conflict"


def test_a_point_captures_every_block_disk_and_a_fork_keeps_them(client, cluster):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    machine = client.machine.create(boot.id, wait=True)
    extra = client.disk.create(1024**2, name="data", wait=True)
    client.machine.plug(machine.id, client.machine.device.block("data", extra.id))
    point = client.machine.capture(machine.id, wait=True)
    assert set(point.disks) == {"boot", "data"}
    assert point.disks["data"] == extra.id
    fork = client.machine.fork(machine.id, name="multi-disk-fork")
    assert fork.id != machine.id
    forked_point = client.machine.capture(fork.id, wait=True)
    assert set(forked_point.disks) == {"boot", "data"}
    assert forked_point.disks["data"] != extra.id  # a copy-on-write copy
    for one in (fork, machine):
        client.machine.stop(one.id)
        client.machine.until(one.id, "stopped")
    client.point.remove(forked_point.id)
    client.point.remove(point.id)
    for one in (fork, machine):
        answer = client.machine.remove(one.id, disks="all")
        assert len(answer.left) == 2  # boot first, then the extra block disk


def test_branches_hold_their_point_until_the_branches_are_gone(client, machine, cluster):
    with client.machine.branches(machine.id, count=2) as made:
        points = list(client.point.list(of=machine.id))
        assert len(points) == 1
        assert points[0].ready
        assert len(made) == 2
    assert list(client.point.list(of=machine.id)) == []


def test_branches_keep_their_point_while_a_winner_runs(client, machine, cluster):
    kept: set[str] = set()
    with client.machine.branches(machine.id, count=2, keep=kept) as made:
        kept.add(made[0].id)
        points = list(client.point.list(of=machine.id))
        assert len(points) == 1
    # A real cluster may share the point's memory pages with the kept winner.
    assert len(list(client.point.list(of=machine.id))) == 1
    client.machine.stop(made[0].id)
    client.machine.remove(made[0].id, disks="all")
    client.point.remove(points[0].id)
    assert not cluster._points


def test_fork_can_retain_its_source_point(client, machine, cluster):
    held: list = []
    fork = client.machine.fork(machine.id, keep_point=True, point_out=held)
    assert len(held) == 1
    assert held[0].id in cluster._points
    client.machine.stop(fork.id)
    client.machine.remove(fork.id, disks="all")
    client.point.remove(held[0].id)
    assert not cluster._points


def test_exit_code_propagates_through_exec(client, machine):
    assert client.machine.exec(machine.id, ["sh", "-c", "exit 7"]).code == 7
