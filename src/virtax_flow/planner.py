"""Cost-based checkpoint planning for :func:`virtax_flow.bisect`.

The classic full checkpoint chain captures ``N+1`` memory points and forks
``N`` machines during the forward pass. That wins when each health check is
expensive (minutes of a migration), and loses badly when checks are cheap and
points/forks dominate (``docs/BISECT.md`` works this out for the 8-step demo).

This module makes the trade-off explicit instead of assuming one regime:

* ``linear`` - capture point 0, check it on a fresh fork, execute steps in
  place on one disposable branch checking after each, then confirm on a fresh
  fork from point 0: one point and three forks total (initial check, in-place
  pass, confirmation).
* ``segmented`` - capture checkpoints every ``k`` steps, execute each segment
  in place, binary-search the failing segment over checkpoints, then binary
  -search within that segment by replaying at most ``k-1`` steps per probe.
* ``checkpointed`` - the original full chain (``k=1``), with no prefix replay.

``expected_cost`` simulates the *actual* deterministic search for every
possible culprit step under a uniform prior and averages the exact work
(counting points, forks, prefix step re-executions, checks and confirmation).
``plan`` searches uniform strides and dynamic-programming variable partitions
for the cheapest strategy. Costs must be measured on the target client (see
``bisect(..., strategy="auto")``) or supplied explicitly; no timings are
hard-coded or invented here.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

Strategy = str  # "auto" | "linear" | "segmented" | "checkpointed"


@dataclass(frozen=True)
class CostModel:
    """Measured or supplied cost of each primitive, in seconds.

    ``step_seconds[i]`` is the cost of step ``i+1``; ``point`` is one
    ``machine.capture(wait=True)``; ``fork`` is one disk copy + disk ready +
    machine create + branch cleanup; ``check`` is the predicate itself
    (excluding the fork needed to reach the checkpoint).
    """

    step_seconds: tuple[float, ...]
    point: float
    fork: float
    check: float
    no_failure_prob: float = 0.0

    def __post_init__(self) -> None:
        steps = tuple(float(v) for v in self.step_seconds)
        object.__setattr__(self, "step_seconds", steps)
        if not steps:
            raise ValueError("step_seconds must not be empty")
        if any(v < 0 for v in (*steps, self.point, self.fork, self.check)):
            raise ValueError("costs must be non-negative")
        if not 0.0 <= self.no_failure_prob < 1.0:
            raise ValueError("no_failure_prob must be in [0, 1)")

    @property
    def n(self) -> int:
        return len(self.step_seconds)

    @property
    def prefix(self) -> tuple[float, ...]:
        out = [0.0]
        for value in self.step_seconds:
            out.append(out[-1] + value)
        return tuple(out)

    def as_dict(self) -> dict[str, Any]:
        return {
            "step_seconds": list(self.step_seconds),
            "point": round(self.point, 6),
            "fork": round(self.fork, 6),
            "check": round(self.check, 6),
            "no_failure_prob": self.no_failure_prob,
        }


@dataclass(frozen=True)
class Plan:
    """A concrete bisect strategy with its predicted work under ``costs``."""

    strategy: str
    boundaries: tuple[int, ...]
    expected_seconds: float
    expected_checks: float
    expected_points: int
    costs: CostModel
    reason: str = ""
    max_points: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "boundaries": list(self.boundaries),
            "expected_seconds": round(self.expected_seconds, 6),
            "expected_checks": round(self.expected_checks, 6),
            "expected_points": self.expected_points,
            "costs": self.costs.as_dict(),
            "reason": self.reason,
            "max_points": self.max_points,
        }


def _validate(boundaries: Sequence[int], n: int) -> tuple[int, ...]:
    b = tuple(int(v) for v in boundaries)
    if not b or b[0] != 0 or b[-1] != n:
        raise ValueError(f"boundaries must start at 0 and end at {n}")
    if any(x >= y for x, y in pairwise(b)):
        raise ValueError("boundaries must be strictly increasing")
    return b


def _search_cost(
    costs: CostModel, boundaries: tuple[int, ...], culprit: int, strategy: str
) -> tuple[float, int]:
    """Exact (seconds, checks) of locating+confirming one culprit step."""
    prefix = costs.prefix
    probe = costs.fork + costs.check
    checks = 0
    seconds = 0.0

    if strategy == "linear":
        # Initial check on a fork from point 0, then one disposable branch
        # executing steps 1..culprit in place and checking after each, then
        # confirmation on a fresh fork from point 0. Three forks total.
        seconds = 3 * costs.fork + 2 * prefix[culprit] + (culprit + 2) * costs.check
        checks = culprit + 2
        return seconds, checks

    # 1. Check point 0 passes (final_ok at n is paid unconditionally outside).
    seconds += probe
    checks += 1

    # 2. Binary search over interior checkpoint boundaries.
    lo_b, hi_b = 0, len(boundaries) - 1
    while hi_b - lo_b > 1:
        mid = (lo_b + hi_b) // 2
        seconds += probe
        checks += 1
        if boundaries[mid] < culprit:
            lo_b = mid
        else:
            hi_b = mid

    # 3. Binary search within the failing segment (prefix replay from its start).
    lo, hi = boundaries[lo_b], boundaries[hi_b]
    while hi - lo > 1:
        mid = (lo + hi) // 2
        seconds += probe + (prefix[mid] - prefix[lo])
        checks += 1
        if mid < culprit:
            lo = mid
        else:
            hi = mid

    # 4. Confirm on a fresh fork from the segment's start boundary (not from
    # the last intra-segment probe index `lo`).
    seconds += probe + (prefix[culprit] - prefix[boundaries[lo_b]])
    checks += 1
    return seconds, checks


def expected_cost(
    costs: CostModel, boundaries: tuple[int, ...], *, strategy: str | None = None
) -> float:
    """Expected total seconds under a uniform prior over the culprit step."""
    n = costs.n
    b = _validate(boundaries, n)
    mode = strategy or _infer_strategy(b, n)
    p_fail = 1.0 - costs.no_failure_prob
    failure = sum(_search_cost(costs, b, j, mode)[0] for j in range(1, n + 1)) / n
    if mode == "linear":
        # Point 0 only; steps run during the in-place search. A clean run pays
        # one fork, all steps and n checks.
        clean = 2 * costs.fork + (n + 1) * costs.check + sum(costs.step_seconds)
        return costs.point + (1.0 - p_fail) * clean + p_fail * failure
    m = len(b) - 1
    forward = sum(costs.step_seconds) + len(b) * costs.point + m * costs.fork
    final_ok = costs.fork + costs.check
    return forward + final_ok + p_fail * failure


def expected_checks(
    costs: CostModel, boundaries: tuple[int, ...], *, strategy: str | None = None
) -> float:
    """Expected number of health-check invocations under a uniform prior."""
    n = costs.n
    b = _validate(boundaries, n)
    mode = strategy or _infer_strategy(b, n)
    p_fail = 1.0 - costs.no_failure_prob
    failure_checks = sum(_search_cost(costs, b, j, mode)[1] for j in range(1, n + 1)) / n
    if mode == "linear":
        return (1.0 - p_fail) * (n + 1) + p_fail * failure_checks
    return 1.0 + p_fail * failure_checks


def _infer_strategy(b: tuple[int, ...], n: int) -> str:
    if len(b) == 2:
        return "linear"
    if b == tuple(range(n + 1)):
        return "checkpointed"
    return "segmented"


def _strides(n: int) -> list[tuple[int, ...]]:
    out: list[tuple[int, ...]] = []
    for k in range(2, n):
        b = list(range(0, n, k))
        if b[-1] != n:
            b.append(n)
        out.append(tuple(b))
    out.append(tuple(range(n + 1)))
    return out


def _dp_boundaries(costs: CostModel, segments: int) -> tuple[int, ...]:
    """Optimal checkpoint placement for a fixed number of segments (DP).

    Segment cost is the mean over its culprits of the intra-segment binary
    search + confirmation, plus the point/fork needed to end the segment.
    The checkpoint-boundary search cost is a constant for a fixed segment
    count, so minimizing this sum minimizes total expected work too.
    """
    n, prefix = costs.n, costs.prefix
    fork, point, check = costs.fork, costs.point, costs.check
    probe = fork + check
    seg_cost = [[0.0] * (n + 1) for _ in range(n + 1)]

    def intra(a: int, b: int, culprit: int) -> tuple[float, int]:
        sec = probe
        checks = 1
        lo, hi = a, b
        while hi - lo > 1:
            mid = (lo + hi) // 2
            sec += probe + (prefix[mid] - prefix[a])
            checks += 1
            if mid < culprit:
                lo = mid
            else:
                hi = mid
        return sec + probe + (prefix[culprit] - prefix[a]), checks + 1

    for a in range(n):
        for b in range(a + 1, n + 1):
            sec = sum(intra(a, b, j)[0] for j in range(a + 1, b + 1)) / (b - a)
            seg_cost[a][b] = sec + point + fork

    inf = float("inf")
    dp = [[inf] * (n + 1) for _ in range(segments + 1)]
    prev = [[0] * (n + 1) for _ in range(segments + 1)]
    dp[0][0] = 0.0
    for s in range(1, segments + 1):
        for b in range(s, n + 1):
            for a in range(s - 1, b):
                cand = dp[s - 1][a] + seg_cost[a][b]
                if cand < dp[s][b]:
                    dp[s][b] = cand
                    prev[s][b] = a
    out = []
    at = n
    for s in range(segments, 0, -1):
        out.append(at)
        at = prev[s][at]
    out.append(0)
    return tuple(reversed(out))


def plan(
    costs: CostModel,
    *,
    strategy: Strategy = "auto",
    allow_in_place: bool = False,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> Plan:
    """Choose the cheapest checkpoint strategy for ``costs``.

    ``strategy="auto"`` isolates checks on fresh forks unless ``allow_in_place=True``
    admits linear alongside checkpoint plans. Only opt in or force ``"linear"``
    for idempotent checks that cannot affect later steps or checks.
    Automatic planning evaluates the full chain, uniform strides, and
    DP-optimized variable partitions (exhaustive for N <= 32, geometric stride
    ladder above that), scoring each with the
    exact expected cost. ``strategy="linear"``, ``"segmented"`` and
    ``"checkpointed"`` force the corresponding family.

    ``max_points`` caps the number of live frozen memory points (and thus
    frozen point disks) at any time. For a budget ``B >= 2`` over ``N`` steps,
    the tightest uniform stride uses ``ceil(N/(B-1))`` steps per segment;
    ``B = 1`` allows only the linear strategy. Every candidate is still scored
    with exact per-culprit simulation, and an infeasible budget raises
    ``ValueError``.
    """
    if strategy not in ("auto", "linear", "segmented", "checkpointed"):
        raise ValueError(f"unknown strategy {strategy!r}")
    n = costs.n
    if max_points is not None and max_points < 1:
        raise ValueError("max_points must be at least 1")
    if segment_size is not None and segment_size < 2 and strategy in ("auto", "segmented"):
        raise ValueError("segment_size must be at least 2")
    if strategy == "segmented" and n < 3:
        raise ValueError("segmented strategy requires at least 3 steps")

    def stride_boundaries(size: int) -> tuple[int, ...]:
        return (*tuple(range(0, n, size)), n)

    full = tuple(range(n + 1))
    candidates: list[tuple[int, ...]]
    if strategy == "linear":
        candidates = []
    elif strategy == "checkpointed":
        candidates = [full]
    elif segment_size is not None:
        candidates = [stride_boundaries(segment_size)]
        if strategy == "auto":
            candidates.append(full)
    else:
        if n <= 32:
            candidates = _strides(n)
            limit = n
        else:
            # For long step lists, evaluate a geometric ladder of strides
            # instead of every stride 2..n-1; `_search_cost` still simulates
            # every culprit exactly for each candidate.
            ladder = (2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256)
            candidates = [
                stride_boundaries(k)
                for k in ladder if k < n
            ] + [full]
            limit = 0  # skip the O(n^3) DP past 32 steps
        if max_points is not None and max_points >= 2:
            # Guarantee the tightest budget-respecting stride is considered.
            tight = max(2, math.ceil(n / (max_points - 1)))
            candidates.append(stride_boundaries(tight))
        for segments in range(2, limit + 1):
            candidates.append(_dp_boundaries(costs, segments))
        if strategy == "segmented":
            candidates = [c for c in candidates if c != full]

    # (0, n) can represent a two-point checkpoint plan or a one-point
    # linear pass. Keep the execution mode explicit when scoring and budgeting.
    eligible = [
        ("checkpointed" if b == full else "segmented", b)
        for b in dict.fromkeys(candidates)
        if max_points is None or len(b) <= max_points
    ]
    linear_eligible = strategy == "linear" or (strategy == "auto" and allow_in_place)
    if linear_eligible:
        eligible.insert(0, ("linear", (0, n)))
    if not eligible:
        raise ValueError(
            f"no {strategy} strategy fits max_points={max_points} for {n} steps"
        )

    best: Plan | None = None
    full_cost = expected_cost(costs, full, strategy="checkpointed")
    for mode, boundaries in eligible:
        sec = expected_cost(costs, boundaries, strategy=mode)
        key = (sec, len(boundaries))
        if best is None or key < (best.expected_seconds, len(best.boundaries)):
            best = Plan(
                strategy=mode,
                boundaries=boundaries,
                expected_seconds=sec,
                expected_checks=expected_checks(costs, boundaries, strategy=mode),
                expected_points=1 if mode == "linear" else len(boundaries),
                costs=costs,
            )
    assert best is not None
    alternatives = f"checkpointed={full_cost:.3f}s, chosen={best.expected_seconds:.3f}s"
    if linear_eligible:
        linear_cost = expected_cost(costs, (0, n), strategy="linear")
        alternatives = f"linear={linear_cost:.3f}s, {alternatives}"
    best = Plan(
        strategy=best.strategy,
        boundaries=best.boundaries,
        expected_seconds=best.expected_seconds,
        expected_checks=best.expected_checks,
        expected_points=best.expected_points,
        costs=best.costs,
        reason=f"minimum expected work ({alternatives}) under uniform culprit prior",
        max_points=max_points,
    )
    return best
