"""Natsume ``add\\0`` archive parser and same-size member patcher."""

from __future__ import annotations

import struct
from dataclasses import dataclass


def _u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


@dataclass(frozen=True)
class AddMember:
    name: str
    offset: int
    size: int


def parse(data: bytes | bytearray) -> list[AddMember]:
    if data[:4] != b"add\x00":
        raise ValueError("not an ADD archive")
    version = data[4]
    offset = _u32(data, 8)
    files = _u32(data, 16) if version <= 4 else _u32(data, 12)
    members: list[AddMember] = []
    position = offset
    for _ in range(files):
        if position + 32 > len(data):
            break
        data_offset = _u32(data, position)
        size = _u32(data, position + 4)
        name_offset = _u32(data, position + 16)
        position += 32
        name = ""
        if name_offset and name_offset < len(data):
            end = data.find(b"\x00", name_offset)
            if end < 0:
                end = len(data)
            name = bytes(data[name_offset:end]).decode("latin1")
        members.append(AddMember(name=name, offset=data_offset, size=size))
    return members


def member(data: bytes | bytearray, name: str) -> AddMember:
    for entry in parse(data):
        if entry.name == name:
            return entry
    raise KeyError(name)


def read_member(data: bytes | bytearray, name: str) -> bytes:
    entry = member(data, name)
    return bytes(data[entry.offset : entry.offset + entry.size])


def write_member(data: bytearray, name: str, payload: bytes) -> None:
    entry = member(data, name)
    if len(payload) != entry.size:
        raise ValueError(
            f"Member {name} must keep its size ({entry.size}); got {len(payload)}"
        )
    data[entry.offset : entry.offset + entry.size] = payload


def _entry_position(data: bytearray, name: str) -> int:
    version = data[4]
    position = _u32(data, 8)
    files = _u32(data, 16) if version <= 4 else _u32(data, 12)
    for _ in range(files):
        if position + 32 > len(data):
            break
        name_offset = _u32(data, position + 16)
        entry_name = ""
        if name_offset and name_offset < len(data):
            end = data.find(0, name_offset)
            if end < 0:
                end = len(data)
            entry_name = bytes(data[name_offset:end]).decode("latin1")
        if entry_name == name:
            return position
        position += 32
    raise KeyError(name)


def append_member(data: bytearray, name: str, payload: bytes) -> int:
    """Append a resized member at the end of the ADD and update its entry.

    Existing member data is left untouched; only the target table entry's
    offset/size are redirected.  Returns the new data offset.
    """
    position = _entry_position(data, name)
    new_offset = (len(data) + 3) & ~3
    if new_offset > len(data):
        data.extend(b"\x00" * (new_offset - len(data)))
    data.extend(payload)
    struct.pack_into("<I", data, position, new_offset)
    struct.pack_into("<I", data, position + 4, len(payload))
    return new_offset


def rebuild_with_replacements(
    data: bytes | bytearray,
    replacements: dict[str, bytes],
) -> bytearray:
    """Rebuild the ADD data area with replaced member payloads, compacted."""
    if data[:4] != b"add\x00":
        raise ValueError("not an ADD archive")
    members = parse(data)
    if not members:
        return bytearray(data)
    table_offset = _u32(data, 8)
    prefix_len = min(entry.offset for entry in members)
    rebuilt = bytearray(data[:prefix_len])
    offsets: list[tuple[int, int]] = []
    for entry in members:
        payload = replacements.get(entry.name)
        if payload is None:
            payload = bytes(data[entry.offset : entry.offset + entry.size])
        padding = (-len(rebuilt)) & 15
        if padding:
            rebuilt.extend(b"\x00" * padding)
        offsets.append((len(rebuilt), len(payload)))
        rebuilt.extend(payload)
    for index, (offset, size) in enumerate(offsets):
        position = table_offset + index * 32
        struct.pack_into("<II", rebuilt, position, offset, size)
    if len(data) >= 24 and _u32(data, 20) == len(data):
        struct.pack_into("<I", rebuilt, 20, len(rebuilt))
    return rebuilt


def replace_member_compact(data: bytearray, name: str, payload: bytes) -> None:
    members = parse(data)
    if not any(entry.name == name for entry in members):
        raise KeyError(name)
    rebuilt = rebuild_with_replacements(data, {name: payload})
    data[:] = rebuilt
