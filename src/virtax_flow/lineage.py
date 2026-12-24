"""Fork provenance from the cluster's own event stream.

Virtax's `Cluster/Events` reports `PointCaptured {point, of}` and
`PointReady {point, of}`, but `MachineCreated` names only the machine. To
answer "which running state did this branch come from?" the SDK correlates:

- `PointCaptured.of` (the machine a point froze),
- `Point.labels` written by workflow layers such as `virtax_flow.bisect`
  (`virtax_flow.bisect.run`, `virtax_flow.bisect.step`), and
- event order within a step (disk copies after a point, machines created from
  a copied disk), marked as an *inferred* edge.

    from virtax_flow.lineage import Lineage

    graph = Lineage.from_client(client)      # reads Cluster/Events once
    print(graph.cut(fork.id))                # minimal ancestry to reproduce fork
    print(graph.to_mermaid())

The same model reads `site/assets/trace.json`, so the interactive replay and
the SDK share one provenance implementation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._pb.virtax.control import cluster_pb2

KINDS = {
    "machine": "mch",
    "point": "pnt",
    "disk": "dsk",
    "network": "net",
    "port": "prt",
}


def kind_of(identifier: str) -> str | None:
    for kind, prefix in KINDS.items():
        if identifier.startswith(prefix + "_"):
            return kind
    return None


@dataclass(frozen=True)
class Node:
    """One control-plane object observed in the event stream."""

    id: str
    kind: str
    created: int
    event: str
    parent: str | None = None
    inferred: bool = False
    removed: int | None = None
    of: str | None = None
    labels: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "created": self.created,
            "event": self.event,
            "parent": self.parent,
            "inferred": self.inferred,
            "removed": self.removed,
            "of": self.of,
            "labels": dict(self.labels),
        }


@dataclass
class Lineage:
    """A provenance graph reconstructed from control-plane events."""

    nodes: dict[str, Node] = field(default_factory=dict)
    events: int = 0

    @classmethod
    def from_client(cls, client) -> Lineage:
        """Read the current event history over `Cluster/Events`."""
        return cls.from_events(
            client.cluster.events(after=0, follow=False, resume=False, timeout=None)
        )

    @classmethod
    async def afrom_client(cls, client) -> Lineage:
        """The async form of :meth:`from_client`."""
        events = [
            event
            async for event in client.cluster.events(
                after=0, follow=False, resume=False, timeout=None
            )
        ]
        return cls.from_events(events)

    @classmethod
    def from_trace(cls, path: str | Path) -> Lineage:
        """Read a JSON recording written by `scripts/record_trace.py`.

        Point labels are not carried by `Cluster/Events`; the recording stores
        the bisect checkpoint chain in the step's detail, so those labels are
        attached here as they were written on the points during the run.
        """
        trace = json.loads(Path(path).read_text(encoding="utf-8"))
        events = [
            {"kind": event["kind"], "data": event["data"]}
            for step in trace["steps"]
            for event in step["events"]
        ]
        graph = cls.from_events(events)
        bisect: dict[str, Any] = next(
            (step["detail"] for step in trace["steps"] if step["id"] == "04-bisect"), {}
        )
        for index, point_id in enumerate(bisect.get("checkpoints", [])):
            node = graph.nodes.get(point_id)
            if node is not None:
                graph.nodes[point_id] = Node(
                    id=node.id, kind=node.kind, created=node.created,
                    event=node.event, parent=node.parent, inferred=node.inferred,
                    removed=node.removed, of=node.of,
                    labels={**node.labels, "virtax_flow.bisect.run": "migration",
                            "virtax_flow.bisect.step": str(index)},
                )
        return graph

    @classmethod
    def from_events(cls, events: Any) -> Lineage:
        """Build a graph from pb2 `Event`s or `{"kind", "data"}` trace dicts."""
        graph = cls()
        last_point: str | None = None
        last_disk: str | None = None
        for index, raw in enumerate(events):
            graph.events += 1
            data: dict[str, Any] = {}
            if isinstance(raw, cluster_pb2.Event):
                kind = raw.WhichOneof("what")
                if kind is None:
                    continue
                payload = getattr(raw, kind)
                for descriptor, value in payload.ListFields():
                    if descriptor.message_type is not None and descriptor.message_type.GetOptions().map_entry:
                        data[descriptor.name] = dict(value)
                    else:
                        data[descriptor.name] = value
            else:
                kind, given = raw.get("kind"), raw.get("data") or {}
                if isinstance(given, dict):
                    data = given
            if kind is None:
                continue
            primary: Any = next(
                (data.get(name) for name in ("point", "machine", "disk", "network", "port")
                 if isinstance(data.get(name), str)),
                None,
            )
            if primary is None:
                continue
            node_kind = kind_of(primary)
            if node_kind is None:
                continue
            if kind.endswith("_removed"):
                node = graph.nodes.get(primary)
                if node is not None:
                    graph.nodes[primary] = Node(
                        id=node.id, kind=node.kind, created=node.created,
                        event=node.event, parent=node.parent, inferred=node.inferred,
                        removed=index, of=node.of, labels=node.labels,
                    )
                continue
            of = data.get("of") if isinstance(data.get("of"), str) else None
            parent = of
            inferred = False
            if kind == "disk_created":
                parent = last_point
                inferred = True
            elif kind == "machine_created":
                parent = last_disk or last_point
                inferred = bool(parent)
            elif kind == "point_captured":
                last_point = primary
            elif kind == "disk_ready":
                last_disk = primary
            raw_labels = data.get("labels")
            labels: dict[str, str] = {
                str(key): str(value) for key, value in raw_labels.items()
            } if isinstance(raw_labels, dict) else {}
            node = graph.nodes.get(primary)
            if node is None:
                graph.nodes[primary] = Node(
                    id=primary, kind=node_kind, created=index, event=kind,
                    parent=parent, inferred=inferred, of=of, labels=dict(labels),
                )
            else:
                graph.nodes[primary] = Node(
                    id=primary, kind=node.kind, created=node.created,
                    event=node.event, parent=node.parent or parent,
                    inferred=node.inferred or inferred, removed=node.removed,
                    of=node.of or of, labels=dict(labels) or node.labels,
                )
        return graph

    def ancestors(self, identifier: str) -> set[str]:
        """Every node on the parent chain leading to ``identifier``."""
        found: set[str] = set()
        current = self.nodes.get(identifier)
        seen: set[str] = set()
        while current is not None and current.parent and current.parent not in seen:
            seen.add(current.parent)
            found.add(current.parent)
            current = self.nodes.get(current.parent)
        return found

    def descendants(self, identifier: str) -> set[str]:
        """Every node whose parent chain passes through ``identifier``."""
        found: set[str] = set()
        frontier = [identifier]
        seen: set[str] = set()
        while frontier:
            current = frontier.pop()
            for node in self.nodes.values():
                if node.parent == current and node.id not in seen:
                    seen.add(node.id)
                    found.add(node.id)
                    frontier.append(node.id)
        return found

    def cut(self, identifier: str) -> set[str]:
        """The minimal causal ancestry needed to reproduce ``identifier``."""
        return self.ancestors(identifier) | ({identifier} if identifier in self.nodes else set())

    def to_mermaid(self, limit: int = 40) -> str:
        """A Mermaid flowchart of the provenance graph (newest nodes first)."""
        nodes = sorted(self.nodes.values(), key=lambda node: -node.created)[:limit]
        included = {node.id for node in nodes}
        lines = ["flowchart LR"]
        for node in reversed(nodes):
            label = node.id
            if node.removed is not None:
                label += " (removed)"
            shape = {"point": "((", "machine": "[", "disk": "[(", "network": "[", "port": "{"}[node.kind]
            close = {"point": "))", "machine": "]", "disk": ")]", "network": "]", "port": "}"}[node.kind]
            lines.append(f"  {node.id}{shape}\"{label}\"{close}")
        for node in reversed(nodes):
            if node.parent in included:
                edge = "-.->" if node.inferred else "-->"
                lines.append(f"  {node.parent} {edge} {node.id}")
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        return {
            "events": self.events,
            "nodes": len(self.nodes),
            "removed": sum(node.removed is not None for node in self.nodes.values()),
            "graph": {key: node.as_dict() for key, node in self.nodes.items()},
        }
