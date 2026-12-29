# Tutorial: fork a running machine, try two changes, keep the better one

This is the workflow points exist for, written with the SDK. It runs with no
cluster, using the fake control plane; on a cluster, drop the `control()`
block and `connect()` reads `VIRTAX_API` and `VIRTAX_API_KEY`.

```python
import virtax_flow
from virtax_flow.testing import control

with control() as cluster:
    client = virtax_flow.connect(cluster.endpoint, api_key="demo")

    network = client.network.create(name="checkout")
    boot = client.image.oci("docker.io/library/busybox:1.37")
    production = client.machine.create(
        boot.id,
        args=["httpd", "-f", "-p", "8080"],
        devices=[client.machine.device.net("eth0", network.id)],
        name="checkout-1",
        wait=True,
    )
    client.machine.fs.write(production.id, "/srv/index.html", "checkout v1\n")
```

## 1. Branch from the running machine

`branches()` captures one point, copies the boot disk once per branch, starts
each machine from the point and removes them all at the end of the block.

```python
    range_ = next(r for r in client.range.list() if r.use == "ports")
    port = client.port.allocate(range_.name, "tcp", to=(production.id, "eth0", 8080), name="checkout")

    with client.machine.branches(production.id, count=2, name="try") as tries:
        cheap, careful = tries
        client.machine.fs.write(cheap.id, "/srv/index.html", "checkout v2-cheap\n")
        client.machine.fs.write(careful.id, "/srv/index.html", "checkout v2-careful\n")

        for branch in tries:
            answer = client.machine.exec(branch.id, ["cat", "/srv/index.html"])
            print(branch.name, answer.text.strip())

        # Route the public port to the candidate while it exists, then restore
        # production before the branch is removed with the block.
        try:
            client.port.point(port.id, to=(careful.id, "eth0", 8080))
            print(port.url, "->", careful.name)
            assert client.machine.exec(production.id, ["cat", "/srv/index.html"]).text == "checkout v1\n"
        finally:
            client.port.point(port.id, to=(production.id, "eth0", 8080))
```

Output:

```
try-0 checkout v2-cheap
try-1 checkout v2-careful
```

Both branches resumed from the same running memory, and the production
machine never saw either change:

```python
        assert client.machine.exec(production.id, ["cat", "/srv/index.html"]).text == "checkout v1\n"
```

After the block the branches are stopped and removed (their disks too), and
so is the point they came from.

## 2. Routing is the deploy

A public port forwards to one machine, and `port.point` changes which one -
no rebuild and no new address. A branch only exists inside its block, so
route to it there; when the block ends, route back to production:

```python
    client.port.point(port.id, to=(production.id, "eth0", 8080))
```

That is also the rollback: the old machine never stopped.

## 3. Turn it into a test

The same code is a test, with the fake:

```python
import virtax_flow
from virtax_flow.testing import control

def test_a_branch_cannot_change_production():
    with control() as cluster:
        client = virtax_flow.connect(cluster.endpoint, api_key="test")
        boot = client.image.oci("busybox")
        machine = client.machine.create(boot.id, wait=True)
        client.machine.fs.write(machine.id, "/etc/config", "a")

        with client.machine.branches(machine.id, count=1) as (branch,):
            client.machine.fs.write(branch.id, "/etc/config", "b")
            assert client.machine.fs.read_text(branch.id, "/etc/config") == "b"

        assert client.machine.fs.read_text(machine.id, "/etc/config") == "a"
        client.close()
```

## What to remember

- A point is the whole machine at an instant; a branch is a machine started
  from it with a copy of its boot disk.
- Copies are copy-on-write: many branches share memory pages and disk layers
  until they write.
- Clean up what you make: `branches()` does it for its machines; a point's
  frozen disks go with `client.point.remove(point.id)`. On a real cluster,
  remove the production machine, network and any allocated public port when
  done, and close the client.
