"""Ingestion pipeline orchestrating loaders, chunking, and indexing."""

from __future__ import annotations

import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config import Settings, get_settings
from app.connectors.confluence_connector import ConfluenceConnector
from app.connectors.jira_connector import JiraConnector
from app.connectors.pdf_loader import load_pdf
from app.connectors.word_loader import load_word
from app.ingestion.chunker import chunk_by_size, deduplicate_chunks, merge_small_chunks
from app.ingestion.metadata_extractor import enrich_metadata
from app.models.schemas import DocumentChunk, IngestResponse
from app.retrieval.vector_store import VectorStore

logger = logging.getLogger(__name__)

SYNC_STATE_DIR = Path("/tmp/qa_sync_state")


class IngestionPipeline:
    def __init__(self, settings: Settings | None = None, vector_store: VectorStore | None = None):
        self.settings = settings or get_settings()
        self.vector_store = vector_store or VectorStore(self.settings)
        self.confluence = ConfluenceConnector(self.settings)
        self.jira = JiraConnector(self.settings)
        SYNC_STATE_DIR.mkdir(parents=True, exist_ok=True)
        Path(self.settings.upload_dir).mkdir(parents=True, exist_ok=True)

    def ingest_files(
        self,
        file_paths: list[str],
        permission_group: str = "qa-team",
        project: str | None = None,
    ) -> IngestResponse:
        all_chunks: list[DocumentChunk] = []
        errors: list[str] = []

        for path_str in file_paths:
            path = Path(path_str)
            try:
                suffix = path.suffix.lower()
                if suffix == ".pdf":
                    chunks = load_pdf(path, permission_group=permission_group, project=project)
                elif suffix in {".docx", ".doc"}:
                    chunks = load_word(path, permission_group=permission_group, project=project)
                else:
                    errors.append(f"Unsupported file type: {path.name}")
                    continue
                all_chunks.extend(self._process_chunks(chunks))
            except Exception as exc:
                logger.exception("Failed to ingest %s", path)
                errors.append(f"{path.name}: {exc}")

        indexed = self._index_chunks(all_chunks)
        return IngestResponse(
            status="completed",
            chunks_indexed=indexed,
            sources_processed=len(file_paths) - len(errors),
            errors=errors,
        )

    def ingest_uploaded_files(
        self,
        filenames: list[str],
        permission_group: str = "qa-team",
        project: str | None = None,
    ) -> IngestResponse:
        paths = [str(Path(self.settings.upload_dir) / name) for name in filenames]
        return self.ingest_files(paths, permission_group=permission_group, project=project)

    def save_upload(self, filename: str, content: bytes) -> str:
        dest = Path(self.settings.upload_dir) / filename
        dest.write_bytes(content)
        return str(dest)

    def ingest_confluence(
        self,
        space_keys: list[str] | None = None,
        page_ids: list[str] | None = None,
        incremental: bool = True,
        since: datetime | None = None,
        permission_group: str = "qa-team",
    ) -> IngestResponse:
        errors: list[str] = []
        sync_key = "confluence"
        if incremental and since is None:
            since = self._read_sync_cursor(sync_key)

        try:
            pages = self.confluence.fetch_pages(space_keys=space_keys, page_ids=page_ids, since=since)
            chunks = self.confluence.pages_to_chunks(pages, permission_group=permission_group)
            chunks = self._process_chunks(chunks)
            indexed = self._index_chunks(chunks)
            if pages:
                latest = max(
                    (p.get("version", {}).get("when") for p in pages if p.get("version", {}).get("when")),
                    default=None,
                )
                if latest:
                    self._write_sync_cursor(sync_key, latest)
            return IngestResponse(
                status="completed",
                chunks_indexed=indexed,
                sources_processed=len(pages),
                errors=errors,
            )
        except Exception as exc:
            logger.exception("Confluence ingestion failed")
            errors.append(str(exc))
            return IngestResponse(status="failed", chunks_indexed=0, sources_processed=0, errors=errors)

    def ingest_jira(
        self,
        project_keys: list[str] | None = None,
        jql: str | None = None,
        issue_types: list[str] | None = None,
        incremental: bool = True,
        since: datetime | None = None,
        permission_group: str = "qa-team",
    ) -> IngestResponse:
        errors: list[str] = []
        sync_key = "jira"
        if incremental and since is None:
            since = self._read_sync_cursor(sync_key)

        try:
            query = self.jira.build_jql(
                project_keys=project_keys,
                issue_types=issue_types,
                since=since,
                custom_jql=jql,
            )
            issues = self.jira.search_issues(query)
            chunks = self.jira.issues_to_chunks(issues, permission_group=permission_group)
            chunks = self._process_chunks(chunks)
            indexed = self._index_chunks(chunks)

            if issues:
                updated_times = [
                    i.get("fields", {}).get("updated")
                    for i in issues
                    if i.get("fields", {}).get("updated")
                ]
                if updated_times:
                    self._write_sync_cursor(sync_key, max(updated_times))

            return IngestResponse(
                status="completed",
                chunks_indexed=indexed,
                sources_processed=len(issues),
                errors=errors,
            )
        except Exception as exc:
            logger.exception("Jira ingestion failed")
            errors.append(str(exc))
            return IngestResponse(status="failed", chunks_indexed=0, sources_processed=0, errors=errors)

    def _process_chunks(self, chunks: list[DocumentChunk]) -> list[DocumentChunk]:
        chunks = [enrich_metadata(c) for c in chunks]
        chunks = merge_small_chunks(chunks)
        chunks = chunk_by_size(chunks)
        return deduplicate_chunks(chunks)

    def _index_chunks(self, chunks: list[DocumentChunk]) -> int:
        if not chunks:
            return 0
        self.vector_store.ensure_collection()
        self.vector_store.upsert_chunks(chunks)
        return len(chunks)

    def _cursor_path(self, key: str) -> Path:
        return SYNC_STATE_DIR / f"{key}.cursor"

    def _read_sync_cursor(self, key: str) -> Optional[datetime]:
        path = self._cursor_path(key)
        if not path.exists():
            return None
        raw = path.read_text().strip()
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _write_sync_cursor(self, key: str, value: str) -> None:
        self._cursor_path(key).write_text(value)
