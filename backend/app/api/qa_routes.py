from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.models.schemas import (
    GapAnalysisRequest,
    GapAnalysisResponse,
    GenerateTestsRequest,
    GenerateTestsResponse,
    ReleaseReadinessRequest,
    ReleaseReadinessResponse,
    TraceabilityRequest,
    TraceabilityResponse,
)
from app.qa.gap_analysis import GapAnalysisService
from app.qa.release_readiness import ReleaseReadinessService
from app.qa.test_generator import TestGeneratorService
from app.qa.traceability import TraceabilityService
from app.security.permissions import get_permission_group, get_user_id

router = APIRouter(prefix="/qa", tags=["qa"])


@router.post("/traceability", response_model=TraceabilityResponse)
def traceability(
    traceability_request: Annotated[TraceabilityRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    user_id: str | None = Depends(get_user_id),
) -> TraceabilityResponse:
    traceability_request.permission_group = traceability_request.permission_group or permission_group
    traceability_request.user_id = traceability_request.user_id or user_id
    return TraceabilityService().map_traceability(traceability_request)


@router.post("/gap-analysis", response_model=GapAnalysisResponse)
def gap_analysis(
    gap_request: Annotated[GapAnalysisRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    user_id: str | None = Depends(get_user_id),
) -> GapAnalysisResponse:
    gap_request.permission_group = gap_request.permission_group or permission_group
    gap_request.user_id = gap_request.user_id or user_id
    return GapAnalysisService().analyze(gap_request)


@router.post("/generate-tests", response_model=GenerateTestsResponse)
def generate_tests(
    generate_request: Annotated[GenerateTestsRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    user_id: str | None = Depends(get_user_id),
) -> GenerateTestsResponse:
    generate_request.permission_group = generate_request.permission_group or permission_group
    generate_request.user_id = generate_request.user_id or user_id
    return TestGeneratorService().generate(generate_request)


@router.post("/release-readiness", response_model=ReleaseReadinessResponse)
def release_readiness(
    readiness_request: Annotated[ReleaseReadinessRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    user_id: str | None = Depends(get_user_id),
) -> ReleaseReadinessResponse:
    readiness_request.permission_group = readiness_request.permission_group or permission_group
    readiness_request.user_id = readiness_request.user_id or user_id
    return ReleaseReadinessService().summarize(readiness_request)
