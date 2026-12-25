#!/usr/bin/env python3
"""Compare our vendored protobuf descriptors with the official virtax 0.1.21 wheel.

    python scripts/check_proto_parity.py

Both packages install side by side (`virtax_flow` and `virtax`). For every
`*_pb2` module present in both, compare `DESCRIPTOR.serialized_pb` byte for
byte. This checks wire-level schema parity with the sponsor's shipped SDK,
without needing a running cluster.
"""

from __future__ import annotations

import importlib
import pkgutil

import virtax._proto as official_pkg

import virtax_flow._pb as ours_pkg


def collect(pkg, separator: str) -> dict[str, object]:
    found: dict[str, object] = {}
    for entry in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + "."):
        if entry.name.endswith("_pb2"):
            short = entry.name.split(separator, 1)[-1]
            found[short] = importlib.import_module(entry.name)
    return found


def main() -> int:
    official = collect(official_pkg, "._proto.")
    ours = collect(ours_pkg, "._pb.")
    common = sorted(set(official) & set(ours))
    differing = [
        name for name in common
        if official[name].DESCRIPTOR.serialized_pb != ours[name].DESCRIPTOR.serialized_pb
    ]
    print(
        f"proto parity: {len(common) - len(differing)}/{len(common)} shared "
        f"descriptors identical to official virtax"
    )
    if differing:
        for name in differing:
            print(f"  DIFF {name}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
