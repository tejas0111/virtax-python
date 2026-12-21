"""A Python client for the Virtax control API.

    import virtax

    client = virtax.connect()                      # VIRTAX_API and VIRTAX_API_KEY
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

    from virtax.testing import control

    with control() as cluster:
        client = virtax.connect(cluster.endpoint, api_key="test")
        ...
"""

from . import ids
from ._common import GiB, MiB
from .aio import AsyncClient
from .aio import connect as aconnect
from .client import Client, Process, connect
from .errors import Failure, VirtaxError
from .ids import InvalidId, id
from .models import (
    Disk,
    ExecResult,
    Machine,
    Network,
    Point,
    PublicPort,
    Range,
)

__version__ = "0.1.0"

__all__ = [
    "AsyncClient",
    "Client",
    "Disk",
    "ExecResult",
    "Failure",
    "GiB",
    "InvalidId",
    "Machine",
    "MiB",
    "Network",
    "Point",
    "Process",
    "PublicPort",
    "Range",
    "VirtaxError",
    "aconnect",
    "connect",
    "id",
    "ids",
]
