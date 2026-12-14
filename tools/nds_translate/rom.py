"""ROM access helpers.

The pipeline reads the ROM with ndspy for the filesystem tree, but computes
absolute file offsets from the Nitro FAT directly. The absolute offsets are the
only thing the injector needs, which lets us patch bytes in place without
rebuilding the filesystem.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import ndspy.rom


def _u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _decode_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("latin-1").rstrip("\x00 ")
    return str(value).rstrip("\x00 ")


@dataclass(frozen=True)
class RomHeader:
    title: str
    game_code: str
    maker_code: str
    fnt_offset: int
    fnt_size: int
    fat_offset: int
    fat_size: int
    arm9_offset: int
    arm9_size: int


@dataclass(frozen=True)
class RomFile:
    id: int
    name: str | None
    start: int
    end: int

    @property
    def size(self) -> int:
        return max(0, self.end - self.start)


class Rom:
    """An opened NDS ROM with filesystem and absolute offsets."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.raw = self.path.read_bytes()
        self.nds = ndspy.rom.NintendoDSRom.fromFile(str(self.path))
        self.header = self._parse_header()

    def _parse_header(self) -> RomHeader:
        if len(self.raw) < 0x200:
            raise ValueError(f"ROM too small for an NDS header: {len(self.raw)} bytes")
        return RomHeader(
            title=_decode_text(self.raw[0x00:0x0C]),
            game_code=_decode_text(self.raw[0x0C:0x10]),
            maker_code=_decode_text(self.raw[0x10:0x12]),
            fnt_offset=_u32(self.raw, 0x40),
            fnt_size=_u32(self.raw, 0x44),
            fat_offset=_u32(self.raw, 0x48),
            fat_size=_u32(self.raw, 0x4C),
            arm9_offset=_u32(self.raw, 0x20),
            arm9_size=_u32(self.raw, 0x2C),
        )

    @property
    def sha1(self) -> str:
        return hashlib.sha1(self.raw).hexdigest()

    @property
    def file_count(self) -> int:
        return len(self.nds.files)

    def _fat_entry(self, file_id: int) -> tuple[int, int]:
        offset = self.header.fat_offset + file_id * 8
        if offset + 8 > len(self.raw):
            raise ValueError(f"FAT entry {file_id} outside ROM")
        start = _u32(self.raw, offset)
        end = _u32(self.raw, offset + 4)
        return start, end

    def _file_name(self, file_id: int) -> str | None:
        try:
            name = self.nds.filenames.filenameOf(file_id)
        except Exception:
            return None
        if name is None:
            return None
        return str(name)

    def files(self) -> Iterator[RomFile]:
        for file_id in range(self.file_count):
            start, end = self._fat_entry(file_id)
            if start == 0 and end == 0:
                continue
            if start > len(self.raw) or end > len(self.raw) or end < start:
                # Keep the entry visible for diagnostics, but do not read it.
                yield RomFile(file_id, self._file_name(file_id), start, end)
                continue
            yield RomFile(file_id, self._file_name(file_id), start, end)

    def read_file(self, rom_file: RomFile) -> bytes:
        if rom_file.start > len(self.raw) or rom_file.end > len(self.raw):
            raise ValueError(f"File {rom_file.name or rom_file.id} outside ROM")
        return self.raw[rom_file.start : rom_file.end]

    def file_by_name(self, name: str) -> RomFile:
        for rom_file in self.files():
            if rom_file.name == name:
                return rom_file
        raise KeyError(name)

    def summary(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "title": self.header.title,
            "game_code": self.header.game_code,
            "maker_code": self.header.maker_code,
            "size": len(self.raw),
            "sha1": self.sha1,
            "file_count": self.file_count,
        }
