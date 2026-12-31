"""A Python client for the Virtax control API.

    import virtax_flow

    client = virtax_flow.connect()                      # VIRTAX_API and VIRTAX_API_KEY
    network = client.network.create(name="web")
    boot = client.image.oci("docker.io/library/busybox:1.37")
    machine = client.machine.create(
        boot.id,
        args=["httpd", "-f", "-p", "8080"],
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    print(client.machine.exec(machine.id, ["hostname"]).text)

Tests run the same code without a cluster:

    from virtax_flow.testing import control

    with control() as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="test")
        ...
"""

from . import ids
from ._common import GiB, MiB
from ._version import __version__
from .aio import AsyncClient
from .aio import connect as aconnect
from .benchmark import Benchmark
from .bisect import BisectResult, Probe, abisect, bisect
from .certify import CertifyResult, CertifyVerdict, certify_point, certify_points
from .client import Client, Process, connect
from .compare import Difference, acompare, compare
from .compat import OfficialAdapter, adapt
from .config import ClientConfig, Retry
from .conformance import Report
from .conformance import run as conformance
from .errors import (
    ConflictError,
    ExhaustedError,
    Failure,
    ForbiddenError,
    InvalidError,
    MissingError,
    UnavailableError,
    VirtaxError,
)
from .ids import InvalidId, id
from .lineage import Lineage, Node
from .minimize import MinimizeResult, Reduction, minimize
from .models import (
    Disk,
    ExecResult,
    Machine,
    Network,
    Point,
    PublicPort,
    Range,
)
from .promote import Promotion, acanary, canary
from .speculate import Exploration, Outcome, aexplore, arace, explore, race

__all__ = [
    "AsyncClient",
    "Benchmark",
    "BisectResult",
    "CertifyResult",
    "CertifyVerdict",
    "Client",
    "ClientConfig",
    "ConflictError",
    "Difference",
    "Disk",
    "ExecResult",
    "ExhaustedError",
    "Exploration",
    "Failure",
    "ForbiddenError",
    "GiB",
    "InvalidError",
    "InvalidId",
    "Lineage",
    "Machine",
    "MiB",
    "MinimizeResult",
    "MissingError",
    "Network",
    "Node",
    "OfficialAdapter",
    "Outcome",
    "Point",
    "Probe",
    "Process",
    "Promotion",
    "PublicPort",
    "Range",
    "Reduction",
    "Report",
    "Retry",
    "UnavailableError",
    "VirtaxError",
    "__version__",
    "abisect",
    "acanary",
    "acompare",
    "aconnect",
    "adapt",
    "aexplore",
    "arace",
    "benchmark",
    "bisect",
    "canary",
    "certify_point",
    "certify_points",
    "compare",
    "conformance",
    "connect",
    "explore",
    "id",
    "ids",
    "minimize",
    "race",
]
