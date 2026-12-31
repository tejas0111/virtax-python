# The protos

The vendored protobuf definitions come from [Virtax, by Azin Tech Operating
Company B.V.](https://github.com/boxd-sh/virtax/tree/v0.1.27), under the
[Apache License 2.0](../LICENSE) (Apache-2.0). The virtax-flow contributors
modified one RPC type reference as detailed below. We generate the [Python
and gRPC bindings](../src/virtax_flow/_pb/) from these definitions locally,
then rewrite imports from `virtax.*` to `virtax_flow._pb.virtax.*` and add
package initializers in [`scripts/generate.sh`](../scripts/generate.sh).

These are the protos of virtax: originally taken from the `virtax` npm package
`0.1.16` (`package/proto`), now synced to upstream
[`boxd-sh/virtax`](https://github.com/boxd-sh/virtax) tag `v0.1.27`
(30 Dec 2026, rules 15) for the `cluster/proto`, `control/api/proto`,
`guest/init/proto` and `machine/proto` trees.

One rpc method returns a message with the same name as the method, which
`protoc` reads as the method and stops. Upstream 0.1.23 fixed two of the
three patches this tree used to carry (`control/cluster.proto` `Totals` and
`control/fs.proto` `Read`); this tree keeps the third, fully qualified:

| File | Before | After |
| - | - | - |
| `virtax/files/files.proto` | `returns (stream Read)` | `returns (stream .virtax.files.Read)` |

Nothing else differs from upstream `v0.1.27` (diff the vendored `proto/` tree
against the four upstream proto directories at that tag). The same
`files.proto` qualification is still needed for `protoc`; it does not change
the serialized descriptor. Regenerate the stubs with `scripts/generate.sh`.

## Parity with official `virtax` 0.1.27

`python scripts/check_proto_parity.py` compares our vendored generated
descriptors against those shipped in the installed official `virtax` wheel:
**30/30 shared `*_pb2` descriptors are byte-identical to official 0.1.27**,
and the fake differential against official 0.1.27 shows 0 differences. The
live differential recorded in the 28 Dec bundle was against official 0.1.25
and also shows 0 differences. Descriptors changed additively in 0.1.26/0.1.27
(rules 14/15); see [`UPGRADE_NOTES.md`](../docs/UPGRADE_NOTES.md). This is
part of `./scripts/check.sh` and checks wire compatibility without a cluster.

Upstream 0.1.22–0.1.27 added fields and messages (rules 11–15:
`Disk.lost`, `DiskLost`, `TooManyWaiting`, `CertificateJudged`,
`JudgeCertificates`, `Reported.Found/Lost/Reached`, ingress
`AliasAlone`/`ShownPair`, and guest `inside`/`files`/`init` additions) without
changing any existing field number; no control API RPC was added or renamed
since 0.1.21. See [`docs/UPGRADE_NOTES.md`](../docs/UPGRADE_NOTES.md).
