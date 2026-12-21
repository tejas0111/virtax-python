# 1. Use the official protos, not a hand-written client

The control API is gRPC, described by the protos in the virtax repository. We
vendor them from the npm package `virtax` and generate Python stubs, so every
message and field the cluster has is available, and a new field needs no SDK
change. A hand-written REST-like client would drift from the API.

Trade-off: the generated tree is committed, so the SDK installs without
`protoc`. `scripts/generate.sh` rebuilds it.
