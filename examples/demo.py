#!/usr/bin/env python3
"""A two-minute tour of the SDK, against the fake control plane.

Run it with no cluster, no KVM and no root:

    python examples/demo.py

The output is what the demo video shows. Every call is a real gRPC call to a
protocol-faithful control plane; against a cluster, drop the ``control()``
block and ``connect()`` reads VIRTAX_API and VIRTAX_API_KEY.
"""

from __future__ import annotations

import time

import virtax_flow
from virtax_flow.testing import control


def say(text: str, pause: float = 0.35) -> None:
    print(text, flush=True)
    time.sleep(pause)


def main() -> None:
    with control() as cluster:
        say("$ python examples/demo.py", 0.6)
        say("")
        say("No cluster? Start the protocol-faithful one from the package:", 0.3)
        say("    from virtax_flow.testing import control", 0.15)
        say("    with control() as cluster:   # a real gRPC server, in memory", 0.5)
        say("")
        client = virtax_flow.connect(cluster.endpoint, api_key="demo")
        say(f"connected to {cluster.endpoint}   (on a cluster: VIRTAX_API + VIRTAX_API_KEY)")

        network = client.network.create(name="checkout")
        say(f"network   {network.id}  {network.name}")

        boot = client.image.oci("docker.io/library/busybox:1.37")
        say(f"boot disk {boot.id}  ready={boot.ready}")

        machine = client.machine.create(
            boot.id,
            args=["httpd", "-f", "-p", "8080"],
            devices=[client.machine.device.net("eth0", network.id)],
            name="checkout-1",
            wait=True,
        )
        say(f"machine   {machine.id}  {machine.name}  {machine.phase}")

        answer = client.machine.exec(machine.id, ["hostname"])
        say(f"exec      hostname -> {answer.text.strip()}")

        client.machine.fs.write(machine.id, "/srv/index.html", "checkout v1\n")
        answer = client.machine.exec(machine.id, ["cat", "/srv/index.html"])
        say(f"file      /srv/index.html -> {answer.text.strip()!r}")

        point = client.machine.capture(machine.id, name="before-deploy", wait=True)
        say(f"point     {point.id}  ready={point.ready}  boot -> {point.disks['boot']}")
        say("          (memory, devices and disks at one instant)")

        fork = client.machine.fork(machine.id, name="checkout-canary")
        say(f"fork      {fork.id}  {fork.name}  {fork.phase}")
        say("          capture -> copy boot disk -> start: four steps, any of them yours")

        client.machine.fs.write(fork.id, "/srv/index.html", "checkout v2 (canary)\n")
        old = client.machine.exec(machine.id, ["cat", "/srv/index.html"]).text.strip()
        new = client.machine.exec(fork.id, ["cat", "/srv/index.html"]).text.strip()
        say(f"compare   original={old!r}  fork={new!r}")

        port = client.port.allocate("public", "tcp", to=(fork.id, "eth0", 8080), name="canary")
        say(f"port      {port.url}  ->  {port.to}:{port.net}:{port.inside}")

        say("")
        say("events    (the machine stream the waits follow):", 0.2)
        for event in client.cluster.events(machine=machine.id, after=0, follow=False):
            which = event.WhichOneof("what")
            say(f"          {event.at:>3}  {which}", 0.08)

        say("")
        say("typed failures:", 0.2)
        try:
            client.machine.get("mch_0000000000000000000")
        except virtax_flow.VirtaxError as error:
            say(f"          {error.failure.class_}: {error.code}  ({error.failure.type})")

        say("")
        say("Every wait, stream and error here is the code a cluster sees.")
        say("https://github.com/tejas0111/virtax-python", 0.2)
        client.close()


if __name__ == "__main__":
    main()
