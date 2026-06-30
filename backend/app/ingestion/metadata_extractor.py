"""Metadata extraction and enrichment for document chunks."""

from __future__ import annotations

import re
from datetime import datetime

from app.ingestion.chunker import extract_jira_keys
from app.models.schemas import ChunkMetadata, DocumentChunk


RELEASE_PATTERN = re.compile(r"\b(?:release|version|v)\s*[\d.]+", re.IGNORECASE)
REQUIREMENT_PATTERN = re.compile(r"\b(?:REQ|FR|NFR)-[\w-]+\b", re.IGNORECASE)


def enrich_metadata(chunk: DocumentChunk) -> DocumentChunk:
    meta = chunk.metadata
    updates: dict = {}

    if not meta.release:
        match = RELEASE_PATTERN.search(chunk.content)
        if match:
            updates["release"] = match.group(0)

    labels = list(meta.labels)
    for req in REQUIREMENT_PATTERN.findall(chunk.content):
        tag = req.upper()
        if tag not in labels:
            labels.append(tag)
    if labels != meta.labels:
        updates["labels"] = labels

    jira_keys = [k for k in extract_jira_keys(chunk.content) if not k.startswith("REQ-")]
    if jira_keys and not meta.issue_key:
        updates["issue_key"] = jira_keys[0]

    if updates:
        meta = meta.model_copy(update=updates)
    return DocumentChunk(chunk_id=chunk.chunk_id, content=chunk.content, metadata=meta)


def extract_requirement_refs(chunks: list[DocumentChunk]) -> dict[str, list[str]]:
    """Map requirement IDs to chunk IDs."""
    mapping: dict[str, list[str]] = {}
    for chunk in chunks:
        for req in REQUIREMENT_PATTERN.findall(chunk.content):
            req_id = req.upper()
            mapping.setdefault(req_id, []).append(chunk.chunk_id)
    return mapping


def extract_story_test_links(chunks: list[DocumentChunk]) -> dict[str, list[str]]:
    """Infer story -> test case links from co-occurring Jira keys in content."""
    links: dict[str, list[str]] = {}
    for chunk in chunks:
        keys = extract_jira_keys(chunk.content)
        stories = [k for k in keys if chunk.metadata.source_type == "jira_story" or k == chunk.metadata.issue_key]
        tests = [k for k in keys if k != chunk.metadata.issue_key]
        for story in stories:
            for test in tests:
                if test != story:
                    links.setdefault(story, [])
                    if test not in links[story]:
                        links[story].append(test)
    return links


def metadata_to_payload(meta: ChunkMetadata) -> dict:
    return {
        "source_type": meta.source_type,
        "source_name": meta.source_name,
        "document_id": meta.document_id,
        "page_id": meta.page_id,
        "issue_key": meta.issue_key,
        "test_case_id": meta.test_case_id,
        "title": meta.title,
        "section_heading": meta.section_heading,
        "project": meta.project,
        "component": meta.component,
        "release": meta.release,
        "sprint": meta.sprint,
        "labels": meta.labels,
        "owner": meta.owner,
        "created_date": meta.created_date.isoformat() if meta.created_date else None,
        "updated_date": meta.updated_date.isoformat() if meta.updated_date else None,
        "url": meta.url,
        "permission_group": meta.permission_group,
    }


def parse_sync_cursor(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None
