from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.common import NotFoundError, ValidationError
from app.infrastructure.models import (
    ActivityRow,
    ArtifactRow,
    ContextRow,
    DecisionRow,
    GoalRow,
    NoteRow,
    ProjectRow,
    TaskRow,
    WorkSessionContextItemRow,
    WorkSessionEntityChangeRow,
    WorkSessionRow,
)


class WorkSessionRepository:
    def __init__(self, session: Session):
        self.session = session

    def project_exists(self, project_id: UUID) -> bool:
        return self.session.get(ProjectRow, str(project_id)) is not None

    def get(self, session_id: UUID) -> WorkSessionRow | None:
        return self.session.get(WorkSessionRow, str(session_id))

    def validate_references(self, project_id, references):
        models = {
            "PROJECT": ProjectRow,
            "GOAL": GoalRow,
            "TASK": TaskRow,
            "DECISION": DecisionRow,
            "CONTEXT": ContextRow,
            "NOTE": NoteRow,
            "ARTIFACT": ArtifactRow,
        }
        grouped = {}
        for kind, entity_id in references:
            model = models.get(kind.upper())
            if model is None:
                raise ValidationError("Unknown Handoff Entity Reference type.")
            grouped.setdefault(model, set()).add(entity_id)
        for model, ids in grouped.items():
            project = model.id if model is ProjectRow else model.project_id
            rows = self.session.execute(
                select(model.id, project.label("project_id")).where(model.id.in_(ids))
            ).all()
            if len(rows) != len(ids):
                raise ValidationError("Handoff Entity Reference was not found.")
            if any(row.project_id != str(project_id) for row in rows):
                raise ValidationError("Handoff Entity Reference must belong to the same project.")

    def list(self, project_id: UUID, limit: int = 50) -> list[WorkSessionRow]:
        return list(
            self.session.scalars(
                select(WorkSessionRow)
                .where(WorkSessionRow.project_id == str(project_id))
                .order_by(WorkSessionRow.updated_at.desc(), WorkSessionRow.id.desc())
                .limit(limit)
            )
        )

    def add_context_selection(
        self, session_id: UUID, context_id: UUID, selection_reason: str, freshness: str
    ) -> WorkSessionContextItemRow:
        work_session = self.get(session_id)
        if work_session is None:
            raise NotFoundError("Work Session was not found.")
        context = self.session.get(ContextRow, str(context_id))
        if context is None:
            raise NotFoundError("Context was not found.")
        if context.project_id != work_session.project_id:
            raise ValidationError("Context must belong to the same project as the Work Session.")
        row = WorkSessionContextItemRow(
            work_session_id=work_session.id,
            context_id=context.id,
            selection_reason=selection_reason,
            freshness=freshness,
            selected_at=work_session.updated_at,
        )
        self.session.add(row)
        return row

    def add_entity_change(
        self,
        session_id: UUID,
        project_id: UUID,
        entity_type: str,
        entity_id: UUID,
        operation: str,
        activity_id: UUID,
    ) -> WorkSessionEntityChangeRow:
        work_session = self.get(session_id)
        if work_session is None:
            raise NotFoundError("Work Session was not found.")
        if work_session.project_id != str(project_id):
            raise ValidationError("Entity change must belong to the same project.")
        activity = self.session.get(ActivityRow, str(activity_id))
        if activity is None:
            raise NotFoundError("Activity was not found.")
        if activity.project_id != str(project_id):
            raise ValidationError("Activity must belong to the same project.")
        entity_models = {
            "GOAL": GoalRow,
            "TASK": TaskRow,
            "DECISION": DecisionRow,
            "CONTEXT": ContextRow,
            "NOTE": NoteRow,
            "ARTIFACT": ArtifactRow,
            "PROJECT": ProjectRow,
        }
        model = entity_models.get(entity_type.upper())
        if model is None:
            raise ValidationError("Unsupported entity type.")
        entity = self.session.get(model, str(entity_id))
        if entity is None:
            raise NotFoundError("Changed entity was not found.")
        if entity_type.upper() == "PROJECT":
            entity_project_id = entity.id
        else:
            entity_project_id = entity.project_id
        if entity_project_id != str(project_id):
            raise ValidationError("Entity must belong to the same project.")
        row = WorkSessionEntityChangeRow(
            work_session_id=work_session.id,
            project_id=str(project_id),
            entity_type=entity_type,
            entity_id=str(entity_id),
            operation=operation,
            activity_id=activity.id,
            created_at=work_session.updated_at,
        )
        self.session.add(row)
        return row
