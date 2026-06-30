from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, UploadFile

from app.ingestion.pipeline import IngestionPipeline
from app.models.schemas import IngestConfluenceRequest, IngestFilesResponse, IngestJiraRequest, IngestResponse
from app.security.permissions import get_permission_group

router = APIRouter(prefix="/ingest", tags=["ingestion"])


def get_pipeline() -> IngestionPipeline:
    return IngestionPipeline()


@router.post("/files", response_model=IngestFilesResponse)
async def ingest_files(
    files: list[UploadFile] = File(...),
    permission_group: str = Depends(get_permission_group),
    pipeline: IngestionPipeline = Depends(get_pipeline),
) -> IngestFilesResponse:
    saved: list[str] = []
    for upload in files:
        content = await upload.read()
        path = pipeline.save_upload(upload.filename or "upload.bin", content)
        saved.append(path)

    result = pipeline.ingest_files(saved, permission_group=permission_group)
    return IngestFilesResponse(
        status=result.status,
        chunks_indexed=result.chunks_indexed,
        sources_processed=result.sources_processed,
        errors=result.errors,
        files=[f.split("/")[-1] for f in saved],
    )


@router.post("/confluence", response_model=IngestResponse)
def ingest_confluence(
    confluence_request: Annotated[IngestConfluenceRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    pipeline: IngestionPipeline = Depends(get_pipeline),
) -> IngestResponse:
    group = confluence_request.permission_group or permission_group
    return pipeline.ingest_confluence(
        space_keys=confluence_request.space_keys,
        page_ids=confluence_request.page_ids,
        incremental=confluence_request.incremental,
        since=confluence_request.since,
        permission_group=group,
    )


@router.post("/jira", response_model=IngestResponse)
def ingest_jira(
    jira_request: Annotated[IngestJiraRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    pipeline: IngestionPipeline = Depends(get_pipeline),
) -> IngestResponse:
    group = jira_request.permission_group or permission_group
    return pipeline.ingest_jira(
        project_keys=jira_request.project_keys,
        jql=jira_request.jql,
        issue_types=jira_request.issue_types,
        incremental=jira_request.incremental,
        since=jira_request.since,
        permission_group=group,
    )
