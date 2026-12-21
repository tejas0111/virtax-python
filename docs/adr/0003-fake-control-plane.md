# 3. Test against a real gRPC fake, not mocks

`virtax.testing.control()` runs the real generated servicers on a real gRPC
socket, keeps an event log and machine files, and sends the API's own failure
messages in the details trailer. Tests exercise serialization, streaming,
metadata and error parsing, and the demo needs no KVM.

Trade-off: the fake must be maintained as the protos change. It implements the
core services, not all of them, and it does not mimic a cluster's timing.
