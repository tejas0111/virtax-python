"""Local demo of the transactional fence adapter.

Runs a fake workload with concurrent writers, drains in-flight work, persists
the fence token and committed sequence, rejects a mismatched resume, then
resumes successfully. This is a local, single-process demo only; it is not a
cluster or VM proof.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from virtax_flow.fence import AdmissionFence


def main() -> None:
    with TemporaryDirectory() as temp:
        state_dir = Path(temp) / "fence"
        fence = AdmissionFence(participants=["web", "db", "cache"], state_dir=state_dir)

        # Simulate in-flight work.
        in_flight = threading.Event()
        done = threading.Event()

        def worker() -> None:
            with fence.operation():
                in_flight.set()
                time.sleep(0.2)
            done.set()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        in_flight.wait(timeout=1)

        committed_seq = 4649
        result = fence.quiesce(cut="cut-demo", drained_seq=committed_seq, timeout=2.0)
        assert result.ok, result
        print(f"quiesced: cut={result.cut} token={result.token} drained_seq={result.drained_seq}")
        assert done.is_set()
        print("in-flight work drained before ack: yes")

        # New work is refused while fenced.
        decision = fence.admit()
        print(f"admission while fenced: allowed={decision.allowed} response={decision.response}")

        # Mismatched participant sequence blocks resume.
        bad = fence.resume(
            cut="cut-demo",
            participants=["web", "db", "cache"],
            tokens=[result.token, result.token, result.token],
            seqs=[committed_seq, committed_seq + 1, committed_seq],
        )
        print(f"mismatched resume: ok={bad.ok} error={bad.error}")
        assert not bad.ok

        # Matching tokens/sequences resume.
        good = fence.resume(
            cut="cut-demo",
            participants=["web", "db", "cache"],
            tokens=[result.token, result.token, result.token],
            seqs=[committed_seq, committed_seq, committed_seq],
        )
        print(f"resume: ok={good.ok} agreed={good.agreed}")
        assert good.ok and fence.admit().allowed

        # Persisted state round-trips.
        reopened = AdmissionFence(state_dir=state_dir)
        print(f"reopened: fenced={reopened.fenced}")
        assert reopened.fenced is False


if __name__ == "__main__":
    main()
    print("transaction fence demo: OK")
