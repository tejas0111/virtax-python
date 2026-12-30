"""Restore independent and coordinated checkpoints of the same three writers."""

from virtax_flow.testing.fleet_demo import TIERS, run_demo


def show(epochs: list[int]) -> str:
    return ",".join(f"{tier}={epoch}" for tier, epoch in zip(TIERS, epochs, strict=True))


if __name__ == "__main__":
    report, torn, frozen, live = run_demo()
    print(report.format())
    assert report.status == "consistent" and report.cleanup_ok
    assert torn == [1, 2, 3] and frozen == [3, 3, 3] and live == [4, 4, 4]
    print(f"independent captures: {show(torn)} (inconsistent)")
    print(f"fleet cut protocol: {show(frozen)} (points ready), resumed -> {show(live)}")
