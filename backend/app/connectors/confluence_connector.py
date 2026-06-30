"""Confluence connector via Atlassian REST API."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from app.config import Settings
from app.models.schemas import ChunkMetadata, DocumentChunk

logger = logging.getLogger(__name__)


class ConfluenceConnector:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base_url = settings.atlassian_base_url.rstrip("/")
        self.auth = (settings.atlassian_email, settings.atlassian_api_token)

    def _client(self) -> httpx.Client:
        return httpx.Client(auth=self.auth, timeout=60.0)

    def fetch_pages(
        self,
        space_keys: list[str] | None = None,
        page_ids: list[str] | None = None,
        since: datetime | None = None,
    ) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []
        spaces = space_keys or self.settings.confluence_spaces

        with self._client() as client:
            if page_ids:
                for pid in page_ids:
                    resp = client.get(
                        f"{self.base_url}/wiki/rest/api/content/{pid}",
                        params={"expand": "body.storage,version,space,metadata.labels"},
                    )
                    resp.raise_for_status()
                    pages.append(resp.json())
            else:
                for space in spaces:
                    start = 0
                    while True:
                        params: dict[str, Any] = {
                            "spaceKey": space,
                            "type": "page",
                            "expand": "body.storage,version,space,metadata.labels",
                            "limit": 50,
                            "start": start,
                        }
                        if since:
                            params["lastModified"] = since.strftime("%Y-%m-%d")
                        resp = client.get(f"{self.base_url}/wiki/rest/api/content", params=params)
                        resp.raise_for_status()
                        data = resp.json()
                        results = data.get("results", [])
                        pages.extend(results)
                        if data.get("_links", {}).get("next") is None or not results:
                            break
                        start += len(results)

        return pages

    def pages_to_chunks(
        self,
        pages: list[dict[str, Any]],
        permission_group: str = "qa-team",
    ) -> list[DocumentChunk]:
        chunks: list[DocumentChunk] = []
        for page in pages:
            page_id = page.get("id", "")
            title = page.get("title", "")
            space = page.get("space", {}).get("key", "")
            version = page.get("version", {})
            updated = version.get("when")
            updated_dt = datetime.fromisoformat(updated.replace("Z", "+00:00")) if updated else None
            labels = [
                lb.get("name", "")
                for lb in page.get("metadata", {}).get("labels", {}).get("results", [])
            ]
            body = page.get("body", {}).get("storage", {}).get("value", "")
            plain = _strip_html(body)
            if not plain.strip():
                continue

            sections = _split_by_headings(plain)
            if not sections:
                sections = [(None, plain)]

            url = f"{self.base_url}/wiki/spaces/{space}/pages/{page_id}"
            for idx, (heading, content) in enumerate(sections, start=1):
                chunk_id = f"conf-{page_id}-{idx}"
                metadata = ChunkMetadata(
                    source_type="confluence",
                    source_name=title,
                    document_id=page_id,
                    page_id=page_id,
                    title=title,
                    section_heading=heading,
                    project=space,
                    labels=labels,
                    updated_date=updated_dt,
                    url=url,
                    permission_group=permission_group,
                )
                chunks.append(DocumentChunk(chunk_id=chunk_id, content=content, metadata=metadata))
        return chunks


def _strip_html(html: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _split_by_headings(text: str) -> list[tuple[str | None, str]]:
    import re

    parts = re.split(r"(?=(?:^|\n)(?:#{1,3}\s+|\[H[1-3]\]\s+))", text)
    sections: list[tuple[str | None, str]] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.split("\n", 1)
        first = lines[0].strip()
        if re.match(r"^(#{1,3}\s+|\[H[1-3]\]\s+)", first):
            heading = re.sub(r"^(#{1,3}\s+|\[H[1-3]\]\s+)", "", first).strip()
            content = lines[1].strip() if len(lines) > 1 else heading
            sections.append((heading, content))
        else:
            sections.append((None, part))
    return sections
