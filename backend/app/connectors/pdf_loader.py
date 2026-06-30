"""PDF document loader using PyMuPDF with structured Markdown markup."""

from __future__ import annotations

import hashlib
from pathlib import Path

import fitz

from app.connectors.pdf_markup import extract_page_markup, split_into_sections
from app.models.schemas import ChunkMetadata, DocumentChunk


def _doc_id(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]


def load_pdf(
    file_path: str | Path,
    permission_group: str = "qa-team",
    project: str | None = None,
) -> list[DocumentChunk]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    doc = fitz.open(path)
    document_id = _doc_id(path)
    chunks: list[DocumentChunk] = []

    all_blocks = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        all_blocks.extend(extract_page_markup(page, page_num + 1))

    sections = split_into_sections(all_blocks)

    if not sections:
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text").strip()
            if not text:
                continue
            chunks.append(
                _make_chunk(
                    document_id=document_id,
                    path=path,
                    section_idx=len(chunks) + 1,
                    content=text,
                    section_heading=None,
                    page_id=str(page_num + 1),
                    project=project,
                    permission_group=permission_group,
                )
            )
    else:
        for idx, section in enumerate(sections, start=1):
            page_label = (
                str(section.page_start)
                if section.page_start == section.page_end
                else f"{section.page_start}-{section.page_end}"
            )
            chunks.append(
                _make_chunk(
                    document_id=document_id,
                    path=path,
                    section_idx=idx,
                    content=section.markdown,
                    section_heading=section.heading,
                    page_id=page_label,
                    project=project,
                    permission_group=permission_group,
                )
            )

    doc.close()
    return chunks


def _make_chunk(
    document_id: str,
    path: Path,
    section_idx: int,
    content: str,
    section_heading: str | None,
    page_id: str,
    project: str | None,
    permission_group: str,
) -> DocumentChunk:
    chunk_id = f"pdf-{document_id}-s{section_idx}"
    labels = ["markdown"] if _has_markup(content) else []
    return DocumentChunk(
        chunk_id=chunk_id,
        content=content,
        metadata=ChunkMetadata(
            source_type="pdf",
            source_name=path.name,
            document_id=document_id,
            page_id=page_id,
            title=path.stem,
            section_heading=section_heading,
            project=project,
            labels=labels,
            permission_group=permission_group,
        ),
    )


def _has_markup(content: str) -> bool:
    return any(content.startswith(prefix) for prefix in ("#", "- ", "* ", "**"))
