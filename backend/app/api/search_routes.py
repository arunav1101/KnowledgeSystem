from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.models.schemas import SearchRequest, SearchResponse
from app.retrieval.rag_service import RAGService
from app.security.permissions import get_permission_group, get_user_id

router = APIRouter(prefix="/search", tags=["search"])


def get_rag_service() -> RAGService:
    return RAGService()


@router.post("", response_model=SearchResponse)
def search(
    search_request: Annotated[SearchRequest, Body()],
    permission_group: str = Depends(get_permission_group),
    user_id: str | None = Depends(get_user_id),
    rag_service: RAGService = Depends(get_rag_service),
) -> SearchResponse:
    group = search_request.permission_group or permission_group
    return rag_service.search(
        query=search_request.query,
        filters=search_request.filters,
        top_k=search_request.top_k,
        permission_group=group,
        user_id=search_request.user_id or user_id,
    )
