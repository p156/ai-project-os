from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_search_session
from app.infrastructure.models import ActivityRow

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/status")
def status(
    session: Annotated[Session, Depends(get_search_session)],
    project_id: str | None = Query(default=None),
) -> dict:
    query = select(ActivityRow).where(ActivityRow.actor_type == "AI_AGENT")
    if project_id:
        query = query.where(ActivityRow.project_id == project_id)
    latest = session.scalars(query.order_by(ActivityRow.created_at.desc()).limit(1)).first()
    return {
        "enabled": True,
        "transport": "stdio",
        "last_ai_write": latest.created_at if latest else None,
    }
