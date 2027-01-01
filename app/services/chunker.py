from dataclasses import dataclass
import re
from typing import Any

from app.services.extractors import ExtractedSegment

_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    content: str
    metadata: dict[str, Any]


def _split_long_unit(text: str, max_len: int) -> list[str]:
    words = text.split()
    if not words:
        return []

    parts: list[str] = []
    current = ""
    for word in words:
        if len(word) > max_len:
            if current:
                parts.append(current)
                current = ""
            for i in range(0, len(word), max_len):
                parts.append(word[i : i + max_len])
            continue

        candidate = f"{current} {word}".strip() if current else word
        if len(candidate) <= max_len:
            current = candidate
        else:
            parts.append(current)
            current = word

    if current:
        parts.append(current)
    return parts


def _split_into_units(text: str, max_len: int) -> list[str]:
    units: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT_RE.split(text.strip()):
        para = " ".join(paragraph.split())
        if not para:
            continue
        if len(para) <= max_len:
            units.append(para)
            continue

        for sentence in _SENTENCE_SPLIT_RE.split(para):
            sent = sentence.strip()
            if not sent:
                continue
            if len(sent) <= max_len:
                units.append(sent)
            else:
                units.extend(_split_long_unit(sent, max_len))
    return units


def _overlap_tail(units: list[str], overlap_chars: int) -> list[str]:
    if overlap_chars <= 0 or not units:
        return []

    tail: list[str] = []
    total = 0
    for unit in reversed(units):
        added_len = len(unit) + (1 if tail else 0)
        if tail and total + added_len > overlap_chars:
            break
        tail.append(unit)
        total += added_len
        if total >= overlap_chars:
            break
    tail.reverse()
    return tail


def chunk_segments(
    segments: list[ExtractedSegment],
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[TextChunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

    chunks: list[TextChunk] = []
    chunk_index = 0

    for segment in segments:
        units = _split_into_units(segment.text, chunk_size)
        if not units:
            continue

        current_units: list[str] = []
        current_len = 0

        for unit in units:
            separator = 1 if current_units else 0
            if current_units and current_len + separator + len(unit) > chunk_size:
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_index,
                        content=" ".join(current_units),
                        metadata=dict(segment.metadata),
                    )
                )
                chunk_index += 1

                overlap_units = _overlap_tail(current_units, chunk_overlap)
                while overlap_units and (
                    len(" ".join(overlap_units)) + 1 + len(unit) > chunk_size
                ):
                    overlap_units.pop(0)

                current_units = overlap_units
                current_len = len(" ".join(current_units))

            current_units.append(unit)
            current_len = len(" ".join(current_units))

        if current_units:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    content=" ".join(current_units),
                    metadata=dict(segment.metadata),
                )
            )
            chunk_index += 1

    return chunks
