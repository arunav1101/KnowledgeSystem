"""Qdrant vector store for chunk embeddings."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import Settings, get_settings
from app.ingestion.metadata_extractor import metadata_to_payload
from app.models.schemas import DocumentChunk, SearchFilters

logger = logging.getLogger(__name__)


class VectorStore:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.client = QdrantClient(
            host=self.settings.qdrant_host,
            port=self.settings.qdrant_port,
            api_key=self.settings.qdrant_api_key or None,
        )
        self._openai: OpenAI | None = None
        if self.settings.openai_api_key:
            self._openai = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_api_base if self.settings.azure_openai else None,
            )

    def ensure_collection(self) -> None:
        collections = [c.name for c in self.client.get_collections().collections]
        if self.settings.qdrant_collection not in collections:
            self.client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config=qmodels.VectorParams(
                    size=self.settings.embedding_dimensions,
                    distance=qmodels.Distance.COSINE,
                ),
            )
            self._ensure_payload_indexes()

    def _ensure_payload_indexes(self) -> None:
        keyword_fields = [
            "source_type",
            "project",
            "component",
            "release",
            "sprint",
            "issue_key",
            "test_case_id",
            "permission_group",
            "document_id",
        ]
        for field in keyword_fields:
            try:
                self.client.create_payload_index(
                    collection_name=self.settings.qdrant_collection,
                    field_name=field,
                    field_schema=qmodels.PayloadSchemaType.KEYWORD,
                )
            except Exception:
                pass

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.settings.openai_api_key:
            # Deterministic mock embeddings for local dev without API key
            return [_mock_embedding(t) for t in texts]
        response = self._openai.embeddings.create(
            model=self.settings.openai_embedding_model,
            input=texts,
        )
        return [item.embedding for item in response.data]

    def upsert_chunks(self, chunks: list[DocumentChunk]) -> None:
        texts = [c.content for c in chunks]
        vectors = self.embed_texts(texts)
        points = []
        for chunk, vector in zip(chunks, vectors):
            payload = metadata_to_payload(chunk.metadata)
            payload["content"] = chunk.content
            payload["chunk_id"] = chunk.chunk_id
            points.append(
                qmodels.PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_URL, chunk.chunk_id)),
                    vector=vector,
                    payload=payload,
                )
            )
        self.client.upsert(collection_name=self.settings.qdrant_collection, points=points)

    def vector_search(
        self,
        query: str,
        top_k: int = 10,
        filters: Optional[SearchFilters] = None,
        permission_group: str = "qa-team",
    ) -> list[dict[str, Any]]:
        self.ensure_collection()
        vector = self.embed_texts([query])[0]
        qfilter = self._build_filter(filters, permission_group)
        results = self.client.search(
            collection_name=self.settings.qdrant_collection,
            query_vector=vector,
            limit=top_k,
            query_filter=qfilter,
            with_payload=True,
        )
        return [
            {
                "chunk_id": r.payload.get("chunk_id", str(r.id)),
                "content": r.payload.get("content", ""),
                "score": float(r.score),
                "metadata": {k: v for k, v in r.payload.items() if k != "content"},
            }
            for r in results
        ]

    def keyword_search(
        self,
        terms: list[str],
        top_k: int = 10,
        filters: Optional[SearchFilters] = None,
        permission_group: str = "qa-team",
    ) -> list[dict[str, Any]]:
        self.ensure_collection()
        must: list[qmodels.Condition] = [
            qmodels.FieldCondition(key="permission_group", match=qmodels.MatchValue(value=permission_group))
        ]
        if filters:
            must.extend(self._filter_conditions(filters))

        should: list[qmodels.Condition] = []
        for term in terms:
            should.extend(
                [
                    qmodels.FieldCondition(key="issue_key", match=qmodels.MatchValue(value=term)),
                    qmodels.FieldCondition(key="test_case_id", match=qmodels.MatchValue(value=term)),
                    qmodels.FieldCondition(key="release", match=qmodels.MatchText(text=term)),
                    qmodels.FieldCondition(key="content", match=qmodels.MatchText(text=term)),
                    qmodels.FieldCondition(key="title", match=qmodels.MatchText(text=term)),
                ]
            )

        scroll_filter = qmodels.Filter(must=must, should=should if should else None)
        results, _ = self.client.scroll(
            collection_name=self.settings.qdrant_collection,
            scroll_filter=scroll_filter,
            limit=top_k,
            with_payload=True,
        )
        return [
            {
                "chunk_id": r.payload.get("chunk_id", str(r.id)),
                "content": r.payload.get("content", ""),
                "score": 1.0,
                "metadata": {k: v for k, v in r.payload.items() if k != "content"},
            }
            for r in results
        ]

    def scroll_by_metadata(
        self,
        filters: SearchFilters,
        permission_group: str = "qa-team",
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        self.ensure_collection()
        must = self._filter_conditions(filters)
        must.append(
            qmodels.FieldCondition(key="permission_group", match=qmodels.MatchValue(value=permission_group))
        )
        results, _ = self.client.scroll(
            collection_name=self.settings.qdrant_collection,
            scroll_filter=qmodels.Filter(must=must),
            limit=limit,
            with_payload=True,
        )
        return [
            {
                "chunk_id": r.payload.get("chunk_id", str(r.id)),
                "content": r.payload.get("content", ""),
                "score": 1.0,
                "metadata": {k: v for k, v in r.payload.items() if k != "content"},
            }
            for r in results
        ]

    def _build_filter(
        self,
        filters: Optional[SearchFilters],
        permission_group: str,
    ) -> qmodels.Filter:
        must = [
            qmodels.FieldCondition(key="permission_group", match=qmodels.MatchValue(value=permission_group))
        ]
        if filters:
            must.extend(self._filter_conditions(filters))
        return qmodels.Filter(must=must)

    def _filter_conditions(self, filters: SearchFilters) -> list[qmodels.Condition]:
        conditions: list[qmodels.Condition] = []
        mapping = {
            "project": filters.project,
            "component": filters.component,
            "release": filters.release,
            "sprint": filters.sprint,
            "source_type": filters.source_type,
        }
        for field, value in mapping.items():
            if value:
                conditions.append(
                    qmodels.FieldCondition(key=field, match=qmodels.MatchValue(value=value))
                )
        if filters.labels:
            for label in filters.labels:
                conditions.append(
                    qmodels.FieldCondition(key="labels", match=qmodels.MatchValue(value=label))
                )
        return conditions


def _mock_embedding(text: str, dim: int = 1536) -> list[float]:
    import hashlib

    seed = int(hashlib.md5(text.encode()).hexdigest(), 16)
    values = []
    for i in range(dim):
        seed = (seed * 1103515245 + 12345 + i) & 0x7FFFFFFF
        values.append((seed % 1000) / 1000.0 - 0.5)
    norm = sum(v * v for v in values) ** 0.5 or 1.0
    return [v / norm for v in values]
