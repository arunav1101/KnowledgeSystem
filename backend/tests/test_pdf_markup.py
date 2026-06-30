"""Tests for PDF markup extraction."""

from app.connectors.pdf_markup import (
    MarkupBlock,
    blocks_to_markdown,
    split_into_sections,
)


def test_blocks_to_markdown_renders_headings_and_lists():
    blocks = [
        MarkupBlock(kind="heading", text="Requirements", page=1, level=1),
        MarkupBlock(kind="paragraph", text="The system shall authenticate users.", page=1),
        MarkupBlock(kind="list_item", text="Valid email required", page=1),
        MarkupBlock(kind="list_item", text="Password minimum 8 characters", page=1),
    ]
    markdown = blocks_to_markdown(blocks)
    assert "# Requirements" in markdown
    assert "authenticate users" in markdown
    assert "- Valid email required" in markdown
    assert "- Password minimum 8 characters" in markdown


def test_blocks_to_markdown_applies_bold():
    blocks = [
        MarkupBlock(kind="paragraph", text="Important note", page=2, marks=["bold"]),
    ]
    assert blocks_to_markdown(blocks) == "**Important note**"


def test_split_into_sections_groups_by_heading():
    blocks = [
        MarkupBlock(kind="heading", text="Login", page=1, level=1),
        MarkupBlock(kind="paragraph", text="Users log in with email.", page=1),
        MarkupBlock(kind="heading", text="Password Reset", page=2, level=2),
        MarkupBlock(kind="paragraph", text="Reset link expires in 24 hours.", page=2),
    ]
    sections = split_into_sections(blocks)
    assert len(sections) == 2
    assert sections[0].heading == "Login"
    assert "Users log in" in sections[0].markdown
    assert sections[1].heading == "Password Reset"
    assert sections[1].page_start == 2


def test_split_into_sections_tracks_page_range():
    blocks = [
        MarkupBlock(kind="heading", text="Overview", page=1, level=1),
        MarkupBlock(kind="paragraph", text="Intro on page 1.", page=1),
        MarkupBlock(kind="paragraph", text="Continued on page 2.", page=2),
    ]
    sections = split_into_sections(blocks)
    assert len(sections) == 1
    assert sections[0].page_start == 1
    assert sections[0].page_end == 2
