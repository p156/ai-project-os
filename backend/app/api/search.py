from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_search_session
from app.application.search import build_context_package, search

router = APIRouter(tags=["search"])


class ContextPackageRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    goal_id: UUID | None = None
    max_context_items: int = Field(default=30, ge=1, le=200)
    max_characters: int = Field(default=20000, ge=1, le=200000)


@router.get("/search")
def global_search(
    session: Annotated[Session, Depends(get_search_session)],
    q: str = Query(default="", max_length=500),
    project_id: UUID | None = None,
    types: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    allowed = set(types.split(",")) if types else None
    rows, total = search(
        session, q, str(project_id) if project_id else None, allowed, limit, offset
    )
    return {
        "items": [row.__dict__ for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/projects/{project_id}/context-package")
def context_package(
    project_id: UUID,
    payload: ContextPackageRequest,
    session: Annotated[Session, Depends(get_search_session)],
):
    return build_context_package(
        session,
        str(project_id),
        payload.query,
        str(payload.goal_id) if payload.goal_id else None,
        payload.max_context_items,
        payload.max_characters,
    )
