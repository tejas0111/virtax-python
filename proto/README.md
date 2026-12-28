# The protos

These are the protos of virtax: originally taken from the `virtax` npm package
`0.1.16` (`package/proto`), now synced to upstream
[`boxd-sh/virtax`](https://github.com/boxd-sh/virtax) tag `v0.1.23`
(27 Dec 2026) for the `cluster/proto`, `control/api/proto`,
`guest/init/proto` and `machine/proto` trees.

One rpc method returns a message with the same name as the method, which
`protoc` reads as the method and stops. Upstream 0.1.23 fixed two of the
three patches this tree used to carry (`control/cluster.proto` `Totals` and
`control/fs.proto` `Read`); this tree keeps the third, fully qualified:

| File | Before | After |
| - | - | - |
| `virtax/files/files.proto` | `returns (stream Read)` | `returns (stream .virtax.files.Read)` |

Nothing else differs from upstream `v0.1.23` (diff the vendored `proto/` tree
against the four upstream proto directories at that tag). Regenerate the
stubs with `scripts/generate.sh`.

## Parity with official `virtax` 0.1.23 through 0.1.25

`python scripts/check_proto_parity.py` compares our vendored generated
descriptors against those shipped in the official `virtax` wheels:
**30/30 shared `*_pb2` descriptors are byte-identical to both 0.1.23 and
0.1.25 (30/30 each)**, and the live differential against official 0.1.25
shows 0 differences. This is part of
`./scripts/check.sh` and checks wire compatibility without a cluster.

Upstream 0.1.22 and 0.1.23 added fields and messages (rules 11 and 12:
`Disk.lost`, `DiskLost`, `TooManyWaiting`, `CertificateJudged`,
`JudgeCertificates`, `Reported.Found/Lost/Reached`, ingress
`AliasAlone`/`ShownPair`, and guest `inside`/`files`/`init` additions) without
changing any existing field number; no control API RPC was added or renamed
since 0.1.21. See [`docs/UPGRADE_NOTES.md`](../docs/UPGRADE_NOTES.md).
