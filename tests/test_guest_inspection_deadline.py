"""State inspection must put the requested deadline on the real guest RPC."""

import threading
import time

import pytest

from virtax_flow.errors import VirtaxError
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.state import inspect_state


@pytest.mark.parametrize("transport", ["guest", "auto"])
def test_guest_state_inspection_times_out_while_handler_is_delayed(cluster, client, machine, transport):
    entered = threading.Event()
    release = threading.Event()

    class DelayedCore(GuestServiceCore):
        def clone(self, **kwargs):
            return DelayedCore()

        def call(self, method, payload, **kwargs):
            entered.set()
            release.wait(2)
            return super().call(method, payload, **kwargs)

    cluster.define_guest_service("virtax-flow", hooks=[])
    cluster.register_guest_service("virtax-flow", DelayedCore())
    client.machine.services(machine.id, [("virtax-flow", {})])
    started = time.monotonic()
    try:
        with pytest.raises(VirtaxError) as error:
            inspect_state(client, machine.id, transport=transport, timeout=0.05)
        assert error.value.code == "timed-out"
        assert entered.is_set()
        # Generous headroom for shared-host scheduling; the blocked handler
        # cannot finish for two seconds without release, so this proves the
        # client deadline cancels its wait rather than accepting late success.
        assert time.monotonic() - started < 1.5
    finally:
        release.set()
