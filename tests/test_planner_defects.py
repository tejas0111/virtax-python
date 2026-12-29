"""Regression tests for planner/engine parity and edge cases."""

from __future__ import annotations

import pytest
from test_bisect import stateful, steps_with_bad

from virtax_flow import bisect
from virtax_flow.planner import CostModel, expected_checks, expected_cost, plan


@pytest.fixture
def cluster():
    import test_bisect as tb

    import virtax_flow.testing as testing

    with testing.Control(exec_handler=stateful) as running:
        tb.cluster_files = running._files
        yield running


@pytest.fixture
def client(cluster):
    import virtax_flow

    with virtax_flow.connect(cluster.endpoint, api_key="test", timeout=300) as connected:
        yield connected


@pytest.fixture
def machine(client):
    boot = client.image.oci("docker.io/library/busybox:1.37")
    return client.machine.create(boot.id, wait=True)


@pytest.mark.parametrize("calibrate", [False, True])
def test_auto_isolates_checks_that_consume_pending_records(client, machine, cluster, calibrate):
    steps = steps_with_bad(4, 3)
    steps[0] = ["set", "/pending", "record"]
    costs = None if calibrate else CostModel((0.01,) * 4, point=1, fork=1, check=0.001)

    def check(branch):
        files = cluster._files.get(branch.id, {})
        pending = files.pop(b"/pending", None)
        return pending is None or files.get(b"/step/3") != b"BAD"

    # In-place probing consumes the record before step 3 can break it.
    linear = bisect(client, steps, check, from_=machine.id, strategy="linear", costs=costs)
    assert not linear.reproduced
    result = bisect(client, steps, check, from_=machine.id, strategy="auto", costs=costs)
    assert result.first_bad == 3
    assert result.confirmed is True
    assert result.strategy in ("segmented", "checkpointed")


def test_linear_cost_model_counts_three_forks_and_two_prefix_replays():
    costs = CostModel(step_seconds=(0.1,) * 4, point=0.2, fork=0.3, check=0.05)
    # 1 point (capture 0); for culprit j: initial check (1 fork),
    # in-place search (1 fork + j*(step+check)), confirmation
    # (1 fork + j*step + check): j+2 checks total.
    mean_culprit = (1 + 2 + 3 + 4) / 4
    expected = (
        costs.point
        + 3 * costs.fork
        + 2 * mean_culprit * 0.1
        + (mean_culprit + 2) * costs.check
    )
    assert expected_cost(costs, (0, 4), strategy="linear") == pytest.approx(expected)
    assert expected_checks(costs, (0, 4), strategy="linear") == pytest.approx(
        mean_culprit + 2
    )


@pytest.mark.parametrize("strategy", ["segmented", "checkpointed", "linear"])
def test_callable_boolean_check_works_in_every_strategy(client, machine, strategy):
    import test_bisect as tb

    def check(branch):
        files = tb.cluster_files.get(branch.id, {})
        return files.get(b"/step/6") != b"BAD"

    result = bisect(
        client, steps_with_bad(8, 6), check, from_=machine.id,
        strategy=strategy, segment_size=4 if strategy == "segmented" else None,
    )
    assert result.first_bad == 6
    assert result.confirmed is True


@pytest.mark.parametrize("n", [1, 2])
def test_forced_segmented_on_small_n_raises_value_error(n):
    costs = CostModel(step_seconds=(0.1,) * n, point=0.1, fork=0.1, check=0.1)
    with pytest.raises(ValueError, match="at least 3 steps"):
        plan(costs, strategy="segmented")


def test_auto_honors_segment_size():
    costs = CostModel(step_seconds=(0.01,) * 16, point=0.1, fork=0.1, check=0.5)
    default = plan(costs, strategy="auto")
    chosen = plan(costs, strategy="auto", segment_size=4)
    assert default.boundaries != chosen.boundaries
    assert chosen.boundaries == (0, 4, 8, 12, 16)


def test_cli_flag_overrides_scenario_strategy(capsys, tmp_path):
    import json
    from pathlib import Path

    from virtax_flow.__main__ import main

    scenario = tmp_path / "scenario.json"
    source = Path(__file__).resolve().parent.parent / "examples/bisect-scenario.json"
    spec = json.loads(source.read_text(encoding="utf-8"))
    spec["strategy"] = "checkpointed"
    scenario.write_text(json.dumps(spec), encoding="utf-8")
    report = tmp_path / "out.json"
    assert main([
        "bisect", str(scenario), "--simulate", "--strategy", "auto", "--json", str(report)
    ]) == 0
    capsys.readouterr()
    data = json.loads(report.read_text(encoding="utf-8"))
    # The scenario asks for checkpointed (plan=None); an explicit --strategy
    # auto must override it and produce a calibrated plan, whatever strategy
    # the millisecond calibration selects under load.
    assert data["plan"] is not None
    assert data["strategy"] == data["plan"]["strategy"]


@pytest.mark.parametrize(
    ("strategy", "boundaries"),
    [
        ("linear", (0, 4)),
        ("segmented", (0, 2, 4)),
        ("checkpointed", (0, 1, 2, 3, 4)),
    ],
)
def test_predicted_cost_matches_actual_api_calls(
    client, machine, strategy, boundaries
):
    costs = CostModel(step_seconds=(0.02, 0.03, 0.01, 0.04), point=0.2,
                      fork=0.3, check=0.05)
    totals = []
    for bad in range(1, 5):
        counts = {"capture": 0, "create": 0, "check": 0, "steps": []}
        orig_capture, orig_create, orig_exec = (
            client.machine.capture, client.machine.create, client.machine.exec
        )

        def capture(*args, _orig=orig_capture, _counts=counts, **kwargs):
            _counts["capture"] += 1
            return _orig(*args, **kwargs)

        def create(*args, _orig=orig_create, _counts=counts, **kwargs):
            _counts["create"] += 1
            return _orig(*args, **kwargs)

        def exec_(mid, command, _orig=orig_exec, _counts=counts, **kwargs):
            if list(command) == ["healthy"]:
                _counts["check"] += 1
            else:
                _counts["steps"].append(int(command[1].rsplit("/", 1)[-1]))
            return _orig(mid, command, **kwargs)

        client.machine.capture = capture
        client.machine.create = create
        client.machine.exec = exec_
        try:
            result = bisect(
                client, steps_with_bad(4, bad), ["healthy"],
                from_=machine.id, strategy=strategy,
                costs=None if strategy == "checkpointed" else costs,
                segment_size=2 if strategy == "segmented" else None,
            )
        finally:
            client.machine.capture = orig_capture
            client.machine.create = orig_create
            client.machine.exec = orig_exec
        assert result.first_bad == bad
        actual = (
            counts["capture"] * costs.point
            + counts["create"] * costs.fork
            + counts["check"] * costs.check
            + sum(costs.step_seconds[i - 1] for i in counts["steps"])
        )
        totals.append(actual)
    assert sum(totals) / len(totals) == pytest.approx(
        expected_cost(costs, boundaries, strategy=strategy), rel=1e-6
    )


def test_linear_flaky_check_does_not_confirm_last_step(client, machine, cluster):
    import test_bisect as tb

    calls = {"n": 0}

    def check(branch):
        files = tb.cluster_files.get(branch.id, {})
        healthy = not any(v == b"BAD" for v in files.values())
        if healthy:
            return True
        calls["n"] += 1
        # Only the final check_point(n) fails; every in-place check passes.
        return calls["n"] != 1

    result = bisect(
        client, steps_with_bad(4, 2), check, from_=machine.id, strategy="linear"
    )
    assert result.reproduced is False
    assert result.first_bad is None
    assert result.error
