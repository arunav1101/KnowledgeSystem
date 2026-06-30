"""Test case generation from requirements."""

from __future__ import annotations

import json
import logging
import uuid

from openai import OpenAI

from app.config import Settings, get_settings
from app.logging.audit_logger import AuditLogger
from app.models.schemas import (
    GeneratedTestCase,
    GenerateTestsRequest,
    GenerateTestsResponse,
    SourceCitation,
)
from app.retrieval.rag_service import RAGService

logger = logging.getLogger(__name__)


class TestGeneratorService:
    def __init__(
        self,
        settings: Settings | None = None,
        rag_service: RAGService | None = None,
        audit_logger: AuditLogger | None = None,
    ):
        self.settings = settings or get_settings()
        self.rag_service = rag_service or RAGService(self.settings)
        self.audit_logger = audit_logger or AuditLogger()
        self._openai: OpenAI | None = None
        if self.settings.openai_api_key:
            self._openai = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_api_base if self.settings.azure_openai else None,
            )

    def generate(self, request: GenerateTestsRequest) -> GenerateTestsResponse:
        query_id = str(uuid.uuid4())
        query = request.requirement_text or request.story_key or ""
        search_result = self.rag_service.search(
            query=query,
            top_k=8,
            permission_group=request.permission_group,
            user_id=request.user_id,
        )

        test_cases = self._generate_tests(query, search_result.citations, request.count, request.story_key)

        self.audit_logger.log_query(
            query_id=query_id,
            endpoint="/qa/generate-tests",
            query=query,
            retrieved_chunk_ids=[c.chunk_id for c in search_result.citations],
            response_summary=f"generated={len(test_cases)}",
            user_id=request.user_id,
        )

        return GenerateTestsResponse(
            test_cases=test_cases,
            source_citations=search_result.citations,
            query_id=query_id,
        )

    def _generate_tests(
        self,
        requirement: str,
        citations: list[SourceCitation],
        count: int,
        story_key: str | None,
    ) -> list[GeneratedTestCase]:
        context = "\n".join(f"- {c.title or c.source_name}: {c.snippet}" for c in citations)

        if self._openai:
            try:
                prompt = (
                    f"Generate {count} detailed test cases as JSON array with fields: "
                    f"title, steps (array), expected_result, priority.\n"
                    f"Requirement:\n{requirement}\n\nContext:\n{context}"
                )
                response = self._openai.chat.completions.create(
                    model=self.settings.openai_chat_model,
                    messages=[
                        {"role": "system", "content": "You are a senior QA engineer. Return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.3,
                )
                raw = response.choices[0].message.content or "[]"
                raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                data = json.loads(raw)
                return [
                    GeneratedTestCase(
                        title=item.get("title", f"Test Case {i + 1}"),
                        steps=item.get("steps", []),
                        expected_result=item.get("expected_result", ""),
                        priority=item.get("priority", "Medium"),
                        linked_story=story_key,
                    )
                    for i, item in enumerate(data[:count])
                ]
            except Exception as exc:
                logger.warning("Test generation LLM failed: %s", exc)

        return self._fallback_tests(requirement, count, story_key)

    def _fallback_tests(self, requirement: str, count: int, story_key: str | None) -> list[GeneratedTestCase]:
        templates = [
            ("Happy path validation", ["Execute primary flow", "Verify expected output"], "System behaves as specified"),
            ("Negative input handling", ["Provide invalid input", "Submit request"], "Appropriate error is shown"),
            ("Boundary value check", ["Test min/max limits", "Observe behavior"], "Limits are enforced correctly"),
            ("Permission check", ["Access with unauthorized role", "Attempt action"], "Access is denied"),
            ("Regression check", ["Run related existing tests", "Compare results"], "No regressions detected"),
        ]
        cases = []
        for i in range(min(count, len(templates))):
            title, steps, expected = templates[i]
            cases.append(
                GeneratedTestCase(
                    title=f"{title} - {requirement[:40]}",
                    steps=steps,
                    expected_result=expected,
                    priority="High" if i == 0 else "Medium",
                    linked_story=story_key,
                )
            )
        return cases
