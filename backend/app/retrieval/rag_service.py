"""RAG answer generation with citations."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from openai import OpenAI

from app.config import Settings, get_settings
from app.logging.audit_logger import AuditLogger
from app.models.schemas import SearchFilters, SearchResponse, SourceCitation
from app.retrieval.hybrid_search import HybridSearch

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a knowledge assistant. Answer questions using only the provided context.
Cite sources by referencing issue keys, document titles, or page names when relevant.
If information is missing, say so clearly. Focus on requirements, test coverage, and traceability."""


class RAGService:
    def __init__(
        self,
        settings: Settings | None = None,
        hybrid_search: HybridSearch | None = None,
        audit_logger: AuditLogger | None = None,
    ):
        self.settings = settings or get_settings()
        self.hybrid_search = hybrid_search or HybridSearch(self.settings)
        self.audit_logger = audit_logger or AuditLogger()
        self._openai: OpenAI | None = None
        if self.settings.openai_api_key:
            self._openai = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_api_base if self.settings.azure_openai else None,
            )

    def search(
        self,
        query: str,
        filters: Optional[SearchFilters] = None,
        top_k: int = 10,
        permission_group: str = "qa-team",
        user_id: str | None = None,
    ) -> SearchResponse:
        query_id = str(uuid.uuid4())
        results = self.hybrid_search.search(
            query=query,
            top_k=top_k,
            filters=filters,
            permission_group=permission_group,
        )
        citations = [self._to_citation(r) for r in results]
        answer = self._generate_answer(query, results)

        self.audit_logger.log_query(
            query_id=query_id,
            endpoint="/search",
            query=query,
            filters=filters.model_dump() if filters else None,
            retrieved_chunk_ids=[c.chunk_id for c in citations],
            response_summary=answer[:500],
            user_id=user_id,
        )

        return SearchResponse(answer=answer, citations=citations, query_id=query_id)

    def retrieve_context(
        self,
        query: str,
        filters: Optional[SearchFilters] = None,
        top_k: int = 10,
        permission_group: str = "qa-team",
    ) -> list[dict[str, Any]]:
        return self.hybrid_search.search(query, top_k=top_k, filters=filters, permission_group=permission_group)

    def _generate_answer(self, query: str, results: list[dict[str, Any]]) -> str:
        if not results:
            return "No relevant sources found for your query."

        context_blocks = []
        for i, r in enumerate(results, start=1):
            meta = r.get("metadata", {})
            header = meta.get("title") or meta.get("issue_key") or meta.get("source_name") or f"Source {i}"
            context_blocks.append(f"[{i}] {header}\n{r.get('content', '')[:1500]}")

        context = "\n\n".join(context_blocks)

        if not self._openai:
            return self._fallback_answer(query, results)

        try:
            response = self._openai.chat.completions.create(
                model=self.settings.openai_chat_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {query}",
                    },
                ],
                temperature=0.2,
            )
            return response.choices[0].message.content or self._fallback_answer(query, results)
        except Exception as exc:
            logger.warning("LLM generation failed: %s", exc)
            return self._fallback_answer(query, results)

    def _fallback_answer(self, query: str, results: list[dict[str, Any]]) -> str:
        lines = [f"Found {len(results)} relevant source(s) for: {query}"]
        for r in results[:5]:
            meta = r.get("metadata", {})
            label = meta.get("issue_key") or meta.get("title") or meta.get("source_name")
            lines.append(f"- {label}: {r.get('content', '')[:200]}...")
        return "\n".join(lines)

    def _to_citation(self, result: dict[str, Any]) -> SourceCitation:
        meta = result.get("metadata", {})
        return SourceCitation(
            chunk_id=result.get("chunk_id", ""),
            source_type=meta.get("source_type", ""),
            source_name=meta.get("source_name", ""),
            title=meta.get("title"),
            section_heading=meta.get("section_heading"),
            page_id=meta.get("page_id"),
            issue_key=meta.get("issue_key"),
            test_case_id=meta.get("test_case_id"),
            url=meta.get("url"),
            snippet=result.get("content", "")[:300],
            score=result.get("score", 0.0),
        )
