# The protos

These are the protos of virtax `0.1.16`, taken from the npm package `virtax`
(`npm pack virtax@0.1.16`, then `package/proto`), with `cluster.proto` and
`storage.proto` updated from virtax `v0.1.21` as noted under Parity below. The Control API docs recommend
exactly this way of getting them. They were checked against `0.1.18` on
2026-12-22: the schema is unchanged; the only differences are the three
return-type spellings below, which this tree fixes and upstream does not.

Three rpc methods return a message with the same name as the method, which
`protoc` reads as the method and stops. The docs name two of them; the third is
in `files.proto`. We write the return type fully qualified:

| File | Before | After |
| - | - | - |
| `virtax/control/cluster.proto` | `returns (Totals)` | `returns (.virtax.control.cluster.Totals)` |
| `virtax/control/fs.proto` | `returns (stream Read)` | `returns (stream .virtax.control.fs.Read)` |
| `virtax/files/files.proto` | `returns (stream Read)` | `returns (stream .virtax.files.Read)` |

Nothing else is changed. Regenerate the stubs with `scripts/generate.sh`.

## Parity with official `virtax` 0.1.21

`cluster.proto` and `storage.proto` were updated from virtax `v0.1.21`
(the rules-10 `HeldCapture`, `LeftLayer`, `TakenDisk.top`, image `layer`
and `holds_nothing` fields). `python scripts/check_proto_parity.py` compares
our vendored generated descriptors against those shipped in the official
`virtax` 0.1.21 wheel: **30/30 shared `*_pb2` descriptors are byte-identical**.
This is part of `./scripts/check.sh` and checks wire compatibility without a
cluster.
