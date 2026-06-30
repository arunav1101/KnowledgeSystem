import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from app.connectors.word_loader import load_word
from app.models.schemas import ChunkMetadata, DocumentChunk


def test_load_word_by_headings():
  try:
    from docx import Document
  except ImportError:
    pytest.skip("python-docx not installed")

  with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "spec.docx"
    doc = Document()
    doc.add_heading("Authentication", level=1)
    doc.add_paragraph("Users must log in with email.")
    doc.add_heading("Password Reset", level=2)
    doc.add_paragraph("Users can reset via email link.")
    doc.save(path)

    chunks = load_word(path, permission_group="qa-team", project="PROJ")
    assert len(chunks) >= 2
    assert any(c.metadata.section_heading == "Authentication" for c in chunks)
    assert all(c.metadata.source_type == "word" for c in chunks)


@patch("app.connectors.pdf_loader.fitz.open")
def test_load_pdf_creates_section_chunks_with_markup(mock_open):
    mock_page = type("Page", (), {})()
    mock_page.get_text = lambda mode: (
        {"blocks": [
            {
                "type": 0,
                "lines": [
                    {"spans": [{"text": "Requirements", "size": 18, "flags": 0}]},
                    {"spans": [{"text": "User must login.", "size": 11, "flags": 0}]},
                ],
            }
        ]}
        if mode == "dict"
        else "Requirements\nUser must login."
    )
    mock_doc = MagicMockDoc([mock_page])
    mock_open.return_value = mock_doc

    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        path = Path(f.name)
        path.write_bytes(b"%PDF-1.4")
        from app.connectors.pdf_loader import load_pdf

        chunks = load_pdf(path)
        assert len(chunks) >= 1
        assert chunks[0].metadata.source_type == "pdf"
        assert "# Requirements" in chunks[0].content or "Requirements" in chunks[0].content
        assert "markdown" in chunks[0].metadata.labels


class MagicMockDoc:
    def __init__(self, pages):
        self._pages = pages

    def __len__(self):
        return len(self._pages)

    def __getitem__(self, idx):
        return self._pages[idx]

    def close(self):
        pass
