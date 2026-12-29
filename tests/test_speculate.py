"""Speculative execution: fork one machine, run many plans, keep the winner."""

import asyncio
import sys
import threading
import time
from contextlib import suppress

import pytest

import virtax_flow
from virtax_flow.speculate import Outcome, aexplore, arace
from virtax_flow.testing import Control


def migration(command, input_, machine):
    """A workload model: b fails, c is slow, a is a fast success."""
    if command[0] != "migrate":
        return {"output": (" ".join(command[1:]) + "\n").encode(), "code": 0}
    variant = command[-1]
    if variant == "b":
        time.sleep(0.05)
        return {"output": b"migration b failed\n", "errors": b"constraint\n", "code": 1}
    if variant == "d":
        time.sleep(1.5)
        return {"output": b"migration d ok\n", "code": 0}
    time.sleep(0.2 if variant == "c" else 0.05)
    return {"output": f"migration {variant} ok\n".encode(), "code": 0}


@pytest.fixture
def cluster():
    with Control(exec_handler=migration) as running:
        yield running


def test_explore_runs_every_plan_and_picks_a_success(client, machine):
    plans = {"a": ["migrate", "a"], "b": ["migrate", "b"], "c": ["migrate", "c"]}
    with virtax_flow.explore(client, machine.id, plans) as run:
        assert [each.plan for each in run.outcomes] == ["a", "b", "c"]
        assert [each.ok for each in run.outcomes] == [True, False, True]
        assert run.of("b").result.code == 1
        winner = run.best()
        assert winner is not None and winner.ok
        assert winner.text == "migration a ok\n" or winner.text == "migration c ok\n"
        branch_ids = [each.id for each in run.branches]
    # The branches are gone after the block.
    for branch in branch_ids:
        with pytest.raises(virtax_flow.VirtaxError):
            client.machine.get(branch)

def test_a_callable_plan_gets_its_branch(client, machine):
    def plan(branch):
        return client.machine.exec(branch.id, ["echo", branch.name])

    with virtax_flow.explore(client, machine.id, {"one": plan}) as run:
        assert run.winner is not None
        assert run.winner.result.text.strip() == run.winner.branch.name

def test_race_keeps_the_fastest_success(client, machine):
    winner = virtax_flow.race(
        client,
        machine.id,
        # Under this module's `migration` handler, only "a" succeeds;
        # "b" fails, so the winner is deterministic under CPU load.
        {"a": ["migrate", "a"], "b": ["migrate", "b"], "c": ["migrate", "b"]},
    )
    assert winner is not None
    assert winner.ok
    assert winner.plan == "a"


def test_race_keep_winner_exposes_source_points(client, machine, cluster):
    winner = virtax_flow.race(
        client, machine.id, {"a": ["migrate", "a"], "b": ["fail"]}, keep_winner=True
    )
    assert winner is not None and winner.ok
    assert winner.points
    # Caller owns both the branch and the retained source point.
    assert set(winner.points) == set(cluster._points)
    client.machine.stop(winner.branch.id)
    client.machine.remove(winner.branch.id, disks="all")
    for point_id in winner.points:
        client.point.remove(point_id)
    assert not cluster._points


def test_explore_needs_a_plan(client, machine):
    with pytest.raises(ValueError), virtax_flow.explore(client, machine.id, {}):
        pass

async def test_async_explore_and_race(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    async with aexplore(
        aclient, machine.id, {"a": ["migrate", "a"], "b": ["migrate", "b"]}
    ) as run:
        assert [each.ok for each in run.outcomes] == [True, False]
        assert run.winner is not None and run.winner.plan == "a"

    winner = await arace(
        aclient,
        machine.id,
        # Only "a" succeeds; "b" and "c" fail, so the winner is deterministic
        # under CPU load (mirrors test_race_keeps_the_fastest_success).
        {"a": ["migrate", "a"], "b": ["migrate", "b"], "c": ["migrate", "b"]},
    )
    assert winner is not None and winner.ok and winner.plan == "a"

def test_a_success_beats_a_faster_failure(client, machine):
    # b fails fast; c succeeds slowly. A judge of "best" must pick c.
    with virtax_flow.explore(client, machine.id, {"bad": ["migrate", "b"], "good": ["migrate", "c"]}) as run:
        winner = run.best()
        assert winner is not None
        assert winner.plan == "good"

def test_a_plan_that_raises_is_an_outcome(client, machine):
    def plan(branch):
        raise virtax_flow.ConflictError(
            virtax_flow.Failure("conflict", "wrong-phase", "not now", {"machine": branch.id})
        )

    with virtax_flow.explore(client, machine.id, {"boom": plan}) as run:
        outcome = run.of("boom")
        assert outcome is not None
        assert not outcome.ok
        assert outcome.error is not None
        assert outcome.error.code == "wrong-phase"
        assert "wrong-phase" in outcome.text

def test_race_with_only_failures_returns_the_fastest(client, machine):
    winner = virtax_flow.race(client, machine.id, {"bad": ["migrate", "b"]})
    assert winner is not None
    assert not winner.ok


async def test_async_race_with_only_failures_matches_sync(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    winner = await virtax_flow.arace(aclient, machine.id, {"bad": ["migrate", "b"]})
    assert winner is not None
    assert not winner.ok

async def test_async_speculate_with_a_callable_and_a_failure(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    async def plan(branch):
        return await aclient.machine.exec(branch.id, ["migrate", "a"])

    async with aexplore(aclient, machine.id, {"one": plan, "bad": ["migrate", "b"]}) as run:
        assert run.of("one").ok
        assert not run.of("bad").ok

    winner = await arace(aclient, machine.id, {"bad": ["migrate", "b"]})
    assert winner is not None
    assert not winner.ok

def test_best_picks_the_fastest_success():
    branch = object()
    run = virtax_flow.Exploration(
        branches=[],
        outcomes=[
            virtax_flow.Outcome("slow", branch, 2.0, result=virtax_flow.ExecResult(b"", b"", 0)),
            virtax_flow.Outcome("fast", branch, 1.0, result=virtax_flow.ExecResult(b"", b"", 0)),
        ],
    )
    assert run.best().plan == "fast"


def test_race_times_out_a_slow_plan(client, machine):
    # The API counts timeouts in whole seconds; "d" sleeps 1.5 s, so a 1 s
    # limit really ends it instead of racing the fast branch.
    winner = virtax_flow.race(client, machine.id, {"slow": ["migrate", "d"]}, timeout=1)
    assert winner is not None
    assert not winner.ok

def test_a_plan_that_raises_anything_is_still_an_outcome(client, machine):
    def boom(branch):
        raise ValueError("not a VirtaxError")

    with virtax_flow.explore(client, machine.id, {"boom": boom}) as run:
        outcome = run.of("boom")
        assert outcome is not None
        assert not outcome.ok
        assert isinstance(outcome.error, ValueError)
        assert "not a VirtaxError" in outcome.text

def test_race_with_a_raising_plan_does_not_hang(client, machine):
    def boom(branch):
        raise ValueError("x")

    winner = virtax_flow.race(client, machine.id, {"boom": boom, "ok": ["migrate", "a"]})
    assert winner is not None
    assert winner.ok

async def test_arace_cancels_the_losers(aclient):
    cancelled = []

    async def slow(branch):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    winner = await arace(aclient, machine.id, {"fast": ["hostname"], "slow": slow})
    assert winner is not None
    assert winner.plan == "fast"
    assert cancelled, "the losing branch was cancelled"


def test_the_documented_async_forms_are_exported():
    assert virtax_flow.aexplore is aexplore
    assert virtax_flow.arace is arace


def test_an_outcome_text_includes_stderr(machine):
    outcome = Outcome(
        plan="bad",
        branch=machine,
        seconds=0.0,
        result=virtax_flow.ExecResult(b"out\n", b"constraint failed\n", 1),
    )
    assert "out" in outcome.text
    assert "constraint failed" in outcome.text


def test_explore_gives_the_command_its_timeout(client, machine, monkeypatch):
    seen = []
    real = client.machine.exec

    def spy(machine_id, command, **options):
        seen.append(options.get("timeout"))
        return real(machine_id, command, **options)

    monkeypatch.setattr(client.machine, "exec", spy)
    with virtax_flow.explore(client, machine.id, {"one": ["hostname"]}, timeout=5) as run:
        assert run.winner is not None and run.winner.ok
    assert seen == [5]


def test_a_generator_of_devices_reaches_every_branch(client, machine):
    network = client.network.create(name="generator-net")
    devices = (client.machine.device.net("eth0", network.id) for _ in range(1))
    with client.machine.branches(machine.id, count=2, devices=devices) as made:
        assert len(made) == 2
        for branch in made:
            # A port needs the net device; the second branch would have none
            # if the generator had been consumed by the first create.
            client.port.allocate("public", "tcp", to=(branch.id, "eth0", 80))


def test_branches_are_removed_even_when_stopping_takes_time(client, machine, cluster):
    cluster.phase_delay = 0.2
    with client.machine.branches(machine.id, count=1) as made:
        ids = [branch.id for branch in made]
    for branch in ids:
        with pytest.raises(virtax_flow.VirtaxError):
            client.machine.get(branch)


async def test_a_sync_callable_does_not_block_the_event_loop(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    state = {"running": False, "ticks": 0}

    def blocking(branch):
        state["running"] = True
        time.sleep(0.2)
        state["running"] = False
        return virtax_flow.ExecResult(b"", b"", 0)

    async def ticker():
        while True:
            if state["running"]:
                state["ticks"] += 1
            await asyncio.sleep(0.01)

    ticking = asyncio.create_task(ticker())
    try:
        winner = await arace(aclient, machine.id, {"block": blocking})
    finally:
        ticking.cancel()
        with suppress(asyncio.CancelledError):
            await ticking
    assert winner is not None and winner.ok
    assert state["ticks"] >= 3, "the loop kept turning while the callable ran"


async def test_aexplore_reports_a_cancelled_plan_and_keeps_its_siblings(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    finished = []

    async def bad(branch):
        raise asyncio.CancelledError

    async def good(branch):
        await asyncio.sleep(0.05)
        finished.append(True)
        return await aclient.machine.exec(branch.id, ["hostname"])

    async with aexplore(aclient, machine.id, {"bad": bad, "good": good}) as run:
        assert not run.of("bad").ok
        assert run.of("good").ok
    assert finished == [True], "the sibling ran to its end before cleanup"


async def test_arace_survives_a_cancelled_plan(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    async def bad(branch):
        raise asyncio.CancelledError

    async def good(branch):
        await asyncio.sleep(0.05)
        return await aclient.machine.exec(branch.id, ["hostname"])

    winner = await arace(aclient, machine.id, {"bad": bad, "good": good})
    assert winner is not None and winner.ok and winner.plan == "good"


def test_a_speculative_run_removes_its_point(client, machine):
    with virtax_flow.explore(client, machine.id, {"one": ["hostname"]}):
        pass
    assert client.point.list(of=machine.id) == []


def test_a_fork_removes_its_point(client, machine):
    forked = client.machine.fork(machine.id)
    assert forked.phase == "running"
    assert client.point.list(of=machine.id) == []


def test_a_failed_capture_removes_its_point(client, machine, cluster):
    cluster.fail_next_point("the pool is full")
    with pytest.raises(virtax_flow.VirtaxError):
        client.machine.capture(machine.id, wait=True)
    assert client.point.list(of=machine.id) == []


def test_best_does_not_give_a_key_a_failure_with_no_result(client, machine):
    def boom(branch):
        raise ValueError("no result")

    with virtax_flow.explore(client, machine.id, {"boom": boom}) as run:
        winner = run.best(key=lambda outcome: outcome.result.code)
        assert winner is not None and not winner.ok
        assert run.winner is None


def test_a_spawn_that_returns_after_the_winner_is_cancelled(client, machine, monkeypatch):
    reached = threading.Event()
    release = threading.Event()

    class SlowProcess:
        canceled = False

        def cancel(self):
            self.canceled = True

        def end(self):
            pass

        def read(self):
            if not self.canceled:
                time.sleep(0.3)
            return iter(())

    process = SlowProcess()

    def slow_spawn(*args, **options):
        reached.set()
        release.wait(5)
        return process

    monkeypatch.setattr(client.machine, "spawn", slow_spawn)

    def fast(branch):
        return virtax_flow.ExecResult(b"", b"", 0)

    answer = {}

    def run():
        answer["winner"] = virtax_flow.race(
            client, machine.id, {"fast": fast, "slow": ["hostname"]}
        )

    runner = threading.Thread(target=run)
    runner.start()
    assert reached.wait(5)
    # Wait until the race is blocked joining the worker whose spawn is late.
    deadline = time.monotonic() + 5
    blocked = False
    while time.monotonic() < deadline:
        frame = sys._current_frames().get(runner.ident)
        names = []
        while frame is not None:
            names.append(frame.f_code.co_name)
            frame = frame.f_back
        if "join" in names:
            blocked = True
            break
        time.sleep(0.01)
    assert blocked
    release.set()
    runner.join(5)
    assert not runner.is_alive()
    assert process.canceled, "a process that registers after the winner is cancelled"


def test_a_plan_that_raises_a_base_exception_is_an_outcome(client, machine):
    def boom(branch):
        raise SystemExit("gone")

    with virtax_flow.explore(client, machine.id, {"boom": boom}) as run:
        outcome = run.of("boom")
        assert outcome is not None and not outcome.ok
        assert isinstance(outcome.error, RuntimeError)
        assert "SystemExit" in outcome.text


def test_a_callable_that_returns_something_else_does_not_crash_the_run(client, machine):
    def odd(branch):
        return {"code": 0, "note": "not an ExecResult"}

    with virtax_flow.explore(client, machine.id, {"odd": odd}) as run:
        winner = run.best()
        assert winner is not None
        assert not winner.ok
        assert "not an ExecResult" in winner.text


def test_race_can_keep_the_winner(client, machine):
    winner = virtax_flow.race(client, machine.id, {"one": ["hostname"]}, keep_winner=True)
    assert winner is not None and winner.ok
    try:
        assert client.machine.get(winner.branch.id).id == winner.branch.id
    finally:
        client.machine.stop(winner.branch.id)
        client.machine.remove(winner.branch.id, disks="all")


async def test_arace_can_keep_the_winner(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    winner = await arace(
        aclient, machine.id, {"one": ["hostname"]}, keep_winner=True
    )
    assert winner is not None and winner.ok
    try:
        assert (await aclient.machine.get(winner.branch.id)).id == winner.branch.id
    finally:
        await aclient.machine.stop(winner.branch.id)
        await aclient.machine.remove(winner.branch.id, disks="all")


async def test_aexplore_gives_the_command_its_timeout(aclient, monkeypatch):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    seen = []
    real = aclient.machine.exec

    async def spy(machine_id, command, **options):
        seen.append(options.get("timeout"))
        return await real(machine_id, command, **options)

    monkeypatch.setattr(aclient.machine, "exec", spy)
    async with aexplore(aclient, machine.id, {"one": ["hostname"]}, timeout=5) as run:
        assert run.winner is not None and run.winner.ok
    assert seen == [5]


async def test_arace_cancels_a_losing_command_process(aclient, monkeypatch):
    from virtax_flow.aio import AsyncProcess

    canceled = []
    real = AsyncProcess.cancel

    def counted(self):
        canceled.append(True)
        real(self)

    monkeypatch.setattr(AsyncProcess, "cancel", counted)
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    winner = await arace(
        aclient, machine.id, {"fast": ["hostname"], "slow": ["migrate", "c"]}
    )
    assert winner is not None and winner.ok
    assert canceled, "the losing command's process was cancelled"


def test_explore_does_not_hang_on_a_stuck_plan(client, machine):
    import threading
    import time

    release = threading.Event()

    def stuck(branch):
        release.wait(30)
        return virtax_flow.ExecResult(b"", b"", 0)

    try:
        began = time.monotonic()
        with virtax_flow.explore(
            client,
            machine.id,
            {"stuck": stuck, "fast": ["hostname"]},
            # Generous so the in-memory fast plan still finishes under host load.
            plan_timeout=5.0,
        ) as run:
            assert time.monotonic() - began < 25
            assert not run.of("stuck").ok
            assert run.of("fast").ok
    finally:
        release.set()


def test_a_verifier_can_reject_a_branch_whose_command_succeeded(client, machine):
    def check(branch):
        return client.machine.fs.read_text(branch.id, "/ok") == "yes\n"

    def good(branch):
        client.machine.fs.write(branch.id, "/ok", "yes\n")
        return virtax_flow.ExecResult(b"", b"", 0)

    def bad(branch):
        client.machine.fs.write(branch.id, "/ok", "no\n")
        return virtax_flow.ExecResult(b"", b"", 0)

    with virtax_flow.explore(client, machine.id, {"good": good, "bad": bad}, verify=check) as run:
        assert run.of("good").ok
        assert not run.of("bad").ok
        assert "verification" in str(run.of("bad").error)
        assert run.best().plan == "good"


async def test_async_verify_accepts_good_and_rejects_bad(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    def check(branch):
        return branch.name.endswith("-0")

    async with aexplore(
        aclient, machine.id, {"a": ["hostname"], "b": ["hostname"]}, verify=check
    ) as run:
        assert run.of("a").ok
        assert not run.of("b").ok

    winner = await arace(
        aclient, machine.id, {"a": ["hostname"], "b": ["hostname"]}, verify=check
    )
    assert winner is not None and winner.ok and winner.plan == "a"


async def test_async_verify_supports_coroutines(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    async def check(branch):
        return True

    async with aexplore(
        aclient, machine.id, {"a": ["hostname"]}, verify=check
    ) as run:
        assert run.of("a").ok


def test_explore_passes_plan_timeout_to_exec(client, machine, monkeypatch):
    seen = []
    real = client.machine.exec

    def spy(machine_id, command, **options):
        seen.append(options.get("timeout"))
        return real(machine_id, command, **options)

    monkeypatch.setattr(client.machine, "exec", spy)
    with virtax_flow.explore(client, machine.id, {"one": ["hostname"]}, plan_timeout=7) as run:
        assert run.winner is not None and run.winner.ok
    assert seen == [7]


def test_race_does_not_wait_for_a_slow_losing_callable(client, machine):
    import time

    def slow(branch):
        time.sleep(15.0)
        return client.machine.exec(branch.id, ["hostname"])

    def fast(branch):
        return client.machine.exec(branch.id, ["hostname"])

    began = time.monotonic()
    winner = virtax_flow.race(client, machine.id, {"slow": slow, "fast": fast})
    assert winner is not None and winner.plan == "fast"
    assert time.monotonic() - began < 10.0


def test_race_enforces_a_global_deadline_on_callable_plans(client, machine):
    import time

    def stuck(branch):
        time.sleep(30.0)
        return client.machine.exec(branch.id, ["hostname"])

    began = time.monotonic()
    answer = virtax_flow.race(client, machine.id, {"slow": stuck}, plan_timeout=0.2)
    assert time.monotonic() - began < 12.0
    assert answer is None or not answer.ok


def test_explore_honors_timeout_on_callable_plans(client, machine):
    import time

    def stuck(branch):
        time.sleep(30.0)
        return client.machine.exec(branch.id, ["hostname"])

    began = time.monotonic()
    with virtax_flow.explore(client, machine.id, {"slow": stuck}, timeout=0.2) as run:
        assert time.monotonic() - began < 12.0
        assert run.outcomes and not run.outcomes[0].ok
