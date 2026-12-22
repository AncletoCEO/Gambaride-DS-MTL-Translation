"""ADT dialogue pagination and 0x0003 trampoline patcher for Ganbaride."""

from __future__ import annotations

from dataclasses import dataclass
import re
import struct
import unicodedata

from .adt import (
    ADT_MARKER,
    Instruction,
    collect_all_targets,
    parse_strict_instructions,
    text_records,
)
from .scanner import scan_marker_nul

MAX_CELLS_PER_LINE = 15
MAX_LINES_PER_SCREEN = 2
DIALOGUE_OPCODES = frozenset({0x6000, 0x6001, 0x6002})


@dataclass(frozen=True)
class DialogueBlock:
    start: int
    end: int
    speaker_arg: int
    pure: bool
    inner: tuple[Instruction, ...]


@dataclass(frozen=True)
class CompiledBlock:
    block: DialogueBlock
    key: str | None
    english: str
    code: bytes


def normalize_ws(text: str) -> str:
    return " ".join(text.split())


def canonical_ws(text: str) -> str:
    joined = normalize_ws(text)
    return re.sub(r"(?<=\S)- (?=\S)", "", joined)


def paginate_english(
    text: str,
    max_cells: int = MAX_CELLS_PER_LINE,
    max_lines: int = MAX_LINES_PER_SCREEN,
) -> list[list[str]]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        if len(word) > max_cells:
            if cur:
                lines.append(cur)
                cur = ""
            step = max_cells - 1
            while len(word) > max_cells:
                lines.append(word[:step] + "-")
                word = word[step:]
            cur = word
            continue
        candidate = f"{cur} {word}".strip()
        if len(candidate) <= max_cells:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if not lines:
        lines = [" "]
    return [lines[i : i + max_lines] for i in range(0, len(lines), max_lines)]


def encode_ascii_payload(line: str) -> bytes:
    for char in line:
        if not (0x20 <= ord(char) <= 0x7E):
            raise ValueError(f"non-ASCII character {char!r} in dialogue line")
    payload = line.encode("ascii")
    if len(payload) > MAX_CELLS_PER_LINE:
        raise ValueError(f"line exceeds {MAX_CELLS_PER_LINE} cells: {line!r}")
    while len(payload) % 4 != 3:
        payload += b" "
    if len(payload) > MAX_CELLS_PER_LINE:
        raise ValueError(f"encoded line exceeds {MAX_CELLS_PER_LINE} bytes")
    return payload


def pack_command(arg0: int, arg1: int) -> bytes:
    return struct.pack("<HHII", 0x6001, 0xFEFE, arg0, arg1)


def encode_text_insn(payload: bytes) -> bytes:
    if b"\x00" in payload:
        raise ValueError("inline text payload cannot contain NUL")
    raw = b"\x00\x60\xfe\xfe" + payload + b"\x00"
    return raw + b"\x00" * ((-len(raw)) & 3)


def compile_dialogue_block(
    speaker_arg: int,
    english: str,
    encode_fn=encode_ascii_payload,
) -> bytes:
    screens = paginate_english(english)
    out = bytearray()
    out.extend(pack_command(2, speaker_arg))
    for screen_index, screen in enumerate(screens):
        if screen_index > 0:
            out.extend(pack_command(1, 0))
        for line_index, line in enumerate(screen):
            if line_index > 0:
                out.extend(pack_command(0, 0))
            out.extend(encode_text_insn(encode_fn(line)))
    out.extend(pack_command(4, 0))
    return bytes(out)


def emit_jump_0003(source_offset: int, target_offset: int) -> bytes:
    delta = target_offset - (source_offset + 4)
    return struct.pack("<HHi", 0x0003, 0xFEFE, delta)


def find_dialogue_blocks(data: bytes) -> list[DialogueBlock]:
    instructions = parse_strict_instructions(data)
    blocks: list[DialogueBlock] = []
    stack: list[tuple[Instruction, int, int]] = []
    for index, ins in enumerate(instructions):
        if ins.opcode != 0x6001 or ins.size < 12:
            continue
        arg0 = struct.unpack_from("<I", data, ins.offset + 4)[0]
        if arg0 == 2:
            speaker = struct.unpack_from("<I", data, ins.offset + 8)[0]
            stack.append((ins, speaker, index))
        elif arg0 == 4 and stack:
            open_ins, speaker, open_index = stack.pop()
            inner = tuple(instructions[open_index + 1 : index])
            pure = all(item.opcode in DIALOGUE_OPCODES for item in inner)
            blocks.append(
                DialogueBlock(
                    start=open_ins.offset,
                    end=ins.offset + ins.size,
                    speaker_arg=speaker,
                    pure=pure,
                    inner=inner,
                )
            )
    return sorted(blocks, key=lambda block: block.start)


_FALLBACK_PUNCTUATION = {
    "。": ".",
    "、": ",",
    "，": ",",
    "・": " ",
    "！": "!",
    "？": "?",
    "～": "~",
    "：": ":",
    "；": ";",
    "％": "%",
    "＠": "@",
    "＃": "#",
    "＝": "=",
}
_FALLBACK_WORDS = {
    "所長": "Director",
    "店長": "Manager",
    "ＤＯＬＬ": "DOLL",
    "少年": "Boy",
    "乙女": "Girl",
    "響鬼": "Hibiki",
}
_FALLBACK_PHRASES = {
    "ムムムムムム！！": "Mmmmmm!!",
    "〜！！": "Aah!!",
    "ぐぁぁぁぁぁぁぁぁぁ": "Gwaaaaaaa",
    "ぐぅぅぅぅぅぅぅ": "Guuuuu",
    "あ……": "Ah...",
    "ククク……": "Kukuku...",
    "ふふ…………": "Hehe...",
}


def _translate_extra_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""
    if all(char == "…" for char in cleaned):
        return "..."
    if cleaned in _FALLBACK_WORDS:
        return _FALLBACK_WORDS[cleaned]
    if cleaned in _FALLBACK_PHRASES:
        return _FALLBACK_PHRASES[cleaned]
    normalized = unicodedata.normalize("NFKC", cleaned)
    normalized = re.sub("…+", "...", normalized)
    for source, target in _FALLBACK_PUNCTUATION.items():
        normalized = normalized.replace(source, target)
    normalized = " ".join(normalized.split())
    return normalized


def fallback_english(data: bytes, block: DialogueBlock) -> str:
    records = [
        record
        for record in text_records(data)
        if block.start <= record.file_offset < block.end
    ]
    output = ""
    for record in records:
        piece = _translate_extra_text(record.text)
        if not piece:
            continue
        if re.fullmatch(r"[.,!?]+|\.\.\.", piece):
            output += piece
        else:
            if output and not output.endswith(" "):
                output += " "
            output += piece
    return output


def non_dialogue_instructions(block: DialogueBlock) -> tuple[Instruction, ...]:
    return tuple(
        instruction
        for instruction in block.inner
        if instruction.opcode not in DIALOGUE_OPCODES
    )


def impure_opcodes(block: DialogueBlock) -> tuple[int, ...]:
    return tuple(dict.fromkeys(instruction.opcode for instruction in non_dialogue_instructions(block)))


def _mixed_prefix_bytes(data: bytes, block: DialogueBlock) -> bytes:
    non_dialogue = non_dialogue_instructions(block)
    if not non_dialogue:
        raise ValueError(f"block at {block.start:#x} has no impure instructions")
    inner = block.inner
    first_dialogue = next(
        (
            index
            for index, instruction in enumerate(inner)
            if instruction.opcode in DIALOGUE_OPCODES
        ),
        None,
    )
    if first_dialogue is None:
        raise ValueError(
            f"mixed block at {block.start:#x}..{block.end:#x} has no dialogue body"
        )
    if any(
        instruction.opcode not in DIALOGUE_OPCODES
        for instruction in inner[first_dialogue:]
    ):
        raise ValueError(
            f"mixed block at {block.start:#x}..{block.end:#x} has non-prefix "
            f"impure opcodes {[hex(op) for op in impure_opcodes(block)]}"
        )
    prefix_start = inner[0].offset
    prefix_end = inner[first_dialogue].offset
    prefix = data[prefix_start:prefix_end]
    if not prefix:
        raise ValueError(f"empty mixed prefix at {block.start:#x}")
    return prefix


def block_layout(data: bytes) -> list[dict[str, object]]:
    instructions = parse_strict_instructions(data)
    targets = collect_all_targets(data, instructions)
    layout: list[dict[str, object]] = []
    for block in find_dialogue_blocks(data):
        prefix = b"" if block.pure else _mixed_prefix_bytes(data, block)
        layout.append(
            {
                "offset": block.start,
                "end": block.end,
                "speaker": block.speaker_arg,
                "pure": block.pure,
                "prefix": prefix.hex(),
                "preserve_interior": any(
                    block.start < target < block.end for target in targets
                ),
            }
        )
    return layout


def compile_mixed_prefix_block(
    data: bytes,
    block: DialogueBlock,
    english: str,
    encode_fn=encode_ascii_payload,
) -> bytes:
    prefix = _mixed_prefix_bytes(data, block)
    base = compile_dialogue_block(block.speaker_arg, english, encode_fn)
    opener = data[block.start : block.start + 12]
    if base[:12] != opener:
        raise ValueError(f"opener mismatch for mixed block at {block.start:#x}")
    return base[:12] + prefix + base[12:]


def build_compiled_blocks(
    data: bytes,
    english_by_key: dict[str, str] | None = None,
    *,
    member_name: str | None = None,
    english_by_offset: dict[tuple[str, int], str] | None = None,
    impure_policy: str = "raise",
    skipped_out: list[dict[str, object]] | None = None,
) -> list[CompiledBlock]:
    if english_by_key is None and english_by_offset is None:
        raise ValueError("an english_by_key or english_by_offset map is required")
    if impure_policy not in ("raise", "skip", "preserve_prefix"):
        raise ValueError(f"unknown impure policy: {impure_policy}")
    blocks = find_dialogue_blocks(data)
    hits = scan_marker_nul(data, marker=ADT_MARKER) if english_by_offset is None else []
    compiled: list[CompiledBlock] = []
    for block in blocks:
        if english_by_offset is not None:
            if member_name is None:
                raise ValueError("member_name is required with english_by_offset")
            page_key = (member_name, block.start)
            if page_key not in english_by_offset:
                raise KeyError(
                    f"missing offset translation for {member_name}@{block.start:#x}"
                )
            english = english_by_offset[page_key]
            key = None
        else:
            block_hits = sorted(
                (hit for hit in hits if block.start <= hit.file_offset < block.end),
                key=lambda hit: hit.file_offset,
            )
            if block_hits:
                key = " ".join(hit.text for hit in block_hits)
                assert english_by_key is not None
                if key not in english_by_key:
                    raise KeyError(f"missing translation for block at {block.start:#x}")
                english = english_by_key[key]
            else:
                key = None
                english = fallback_english(data, block)
        if not block.pure:
            opcodes = impure_opcodes(block)
            if impure_policy == "raise":
                raise ValueError(
                    f"mixed dialogue block at {block.start:#x}..{block.end:#x} "
                    f"with opcodes {[hex(op) for op in opcodes]} is not supported"
                )
            if impure_policy == "skip":
                if skipped_out is not None:
                    skipped_out.append(
                        {
                            "member": member_name,
                            "offset": block.start,
                            "end": block.end,
                            "speaker": block.speaker_arg,
                            "opcodes": list(opcodes),
                        }
                    )
                continue
            if not english.strip():
                english = " "
            code = compile_mixed_prefix_block(data, block, english)
        else:
            if not english.strip():
                english = " "
            code = compile_dialogue_block(block.speaker_arg, english)
        parse_strict_instructions(code)
        reconstructed = " ".join(record.text for record in text_records(code))
        if canonical_ws(reconstructed) != canonical_ws(english):
            raise ValueError(
                f"compiled dialogue mismatch at {block.start:#x}: "
                f"{reconstructed!r} != {english!r}"
            )
        compiled.append(CompiledBlock(block, key, english, code))
    return compiled


def patch_adt_with_trampolines(
    data: bytes,
    replacements: dict[tuple[int, int], bytes],
    *,
    preserve_interior: bool = False,
    reclaim: bool = False,
) -> bytes:
    """Patch dialogue blocks with 0x0003 trampolines.

    With ``reclaim=True`` the dead bytes after each block's initial jump are
    used as a pool for compiled code (best-fit decreasing); any overflow is
    appended at the end of the member. No existing offset moves either way.
    """
    instructions = parse_strict_instructions(data)
    incoming_targets = collect_all_targets(data, instructions)
    out = bytearray(data)
    if len(out) % 4:
        out.extend(b"\x00" * ((-len(out)) & 3))
    entries: list[tuple[int, int, bytes, list[int]]] = []
    for (start, end), new_code in sorted(replacements.items()):
        if end - start < 8:
            raise ValueError(f"trampoline block too small at {start:#x}..{end:#x}")
        if len(new_code) % 4:
            raise ValueError(f"replacement code not aligned at {start:#x}")
        interior = sorted(target for target in incoming_targets if start < target < end)
        if interior:
            if not preserve_interior:
                raise ValueError(
                    f"incoming targets inside trampoline block "
                    f"{start:#x}..{end:#x}: {interior[:4]}"
                )
            early = [target for target in interior if target < start + 8]
            if early:
                raise ValueError(
                    f"interior target inside first 8 bytes at {start:#x}: {early}"
                )
        entries.append((start, end, new_code, interior))
    if not reclaim:
        for start, end, new_code, interior in entries:
            pool_addr = len(out)
            out[start : start + 8] = emit_jump_0003(start, pool_addr)
            if not interior or not preserve_interior:
                out[start + 8 : end] = b"\x00" * (end - start - 8)
            out.extend(new_code)
            return_op = len(out)
            out.extend(emit_jump_0003(return_op, end))
        return bytes(out)

    free_ranges: list[list[int]] = [
        [start + 8, end] for start, end, _code, interior in entries if not interior
    ]
    chunks = sorted(
        ((len(code) + 8, start, end, code) for start, end, code, _interior in entries),
        key=lambda item: (-item[0], item[1]),
    )
    assigned: dict[int, tuple[int, int, bytes]] = {}
    overflow: list[tuple[int, int, bytes]] = []
    for size, start, end, code in chunks:
        best: tuple[int, int, int] | None = None
        for index, (range_start, range_end) in enumerate(free_ranges):
            capacity = range_end - range_start
            if capacity < size:
                continue
            if best is None or capacity < best[0] or (
                capacity == best[0] and index < best[1]
            ):
                best = (capacity, index, range_start)
        if best is None:
            overflow.append((start, end, code))
            continue
        _capacity, index, address = best
        free_ranges[index][0] = address + size
        if free_ranges[index][0] >= free_ranges[index][1]:
            free_ranges.pop(index)
        assigned[start] = (address, end, code)
    for start, end, code in sorted(overflow, key=lambda item: item[0]):
        if len(out) % 4:
            out.extend(b"\x00" * ((-len(out)) & 3))
        address = len(out)
        assigned[start] = (address, end, code)
        out.extend(b"\x00" * (len(code) + 8))
    for start, end, code, _interior in entries:
        address, _target, stored = assigned[start]
        out[start : start + 8] = emit_jump_0003(start, address)
        out[address : address + len(code)] = stored
        out[address + len(code) : address + len(code) + 8] = emit_jump_0003(
            address + len(code), end
        )
    return bytes(out)
