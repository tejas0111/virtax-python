# API coverage

What the SDK implements, which API service each calls, and what the test suite
actually exercises. "Tested" means a test in `tests/` calls it against the fake
control plane; "indirect" means another tested operation depends on it.

Legend: **T** tested, **I** indirect, **U** implemented but untested here (the
fake does not serve it), **-** not implemented.

## Machine (`client.machine`, `virtax.control.machine.Machine`)

| Operation | RPC | Status |
| - | - | - |
| create (oci, efi, from point) | Machine/Create | T |
| get, list, update, remove | Get, List, Update, Remove | T |
| start, stop (grace, force), pause, resume, hibernate, wake | Start, Stop, Pause, Resume, Hibernate, Wake | T |
| capture | Capture | T |
| resize | Resize | U |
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
| disk create, from_image, from_url, copy, grow, get, list, update, ready, remove | Disk/* | T (from_url U) |
| disk pin, unpin | Disk/Pin, Unpin | U |
| point get, list, update, ready, remove, pin, unpin | Point/* | T (update/pin U) |
| network create, get, list, update, remove | Network/* | T (update U) |

## Ports, hosts, ranges (`Port`, `Host`, `Range`)

| Operation | RPC | Status |
| - | - | - |
| port allocate, get, list, update, point, allow, release | Port/* | T (update, point, allow: U in the sync suite) |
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
| version, nodes, node, leadership, leader, events, totals, pool | Cluster/* | T (version, events, leader; the rest U) |
| me, create_key, list_keys, revoke_key | Access/* | T |
| create_store, get_store, list_stores, update_store, remove_store, set, set_all, remove, get, list, ref | Secret/* | T (ref is a builder) |

## Inside and files (`Inside`, `Fs`)

| Operation | RPC | Status |
| - | - | - |
| exec/spawn (stdin, terminal, signal, resize, keep, as) | Inside/Exec | T (exec, spawn; the rest U) |
| join, tunnel, logs, call, console | Inside/* | - |
| environment, services | Inside/Environment, Services | T |

## Async client (`virtax.aio`)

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

Not yet async: `machine.join/logs/tunnel/call/console`, `port` filters on list,
`cluster.node/leadership` (the stream is there, the helper is not).

## The remaining gaps

Every service of the control API has a client path, sync and async, and
`certificate.update` and `registry.update` are wrapped too. What is left is
the `-` rows above (`connect` as a shell, `join`/`logs`/`tunnel`/`call`/
`console` are wrapped but `environment`/`services` are the only Inside calls
without an async form) and any method added to the API after 0.1.16.

## What this table means

The core lifecycle, streaming, points/forks, files and errors are covered end
to end. The long tail (hosts, gateways, zones, certificates, registry
credentials, licenses, usage reports, console/tunnel/join) is deliberately out
of scope for v1, and the README says so. The protos for all of it are
vendored, so each is a small, mechanical addition.
