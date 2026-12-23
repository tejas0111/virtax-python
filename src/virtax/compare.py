"""Compare two machines - usually two forks of one running machine.

    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/out", "a")
        client.machine.fs.write(right.id, "/out", "b")
        seen = compare(client, left.id, right.id)
        assert seen.changed == ("/out",)

The comparison walks the file trees under ``path`` and compares file contents,
not only sizes. It is the cheap way to see what two speculative branches did
differently.
"""

from __future__ import annotations

from dataclasses import dataclass

from ._pb.virtax.control import fs_pb2


@dataclass(frozen=True)
class Difference:
    """What two machines' file trees have, and how they differ."""

    left: str
    right: str
    only_left: tuple[str, ...]
    only_right: tuple[str, ...]
    changed: tuple[str, ...]
    same: int

    @property
    def different(self) -> bool:
        return bool(self.only_left or self.only_right or self.changed)

    @property
    def count(self) -> int:
        return len(self.only_left) + len(self.only_right) + len(self.changed)


def _walk(client, machine: str, path: str) -> dict[str, fs_pb2.Entry]:
    found: dict[str, fs_pb2.Entry] = {}
    for entry in client.machine.fs.list(machine, path):
        name = entry.path.decode("utf-8", "replace")
        if entry.type == fs_pb2.ENTRY_TYPE_DIRECTORY:
            found.update(_walk(client, machine, name))
        else:
            found[name] = entry
    return found


async def _awalk(client, machine: str, path: str) -> dict[str, fs_pb2.Entry]:
    found: dict[str, fs_pb2.Entry] = {}
    for entry in await client.machine.fs.list(machine, path):
        name = entry.path.decode("utf-8", "replace")
        if entry.type == fs_pb2.ENTRY_TYPE_DIRECTORY:
            found.update(await _awalk(client, machine, name))
        else:
            found[name] = entry
    return found


def _difference(
    left: str,
    right: str,
    left_entries: dict[str, fs_pb2.Entry],
    right_entries: dict[str, fs_pb2.Entry],
    left_content: dict[str, bytes],
    right_content: dict[str, bytes],
) -> Difference:
    left_paths, right_paths = set(left_entries), set(right_entries)
    common = left_paths & right_paths
    changed = []
    for path in sorted(common):
        one, two = left_entries[path], right_entries[path]
        if one.type != two.type or one.mode != two.mode or left_content[path] != right_content[path]:
            changed.append(path)
    return Difference(
        left=left,
        right=right,
        only_left=tuple(sorted(left_paths - right_paths)),
        only_right=tuple(sorted(right_paths - left_paths)),
        changed=tuple(changed),
        same=len(common) - len(changed),
    )


def _contents(entries: dict[str, fs_pb2.Entry], read) -> dict[str, bytes]:
    return {
        path: entry.symlink
        if entry.type == fs_pb2.ENTRY_TYPE_SYMLINK
        else read(path)
        for path, entry in entries.items()
        if entry.type in (fs_pb2.ENTRY_TYPE_FILE, fs_pb2.ENTRY_TYPE_SYMLINK)
    }


def compare(client, left: str, right: str, *, path: str = "/") -> Difference:
    """Compare two machines' file trees under ``path``."""
    left_entries = _walk(client, left, path)
    right_entries = _walk(client, right, path)
    left_content = _contents(
        left_entries, lambda path: b"".join(client.machine.fs.read(left, path))
    )
    right_content = _contents(
        right_entries, lambda path: b"".join(client.machine.fs.read(right, path))
    )
    return _difference(
        left, right, left_entries, right_entries, left_content, right_content
    )


async def acompare(client, left: str, right: str, *, path: str = "/") -> Difference:
    """The async form of :func:`compare`."""
    left_entries = await _awalk(client, left, path)
    right_entries = await _awalk(client, right, path)
    left_content = {}
    for path, entry in left_entries.items():
        if entry.type == fs_pb2.ENTRY_TYPE_SYMLINK:
            left_content[path] = entry.symlink
        elif entry.type == fs_pb2.ENTRY_TYPE_FILE:
            left_content[path] = await client.machine.fs.read(left, path)
    right_content = {}
    for path, entry in right_entries.items():
        if entry.type == fs_pb2.ENTRY_TYPE_SYMLINK:
            right_content[path] = entry.symlink
        elif entry.type == fs_pb2.ENTRY_TYPE_FILE:
            right_content[path] = await client.machine.fs.read(right, path)
    return _difference(
        left, right, left_entries, right_entries, left_content, right_content
    )
