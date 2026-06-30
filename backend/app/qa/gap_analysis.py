"""Test coverage gap analysis."""

from __future__ import annotations

import uuid
from collections import defaultdict

from app.logging.audit_logger import AuditLogger
from app.models.schemas import GapAnalysisItem, GapAnalysisRequest, GapAnalysisResponse, SearchFilters
from app.retrieval.vector_store import VectorStore


class GapAnalysisService:
    def __init__(self, vector_store: VectorStore | None = None, audit_logger: AuditLogger | None = None):
        self.vector_store = vector_store or VectorStore()
        self.audit_logger = audit_logger or AuditLogger()

    def analyze(self, request: GapAnalysisRequest) -> GapAnalysisResponse:
        query_id = str(uuid.uuid4())
        filters = SearchFilters(
            project=request.project,
            release=request.release,
            sprint=request.sprint,
            source_type=None,
        )

        all_results = self.vector_store.scroll_by_metadata(filters, permission_group=request.permission_group)
        stories = [r for r in all_results if r.get("metadata", {}).get("source_type") == "jira_story"]
        tests = [r for r in all_results if r.get("metadata", {}).get("source_type") == "jira_test"]

        test_index: dict[str, list[str]] = defaultdict(list)
        for t in tests:
            key = t.get("metadata", {}).get("issue_key", "")
            content = t.get("content", "")
            for story in stories:
                story_key = story.get("metadata", {}).get("issue_key", "")
                if story_key and story_key in content:
                    test_index[story_key].append(key)

        items: list[GapAnalysisItem] = []
        covered = partial = missing = 0

        for story in stories:
            meta = story.get("metadata", {})
            story_key = meta.get("issue_key", "")
            linked = test_index.get(story_key, [])
            if len(linked) >= 2:
                coverage = "covered"
                covered += 1
                recommendation = "Maintain existing test coverage"
            elif len(linked) == 1:
                coverage = "partial"
                partial += 1
                recommendation = "Add edge case and negative test scenarios"
            else:
                coverage = "missing"
                missing += 1
                recommendation = "Create test cases for acceptance criteria"

            items.append(
                GapAnalysisItem(
                    story_key=story_key,
                    story_title=meta.get("title", story_key),
                    test_coverage=coverage,
                    linked_tests=linked,
                    recommendation=recommendation,
                )
            )

        self.audit_logger.log_query(
            query_id=query_id,
            endpoint="/qa/gap-analysis",
            filters=filters.model_dump(),
            retrieved_chunk_ids=[r.get("chunk_id", "") for r in all_results[:50]],
            response_summary=f"covered={covered}, partial={partial}, missing={missing}",
            user_id=request.user_id,
        )

        return GapAnalysisResponse(
            release=request.release,
            total_stories=len(items),
            covered=covered,
            partial=partial,
            missing=missing,
            items=items,
            query_id=query_id,
        )
