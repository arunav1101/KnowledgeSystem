"""Requirement and story traceability mapping."""

from __future__ import annotations

import uuid
from typing import Optional

from app.logging.audit_logger import AuditLogger
from app.models.schemas import (
    SearchFilters,
    TraceabilityLink,
    TraceabilityRequest,
    TraceabilityResponse,
)
from app.retrieval.hybrid_search import HybridSearch


class TraceabilityService:
    def __init__(self, hybrid_search: HybridSearch | None = None, audit_logger: AuditLogger | None = None):
        self.hybrid_search = hybrid_search or HybridSearch()
        self.audit_logger = audit_logger or AuditLogger()

    def map_traceability(self, request: TraceabilityRequest) -> TraceabilityResponse:
        query_id = str(uuid.uuid4())
        query = request.query or request.requirement_id or request.story_key or ""
        filters = SearchFilters(project=None)

        results = self.hybrid_search.search(
            query=query,
            top_k=20,
            filters=filters,
            permission_group=request.permission_group,
        )

        requirement: TraceabilityLink | None = None
        stories: list[TraceabilityLink] = []
        test_cases: list[TraceabilityLink] = []
        gaps: list[str] = []

        for r in results:
            meta = r.get("metadata", {})
            source_type = meta.get("source_type", "")
            key = meta.get("issue_key") or meta.get("document_id", "")
            link = TraceabilityLink(
                source_type=source_type,
                key=key,
                title=meta.get("title") or meta.get("source_name", ""),
                url=meta.get("url"),
                relationship="related",
            )

            if source_type in {"pdf", "word", "confluence"} and requirement is None:
                link.relationship = "requirement"
                requirement = link
            elif source_type == "jira_story":
                link.relationship = "implements"
                stories.append(link)
            elif source_type == "jira_test":
                link.relationship = "validates"
                test_cases.append(link)

        if request.story_key and not any(s.key == request.story_key for s in stories):
            story_results = self.hybrid_search.search(
                query=request.story_key,
                top_k=5,
                permission_group=request.permission_group,
            )
            for r in story_results:
                meta = r.get("metadata", {})
                if meta.get("issue_key") == request.story_key:
                    stories.append(
                        TraceabilityLink(
                            source_type="jira_story",
                            key=request.story_key,
                            title=meta.get("title", request.story_key),
                            url=meta.get("url"),
                            relationship="implements",
                        )
                    )
                    break

        for story in stories:
            linked_tests = [
                t.key
                for t in test_cases
                if story.key in next(
                    (r.get("content", "") for r in results if r.get("metadata", {}).get("issue_key") == t.key),
                    "",
                )
            ]
            if not linked_tests:
                gaps.append(f"Story {story.key} has no linked test cases")

        if requirement and not stories:
            gaps.append(f"Requirement '{requirement.title}' has no mapped stories")
        if stories and not test_cases:
            gaps.append("Stories found but no test cases mapped")

        self.audit_logger.log_query(
            query_id=query_id,
            endpoint="/qa/traceability",
            query=query,
            retrieved_chunk_ids=[r.get("chunk_id", "") for r in results],
            response_summary=f"stories={len(stories)}, tests={len(test_cases)}, gaps={len(gaps)}",
            user_id=request.user_id,
        )

        return TraceabilityResponse(
            requirement=requirement,
            stories=stories,
            test_cases=test_cases,
            gaps=gaps,
            query_id=query_id,
        )
