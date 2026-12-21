# The protos

These are the protos of virtax `0.1.16`, taken from the npm package `virtax`
(`npm pack virtax@0.1.16`, then `package/proto`). The Control API docs recommend
exactly this way of getting them.

Three rpc methods return a message with the same name as the method, which
`protoc` reads as the method and stops. The docs name two of them; the third is
in `files.proto`. We write the return type fully qualified:

| File | Before | After |
| - | - | - |
| `virtax/control/cluster.proto` | `returns (Totals)` | `returns (.virtax.control.cluster.Totals)` |
| `virtax/control/fs.proto` | `returns (stream Read)` | `returns (stream .virtax.control.fs.Read)` |
| `virtax/files/files.proto` | `returns (stream Read)` | `returns (stream .virtax.files.Read)` |

Nothing else is changed. Regenerate the stubs with `scripts/generate.sh`.
