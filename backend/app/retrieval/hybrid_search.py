"""Hybrid search combining vector and keyword retrieval."""

from __future__ import annotations

import re
from typing import Any, Optional

from app.config import Settings, get_settings
from app.ingestion.chunker import extract_jira_keys
from app.models.schemas import SearchFilters
from app.retrieval.vector_store import VectorStore


class HybridSearch:
    def __init__(self, settings: Settings | None = None, vector_store: VectorStore | None = None):
        self.settings = settings or get_settings()
        self.vector_store = vector_store or VectorStore(self.settings)

    def search(
        self,
        query: str,
        top_k: int | None = None,
        filters: Optional[SearchFilters] = None,
        permission_group: str = "qa-team",
    ) -> list[dict[str, Any]]:
        k = top_k or self.settings.top_k
        vector_results = self.vector_store.vector_search(query, top_k=k, filters=filters, permission_group=permission_group)

        keyword_terms = self._extract_keyword_terms(query)
        keyword_results: list[dict[str, Any]] = []
        if keyword_terms:
            keyword_results = self.vector_store.keyword_search(
                keyword_terms, top_k=k, filters=filters, permission_group=permission_group
            )

        return self._fuse_results(vector_results, keyword_results, k)

    def _extract_keyword_terms(self, query: str) -> list[str]:
        terms: list[str] = []
        terms.extend(extract_jira_keys(query))
        quoted = re.findall(r'"([^"]+)"', query)
        terms.extend(quoted)
        release_matches = re.findall(r"\b(?:release|version|v)\s*[\d.]+", query, re.IGNORECASE)
        terms.extend(release_matches)
        uppercase_tokens = re.findall(r"\b[A-Z][A-Z0-9_-]{2,}\b", query)
        terms.extend(uppercase_tokens)
        return list(dict.fromkeys(terms))

    def _fuse_results(
        self,
        vector_results: list[dict[str, Any]],
        keyword_results: list[dict[str, Any]],
        top_k: int,
    ) -> list[dict[str, Any]]:
        vw = self.settings.hybrid_vector_weight
        kw = self.settings.hybrid_keyword_weight
        combined: dict[str, dict[str, Any]] = {}

        for rank, item in enumerate(vector_results):
            cid = item["chunk_id"]
            score = item["score"] * vw * (1.0 / (rank + 1))
            combined[cid] = {**item, "score": score, "match_type": "vector"}

        for rank, item in enumerate(keyword_results):
            cid = item["chunk_id"]
            boost = kw * (1.0 / (rank + 1))
            if cid in combined:
                combined[cid]["score"] += boost
                combined[cid]["match_type"] = "hybrid"
            else:
                combined[cid] = {**item, "score": boost, "match_type": "keyword"}

        ranked = sorted(combined.values(), key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]
