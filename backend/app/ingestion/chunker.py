"""Document chunking utilities."""

from __future__ import annotations

import hashlib
import re
from typing import Iterable

from app.config import Settings, get_settings
from app.models.schemas import DocumentChunk


def chunk_by_size(
    chunks: list[DocumentChunk],
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[DocumentChunk]:
    settings = get_settings()
    size = chunk_size or settings.chunk_size
    overlap_size = overlap or settings.chunk_overlap
    result: list[DocumentChunk] = []

    for chunk in chunks:
        text = chunk.content
        if len(text) <= size:
            result.append(chunk)
            continue

        start = 0
        part = 0
        while start < len(text):
            end = min(start + size, len(text))
            sub_text = text[start:end]
            part += 1
            sub_id = f"{chunk.chunk_id}-p{part}"
            result.append(
                DocumentChunk(
                    chunk_id=sub_id,
                    content=sub_text,
                    metadata=chunk.metadata.model_copy(
                        update={"section_heading": chunk.metadata.section_heading or f"Part {part}"}
                    ),
                )
            )
            if end >= len(text):
                break
            start = end - overlap_size

    return result


def merge_small_chunks(chunks: list[DocumentChunk], min_size: int = 200) -> list[DocumentChunk]:
    if not chunks:
        return []
    merged: list[DocumentChunk] = []
    buffer: DocumentChunk | None = None

    for chunk in chunks:
        if buffer is None:
            buffer = chunk
            continue
        if len(buffer.content) < min_size and buffer.metadata.document_id == chunk.metadata.document_id:
            buffer = DocumentChunk(
                chunk_id=buffer.chunk_id,
                content=f"{buffer.content}\n\n{chunk.content}",
                metadata=buffer.metadata,
            )
        else:
            merged.append(buffer)
            buffer = chunk

    if buffer:
        merged.append(buffer)
    return merged


def extract_jira_keys(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"\b[A-Z][A-Z0-9]+-\d+\b", text)))


def stable_chunk_id(*parts: str) -> str:
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def deduplicate_chunks(chunks: Iterable[DocumentChunk]) -> list[DocumentChunk]:
    seen: set[str] = set()
    unique: list[DocumentChunk] = []
    for chunk in chunks:
        key = chunk.chunk_id
        if key in seen:
            continue
        seen.add(key)
        unique.append(chunk)
    return unique
