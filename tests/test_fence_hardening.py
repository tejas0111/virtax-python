import json
import os
import shlex
import shutil
import sys
from pathlib import Path

import pytest

from virtax_flow import fence
from virtax_flow.fence import AdmissionFence, FenceStore
from virtax_flow.guest_service import QUIESCE, RESUME, GuestServiceCore


@pytest.mark.parametrize("stage", ["closing", "certifying"])
def test_failed_quiesce_save_stays_closed_and_retries(tmp_path, monkeypatch, stage):
    store = FenceStore(tmp_path)
    gate = AdmissionFence(store=store)
    save = store.save

    def fail(state):
        if stage == "closing" or state["token"] is not None:
            raise OSError("disk full")
        save(state)

    with monkeypatch.context() as patch:
        patch.setattr(store, "save", fail)
        with pytest.raises(OSError, match="disk full"):
            gate.quiesce("one", 8)
    assert not gate.admit().allowed and not gate.begin()
    assert gate.token is None and gate.status().token_counter == 0
    assert not gate.resume("one", tokens=[1], seqs=[8]).ok
    if stage == "certifying":
        assert AdmissionFence(store=store).status() == gate.status()
    result = gate.quiesce("one", 8)
    assert result.ok and not result.idempotent and result.token == 1
    assert not gate.admit().allowed
    assert AdmissionFence(store=store).status() == gate.status()


def test_failed_resume_save_does_not_release_or_skip_retry(tmp_path, monkeypatch):
    store = FenceStore(tmp_path)
    gate = AdmissionFence(store=store)
    assert gate.quiesce("one", 8).ok

    def fail(state):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(store, "save", fail)
        with pytest.raises(OSError, match="disk full"):
            gate.resume("one")
    assert not gate.admit().allowed and not gate.begin()
    assert AdmissionFence(store=store).status() == gate.status()
    result = gate.resume("one")
    assert result.ok and not result.idempotent and gate.admit().allowed
    assert AdmissionFence(store=store).status() == gate.status()


@pytest.mark.parametrize("duplicate", ["same", "symlink", "copy", "same-member", "unknown"])
def test_quorum_requires_distinct_durable_participants(tmp_path, duplicate):
    a, b, other = tmp_path / "a", tmp_path / "b", tmp_path / "other"
    for root in (a, b):
        assert AdmissionFence(state_dir=root, participants=["a", "b"]).quiesce("one", 8).ok
    gate = AdmissionFence(state_dir=a)
    if duplicate == "same":
        other = a
    elif duplicate == "symlink":
        other.symlink_to(a)
    elif duplicate == "copy":
        shutil.copytree(a, other)
    else:
        name = "a" if duplicate == "same-member" else "c"
        assert AdmissionFence(state_dir=other, participants=[name]).quiesce("one", 8).ok
    bad = gate.resume("one", state_dirs=[a, other])
    assert not bad.ok and bad.agreed < 2 and not gate.admit().allowed
    good = gate.resume("one", state_dirs=[b, a])
    assert good.ok and good.agreed == 2


def test_barrier_passes_each_cut_to_real_fence_commands(tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTAX_CUT", "stale")
    state = shlex.quote(str(tmp_path))
    cli = shlex.join([sys.executable, str(Path(fence.__file__))])
    args = f'--state {state} --cut="$VIRTAX_CUT"'
    core = GuestServiceCore()
    core.configure(json.dumps({
        "quiesce": [f"{cli} quiesce {args} --participants mch_a --drained-seq 8"],
        "resume": [f"{cli} resume {args} --state-dirs {state}"],
    }), "mch_a", 0)
    for token, cut in enumerate(("first cut", "second cut"), 1):
        payload = json.dumps({"cut": cut, "participants": ["mch_a"]}).encode()
        assert json.loads(core.call(QUIESCE, payload))["ok"]
        status = AdmissionFence(state_dir=tmp_path).status()
        assert (status.cut, status.token) == (cut, token)
        assert json.loads(core.call(RESUME, payload))["ok"]
        assert AdmissionFence(state_dir=tmp_path).admit().allowed
        assert os.environ["VIRTAX_CUT"] == "stale"
