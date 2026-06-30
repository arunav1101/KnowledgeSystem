"""Word document loader using python-docx."""

from __future__ import annotations

import hashlib
from pathlib import Path

from docx import Document

from app.models.schemas import ChunkMetadata, DocumentChunk


def _doc_id(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]


def load_word(
    file_path: str | Path,
    permission_group: str = "qa-team",
    project: str | None = None,
) -> list[DocumentChunk]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Word document not found: {path}")

    doc = Document(path)
    document_id = _doc_id(path)
    chunks: list[DocumentChunk] = []
    current_heading: str | None = None
    section_parts: list[str] = []
    section_idx = 0

    def flush_section() -> None:
        nonlocal section_idx, section_parts
        content = "\n".join(section_parts).strip()
        if not content:
            section_parts = []
            return
        section_idx += 1
        chunk_id = f"word-{document_id}-s{section_idx}"
        metadata = ChunkMetadata(
            source_type="word",
            source_name=path.name,
            document_id=document_id,
            page_id=str(section_idx),
            title=path.stem,
            section_heading=current_heading,
            project=project,
            permission_group=permission_group,
        )
        chunks.append(DocumentChunk(chunk_id=chunk_id, content=content, metadata=metadata))
        section_parts = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name or "").lower()
        if "heading" in style_name:
            flush_section()
            current_heading = text
        section_parts.append(text)

    flush_section()

    if not chunks:
        full_text = "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        if full_text:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"word-{document_id}-s1",
                    content=full_text,
                    metadata=ChunkMetadata(
                        source_type="word",
                        source_name=path.name,
                        document_id=document_id,
                        title=path.stem,
                        project=project,
                        permission_group=permission_group,
                    ),
                )
            )

    return chunks
