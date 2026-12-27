"""The Python views of the API's answers, including the optional fields."""

from virtax_flow import ExecResult, models
from virtax_flow._pb.virtax.cluster import cluster_pb2 as cluster_pb
from virtax_flow._pb.virtax.cluster import ingress_pb2
from virtax_flow._pb.virtax.machine import machine_pb2 as machine_pb
from virtax_flow._pb.virtax.machine import model_pb2 as model_pb


def test_a_machine_with_every_optional_field():
    placed = cluster_pb.Placed(
        id="mch_1",
        name="web",
        phase=machine_pb.Phase.PHASE_STOPPED,
        wanted=machine_pb.Phase.PHASE_RUNNING,
        on="worker-1",
    )
    placed.shape.cpus = 2
    placed.shape.memory = 1024
    placed.shape.kind = model_pb.Kind.KIND_OCI
    placed.waiting = "starting"
    setattr(placed.arriving, "from", "worker-9")
    placed.called_off.doing = cluster_pb.Doing.DOING_START
    placed.made.GetCurrentTime()
    seen = models.Machine.from_proto(placed)
    assert not seen.running
    assert seen.phase == "stopped" and seen.wanted == "running"
    assert seen.waiting == "starting"
    assert seen.arriving == "worker-9"
    assert seen.called_off == "start"
    assert seen.made is not None
    assert seen.command == () and seen.args == ()
    assert seen.raw is placed


def test_a_machine_that_runs():
    placed = cluster_pb.Placed(id="mch_2", phase=machine_pb.Phase.PHASE_RUNNING)
    placed.shape.kind = model_pb.Kind.KIND_OCI
    assert models.Machine.from_proto(placed).running


def test_a_disk_with_architecture_and_failure():
    disk = model_pb.Disk(id="dsk_1", ready=False, failed="no room", waiting="copying")
    disk.architecture = machine_pb.Architecture.ARCHITECTURE_ARM64
    disk.doubtful = "layer shares a place"  # rules 5
    disk.lost = "worker-7"  # rules 12
    seen = models.Disk.from_proto(disk)
    assert seen.architecture == "arm64"
    assert seen.failed == "no room"
    assert seen.waiting == "copying"
    assert seen.doubtful == "layer shares a place"
    assert seen.lost == "worker-7"
    assert not seen.ready


def test_a_point_that_can_never_be_ready():
    point = model_pb.Point(id="pnt_1", of="mch_1", failed="no room in the pool")
    point.doubtful = "a disk holds what cannot be vouched for"
    point.disks.add(name="boot", disk="dsk_1")
    seen = models.Point.from_proto(point)
    assert seen.failed == "no room in the pool"
    assert seen.doubtful == "a disk holds what cannot be vouched for"
    assert seen.disks == {"boot": "dsk_1"}


def test_a_port_that_is_not_routed():
    port = ingress_pb2.PublicPort(id="prt_1", address="1.2.3.4", port=2000)
    seen = models.PublicPort.from_proto(port)
    assert seen.to is None and seen.net is None and seen.inside is None
    assert seen.url == "1.2.3.4:2000"
    assert seen.from_ == ()


def test_a_range_with_a_port_span():
    span = ingress_pb2.Range(name="public", only=[model_pb.PortRange(**{"from": 3000, "to": 4000})])
    seen = models.Range.from_proto(span)
    assert seen.ports == ("3000-4000",)
    assert seen.use == "ports"


def test_an_exec_result():
    ok = ExecResult(b"hi\n", b"", 0, None)
    assert ok.ok and ok.text == "hi\n" and ok.error_text == ""
    failed = ExecResult(b"", b"bad\n", 1, None)
    assert not failed.ok
    signalled = ExecResult(b"", b"", None, "SIGKILL")
    assert not signalled.ok
