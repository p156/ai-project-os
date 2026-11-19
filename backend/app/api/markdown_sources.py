from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_search_session
from app.application.markdown_sources import (
    open_source_folder,
    owner_source,
    register_source,
    reload_source,
    unregister_source,
)

router = APIRouter(prefix="/projects/{project_id}/markdown-source", tags=["markdown-source"])
Database = Annotated[Session, Depends(get_search_session)]


class RegisterMarkdownSource(BaseModel):
    root_path: str = Field(min_length=1, max_length=1024)


@router.get("")
def get_source(project_id: UUID, db: Database):
    return owner_source(db, str(project_id))


@router.post("", status_code=201)
def create_source(project_id: UUID, payload: RegisterMarkdownSource, db: Database):
    return register_source(db, str(project_id), payload.root_path)


@router.post("/reload")
def refresh_source(project_id: UUID, db: Database):
    return reload_source(db, str(project_id))


@router.delete("", status_code=204)
def delete_source(project_id: UUID, db: Database):
    unregister_source(db, str(project_id))
    return Response(status_code=204)


@router.post("/open-folder", status_code=204)
def open_folder(project_id: UUID, db: Database):
    open_source_folder(db, str(project_id))
    return Response(status_code=204)
