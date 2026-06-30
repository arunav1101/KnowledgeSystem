from app.ingestion.chunker import (
    chunk_by_size,
    deduplicate_chunks,
    extract_jira_keys,
    merge_small_chunks,
)
from app.models.schemas import ChunkMetadata, DocumentChunk


def _chunk(content: str, chunk_id: str = "c1") -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        content=content,
        metadata=ChunkMetadata(
            source_type="pdf",
            source_name="spec.pdf",
            document_id="doc1",
        ),
    )


def test_extract_jira_keys():
    text = "See PROJ-123 and QA-45 for details. Also PROJ-123 duplicate."
    keys = extract_jira_keys(text)
    assert keys == ["PROJ-123", "QA-45"]


def test_chunk_by_size_splits_large_content():
    content = "word " * 500
    chunks = chunk_by_size([_chunk(content)], chunk_size=200, overlap=20)
    assert len(chunks) > 1
    assert all(len(c.content) <= 200 for c in chunks)


def test_merge_small_chunks():
    small = _chunk("short", "a")
    small.metadata.document_id = "doc-a"
    large = _chunk("x" * 300, "b")
    large.metadata.document_id = "doc-b"
    merged = merge_small_chunks([small, large], min_size=200)
    assert len(merged) == 2


def test_deduplicate_chunks():
    c1 = _chunk("a", "id1")
    c2 = _chunk("b", "id1")
    c3 = _chunk("c", "id2")
    result = deduplicate_chunks([c1, c2, c3])
    assert len(result) == 2
