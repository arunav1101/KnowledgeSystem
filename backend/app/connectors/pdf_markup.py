"""Structured markup extraction from PDF pages using PyMuPDF."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from statistics import median
from typing import Any

LIST_PATTERN = re.compile(r"^(\u2022|\u2023|\u25E6|\u2043|[-*•]|\d+[.)])\s+")
HEADING_MARKS = ("#", "##", "###")


@dataclass
class MarkupBlock:
    kind: str  # heading, paragraph, list_item, table
    text: str
    page: int
    level: int = 0
    marks: list[str] = field(default_factory=list)


@dataclass
class MarkupSection:
    heading: str | None
    markdown: str
    page_start: int
    page_end: int
    heading_level: int = 0


def extract_page_markup(page: Any, page_num: int) -> list[MarkupBlock]:
    """Parse a PDF page dict into structured markup blocks."""
    page_dict = page.get_text("dict")
    blocks = page_dict.get("blocks", [])
    body_size = _median_body_size(blocks)
    markup: list[MarkupBlock] = []

    for block in blocks:
        block_type = block.get("type", 0)
        if block_type == 0:
            markup.extend(_parse_text_block(block, page_num, body_size))
        elif block_type == 1:
            markup.append(
                MarkupBlock(
                    kind="table",
                    text="[Image or diagram on page — see original PDF]",
                    page=page_num,
                )
            )

    return _merge_consecutive_paragraphs(markup)


def blocks_to_markdown(blocks: list[MarkupBlock]) -> str:
    lines: list[str] = []
    for block in blocks:
        text = block.text.strip()
        if not text:
            continue
        if block.kind == "heading":
            prefix = HEADING_MARKS[min(block.level - 1, len(HEADING_MARKS) - 1)]
            lines.append(f"{prefix} {text}")
        elif block.kind == "list_item":
            lines.append(f"- {text}")
        elif block.kind == "table":
            lines.append(text)
        else:
            if block.marks:
                lines.append(_apply_inline_marks(text, block.marks))
            else:
                lines.append(text)
        lines.append("")
    return "\n".join(lines).strip()


def split_into_sections(blocks: list[MarkupBlock]) -> list[MarkupSection]:
    """Group markup blocks into sections keyed by the nearest heading."""
    if not blocks:
        return []

    sections: list[MarkupSection] = []
    current_heading: str | None = None
    current_level = 0
    current_blocks: list[MarkupBlock] = []
    page_start = blocks[0].page

    def flush() -> None:
        nonlocal current_blocks, page_start
        if not current_blocks and current_heading is None:
            return
        body = blocks_to_markdown(current_blocks)
        if current_heading and body:
            body = f"{'#' * min(current_level, 3)} {current_heading}\n\n{body}"
        elif current_heading:
            body = f"{'#' * min(current_level, 3)} {current_heading}"
        if not body.strip():
            current_blocks = []
            return
        page_end = current_blocks[-1].page if current_blocks else page_start
        sections.append(
            MarkupSection(
                heading=current_heading,
                markdown=body.strip(),
                page_start=page_start,
                page_end=page_end,
                heading_level=current_level,
            )
        )
        current_blocks = []

    for block in blocks:
        if block.kind == "heading":
            flush()
            current_heading = block.text
            current_level = block.level
            page_start = block.page
        else:
            current_blocks.append(block)

    flush()

    if not sections and blocks:
        sections.append(
            MarkupSection(
                heading=None,
                markdown=blocks_to_markdown(blocks),
                page_start=blocks[0].page,
                page_end=blocks[-1].page,
            )
        )

    return sections


def _parse_text_block(block: dict[str, Any], page_num: int, body_size: float) -> list[MarkupBlock]:
    parsed: list[MarkupBlock] = []
    for line in block.get("lines", []):
        spans = line.get("spans", [])
        text = "".join(span.get("text", "") for span in spans).strip()
        if not text:
            continue

        max_size = max((span.get("size", body_size) for span in spans), default=body_size)
        marks = _span_marks(spans)
        is_bold = "bold" in marks and max_size <= body_size * 1.15

        if max_size >= max(body_size * 1.25, 14) and len(text) < 200:
            level = 1
            if max_size >= body_size * 1.8:
                level = 1
            elif max_size >= body_size * 1.45:
                level = 2
            else:
                level = 3
            parsed.append(MarkupBlock(kind="heading", text=text, page=page_num, level=level))
        elif LIST_PATTERN.match(text):
            parsed.append(
                MarkupBlock(
                    kind="list_item",
                    text=LIST_PATTERN.sub("", text).strip(),
                    page=page_num,
                )
            )
        elif is_bold and len(text) < 120:
            parsed.append(MarkupBlock(kind="heading", text=text, page=page_num, level=3))
        else:
            parsed.append(MarkupBlock(kind="paragraph", text=text, page=page_num, marks=marks))

    return parsed


def _median_body_size(blocks: list[dict[str, Any]]) -> float:
    sizes: list[float] = []
    for block in blocks:
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "").strip()
                size = span.get("size", 0)
                if text and size:
                    sizes.append(float(size))
    if not sizes:
        return 11.0
    return float(median(sizes))


def _span_marks(spans: list[dict[str, Any]]) -> list[str]:
    marks: list[str] = []
    for span in spans:
        flags = span.get("flags", 0)
        if flags & 2**4:
            marks.append("bold")
        if flags & 2**1:
            marks.append("italic")
    return list(dict.fromkeys(marks))


def _apply_inline_marks(text: str, marks: list[str]) -> str:
    if "bold" in marks and "italic" in marks:
        return f"***{text}***"
    if "bold" in marks:
        return f"**{text}**"
    if "italic" in marks:
        return f"*{text}*"
    return text


def _merge_consecutive_paragraphs(blocks: list[MarkupBlock]) -> list[MarkupBlock]:
    if not blocks:
        return []
    merged: list[MarkupBlock] = []
    buffer: MarkupBlock | None = None

    for block in blocks:
        if block.kind != "paragraph":
            if buffer:
                merged.append(buffer)
                buffer = None
            merged.append(block)
            continue

        if buffer and buffer.page == block.page:
            buffer = MarkupBlock(
                kind="paragraph",
                text=f"{buffer.text} {block.text}",
                page=block.page,
                marks=list(dict.fromkeys(buffer.marks + block.marks)),
            )
        else:
            if buffer:
                merged.append(buffer)
            buffer = block

    if buffer:
        merged.append(buffer)
    return merged
