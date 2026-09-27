from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from app.application.decisions import DecisionService
from app.domain.common import (
    ActorType,
    ConflictError,
    NotFoundError,
    ValidationError,
    new_id,
    utc_now,
)
from app.domain.status import DecisionStatus, NoteStatus
from app.infrastructure.models import (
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


def _project(session, project_id) -> None:
    if session.get(ProjectRow, str(project_id)) is None:
        raise NotFoundError("Project was not found.")


def _relation(session, project_id, goal_id, task_id) -> None:
    for model, value in ((GoalRow, goal_id), (TaskRow, task_id)):
        if value is None:
            continue
        row = session.get(model, str(value))
        if row is None:
            raise NotFoundError("Related entity was not found.")
        if row.project_id != str(project_id):
            raise ValidationError("Relation must belong to the same project.")


class Phase3Service:
    def __init__(self, factory, paths):
        self.factory = factory
        self.paths = paths
        self.decisions_service = DecisionService(factory)

    def _write(
        self, session, project_id, operation, target_type, target_id, actor_type=ActorType.OWNER
    ):
        from app.application.activity import record_activity

        record_activity(
            session,
            actor_type=actor_type,
            operation=operation,
            project_id=str(project_id),
            target_type=target_type,
            target_id=str(target_id),
            before=None,
            after=None,
            request_id=None,
        )

    def decision(
        self,
        project_id,
        title,
        decision,
        supersedes=None,
        goal_id=None,
        reason=None,
        actor_type=ActorType.OWNER,
    ):
        return self.decisions_service.create_draft(
            project_id, title, decision, supersedes, goal_id, reason, actor_type
        )
        with self.factory.begin() as session:
            _project(session, project_id)
            _relation(session, project_id, goal_id, None)
            if supersedes:
                old = session.get(DecisionRow, str(supersedes))
                if old is None or old.project_id != str(project_id):
                    raise ValidationError("Superseded decision must belong to the same project.")
                if old.status != DecisionStatus.ACTIVE:
                    raise ConflictError("Only an active decision can be superseded.")
            row = DecisionRow(
                id=str(new_id()),
                project_id=str(project_id),
                goal_id=str(goal_id) if goal_id else None,
                title=title,
                decision=decision,
                reason=reason,
                status=DecisionStatus.DRAFT.value,
                supersedes_decision_id=str(supersedes) if supersedes else None,
                created_by="OWNER",
                decided_at=None,
                created_at=_now(),
                updated_at=_now(),
            )
            session.add(row)
            session.flush()
            self._write(
                session, project_id, "DECISION_DRAFT_CREATE", "DECISION", row.id, actor_type
            )
            return row

    def context(
        self, project_id, type, title, content, source, goal_id, task_id, actor_type=ActorType.OWNER
    ):
        with self.factory.begin() as session:
            _project(session, project_id)
            _relation(session, project_id, goal_id, task_id)
            timestamp = _now()
            row = ContextRow(
                id=str(new_id()),
                project_id=str(project_id),
                type=type,
                title=title,
                content=content,
                source=source,
                goal_id=str(goal_id) if goal_id else None,
                task_id=str(task_id) if task_id else None,
                created_by="OWNER",
                created_at=timestamp,
                updated_at=timestamp,
                archived_at=None,
            )
            session.add(row)
            session.flush()
            row.updated_at = row.created_at
            self._write(session, project_id, "CONTEXT_CREATE", "CONTEXT", row.id, actor_type)
            return row

    def note(self, project_id, title, content, actor_type=ActorType.OWNER):
        with self.factory.begin() as session:
            _project(session, project_id)
            row = NoteRow(
                id=str(new_id()),
                project_id=str(project_id),
                title=title,
                content=content,
                status=NoteStatus.INBOX.value,
                created_by="OWNER",
                created_at=_now(),
                updated_at=_now(),
                archived_at=None,
            )
            session.add(row)
            session.flush()
            self._write(session, project_id, "NOTE_INBOX_CREATE", "NOTE", row.id, actor_type)
            return row

    def artifact(
        self, project_id, name, data, mime_type, description=None, actor_type=ActorType.OWNER
    ):
        if (
            not name
            or Path(name).name != name
            or name in {".", ".."}
            or "\\" in name
            or "/" in name
        ):
            raise ValidationError("Unsafe artifact filename.")

        with self.factory.begin() as session:
            _project(session, project_id)
            artifact_id = new_id()
            version = 1
            final = self.paths.artifacts / str(project_id) / str(artifact_id) / str(version)
            final.parent.mkdir(parents=True, exist_ok=False)
            temp = self.paths.temp / f"{artifact_id}.upload"
            try:
                temp.write_bytes(data)
                digest = hashlib.sha256(data).hexdigest()
                final_path = final / name
                final.mkdir()
                shutil.move(str(temp), str(final_path))
                artifact = ArtifactRow(
                    id=str(artifact_id),
                    project_id=str(project_id),
                    goal_id=None,
                    task_id=None,
                    name=name,
                    description=description,
                    artifact_type="FILE",
                    current_version=version,
                    search_enabled=1,
                    created_by=actor_type.value,
                    created_at=_now(),
                    updated_at=_now(),
                    archived_at=None,
                )
                artifact_version = ArtifactVersionRow(
                    id=str(new_id()),
                    artifact_id=str(artifact_id),
                    version=version,
                    file_name=name,
                    mime_type=mime_type,
                    storage_path=final_path.relative_to(self.paths.artifacts).as_posix(),
                    size_bytes=len(data),
                    sha256=digest,
                    created_by=actor_type.value,
                    created_at=_now(),
                )
                session.add_all([artifact, artifact_version])
                session.flush()
                self._write(
                    session, project_id, "ARTIFACT_UPLOAD", "ARTIFACT", artifact_id, actor_type
                )
                return artifact, artifact_version
            except Exception:
                temp.unlink(missing_ok=True)
                raise
