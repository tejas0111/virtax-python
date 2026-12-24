#!/usr/bin/env python3
"""Many futures from one machine, and the winner gets the traffic.

    python examples/speculate.py

No cluster needed: the fake control plane is started here, with a small
workload model so the branches behave differently (b fails, c is slow).
"""

from __future__ import annotations

import time

import virtax_flow
from virtax_flow.testing import control


def workload(command, input_, machine):
    """Model a migration workload: b fails, c is slow, a is a fast success."""
    if command[0] != "migrate":
        return {"output": b"", "code": 0}
    variant = command[-1]
    time.sleep({"a": 0.15, "b": 0.05, "c": 0.30}[variant])
    if variant == "b":
        return {"output": b"migration b: constraint violation\n", "code": 1}
    return {"output": f"migration {variant}: ok\n".encode(), "code": 0}


def main() -> None:
    with control(exec_handler=workload) as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="demo")
        network = client.network.create(name="checkout")
        production = client.machine.create(
            client.image.oci("docker.io/library/busybox:1.37").id,
            name="checkout-1",
            devices=[client.machine.device.net("eth0", network.id)],
            wait=True,
        )
        port = client.port.allocate(
            "public", "tcp", to=(production.id, "eth0", 8080), name="checkout"
        )
        print(f"production  {production.name}  {port.url}")

        plans = {"a": ["migrate", "a"], "b": ["migrate", "b"], "c": ["migrate", "c"]}
        with virtax_flow.explore(client, production.id, plans, name="migration") as run:
            for outcome in run.outcomes:
                state = "ok" if outcome.ok else f"failed ({outcome.result.code})"
                print(f"  branch {outcome.plan}: {state} in {outcome.seconds:.2f}s")
            best = run.best()
            assert best is not None
            print(f"best        {best.plan} in {best.seconds:.2f}s")

        # Promote the fastest success behind a probe. A rejected probe points
        # the port back to production and removes the branch; commit() retires
        # the old machine instead.
        with virtax_flow.canary(
            client,
            production.id,
            plans,
            port=port.id,
            probe=lambda url: True,
            name="promote",
        ) as promotion:
            print(f"canary      {promotion.branch.name}  {promotion.url}")
            client.machine.fs.write(
                promotion.branch.id, "/migration", promotion.branch.name + "\n"
            )
            seen = virtax_flow.compare(client, production.id, promotion.branch.id)
            print(f"diff        {seen.only_right} added, {seen.count} differ")
            promotion.commit()
        print(f"promoted    {port.url} -> {client.machine.get(promotion.branch.id).name}")
        client.close()


if __name__ == "__main__":
    main()
