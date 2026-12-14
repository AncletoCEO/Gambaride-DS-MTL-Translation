"""Natsume LZS (NDS) decompressor and a compatible greedy compressor."""

from __future__ import annotations

import struct


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def decompress(src: bytes) -> bytes:
    """Decompress a Natsume ``LZS\\0`` stream."""
    if src[:4] != b"LZS\x00":
        raise ValueError("not an LZS stream")
    num_size_bits = src[0x05]
    bits_per_unit = src[0x06]
    min_word_size = src[0x19]
    comd = _u32(src, 0x08)
    rawd = _u32(src, 0x0C)
    out_size = _u32(src, 0x10)
    tail_n = src[0x18]
    tail = src[0x1C : 0x1C + tail_n]
    size_mask = 0xFFFF >> (16 - num_size_bits)
    unit = {8: 1, 16: 2, 32: 4}[bits_per_unit]
    out = bytearray()
    units = out_size // unit
    c, r = comd, rawd

    while units > 0:
        bits = 16
        flags = _u16(src, c)
        c += 2
        while units > 0 and bits > 0:
            if flags & 1:
                out += src[r : r + unit]
                r += unit
                units -= 1
            else:
                word = _u16(src, c)
                c += 2
                size = (word & size_mask) + min_word_size
                offset = word >> num_size_bits
                units -= size
                if unit == 1:
                    start = len(out) - offset
                    for index in range(size):
                        out.append(out[start + index])
                else:
                    start = len(out) - offset * unit
                    for index in range(size):
                        out += out[start + index * unit : start + (index + 1) * unit]
            bits -= 1
            flags >>= 1

    out += tail
    return bytes(out)


def compress(
    data: bytes,
    *,
    bits_per_unit: int = 16,
    min_match: int = 3,
    window_limit: int = 64,
    lazy: bool = False,
) -> bytes:
    """Compress ``data`` into a stream accepted by :func:`decompress`.

    The format is LZSS with 16-bit flag groups. ``num_size_bits=3`` gives a
    13-bit offset (up to 8192 units) and a 13-bit length (up to 8194 units).
    """
    if bits_per_unit not in (8, 16, 32):
        raise ValueError("bits_per_unit must be 8, 16 or 32")
    unit = {8: 1, 16: 2, 32: 4}[bits_per_unit]
    if len(data) % unit:
        raise ValueError("data length must be a multiple of the unit size")

    num_size_bits = 3
    min_word_size = min_match
    size_mask = 0xFFFF >> (16 - num_size_bits)
    max_len = size_mask + min_word_size
    max_offset = 0xFFFF >> num_size_bits

    units = len(data) // unit
    values = [data[i : i + unit] for i in range(0, len(data), unit)]

    # Tokens are (is_raw, raw_bytes_or_copy_length, copy_offset, raw_bytes).
    tokens: list[tuple[bool, int, int, bytes]] = []
    table: dict[bytes, list[int]] = {}
    pos = 0

    def remember(index: int) -> None:
        if index + 3 > units:
            return
        key = b"".join(values[index : index + 3])
        bucket = table.setdefault(key, [])
        bucket.append(index)
        if len(bucket) > window_limit:
            del bucket[0]

    def find_match(index: int) -> tuple[int, int]:
        if index + min_match > units:
            return 0, 0
        key = b"".join(values[index : index + 3])
        best_len = 0
        best_off = 0
        for candidate in reversed(table.get(key, [])):
            offset = index - candidate
            if offset <= 0 or offset > max_offset:
                continue
            length = 0
            limit = min(max_len, units - index)
            while length < limit and values[candidate + length] == values[index + length]:
                length += 1
            if length > best_len:
                best_len = length
                best_off = offset
                if length >= 256:
                    break
        return best_len, best_off

    while pos < units:
        best_len, best_off = find_match(pos)
        if best_len >= min_match:
            if lazy and pos + 1 < units:
                next_len, _next_off = find_match(pos + 1)
                if next_len > best_len + 1:
                    tokens.append((True, 1, 0, values[pos]))
                    remember(pos)
                    pos += 1
                    continue
            tokens.append((False, best_len, best_off, b""))
            for index in range(pos, min(pos + best_len, units)):
                remember(index)
            pos += best_len
        else:
            tokens.append((True, 1, 0, values[pos]))
            remember(pos)
            pos += 1

    comd = bytearray()
    rawd = bytearray()
    for start in range(0, len(tokens), 16):
        group = tokens[start : start + 16]
        flags = 0
        for bit, (is_raw, _length, _offset, _raw) in enumerate(group):
            if is_raw:
                flags |= 1 << bit
        comd += struct.pack("<H", flags)
        for is_raw, length, offset, raw in group:
            if is_raw:
                rawd += raw
            else:
                word = ((offset << num_size_bits) | (length - min_word_size)) & 0xFFFF
                comd += struct.pack("<H", word)

    header = bytearray(0x1C)
    header[0:4] = b"LZS\x00"
    header[4] = 0x05
    header[5] = num_size_bits
    header[6] = bits_per_unit
    struct.pack_into("<I", header, 0x08, 0x1C)
    struct.pack_into("<I", header, 0x0C, 0x1C + len(comd))
    struct.pack_into("<I", header, 0x10, len(data))
    header[0x18] = 0
    header[0x19] = min_word_size
    return bytes(header) + bytes(comd) + bytes(rawd)
