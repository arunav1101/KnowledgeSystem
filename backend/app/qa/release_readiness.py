"""Release readiness summary generation."""

from __future__ import annotations

import uuid

from app.logging.audit_logger import AuditLogger
from app.models.schemas import ReleaseReadinessRequest, ReleaseReadinessResponse, SearchFilters
from app.retrieval.rag_service import RAGService
from app.retrieval.vector_store import VectorStore


class ReleaseReadinessService:
    def __init__(
        self,
        vector_store: VectorStore | None = None,
        rag_service: RAGService | None = None,
        audit_logger: AuditLogger | None = None,
    ):
        self.vector_store = vector_store or VectorStore()
        self.rag_service = rag_service or RAGService()
        self.audit_logger = audit_logger or AuditLogger()

    def summarize(self, request: ReleaseReadinessRequest) -> ReleaseReadinessResponse:
        query_id = str(uuid.uuid4())
        filters = SearchFilters(release=request.release, project=request.project)

        results = self.vector_store.scroll_by_metadata(filters, permission_group=request.permission_group)
        bugs = [r for r in results if r.get("metadata", {}).get("source_type") == "jira_bug"]
        stories = [r for r in results if r.get("metadata", {}).get("source_type") == "jira_story"]
        tests = [r for r in results if r.get("metadata", {}).get("source_type") == "jira_test"]

        open_bugs = len(bugs)
        critical_bugs = sum(
            1 for b in bugs if "critical" in (b.get("content", "").lower()) or "blocker" in (b.get("content", "").lower())
        )

        stories_with_tests = 0
        for story in stories:
            story_key = story.get("metadata", {}).get("issue_key", "")
            if any(story_key in t.get("content", "") for t in tests):
                stories_with_tests += 1
        stories_without_tests = len(stories) - stories_with_tests

        blockers = []
        if critical_bugs:
            blockers.append(f"{critical_bugs} critical/blocker bugs open")
        if stories_without_tests:
            blockers.append(f"{stories_without_tests} stories lack test coverage")

        readiness_score = self._compute_score(open_bugs, critical_bugs, stories_without_tests, len(stories))

        rag_query = f"Release readiness for {request.release}: bugs, test coverage, risks"
        rag_result = self.rag_service.search(
            query=rag_query,
            filters=filters,
            top_k=5,
            permission_group=request.permission_group,
            user_id=request.user_id,
        )

        recommendations = [
            "Resolve critical bugs before release",
            "Close test coverage gaps for untested stories",
            "Run full regression suite",
        ]
        if stories_without_tests == 0 and critical_bugs == 0:
            recommendations = ["Proceed with release after final sign-off"]

        summary = (
            f"Release {request.release} readiness score: {readiness_score:.0f}%. "
            f"{len(stories)} stories, {len(tests)} tests, {open_bugs} open bugs. "
            f"{rag_result.answer[:300]}"
        )

        self.audit_logger.log_query(
            query_id=query_id,
            endpoint="/qa/release-readiness",
            query=rag_query,
            filters=filters.model_dump(),
            retrieved_chunk_ids=[r.get("chunk_id", "") for r in results[:30]],
            response_summary=summary[:500],
            user_id=request.user_id,
        )

        return ReleaseReadinessResponse(
            release=request.release,
            readiness_score=readiness_score,
            summary=summary,
            open_bugs=open_bugs,
            critical_bugs=critical_bugs,
            stories_without_tests=stories_without_tests,
            test_pass_rate=None,
            blockers=blockers,
            recommendations=recommendations,
            query_id=query_id,
        )

    def _compute_score(self, open_bugs: int, critical: int, untested: int, total_stories: int) -> float:
        score = 100.0
        score -= min(open_bugs * 3, 30)
        score -= min(critical * 10, 40)
        if total_stories:
            coverage_ratio = 1 - (untested / total_stories)
            score = score * 0.5 + coverage_ratio * 50
        return max(0.0, min(100.0, score))
