"""Deterministic integral placement and residual min-cut certificates."""

from collections import deque
from collections.abc import Mapping, Set
from typing import TypedDict


class Assignment(TypedDict):
    point: str
    worker: str
    forks: int


class Cut(TypedDict):
    points: list[str]
    workers: list[str]
    required: int
    available: int
    cut_capacity: int
    deficit: int


class Proof(TypedDict):
    flow: int
    assignment: list[Assignment]
    cut: Cut | None


def solve(
    demand: Mapping[str, int], slots: Mapping[str, int], eligible: Set[tuple[str, str]]
) -> Proof:
    """Solve one graph. Edges to deleted workers are ignored."""
    total = sum(demand.values())
    points = {p: i for i, p in enumerate(sorted(demand), 1)}
    workers = {w: i for i, w in enumerate(sorted(slots), len(points) + 1)}
    sink = 1 + len(points) + len(workers)
    adj: list[list[int]] = [[] for _ in range(sink + 1)]
    target: list[int] = []
    residual: list[int] = []

    def add(u: int, v: int, capacity: int) -> int:
        # Each forward edge e is immediately followed by its reverse e ^ 1.
        e = len(target)
        adj[u].append(e)
        adj[v].append(e + 1)
        target.extend((v, u))
        residual.extend((capacity, 0))
        return e

    for p, i in points.items():
        add(0, i, demand[p])
    middle = [
        (p, w, add(points[p], workers[w], total + 1)) for p, w in sorted(eligible) if w in workers
    ]
    for w, i in workers.items():
        add(i, sink, slots[w])

    def push(u: int, limit: int) -> int:
        if u == sink:
            return limit
        while cursor[u] < len(adj[u]):
            e = adj[u][cursor[u]]
            v = target[e]
            if residual[e] and level[v] == level[u] + 1:
                sent = push(v, min(limit, residual[e]))
                if sent:
                    residual[e] -= sent
                    residual[e ^ 1] += sent
                    return sent
            cursor[u] += 1
        return 0

    flow = 0
    cut: Cut | None = None
    while flow < total:
        level = [-1] * len(adj)
        level[0] = 0
        queue = deque([0])
        while queue:
            u = queue.popleft()
            for e in adj[u]:
                v = target[e]
                if residual[e] and level[v] < 0:
                    level[v] = level[u] + 1
                    queue.append(v)
        if level[sink] < 0:
            a = [p for p, i in points.items() if level[i] >= 0]
            b = [w for w, i in workers.items() if level[i] >= 0]
            required = sum(demand[p] for p in a)
            available = sum(slots[w] for w in b)
            cut = Cut(
                points=a,
                workers=b,
                required=required,
                available=available,
                cut_capacity=total - required + available,
                deficit=required - available,
            )
            break
        cursor = [0] * len(adj)
        while sent := push(0, total - flow):
            flow += sent
    return Proof(
        flow=flow,
        assignment=[
            Assignment(point=p, worker=w, forks=residual[e ^ 1])
            for p, w, e in middle
            if residual[e ^ 1]
        ],
        cut=cut,
    )
