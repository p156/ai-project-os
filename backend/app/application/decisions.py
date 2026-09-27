from __future__ import annotations

from sqlalchemy import select

from app.application.activity import record_activity
from app.domain.common import (
    ActorType,
    ConflictError,
    NotFoundError,
    ValidationError,
    new_id,
    utc_now,
)
from app.domain.status import DecisionStatus
from app.infrastructure.models import DecisionRow, GoalRow, ProjectRow


def _now():
    return utc_now().isoformat().replace("+00:00", "Z")


class DecisionService:
    """Owner-side decision operations; protected operations are intentionally absent."""

    def __init__(self, factory):
        self.factory = factory

    def _get(self, session, decision_id):
        row = session.get(DecisionRow, str(decision_id))
        if row is None:
            raise NotFoundError("decision was not found.")
        return row

    def create_draft(
        self,
        project_id,
        title,
        decision,
        supersedes=None,
        goal_id=None,
        reason=None,
        actor_type=ActorType.OWNER,
    ):
        with self.factory.begin() as session:
            if session.get(ProjectRow, str(project_id)) is None:
                raise NotFoundError("Project was not found.")
            if goal_id:
                goal = session.get(GoalRow, str(goal_id))
                if goal is None or goal.project_id != str(project_id):
                    raise ValidationError("Relation must belong to the same project.")
            if supersedes:
                old = self._get(session, supersedes)
                if old.project_id != str(project_id):
                    raise ValidationError("Superseded decision must belong to the same project.")
                if old.status != DecisionStatus.ACTIVE:
                    raise ConflictError("Only an active decision can be superseded.")
            timestamp = _now()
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
                created_at=timestamp,
                updated_at=timestamp,
            )
            session.add(row)
            session.flush()
            record_activity(
                session,
                actor_type=actor_type,
                operation="DECISION_DRAFT_CREATE",
                project_id=str(project_id),
                target_type="DECISION",
                target_id=row.id,
                before=None,
                after=None,
                request_id=None,
            )
            return row

    def decisions(self, project_id, status=None):
        with self.factory() as session:
            if session.get(ProjectRow, str(project_id)) is None:
                raise NotFoundError("Project was not found.")
            query = select(DecisionRow).where(DecisionRow.project_id == str(project_id))
            if status:
                query = query.where(DecisionRow.status == status)
            return list(
                session.scalars(query.order_by(DecisionRow.updated_at.desc(), DecisionRow.id))
            )

    def decision(self, decision_id):
        with self.factory() as session:
            return self._get(session, decision_id)

    def edit_draft(self, decision_id, changes, request_id=None):
        with self.factory.begin() as session:
            row = self._get(session, decision_id)
            if row.status != DecisionStatus.DRAFT:
                raise ConflictError("Only a draft decision can be edited.")
            if not changes:
                raise ValidationError("At least one field is required.")
            if "title" in changes and not changes["title"]:
                raise ValidationError("Decision title cannot be empty.")
            if "decision" in changes and not changes["decision"]:
                raise ValidationError("Decision content cannot be empty.")
            if "goal_id" in changes and changes["goal_id"]:
                goal = session.get(GoalRow, str(changes["goal_id"]))
                if goal is None or goal.project_id != row.project_id:
                    raise ValidationError("Relation must belong to the same project.")
            before = {key: getattr(row, key) for key in changes}
            for key, value in changes.items():
                setattr(row, key, str(value) if key == "goal_id" and value else value)
            row.updated_at = _now()
            record_activity(
                session,
                actor_type=ActorType.OWNER,
                operation="DECISION_DRAFT_UPDATE",
                project_id=row.project_id,
                target_type="DECISION",
                target_id=row.id,
                before=before,
                after=changes,
                request_id=request_id,
            )
            return row

    def activate(self, decision_id, request_id=None):
        with self.factory.begin() as session:
            row = self._get(session, decision_id)
            if row.status != DecisionStatus.DRAFT:
                raise ConflictError("Only a draft decision can be activated.")
            if row.supersedes_decision_id:
                previous = self._get(session, row.supersedes_decision_id)
                if previous.project_id != row.project_id:
                    raise ValidationError("Superseded decision must belong to the same project.")
                if previous.status != DecisionStatus.ACTIVE:
                    raise ConflictError("Superseded decision must be active.")
                previous.status = "SUPERSEDED"
                previous.updated_at = _now()
                record_activity(
                    session,
                    actor_type=ActorType.OWNER,
                    operation="DECISION_SUPERSEDE",
                    project_id=previous.project_id,
                    target_type="DECISION",
                    target_id=previous.id,
                    before=None,
                    after=None,
                    request_id=request_id,
                )
            row.status = "ACTIVE"
            row.decided_at = _now()
            row.updated_at = row.decided_at
            record_activity(
                session,
                actor_type=ActorType.OWNER,
                operation="DECISION_ACTIVATE",
                project_id=row.project_id,
                target_type="DECISION",
                target_id=row.id,
                before=None,
                after=None,
                request_id=request_id,
            )
            return row
