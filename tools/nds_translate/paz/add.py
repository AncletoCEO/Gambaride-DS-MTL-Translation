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
