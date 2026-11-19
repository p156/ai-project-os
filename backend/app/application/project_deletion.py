"""Permanently remove one project and the files owned by that project."""

from __future__ import annotations

import logging
import shutil
import stat
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from app.domain.common import ConflictError, NotFoundError, ValidationError
from app.infrastructure import models as m
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.restore_gate import durable_json, project_files_lock
from app.infrastructure.write_conflicts import sqlite_conflicts
from app.paths import AppPaths

_logger = logging.getLogger(__name__)
_DEPENDENTS = (
    m.WorkSessionEntityChangeRow,
    m.TodayTaskSelectionRow,
    m.ApprovalRequestRow,
    m.ArtifactRow,
    m.ContextRow,
    m.WorkSessionRow,
    m.TaskRow,
    m.DecisionRow,
    m.GoalRow,
    m.NoteRow,
    m.ActivityRow,
)
_COUNTS = {
    "goals": m.GoalRow,
    "tasks": m.TaskRow,
    "contexts": m.ContextRow,
    "artifacts": m.ArtifactRow,
    "notes": m.NoteRow,
    "decisions": m.DecisionRow,
    "approvals": m.ApprovalRequestRow,
    "work_sessions": m.WorkSessionRow,
}


def deletion_summary(db: Session, project_id: UUID) -> dict:
    project = db.get(m.ProjectRow, str(project_id))
    if project is None:
        raise NotFoundError("Project was not found.")
    counts = {
        key: db.scalar(
            select(func.count()).select_from(model).where(model.project_id == project.id)
        )
        for key, model in _COUNTS.items()
    }
    return {
        "name": project.name,
        **counts,
        "markdown_source": db.get(m.MarkdownSourceRow, project.id) is not None,
    }


def _file_directory(paths: AppPaths, project_id: UUID) -> Path:
    directory = paths.artifacts / str(project_id)
    # Only the canonical managed project folder can be removed. Reject renamed
    # parents and Windows junctions, even when their targets are inside the root.
    for candidate in (paths.artifacts, directory):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ) or candidate.resolve() != candidate:
            raise ConflictError("Project file folder could not be verified.")
    return directory


def _remove_project_rows(db: Session, project_id: str) -> None:
    artifacts = select(m.ArtifactRow.id).where(m.ArtifactRow.project_id == project_id)
    sessions = select(m.WorkSessionRow.id).where(m.WorkSessionRow.project_id == project_id)
    db.execute(delete(m.ArtifactVersionRow).where(m.ArtifactVersionRow.artifact_id.in_(artifacts)))
    db.execute(
        delete(m.WorkSessionContextItemRow).where(
            m.WorkSessionContextItemRow.work_session_id.in_(sessions)
        )
    )
    db.execute(
        update(m.DecisionRow).where(m.DecisionRow.project_id == project_id)
        .values(supersedes_decision_id=None)
    )
    db.execute(
        update(m.GoalRow).where(m.GoalRow.project_id == project_id).values(parent_goal_id=None)
    )
    for model in _DEPENDENTS:
        db.execute(delete(model).where(model.project_id == project_id))
    db.execute(text("DELETE FROM search_index WHERE project_id = :id"), {"id": project_id})
    db.execute(delete(m.ProjectRow).where(m.ProjectRow.id == project_id))


def _purge_files(paths: AppPaths, project_id: UUID, marker: Path) -> bool:
    try:
        directory = _file_directory(paths, project_id)
        if directory.exists():
            shutil.rmtree(directory)
        marker.unlink(missing_ok=True)
    except (OSError, ConflictError):
        _logger.warning("Managed project file cleanup remains pending.")
        return False
    return True


def delete_project(factory, paths: AppPaths, project_id: UUID, name: str) -> bool:
    marker = paths.runtime / "project-deletions" / f"{project_id}.json"
    with project_files_lock(paths.root), sqlite_conflicts():
        with factory.begin() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            project = db.get(m.ProjectRow, str(project_id))
            if project is None:
                raise NotFoundError("Project was not found.")
            if project.name != name:
                raise ValidationError("Project name confirmation does not match.")
            _file_directory(paths, project_id)
            durable_json(marker, {"project_id": str(project_id)})
            _remove_project_rows(db, str(project_id))
        return _purge_files(paths, project_id, marker)


def resume_project_deletions(paths: AppPaths) -> None:
    marker_dir = paths.runtime / "project-deletions"
    if not marker_dir.is_dir():
        return
    factory = make_session_factory(create_sqlite_engine(paths.database))
    try:
        with project_files_lock(paths.root), factory() as db:
            for marker in marker_dir.glob("*.json"):
                try:
                    project_id = UUID(marker.stem)
                except ValueError:
                    continue
                if marker.name != f"{project_id}.json":
                    continue
                if db.get(m.ProjectRow, str(project_id)) is None:
                    _purge_files(paths, project_id, marker)
                else:
                    marker.unlink(missing_ok=True)
    except (OSError, ConflictError):
        _logger.warning("Managed project file cleanup could not be resumed.")
