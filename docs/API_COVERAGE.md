# API coverage

What the SDK implements, which API service each calls, and what the test suite
actually exercises. "Tested" means a test in `tests/` calls it against the fake
control plane; "indirect" means another tested operation depends on it.

Legend: **T** tested directly, **I** tested indirectly through another
operation.

## Machine (`client.machine`, `virtax.control.machine.Machine`)

| Operation | RPC | Status |
| - | - | - |
| create (oci, efi, from point) | Machine/Create | T |
| get, list, update, remove | Get, List, Update, Remove | T |
| start, stop (grace, force), pause, resume, hibernate, wake | Start, Stop, Pause, Resume, Hibernate, Wake | T |
| capture | Capture | T |
| resize | Resize | T |
| move, back | Move, Back | T |
| moving | Moving (stream) | T |
| plug, unplug, egress, names | Plug, Unplug, Egress, Names | T |
| until, watch | Cluster/Events + Get | T |
| fork, fork_many, branches | Capture + Disk/Copy + Create | T |
| exec, spawn | Inside/Exec | T |
| fs read/write/stat/list/mkdir/remove/rename/realpath | Fs/* | T |
| device.net / device.block | (request builders) | T |
| console, join, logs, tunnel, call | Console, Join, Logs, Tunnel, Call | T (console, join, logs, call, tunnel) |

## Disk, point, network (`Disk`, `Point`, `Network`)

| Operation | RPC | Status |
| - | - | - |
| disk create, from_image, from_url, copy, grow, get, list, update, ready, remove | Disk/* | T |
| disk pin, unpin | Disk/Pin, Unpin | T |
| point get, list, update, ready, remove, pin, unpin | Point/* | T |
| network create, get, list, update, remove | Network/* | T |

## Ports, hosts, ranges (`Port`, `Host`, `Range`)

| Operation | RPC | Status |
| - | - | - |
| port allocate, get, list, update, point, allow, release | Port/* | T |
| host create, get, list, update, point, allow, certify, proxy_protocol, ready, remove | Host/* | T |
| gateway create, get, list, update, point, allow, authorize, revoke, remove | Gateway/* | T |
| zone create, get, list, update, set, unset, remove | Zone/* | T |
| certificate given, issue, get, list, ready, renew, remove | Certificate/* | T |
| issuer get, list | Issuer/* | T |
| registry credential create, get, list, remove | RegistryCredential/* | T |
| license install, get, remove; usage reports get | License/*, UsageReports/Get | T |
| range list, get | Range/Get, List | T (get I) |

## Cluster, access, secrets (`Cluster`, `Access`, `Secret`)

| Operation | RPC | Status |
| - | - | - |
| version, nodes, node, leadership, leader, events, totals, pool | Cluster/* | T |
| guest_service get, list; host_service get, list | GuestService/*, HostService/* | T |
| provider, begin, finish, pair, pairing, approve, paired, me, sign_out, create_key, get_key, list_keys, update_key, revoke_key | Access/* | T |
| create_store, get_store, list_stores, update_store, remove_store, set, set_all, remove, get, list, ref | Secret/* | T (ref is a builder) |

## Inside and files (`Inside`, `Fs`)

| Operation | RPC | Status |
| - | - | - |
| exec/spawn (stdin, terminal, signal, resize, keep, as) | Inside/Exec | T |
| join, tunnel, logs, call, console | Inside/* | T |
| environment, services | Inside/Environment, Services | T |

## Async client (`virtax_flow.aio`)

Implemented and tested for: `machine.create/get/list/start/stop/remove/capture/exec/watch`,
`machine.pause/resume/hibernate/wake/update/fork`, `fs.read/read_text/write/stat/list`,
`disk.create/from_image/from_url/copy/grow/get/list/ready/update/remove`,
`point.get/list/ready/remove`, `network.create/get/list/remove`,
`port.allocate/get/list/update/allow/point/release`, `range.list`,
`cluster.version/leader/nodes/totals/pool/events`, `image.oci/point`, plus
`machine.spawn/branches/fork_many/resize/move/back/plug/unplug/egress/names`,
`disk.pin/unpin`, `point.update/pin/unpin`, `network.update`, the
`host`, `secret` and `access` groups, and the `gateway`, `zone`,
`certificate`, `issuer`, `registry`, `license` and `usage` groups.

The async client covers every group; every row above is tested directly or
indirectly. It carries the same cross-cutting behaviour as the sync client:
retries, leader fallback, `ClientConfig`, the user-agent and interceptors.

## The remaining gaps

Every service of the control API has a client path, sync and async, and
`certificate.update` and `registry.update` are wrapped too. Nothing the SDK
wraps is unimplemented or unexercised: the only indirect row is `range get`,
which another tested operation drives. Shared protobuf descriptors are
byte-identical to official `virtax` 0.1.27 (30/30;
`scripts/check_proto_parity.py`). The fake differential against official
`virtax` 0.1.27 shows 0 differences; the live differential in the 28 Dec
bundle was against official 0.1.25 and also shows 0 differences. The vendored
source is synced to 0.1.27. The control API's RPC names did not change from
0.1.21 to 0.1.27, so what is left is any method added after 0.1.27. The
0.1.22–0.1.27 wire additions are fields and messages (for example
`Disk.lost`, `DiskLost`, `TooManyWaiting`, `CertificateJudged`, and the
0.1.26/0.1.27 additions in [`UPGRADE_NOTES.md`](UPGRADE_NOTES.md)).

The 0.1.26/0.1.27 additions include cluster internal fields (`Worker.holding`,
`Worker.memory_kept`, `WaitingSaid/Words`, `Built.of_itself`, `NotDrained.disks`,
`Proposed.controls`), the internal `Nodes.AgreedUpTo` and guest-init `Forget`
RPCs, `TooManyProcessors`, `WriteRequest.new`, and `Net.former`. They are
present as generated protobuf fields in the vendored stubs; the high-level
sync/async helpers and fake emulate the 0.1.25 control surface. The separate
31 Dec 0.1.27/rules-15 bundle tests conformance, transaction, Fleet Cut and
recovery, not every new rules-14/15 behavior. Newer upstream releases through
0.1.30/rules 16 are not validated here; see [compatibility boundaries](UPGRADE_NOTES.md).

## What this table means

The core lifecycle, streaming, points/forks, files and errors are covered end
to end. Every service group has a client path, sync and async, and every row is
tested directly or indirectly. The protos for the whole API are vendored.

## Workflow layer (built on the control API)

| Operation | RPCs used | Status |
| - | - | - |
| `explore`, `race`, `aexplore`, `arace` | Capture + Disk/Copy + Create + Inside/Exec | T |
| `compare`, `acompare` | Fs/List + Fs/Read | T |
| `canary`, `acanary`, `Promotion.commit/rollback/acommit/arollback` | Capture + Disk/Copy + Create + Port/Point + Machine/Stop/Remove | T |
| `bisect`, `abisect` (multi-disk resume, confirmation, provenance labels) | Capture + Disk/Copy + Create + Inside/Exec + Point/Remove | T |
| `Lineage.from_client`, `afrom_client`, `from_trace`, `cut`, `to_mermaid` | Cluster/Events (`PointCaptured.of`, `PointReady.of`) | T |
| `virtax_golden`, `virtax_sandbox`, `avirtax_sandbox`, `--virtax-keep-failed` | Capture + Disk/Copy + Create + Machine/Stop/Remove | T |
| `virtax_flow.testing.StatefulGuest`, `migration_scenario` | Inside/Exec (fake guest handler) | T |
| `python -m virtax_flow conformance`, `bisect`, `lineage`, `doctor`, `benchmark` | control API (fake or cluster) | T |
| `minimize` (ddmin over warm forks, non-monotonic failures) | Capture + Disk/Copy + Create + Inside/Exec | T |
