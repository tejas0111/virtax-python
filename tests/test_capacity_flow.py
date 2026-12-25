"""Independent job-by-job oracle, including zero demands and zero capacities."""

from collections import Counter
from collections.abc import Callable
from functools import cache
from itertools import product

from virtax_flow._capacity_flow import solve

Vector = tuple[int, ...]
Edges = frozenset[tuple[str, str]]


def oracle(
    demand: dict[str, int], workers: tuple[str, ...], edges: Edges
) -> Callable[[Vector], int]:
    jobs = [
        tuple(i for i, w in enumerate(workers) if (p, w) in edges)
        for p, n in demand.items()
        for _ in range(n)
    ]

    @cache
    def best(index: int, remaining: Vector) -> int:
        if index == len(jobs):
            return 0
        result = best(index + 1, remaining)
        for i in jobs[index]:
            if remaining[i]:
                after = (*remaining[:i], remaining[i] - 1, *remaining[i + 1 :])
                result = max(result, 1 + best(index + 1, after))
        return result

    return lambda slots: best(0, slots)


def verify(demand: dict[str, int], slots: dict[str, int], edges: Edges, expected: int) -> None:
    proof = solve(demand, slots, edges)
    assert proof["flow"] == expected
    sent: Counter[str] = Counter()
    used: Counter[str] = Counter()
    previous = ("", "")
    for row in proof["assignment"]:
        p, w, n = row["point"], row["worker"], row["forks"]
        assert n > 0 and (p, w) in edges and previous < (p, w)
        previous = (p, w)
        sent[p] += n
        used[w] += n
        assert sent[p] <= demand[p] and used[w] <= slots[w]
    assert sum(sent.values()) == expected
    total = sum(demand.values())
    cut = proof["cut"]
    if expected == total:
        assert cut is None
        return
    assert cut is not None
    # Reconstruct alternating closure from the witness, independently of residual IDs.
    a = {p for p, n in demand.items() if sent[p] < n}
    while True:
        b = {w for p, w in edges if p in a and w in slots}
        more = {r["point"] for r in proof["assignment"] if r["worker"] in b} - a
        if not more:
            break
        a.update(more)
    need = sum(demand[p] for p in a)
    have = sum(slots[w] for w in b)
    assert cut["points"] == sorted(a) and cut["workers"] == sorted(b)
    assert cut["required"] == need and cut["available"] == have
    assert cut["cut_capacity"] == total - need + have == expected
    assert cut["deficit"] == need - have == total - expected > 0


def test_exhaustive_graphs_and_losses() -> None:
    for count in range(1, 4):
        points = tuple("abc"[:count])
        for needs in product(range(3), repeat=count):
            demand = dict(zip(points, needs, strict=True))
            smaller: dict[tuple[Edges, Vector], int] = {}
            for size in range(4):
                workers = tuple("xyz"[:size])
                pairs = list(product(points, workers))
                results: dict[tuple[Edges, Vector], int] = {}
                for mask in range(1 << len(pairs)):
                    edges = frozenset(e for i, e in enumerate(pairs) if mask & (1 << i))
                    best = oracle(demand, workers, edges)
                    subsets = []
                    for bits in range(1 << count):
                        subset = {p for i, p in enumerate(points) if bits & (1 << i)}
                        neighbors = tuple(
                            i for i, w in enumerate(workers) if any((p, w) in edges for p in subset)
                        )
                        subsets.append((sum(demand[p] for p in subset), neighbors))
                    # Every deletion is an already verified smaller graph after order-preserving renaming.
                    deleted = []
                    for lost in workers:
                        rename = dict(
                            zip((w for w in workers if w != lost), workers[:-1], strict=True)
                        )
                        deleted.append(frozenset((p, rename[w]) for p, w in edges if w != lost))
                    for values in product(range(3), repeat=size):
                        flow = best(values)
                        verify(demand, dict(zip(workers, values, strict=True)), edges, flow)
                        assert sum(needs) - flow == max(
                            n - sum(values[i] for i in indices) for n, indices in subsets
                        )
                        for i, reduced in enumerate(deleted):
                            assert smaller[reduced, values[:i] + values[i + 1 :]] <= flow
                            if values[i]:
                                assert (
                                    results[edges, (*values[:i], values[i] - 1, *values[i + 1 :])]
                                    <= flow
                                )
                        for pair in edges:
                            assert results[edges - {pair}, values] <= flow
                        results[edges, values] = flow
                smaller = results


def test_uncertainty_completions() -> None:
    # The 2x2 universe includes smaller graphs by setting slots/demand to zero.
    workers = ("x", "y")
    pairs = list(product("ab", workers))
    masks = range(16)
    edges = [frozenset(e for i, e in enumerate(pairs) if mask & (1 << i)) for mask in masks]
    intervals = [(a, b) for a in range(3) for b in range(a, 3)]
    for needs in product(range(3), repeat=2):
        demand = dict(zip("ab", needs, strict=True))
        real = {}
        bounds = {}
        for mask in masks:
            best = oracle(demand, workers, edges[mask])
            for slots in product(range(3), repeat=2):
                real[mask, slots] = best(slots)
                bounds[mask, slots] = solve(
                    demand, dict(zip(workers, slots, strict=True)), edges[mask]
                )["flow"]
        for lo in masks:
            for hi in masks:
                if lo & ~hi:
                    continue
                completions = [m for m in masks if not (lo & ~m or m & ~hi)]
                for (a, b), (c, d) in product(intervals, repeat=2):
                    for pin in masks:
                        low, high = bounds[lo & pin, (a, c)], bounds[hi & pin, (b, d)]
                        assert low <= bounds[lo, (a, c)] and high <= bounds[hi, (b, d)]
                        actual = [
                            real[m & pin, (i, j)]
                            for m in completions
                            for i in range(a, b + 1)
                            for j in range(c, d + 1)
                        ]
                        assert low == min(actual) <= max(actual) == high


def test_large_greedy_trap_and_worker_deletion() -> None:
    n = (1 << 30) - 1
    demand = {"a": n, "b": n}
    edges = frozenset({("a", "x"), ("a", "y"), ("b", "x")})
    verify(demand, {"x": n, "y": n}, edges, 2 * n)
    verify(demand, {"x": n}, edges, n)
