"""ADT script parsing, structure scanning and relocation helpers.

``parse_strict_instructions`` walks the bytecode stream from the first opcode
word to the end of the member, validating every instruction length. Inline
text payloads are excluded from generic pointer scans by ``text_payload_mask``.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import struct

from .paz.ganbaride import ADT_MARKER

OPCODE_SUFFIX = b"\xfe\xfe"

# Fixed instruction sizes (opcode word + operands) inferred across all 25 ADT
# members.  The nine variable opcodes are handled in ``_instruction_size``.
FIXED_INSTRUCTION_LENGTHS: dict[int, int] = {
    0x0000: 4, 0x0003: 8,
    0x6001: 12, 0x6002: 12, 0x6303: 12, 0x6243: 16, 0x6300: 4, 0x6302: 16,
    0x6301: 8, 0x0002: 8, 0x0009: 12, 0x6219: 16, 0x622D: 4, 0x622E: 44,
    0x6232: 4, 0x6233: 8, 0x620E: 32, 0x6305: 4, 0x000C: 20, 0x6246: 12,
    0x623A: 12, 0x6220: 16, 0x6304: 8, 0x621C: 12, 0x620D: 28, 0x620A: 20,
    0x6208: 12, 0x620B: 8, 0x620C: 32, 0x6239: 12, 0x6206: 24, 0x6241: 8,
    0x6211: 8, 0x0004: 8, 0x0021: 8, 0x6225: 12, 0x6216: 12, 0x0100: 12,
    0x000D: 24, 0x6608: 16, 0x6600: 64, 0x6503: 16, 0x6502: 16, 0x623B: 28,
    0x623C: 12, 0x623D: 4, 0x6226: 4, 0x0008: 12, 0x0011: 8, 0x6215: 8,
    0x6217: 32, 0x6248: 20, 0x6224: 16, 0x6223: 16, 0x622B: 16, 0x6235: 16,
    0x0005: 4, 0x660C: 16, 0x6245: 32, 0x6307: 16, 0x6306: 20, 0x6602: 20,
    0x623E: 8, 0x6230: 16, 0x6222: 20, 0x6400: 12, 0x6401: 16, 0x0102: 20,
    0x6229: 8, 0x6244: 4, 0x624D: 8, 0x6247: 4, 0x6601: 24, 0x6249: 12,
    0x621D: 12, 0x6227: 8, 0x6228: 4, 0x624C: 108, 0x622F: 8, 0x623F: 12,
    0x624A: 4, 0x624B: 8, 0x6209: 16,
}

VARIABLE_OPCODES = {0x6000, 0x6238, 0x621F, 0x622A, 0x620F, 0x6210, 0x000F}

# Operand contexts proven to hold layout/format constants that coincide with
# in-file opcode offsets (must not be relocated).  Examples measured on
# adt_00.bin: 0x2000 in 0x6301/0x6303, 0x4118 in 0x6600/0x6608/0x650x, etc.
KNOWN_DECOY_CONTEXTS: frozenset[tuple[int, int]] = frozenset(
    {
        (0x6303, 4),
        (0x6303, 8),
        (0x6301, 4),
        (0x6302, 4),
        (0x000C, 4),
        (0x000C, 8),
        (0x000C, 16),
        (0x6206, 4),
        (0x6206, 8),
        (0x622E, 8),
        (0x6608, 4),
        (0x6600, 12),
        (0x6503, 4),
        (0x6502, 4),
        (0x0021, 4),
        (0x6219, 8),
        (0x620E, 8),
        (0x6224, 4),
        (0x6224, 8),
        (0x6224, 12),
        (0x6400, 4),
        (0x6401, 4),
        (0x6208, 8),
        (0x6306, 8),
        (0x6307, 12),
        (0x660C, 4),
        (0x6210, 8),
        (0x623E, 4),
        (0x6225, 4),
        (0x6225, 8),
        (0x0000, 8),
        (0x0000, 20),
        (0x0000, 28),
        (0x0000, 40),
        (0x0000, 52),
        (0x0000, 60),
        (0x0000, 80),
        (0x0000, 100),
    }
)


@dataclass(frozen=True)
class TextRecord:
    prefix_offset: int
    file_offset: int
    byte_len: int
    text: str


@dataclass(frozen=True)
class PointerCandidate:
    offset: int
    value: int
    opcode: int
    operand_offset: int


@dataclass(frozen=True)
class Instruction:
    offset: int
    opcode: int
    size: int


def _align4(value: int) -> int:
    return (value + 3) & ~3


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def _i32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<i", data, offset)[0]


def _is_opcode_word(data: bytes, offset: int) -> bool:
    return (
        0 <= offset <= len(data) - 4
        and offset % 4 == 0
        and data[offset + 2 : offset + 4] == OPCODE_SUFFIX
    )


def text_records(data: bytes) -> list[TextRecord]:
    records: list[TextRecord] = []
    position = 0
    while True:
        marker_at = data.find(ADT_MARKER, position)
        if marker_at < 0:
            break
        if marker_at % 4 != 1 or data[marker_at - 1] != 0x00:
            position = marker_at + 1
            continue
        start = marker_at + len(ADT_MARKER)
        end = data.find(b"\x00", start)
        if end < 0 or end - start > 400:
            position = marker_at + 1
            continue
        length = end - start
        if length < 1:
            position = marker_at + 1
            continue
        try:
            text = data[start:end].decode("shift_jis")
        except UnicodeDecodeError:
            position = marker_at + 1
            continue
        if not all(char.isprintable() or char.isspace() for char in text):
            position = marker_at + 1
            continue
        records.append(
            TextRecord(
                prefix_offset=marker_at,
                file_offset=start,
                byte_len=length,
                text=text,
            )
        )
        position = marker_at + 1
    return records


def text_payload_mask(data: bytes, records: list[TextRecord]) -> bytearray:
    """Mark text payload bytes (including NUL and 4-byte padding)."""
    blocked = bytearray(len(data))
    for record in records:
        end = _align4(record.file_offset + record.byte_len + 1)
        for position in range(record.file_offset, min(end, len(data))):
            blocked[position] = 1
    return blocked


def opcode_words(
    data: bytes, records: list[TextRecord] | None = None
) -> list[tuple[int, int]]:
    if records is None:
        records = text_records(data)
    blocked = text_payload_mask(data, records)
    result: list[tuple[int, int]] = []
    for offset in range(0, len(data) - 3, 4):
        if blocked[offset]:
            continue
        if data[offset + 2 : offset + 4] == OPCODE_SUFFIX:
            result.append((offset, struct.unpack_from("<H", data, offset)[0]))
    return result


def is_known_decoy(opcode: int, operand_offset: int) -> bool:
    return (opcode, operand_offset) in KNOWN_DECOY_CONTEXTS


def pointer_candidates(data: bytes) -> list[PointerCandidate]:
    """Return aligned words outside text that point at an opcode start."""
    records = text_records(data)
    blocked = text_payload_mask(data, records)
    ops = opcode_words(data, records)
    opcode_offsets = [offset for offset, _opcode in ops]
    opcode_set = set(opcode_offsets)
    candidates: list[PointerCandidate] = []
    for offset in range(0, len(data) - 3, 4):
        if blocked[offset]:
            continue
        value = struct.unpack_from("<I", data, offset)[0]
        if value in opcode_set and value > 0x100:
            index = bisect_right(opcode_offsets, offset) - 1
            if index < 0:
                continue
            opcode_offset, opcode = ops[index]
            delta = offset - opcode_offset
            if delta <= 128:
                candidates.append(
                    PointerCandidate(
                        offset=offset,
                        value=value,
                        opcode=opcode,
                        operand_offset=delta,
                    )
                )
    return candidates


def _next_opcode_offset(data: bytes, start: int) -> int | None:
    for offset in range(start, len(data) - 3, 4):
        if _is_opcode_word(data, offset):
            return offset
    return None


def _instruction_size(data: bytes, offset: int, opcode: int) -> int:
    if opcode in (0x0000, 0x0003):
        nxt = _next_opcode_offset(data, offset + 4)
        if nxt is None:
            return len(data) - offset
        return nxt - offset
    fixed = FIXED_INSTRUCTION_LENGTHS.get(opcode)
    if fixed is not None:
        return fixed
    if opcode == 0x6000:
        end = data.find(b"\x00", offset + 4)
        if end < 0:
            raise ValueError(f"unterminated 0x6000 text at {offset:#x}")
        return _align4(end + 1 - offset)
    if opcode == 0x6238:
        end = data.find(b"\x00", offset + 12)
        if end < 0:
            raise ValueError(f"unterminated 0x6238 string at {offset:#x}")
        return _align4(end + 1 - offset)
    if opcode == 0x621F:
        if offset + 12 > len(data):
            raise ValueError(f"truncated 0x621f at {offset:#x}")
        count = _u32(data, offset + 8)
        if count > 10000:
            raise ValueError(f"implausible 0x621f count {count} at {offset:#x}")
        return 12 + count * 4
    if opcode == 0x000F:
        if offset + 16 > len(data):
            raise ValueError(f"truncated 0x000f at {offset:#x}")
        count = _u32(data, offset + 12)
        if count > 10000:
            raise ValueError(f"implausible 0x000f count {count} at {offset:#x}")
        return 16 + count * 4
    if opcode == 0x622A or opcode == 0x620F or opcode == 0x6210:
        nxt = _next_opcode_offset(data, offset + 4)
        if nxt is None:
            return len(data) - offset
        return nxt - offset
    raise ValueError(f"unknown ADT opcode {opcode:#06x} at {offset:#x}")


def first_instruction_offset(data: bytes) -> int:
    for offset in range(0, len(data) - 3, 4):
        if _is_opcode_word(data, offset):
            return offset
    raise ValueError("no ADT opcode words found")


def parse_strict_instructions(data: bytes) -> list[Instruction]:
    """Parse from the first opcode word to the end with no orphan bytes."""
    instructions: list[Instruction] = []
    position = first_instruction_offset(data)
    while position < len(data):
        if not _is_opcode_word(data, position):
            raise ValueError(f"expected opcode word at {position:#x}")
        opcode = struct.unpack_from("<H", data, position)[0]
        size = _instruction_size(data, position, opcode)
        if size <= 0 or position + size > len(data):
            raise ValueError(
                f"invalid size {size} for opcode {opcode:#06x} at {position:#x}"
            )
        instructions.append(Instruction(position, opcode, size))
        position += size
    if position != len(data):
        raise ValueError(f"unparsed trailing bytes after {position:#x}")
    return instructions


def collect_all_targets(
    data: bytes, instructions: list[Instruction] | None = None
) -> set[int]:
    """Collect absolute and relative code/data targets referenced by the VM."""
    if instructions is None:
        instructions = parse_strict_instructions(data)
    targets: set[int] = set()

    def add(target: int | None) -> None:
        if target is not None and target != 0:
            targets.add(target)

    for ins in instructions:
        offset, opcode, size = ins.offset, ins.opcode, ins.size
        if opcode == 0x621F and size >= 12:
            count = _u32(data, offset + 8)
            for index in range(count):
                add(_u32(data, offset + 12 + index * 4))
        elif opcode == 0x6222 and size >= 20:
            add(_u32(data, offset + 12))
            add(_u32(data, offset + 16))
        elif opcode == 0x6243 and size >= 16:
            if _u32(data, offset + 4) in (7, 8, 9):
                add(_u32(data, offset + 8))
        elif opcode == 0x620F:
            for position in range(offset + 4, offset + size, 4):
                value = _u32(data, position)
                if 0 < value < len(data):
                    add(value)
        elif opcode == 0x6210:
            position = offset + 4
            end = offset + size
            while position + 8 <= end:
                relative = _i32(data, position + 4)
                add(position + 4 + relative)
                label_end = data.find(b"\x00", position + 8, end)
                if label_end < 0:
                    break
                position = _align4(label_end + 1)
                if position >= end:
                    break
        elif opcode in (0x0003, 0x0004) and size >= 8:
            add(offset + 4 + _i32(data, offset + 4))
        elif opcode == 0x0009 and size >= 12:
            add(offset + 8 + _i32(data, offset + 8))
        elif opcode == 0x000D and size >= 24:
            add(offset + 20 + _i32(data, offset + 20))
        elif opcode == 0x000F and size >= 16:
            count = _u32(data, offset + 12)
            for index in range(count):
                entry_offset = offset + 16 + index * 4
                if entry_offset + 4 > offset + size:
                    break
                add(entry_offset + _i32(data, entry_offset))
        elif opcode == 0x622A:
            for position in range(offset + 4, offset + size, 4):
                add(position + _i32(data, position))
        elif opcode == 0x6400 and size >= 12:
            value = _u32(data, offset + 8)
            add(value)
            add(offset + 8 + _i32(data, offset + 8))
    return targets
