from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ChunkMetadata(BaseModel):
    source_type: Literal["pdf", "word", "confluence", "jira_story", "jira_bug", "jira_test"]
    source_name: str
    document_id: str
    page_id: Optional[str] = None
    issue_key: Optional[str] = None
    test_case_id: Optional[str] = None
    title: Optional[str] = None
    section_heading: Optional[str] = None
    project: Optional[str] = None
    component: Optional[str] = None
    release: Optional[str] = None
    sprint: Optional[str] = None
    labels: list[str] = Field(default_factory=list)
    owner: Optional[str] = None
    created_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None
    url: Optional[str] = None
    permission_group: str = "qa-team"


class DocumentChunk(BaseModel):
    chunk_id: str
    content: str
    metadata: ChunkMetadata


class SearchFilters(BaseModel):
    project: Optional[str] = None
    component: Optional[str] = None
    release: Optional[str] = None
    sprint: Optional[str] = None
    source_type: Optional[str] = None
    labels: Optional[list[str]] = None


class SearchRequest(BaseModel):
    query: str
    filters: Optional[SearchFilters] = None
    top_k: int = 10
    permission_group: str = "qa-team"
    user_id: Optional[str] = None


class SourceCitation(BaseModel):
    chunk_id: str
    source_type: str
    source_name: str
    title: Optional[str] = None
    section_heading: Optional[str] = None
    page_id: Optional[str] = None
    issue_key: Optional[str] = None
    test_case_id: Optional[str] = None
    url: Optional[str] = None
    snippet: str
    score: float


class SearchResponse(BaseModel):
    answer: str
    citations: list[SourceCitation]
    query_id: str


class IngestResponse(BaseModel):
    status: str
    chunks_indexed: int
    sources_processed: int
    errors: list[str] = Field(default_factory=list)


class IngestFilesResponse(IngestResponse):
    files: list[str] = Field(default_factory=list)


class IngestConfluenceRequest(BaseModel):
    space_keys: Optional[list[str]] = None
    page_ids: Optional[list[str]] = None
    incremental: bool = True
    since: Optional[datetime] = None
    permission_group: str = "qa-team"


class IngestJiraRequest(BaseModel):
    project_keys: Optional[list[str]] = None
    jql: Optional[str] = None
    issue_types: list[str] = Field(default_factory=lambda: ["Story", "Bug", "Test"])
    incremental: bool = True
    since: Optional[datetime] = None
    permission_group: str = "qa-team"


class TraceabilityRequest(BaseModel):
    requirement_id: Optional[str] = None
    story_key: Optional[str] = None
    query: Optional[str] = None
    permission_group: str = "qa-team"
    user_id: Optional[str] = None


class TraceabilityLink(BaseModel):
    source_type: str
    key: str
    title: str
    url: Optional[str] = None
    relationship: str


class TraceabilityResponse(BaseModel):
    requirement: Optional[TraceabilityLink] = None
    stories: list[TraceabilityLink] = Field(default_factory=list)
    test_cases: list[TraceabilityLink] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    query_id: str


class GapAnalysisRequest(BaseModel):
    release: Optional[str] = None
    project: Optional[str] = None
    sprint: Optional[str] = None
    permission_group: str = "qa-team"
    user_id: Optional[str] = None


class GapAnalysisItem(BaseModel):
    story_key: str
    story_title: str
    test_coverage: Literal["covered", "partial", "missing"]
    linked_tests: list[str] = Field(default_factory=list)
    recommendation: str


class GapAnalysisResponse(BaseModel):
    release: Optional[str] = None
    total_stories: int
    covered: int
    partial: int
    missing: int
    items: list[GapAnalysisItem]
    query_id: str


class GenerateTestsRequest(BaseModel):
    requirement_text: Optional[str] = None
    story_key: Optional[str] = None
    count: int = 5
    permission_group: str = "qa-team"
    user_id: Optional[str] = None


class GeneratedTestCase(BaseModel):
    title: str
    steps: list[str]
    expected_result: str
    priority: str = "Medium"
    linked_story: Optional[str] = None


class GenerateTestsResponse(BaseModel):
    test_cases: list[GeneratedTestCase]
    source_citations: list[SourceCitation] = Field(default_factory=list)
    query_id: str


class ReleaseReadinessRequest(BaseModel):
    release: str
    project: Optional[str] = None
    permission_group: str = "qa-team"
    user_id: Optional[str] = None


class ReleaseReadinessResponse(BaseModel):
    release: str
    readiness_score: float
    summary: str
    open_bugs: int
    critical_bugs: int
    stories_without_tests: int
    test_pass_rate: Optional[float] = None
    blockers: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    query_id: str


class AuditLogEntry(BaseModel):
    query_id: str
    user_id: Optional[str] = None
    endpoint: str
    query: Optional[str] = None
    filters: Optional[dict[str, Any]] = None
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    response_summary: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
