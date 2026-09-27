"""Owner-facing Phase 5 operations on decisions, contexts and artifacts."""

from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select

from app.application.activity import record_activity
from app.application.decisions import DecisionService
from app.domain.common import (
    ActorType,
    ConflictError,
    NotFoundError,
    StorageError,
    ValidationError,
    new_id,
    utc_now,
)
from app.infrastructure.models import (
    ActivityRow,
    ArtifactRow,
    ArtifactVersionRow,
    ContextRow,
    DecisionRow,
    GoalRow,
    NoteRow,
    ProjectRow,
    TaskRow,
)


def _now() -> str:
    return utc_now().isoformat().replace("+00:00", "Z")


def _row(session, model, entity_id):
    result = session.get(model, str(entity_id))
    if result is None:
        raise NotFoundError(f"{model.__tablename__} was not found.")
    return result


def _project(session, project_id):
    return _row(session, ProjectRow, project_id)


def _relation(session, project_id, model, entity_id):
    if entity_id is None:
        return
    related = _row(session, model, entity_id)
    if related.project_id != str(project_id):
        raise ValidationError("Relation must belong to the same project.")


def _name(name: str) -> str:
    if not name or name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
        raise ValidationError("Unsafe artifact filename.")
    return name


class Phase5Service:
    def __init__(self, factory, paths):
        self.factory = factory
        self.paths = paths
        self.decisions_service = DecisionService(factory)

    @staticmethod
    def _activity(session, row, operation, kind, request_id=None, before=None, after=None):
        def serializable(values):
            if values is None:
                return None
            return {
                key: str(value) if isinstance(value, UUID) else value
                for key, value in values.items()
            }

        record_activity(
            session,
            actor_type=ActorType.OWNER,
            operation=operation,
            project_id=row.project_id,
            target_type=kind,
            target_id=row.id,
            before=serializable(before),
            after=serializable(after),
            request_id=request_id,
        )

    def decisions(self, project_id, status=None):
        return self.decisions_service.decisions(project_id, status)
        with self.factory() as session:
            _project(session, project_id)
            query = select(DecisionRow).where(DecisionRow.project_id == str(project_id))
            if status:
                query = query.where(DecisionRow.status == status)
            return list(
                session.scalars(query.order_by(DecisionRow.updated_at.desc(), DecisionRow.id))
            )

    def decision(self, decision_id):
        return self.decisions_service.decision(decision_id)
        with self.factory() as session:
            return _row(session, DecisionRow, decision_id)

    def edit_decision(self, decision_id, changes, request_id=None):
        return self.decisions_service.edit_draft(decision_id, changes, request_id)
        with self.factory.begin() as session:
            row = _row(session, DecisionRow, decision_id)
            if row.status != "DRAFT":
                raise ConflictError("Only a draft decision can be edited.")
            if not changes:
                raise ValidationError("At least one field is required.")
            if "title" in changes and not changes["title"]:
                raise ValidationError("Decision title cannot be empty.")
            if "decision" in changes and not changes["decision"]:
                raise ValidationError("Decision content cannot be empty.")
            if "goal_id" in changes:
                _relation(session, row.project_id, GoalRow, changes["goal_id"])
            before = {key: getattr(row, key) for key in changes}
            for key, value in changes.items():
                setattr(row, key, str(value) if key == "goal_id" and value is not None else value)
            row.updated_at = _now()
            self._activity(
                session, row, "DECISION_DRAFT_UPDATE", "DECISION", request_id, before, changes
            )
            return row

    def activate_decision(self, decision_id, request_id=None):
        return self.decisions_service.activate(decision_id, request_id)
        with self.factory.begin() as session:
            row = _row(session, DecisionRow, decision_id)
            if row.status != "DRAFT":
                raise ConflictError("Only a draft decision can be activated.")
            if row.supersedes_decision_id:
                previous = _row(session, DecisionRow, row.supersedes_decision_id)
                if previous.project_id != row.project_id:
                    raise ValidationError("Superseded decision must belong to the same project.")
                if previous.status != "ACTIVE":
                    raise ConflictError("Superseded decision must be active.")
                previous.status = "SUPERSEDED"
                previous.updated_at = _now()
                self._activity(session, previous, "DECISION_SUPERSEDE", "DECISION", request_id)
            row.status = "ACTIVE"
            row.decided_at = _now()
            row.updated_at = row.decided_at
            self._activity(session, row, "DECISION_ACTIVATE", "DECISION", request_id)
            return row

    def contexts(self, project_id, context_type=None, goal_id=None, task_id=None, query=None):
        with self.factory() as session:
            _project(session, project_id)
            statement = select(ContextRow).where(
                ContextRow.project_id == str(project_id), ContextRow.archived_at.is_(None)
            )
            if context_type:
                statement = statement.where(ContextRow.type == context_type)
            if goal_id:
                statement = statement.where(ContextRow.goal_id == str(goal_id))
            if task_id:
                statement = statement.where(ContextRow.task_id == str(task_id))
            if query:
                escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                statement = statement.where(
                    (ContextRow.title.like(f"%{escaped}%", escape="\\"))
                    | (ContextRow.content.like(f"%{escaped}%", escape="\\"))
                )
            return list(
                session.scalars(statement.order_by(ContextRow.updated_at.desc(), ContextRow.id))
            )

    def notes(self, project_id, status=None):
        with self.factory() as session:
            _project(session, project_id)
            statement = select(NoteRow).where(NoteRow.project_id == str(project_id))
            if status:
                statement = statement.where(NoteRow.status == status)
            return list(session.scalars(statement.order_by(NoteRow.updated_at.desc(), NoteRow.id)))

    def note(self, note_id):
        with self.factory() as session:
            return _row(session, NoteRow, note_id)

    def edit_note(self, note_id, changes, request_id=None):
        with self.factory.begin() as session:
            row = _row(session, NoteRow, note_id)
            if not changes:
                raise ValidationError("At least one field is required.")
            if "content" in changes and not changes["content"]:
                raise ValidationError("Note content cannot be empty.")
            if "status" in changes and changes["status"] not in {"INBOX", "ORGANIZED", "ARCHIVED"}:
                raise ValidationError("Invalid note status.")
            before = {key: getattr(row, key) for key in changes}
            for key, value in changes.items():
                setattr(row, key, value)
            row.updated_at = _now()
            row.archived_at = row.updated_at if row.status == "ARCHIVED" else None
            self._activity(session, row, "NOTE_UPDATE", "NOTE", request_id, before, changes)
            return row

    def context(self, context_id):
        with self.factory() as session:
            return _row(session, ContextRow, context_id)

    def edit_context(self, context_id, changes, request_id=None):
        with self.factory.begin() as session:
            row = _row(session, ContextRow, context_id)
            if row.archived_at:
                raise ConflictError("Archived context cannot be edited.")
            if not changes:
                raise ValidationError("At least one field is required.")
            for key in ("goal_id", "task_id"):
                if key in changes:
                    _relation(
                        session,
                        row.project_id,
                        GoalRow if key == "goal_id" else TaskRow,
                        changes[key],
                    )
            for key in ("title", "content", "type"):
                if key in changes and not changes[key]:
                    raise ValidationError(f"Context {key} cannot be empty.")
            before = {key: getattr(row, key) for key in changes}
            for key, value in changes.items():
                setattr(row, key, str(value) if key in {"goal_id", "task_id"} and value else value)
            row.updated_at = _now()
            self._activity(session, row, "CONTEXT_UPDATE", "CONTEXT", request_id, before, changes)
            return row

    def artifacts(self, project_id):
        with self.factory() as session:
            _project(session, project_id)
            return list(
                session.scalars(
                    select(ArtifactRow)
                    .where(
                        ArtifactRow.project_id == str(project_id), ArtifactRow.archived_at.is_(None)
                    )
                    .order_by(ArtifactRow.updated_at.desc(), ArtifactRow.id)
                )
            )

    def artifact(self, artifact_id):
        with self.factory() as session:
            return _row(session, ArtifactRow, artifact_id)

    def versions(self, artifact_id):
        with self.factory() as session:
            _row(session, ArtifactRow, artifact_id)
            return list(
                session.scalars(
                    select(ArtifactVersionRow)
                    .where(ArtifactVersionRow.artifact_id == str(artifact_id))
                    .order_by(ArtifactVersionRow.version.desc())
                )
            )

    def add_version(self, artifact_id, name, data, mime_type, request_id=None):
        name = _name(name)
        with self.factory() as session:
            artifact = _row(session, ArtifactRow, artifact_id)
            if artifact.archived_at:
                raise ConflictError("Archived artifact cannot receive a version.")
            latest = session.scalar(
                select(func.max(ArtifactVersionRow.version)).where(
                    ArtifactVersionRow.artifact_id == artifact.id
                )
            )
            version = (latest or 0) + 1
            destination = (
                self.paths.artifacts / artifact.project_id / artifact.id / str(version) / name
            )
            if destination.parent.exists():
                raise ConflictError("Artifact version storage already exists.")
            destination.parent.mkdir(parents=True, exist_ok=False)
            try:
                with destination.open("xb") as file:
                    file.write(data)
                row = ArtifactVersionRow(
                    id=str(new_id()),
                    artifact_id=artifact.id,
                    version=version,
                    file_name=name,
                    mime_type=mime_type,
                    storage_path=destination.relative_to(self.paths.artifacts).as_posix(),
                    size_bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    created_by="OWNER",
                    created_at=_now(),
                )
                session.add(row)
                artifact.current_version = version
                artifact.updated_at = _now()
                session.flush()
                self._activity(session, artifact, "ARTIFACT_VERSION_ADD", "ARTIFACT", request_id)
                session.commit()
                return row
            except Exception:
                session.rollback()
                destination.unlink(missing_ok=True)
                destination.parent.rmdir()
                raise

    def download(self, artifact_id, version=None):
        with self.factory() as session:
            artifact = _row(session, ArtifactRow, artifact_id)
            number = artifact.current_version if version is None else version
            row = session.scalar(
                select(ArtifactVersionRow).where(
                    ArtifactVersionRow.artifact_id == artifact.id,
                    ArtifactVersionRow.version == number,
                )
            )
            if row is None:
                raise NotFoundError("Artifact version was not found.")
            relative = Path(row.storage_path)
            root = self.paths.artifacts.resolve()
            if relative.is_absolute() or ".." in relative.parts:
                raise StorageError("Unsafe artifact storage path.")
            destination = (root / relative).resolve()
            if not destination.is_relative_to(root) or not destination.is_file():
                raise StorageError("Artifact file is unavailable.")
            data = destination.read_bytes()
            if len(data) != row.size_bytes or hashlib.sha256(data).hexdigest() != row.sha256:
                raise StorageError("Artifact file failed integrity verification.")
            return data, row.file_name, row.mime_type

    def activities(self, project_id, actor_type=None, operation=None, limit=50, offset=0):
        with self.factory() as session:
            _project(session, project_id)
            statement = select(ActivityRow).where(ActivityRow.project_id == str(project_id))
            if actor_type:
                statement = statement.where(ActivityRow.actor_type == actor_type)
            if operation:
                statement = statement.where(ActivityRow.operation == operation)
            return list(
                session.scalars(
                    statement.order_by(ActivityRow.created_at.desc(), ActivityRow.id.desc())
                    .limit(limit)
                    .offset(offset)
                )
            )

    def activity(self, activity_id):
        with self.factory() as session:
            return _row(session, ActivityRow, activity_id)
