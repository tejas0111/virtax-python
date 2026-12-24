"""Compare two machines - usually two forks of one running machine.

    with client.machine.branches(machine.id, count=2) as (left, right):
        client.machine.fs.write(left.id, "/out", "a")
        client.machine.fs.write(right.id, "/out", "b")
        seen = compare(client, left.id, right.id)
        assert seen.changed == ("/out",)

The comparison walks the file trees under ``path`` and compares file contents,
not only sizes. Pseudo-filesystems and very large files are skipped by default,
so it stays safe on a real Linux guest.
"""

from __future__ import annotations

from dataclasses import dataclass

from ._pb.virtax.control import fs_pb2

SKIP = ("/proc", "/sys", "/dev", "/run")
MAX_FILES = 1000
MAX_BYTES = 1024 * 1024


@dataclass(frozen=True)
class Difference:
    """What two machines' file trees have, and how they differ."""

    left: str
    right: str
    only_left: tuple[str, ...]
    only_right: tuple[str, ...]
    changed: tuple[str, ...]
    same: int
    skipped: int = 0

    @property
    def different(self) -> bool:
        return bool(self.only_left or self.only_right or self.changed)

    @property
    def count(self) -> int:
        return len(self.only_left) + len(self.only_right) + len(self.changed)


def _skipped(path: str, skip: tuple[str, ...]) -> bool:
    return path == "/" or any(
        path == base or path.startswith(base + "/") for base in skip
    )


def _walk(
    client, machine: str, path: str, *, skip, limit, seen_dirs
) -> tuple[dict[str, fs_pb2.Entry], int]:
    found: dict[str, fs_pb2.Entry] = {}
    skipped = 0
    if path in seen_dirs or len(seen_dirs) >= limit:
        return found, 1
    seen_dirs.add(path)
    for entry in client.machine.fs.list(machine, path):
        name = entry.path.decode("utf-8", "replace")
        if _skipped(name, skip):
            skipped += 1
            continue
        if entry.type == fs_pb2.ENTRY_TYPE_DIRECTORY:
            nested, sub = _walk(
                client, machine, name, skip=skip, limit=limit, seen_dirs=seen_dirs
            )
            found.update(nested)
            skipped += sub
        else:
            found[name] = entry
            if len(found) >= limit:
                skipped += 1
                break
    return found, skipped


async def _awalk(
    client, machine: str, path: str, *, skip, limit, seen_dirs
) -> tuple[dict[str, fs_pb2.Entry], int]:
    found: dict[str, fs_pb2.Entry] = {}
    skipped = 0
    if path in seen_dirs or len(seen_dirs) >= limit:
        return found, 1
    seen_dirs.add(path)
    for entry in await client.machine.fs.list(machine, path):
        name = entry.path.decode("utf-8", "replace")
        if _skipped(name, skip):
            skipped += 1
            continue
        if entry.type == fs_pb2.ENTRY_TYPE_DIRECTORY:
            nested, sub = await _awalk(
                client, machine, name, skip=skip, limit=limit, seen_dirs=seen_dirs
            )
            found.update(nested)
            skipped += sub
        else:
            found[name] = entry
            if len(found) >= limit:
                skipped += 1
                break
    return found, skipped


def _contents(
    entries: dict[str, fs_pb2.Entry], read, max_bytes: int
) -> tuple[dict[str, bytes], int]:
    content: dict[str, bytes] = {}
    skipped = 0
    for path, entry in entries.items():
        if entry.type == fs_pb2.ENTRY_TYPE_SYMLINK:
            content[path] = entry.symlink
        elif entry.type == fs_pb2.ENTRY_TYPE_FILE:
            if entry.size > max_bytes:
                skipped += 1
                continue
            content[path] = read(path) if read is not None else b""
    return content, skipped


def _difference(
    left: str,
    right: str,
    left_entries: dict[str, fs_pb2.Entry],
    right_entries: dict[str, fs_pb2.Entry],
    left_content: dict[str, bytes],
    right_content: dict[str, bytes],
    skipped: int,
) -> Difference:
    left_paths = set(left_content) | {
        path for path, entry in left_entries.items()
        if entry.type not in (fs_pb2.ENTRY_TYPE_FILE, fs_pb2.ENTRY_TYPE_SYMLINK)
    }
    right_paths = set(right_content) | {
        path for path, entry in right_entries.items()
        if entry.type not in (fs_pb2.ENTRY_TYPE_FILE, fs_pb2.ENTRY_TYPE_SYMLINK)
    }
    common = left_paths & right_paths
    changed = []
    for path in sorted(common):
        one, two = left_entries[path], right_entries[path]
        if (
            one.type != two.type
            or one.mode != two.mode
            or left_content.get(path) != right_content.get(path)
        ):
            changed.append(path)
    return Difference(
        left=left,
        right=right,
        only_left=tuple(sorted(left_paths - right_paths)),
        only_right=tuple(sorted(right_paths - left_paths)),
        changed=tuple(changed),
        same=len(common) - len(changed),
        skipped=skipped,
    )


def compare(
    client,
    left: str,
    right: str,
    *,
    path: str = "/",
    skip: tuple[str, ...] = SKIP,
    max_files: int = MAX_FILES,
    max_bytes: int = MAX_BYTES,
) -> Difference:
    """Compare two machines' file trees under ``path``."""
    left_entries, left_skipped = _walk(
        client, left, path, skip=skip, limit=max_files, seen_dirs=set()
    )
    right_entries, right_skipped = _walk(
        client, right, path, skip=skip, limit=max_files, seen_dirs=set()
    )
    left_content, skipped_left = _contents(
        left_entries, lambda p: b"".join(client.machine.fs.read(left, p)), max_bytes
    )
    right_content, skipped_right = _contents(
        right_entries, lambda p: b"".join(client.machine.fs.read(right, p)), max_bytes
    )
    return _difference(
        left,
        right,
        left_entries,
        right_entries,
        left_content,
        right_content,
        left_skipped + right_skipped + skipped_left + skipped_right,
    )


async def acompare(
    client,
    left: str,
    right: str,
    *,
    path: str = "/",
    skip: tuple[str, ...] = SKIP,
    max_files: int = MAX_FILES,
    max_bytes: int = MAX_BYTES,
) -> Difference:
    """The async form of :func:`compare`."""
    left_entries, left_skipped = await _awalk(
        client, left, path, skip=skip, limit=max_files, seen_dirs=set()
    )
    right_entries, right_skipped = await _awalk(
        client, right, path, skip=skip, limit=max_files, seen_dirs=set()
    )
    left_content, skipped_left = _contents(left_entries, None, max_bytes)
    right_content, skipped_right = _contents(right_entries, None, max_bytes)
    for path in left_content:
        if left_entries[path].type == fs_pb2.ENTRY_TYPE_FILE:
            left_content[path] = await client.machine.fs.read(left, path)
    for path in right_content:
        if right_entries[path].type == fs_pb2.ENTRY_TYPE_FILE:
            right_content[path] = await client.machine.fs.read(right, path)
    return _difference(
        left,
        right,
        left_entries,
        right_entries,
        left_content,
        right_content,
        left_skipped + right_skipped + skipped_left + skipped_right,
    )
