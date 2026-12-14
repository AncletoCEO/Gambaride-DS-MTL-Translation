"""Bulk translation helper with glossary, ASCII normalization and budget fitting.

The user has no API key. This module uses the public Google Translate web
endpoint in small batches, caches every result, and post-processes names and
length so the result can be injected into fixed-size NDS strings. It is a
machine-assisted draft; the change artifacts record that caveat.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable

from .glossary import DEFAULT_GLOSSARY

_ENDPOINT = "https://translate.googleapis.com/translate_a/single"
_CACHE: dict[str, str] = {}

# Common machine-translation mistakes for this franchise.
_POST = {
    "Judas": "Juda",
    "Juda-s": "Juda's",
    "Knife Rider": "Kamen Rider",
    "Kamen Rider": "Kamen Rider",
    "Shadow Moon": "Shadow Moon",
    "Golgom": "Golgom",
    "Shocker": "Shocker",
    "Destron": "Destron",
    "Badan": "Badan",
    "Makamou": "Makamou",
    "Fangire": "Fangire",
    "Undead": "Undead",
    "Oni": "Oni",
    "Kiva": "Kiva",
    "Garulu": "Garulu",
    "Bassha": "Bassha",
    "Dogga": "Dogga",
    "Tatsulot": "Tatsulot",
    "Wataru": "Wataru",
    "Kotaro": "Kotaro",
    "Nobuhiko": "Nobuhiko",
    "Asakura": "Asakura",
    "Kitaoka": "Kitaoka",
    "Shotaro": "Shotaro",
    "Philip": "Philip",
    "Ryotaro": "Ryotaro",
    "Gentaro": "Gentaro",
    "Eiji": "Eiji",
    "Haruto": "Haruto",
    "Kouta": "Kouta",
    "Takeru": "Takeru",
}

_CONTRACTIONS = {
    "you are": "you're",
    "cannot": "can't",
    "can not": "can't",
    "will not": "won't",
    "do not": "don't",
    "does not": "doesn't",
    "did not": "didn't",
    "is not": "isn't",
    "are not": "aren't",
    "was not": "wasn't",
    "were not": "weren't",
    "have not": "haven't",
    "has not": "hasn't",
    "would not": "wouldn't",
    "could not": "couldn't",
    "should not": "shouldn't",
    "it is": "it's",
    "that is": "that's",
    "there is": "there's",
    "what is": "what's",
    "who is": "who's",
    "let us": "let's",
    "I am": "I'm",
    "we are": "we're",
    "they are": "they're",
    "I will": "I'll",
    "we will": "we'll",
    "they will": "they'll",
}

_FILLERS = (
    "just ",
    "really ",
    "very ",
    "actually ",
    "basically ",
    "simply ",
    "quite ",
    "rather ",
    "somewhat ",
)


def ascii_text(text: str) -> str:
    text = text.replace("\u2026", "...").replace("\u2014", "-").replace("\u2013", "-")
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'")
    text = text.replace("\u2019", "'").replace("\u3000", " ")
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("ascii", "ignore").decode("ascii")


def postprocess(text: str) -> str:
    text = ascii_text(text).strip()
    for wrong, right in _POST.items():
        text = re.sub(rf"\b{re.escape(wrong)}\b", right, text)
    return text


def fit_budget(text: str, budget: int) -> str:
    text = postprocess(text)
    if len(text) <= budget:
        return text
    for long, short in _CONTRACTIONS.items():
        text = re.sub(rf"\b{re.escape(long)}\b", short, text, flags=re.IGNORECASE)
        if len(text) <= budget:
            return text
    for filler in _FILLERS:
        text = re.sub(rf"\b{re.escape(filler.strip())}\b\s*", "", text, flags=re.IGNORECASE)
        if len(text) <= budget:
            return text
    # Abbreviations for common UI terms.
    for long, short in (
        ("Stamina", "STA"),
        ("Attack", "ATK"),
        ("Defense", "DEF"),
        ("Point", "PT"),
        ("points", "pts"),
        ("Kamen Rider", "KR"),
        ("Rider", "Rdr"),
        ("Strength", "STR"),
        ("Power", "PWR"),
    ):
        text = text.replace(long, short)
        if len(text) <= budget:
            return text
    if len(text) > budget:
        cut = text[:budget].rsplit(" ", 1)[0].rstrip(" ,.;:-")
        text = cut if cut else text[:budget]
    return text[:budget]


def _request(lines: list[str], *, delay: float, retries: int = 5) -> list[str]:
    query = "\n".join(lines)
    url = (
        _ENDPOINT
        + "?client=gtx&sl=ja&tl=en&dt=t&q="
        + urllib.parse.quote(query)
    )
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=40) as response:
                data = json.load(response)
            translated = "".join(segment[0] for segment in data[0])
            result = translated.split("\n")
            if len(result) == len(lines):
                return result
            # Fallback: translate one line at a time.
            return [_request([line], delay=delay, retries=retries)[0] for line in lines]
        except Exception as error:  # noqa: BLE001 - network errors vary
            last_error = error
            time.sleep(min(2**attempt, 20) + delay)
    raise RuntimeError(f"translation failed after {retries} attempts: {last_error}")


def translate_lines(
    lines: Iterable[str],
    *,
    batch_size: int = 30,
    delay: float = 0.8,
    cache_path: str | Path | None = None,
) -> dict[str, str]:
    if cache_path and Path(cache_path).is_file():
        _CACHE.update(json.loads(Path(cache_path).read_text(encoding="utf-8")))

    pending = [line for line in dict.fromkeys(lines) if line not in _CACHE]
    for start in range(0, len(pending), batch_size):
        chunk = pending[start : start + batch_size]
        translated = _request(chunk, delay=delay)
        for line, result in zip(chunk, translated):
            _CACHE[line] = result
        if cache_path:
            Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
            Path(cache_path).write_text(
                json.dumps(_CACHE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        time.sleep(delay)
    return {line: _CACHE[line] for line in lines}
