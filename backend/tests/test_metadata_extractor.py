from app.ingestion.metadata_extractor import enrich_metadata, extract_requirement_refs, metadata_to_payload
from app.models.schemas import ChunkMetadata, DocumentChunk


def test_enrich_metadata_extracts_requirement_and_jira_key():
    chunk = DocumentChunk(
        chunk_id="c1",
        content="Story PROJ-99 implements requirement REQ-AUTH-1 for release v2.1",
        metadata=ChunkMetadata(
            source_type="confluence",
            source_name="Login Spec",
            document_id="page-1",
        ),
    )
    enriched = enrich_metadata(chunk)
    assert "REQ-AUTH-1" in enriched.metadata.labels
    assert enriched.metadata.issue_key == "PROJ-99"
    assert enriched.metadata.release is not None


def test_extract_requirement_refs():
    chunks = [
        DocumentChunk(
            chunk_id="c1",
            content="REQ-AUTH-1 details",
            metadata=ChunkMetadata(source_type="pdf", source_name="a", document_id="d1"),
        ),
        DocumentChunk(
            chunk_id="c2",
            content="REQ-AUTH-1 linked tests",
            metadata=ChunkMetadata(source_type="pdf", source_name="b", document_id="d2"),
        ),
    ]
    refs = extract_requirement_refs(chunks)
    assert "REQ-AUTH-1" in refs
    assert len(refs["REQ-AUTH-1"]) == 2


def test_metadata_to_payload():
    meta = ChunkMetadata(
        source_type="jira_story",
        source_name="PROJ-1",
        document_id="PROJ-1",
        issue_key="PROJ-1",
        labels=["auth"],
        permission_group="qa-team",
    )
    payload = metadata_to_payload(meta)
    assert payload["issue_key"] == "PROJ-1"
    assert payload["labels"] == ["auth"]
