"""Bounded SQLite projections for Phase 9; no writes and no content loading."""

from sqlalchemy import func, or_, select

from app.domain.common import NotFoundError, ValidationError
from app.infrastructure.models import (
    ActivityRow,
    ApprovalRequestRow,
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
from app.infrastructure.read_time import instant_microseconds

ENTITY_MODELS = {
    "PROJECT": ProjectRow,
    "GOAL": GoalRow,
    "TASK": TaskRow,
    "DECISION": DecisionRow,
    "CONTEXT": ContextRow,
    "NOTE": NoteRow,
    "ARTIFACT": ArtifactRow,
}
FIELDS = {
    ProjectRow: ("id", "name", "status", "created_at", "updated_at", "archived_at"),
    GoalRow: (
        "id",
        "project_id",
        "parent_goal_id",
        "title",
        "status",
        "priority",
        "sort_order",
        "created_at",
        "updated_at",
    ),
    TaskRow: (
        "id",
        "project_id",
        "goal_id",
        "title",
        "status",
        "priority",
        "sort_order",
        "due_at",
        "created_at",
        "updated_at",
    ),
    DecisionRow: (
        "id",
        "project_id",
        "goal_id",
        "supersedes_decision_id",
        "title",
        "status",
        "created_at",
        "updated_at",
    ),
    ApprovalRequestRow: (
        "id",
        "project_id",
        "decision_id",
        "operation",
        "status",
        "created_at",
        "updated_at",
    ),
    ActivityRow: (
        "id",
        "project_id",
        "actor_type",
        "actor_name",
        "operation",
        "target_type",
        "target_id",
        "request_id",
        "created_at",
    ),
    ArtifactRow: (
        "id",
        "project_id",
        "goal_id",
        "task_id",
        "name",
        "artifact_type",
        "current_version",
        "created_at",
        "updated_at",
    ),
    WorkSessionRow: (
        "id",
        "project_id",
        "actor_type",
        "actor_name",
        "purpose",
        "status",
        "started_at",
        "last_seen_at",
        "completed_at",
        "result_summary",
        "operation_id",
        "created_at",
        "updated_at",
        "handoff_json",
        "open_questions_json",
        "resume_point_json",
    ),
    WorkSessionContextItemRow: (
        "work_session_id",
        "context_id",
        "selection_reason",
        "freshness",
        "selected_at",
    ),
    WorkSessionEntityChangeRow: (
        "id",
        "work_session_id",
        "project_id",
        "entity_type",
        "entity_id",
        "operation",
        "activity_id",
        "created_at",
    ),
}


def instant(column):
    return func.phase9_instant(column)


class ProjectReadRepository:
    def __init__(self, session, project_id):
        self.session = session
        self.project_id = str(project_id)
        connection = session.connection()
        raw = connection.connection.driver_connection
        # sqlite3 legacy transaction mode does not BEGIN for SELECT. Pin one snapshot.
        if not raw.in_transaction:
            connection.exec_driver_sql("BEGIN")
        raw.create_function("phase9_instant", 1, instant_microseconds, deterministic=True)
        self._task_times_validated = False

    def _rows(self, model, filters, order, limit):
        statement = select(*(getattr(model, field) for field in FIELDS[model]))
        return [
            dict(row)
            for row in self.session.execute(
                statement.where(*filters).order_by(*order).limit(limit)
            ).mappings()
        ]

    def project(self):
        rows = self._rows(ProjectRow, [ProjectRow.id == self.project_id], [], 1)
        if not rows:
            raise NotFoundError("Project was not found.")
        return rows[0]

    def _valid_times(self, model, filters, names):
        invalid = [
            (getattr(model, name).is_not(None) & instant(getattr(model, name)).is_(None))
            for name in names
        ]
        if self.session.scalar(select(model.id).where(*filters, or_(*invalid)).limit(1)):
            raise ValidationError(f"Invalid timestamp in {model.__tablename__}.")

    def active_goals(self, limit):
        filters = [
            GoalRow.project_id == self.project_id,
            GoalRow.status == "ACTIVE",
            GoalRow.archived_at.is_(None),
        ]
        self._valid_times(GoalRow, filters, ("created_at", "updated_at"))
        return self._rows(
            GoalRow,
            filters,
            [GoalRow.sort_order, instant(GoalRow.created_at), GoalRow.id],
            limit + 1,
        )

    def tasks(self, category, now, stale_before, limit):
        filters = [
            TaskRow.project_id == self.project_id,
            TaskRow.archived_at.is_(None),
            TaskRow.status.in_(("TODO", "IN_PROGRESS", "BLOCKED")),
        ]
        if not self._task_times_validated:
            self._valid_times(TaskRow, filters, ("created_at", "updated_at", "due_at"))
            self._task_times_validated = True
        order = [TaskRow.sort_order, instant(TaskRow.created_at), TaskRow.id]
        if category == "blocked":
            filters.append(TaskRow.status == "BLOCKED")
        elif category == "due":
            filters.extend(
                [TaskRow.due_at.is_not(None), instant(TaskRow.due_at) <= instant_microseconds(now)]
            )
            order = [instant(TaskRow.due_at), TaskRow.id]
        elif category == "stale":
            filters.append(instant(TaskRow.updated_at) <= instant_microseconds(stale_before))
            order = [instant(TaskRow.updated_at), TaskRow.id]
        return self._rows(TaskRow, filters, order, limit + 1)

    def decisions(self, limit, *, drafts=False):
        filters = [DecisionRow.project_id == self.project_id]
        if drafts:
            filters.append(DecisionRow.status == "DRAFT")
        self._valid_times(DecisionRow, filters, ("updated_at", "created_at"))
        return self._rows(
            DecisionRow,
            filters,
            [instant(DecisionRow.updated_at).desc(), DecisionRow.id],
            limit + 1,
        )

    def approvals(self, limit):
        filters = [
            ApprovalRequestRow.project_id == self.project_id,
            ApprovalRequestRow.status == "PENDING",
        ]
        self._valid_times(ApprovalRequestRow, filters, ("created_at", "updated_at"))
        return self._rows(
            ApprovalRequestRow,
            filters,
            [instant(ApprovalRequestRow.created_at).desc(), ApprovalRequestRow.id],
            limit + 1,
        )

    def activities(self, limit):
        filters = [ActivityRow.project_id == self.project_id]
        self._valid_times(ActivityRow, filters, ("created_at",))
        return self._rows(
            ActivityRow,
            filters,
            [instant(ActivityRow.created_at).desc(), ActivityRow.id.desc()],
            limit + 1,
        )

    def artifacts(self, limit):
        filters = [ArtifactRow.project_id == self.project_id, ArtifactRow.archived_at.is_(None)]
        self._valid_times(ArtifactRow, filters, ("updated_at", "created_at"))
        return self._rows(
            ArtifactRow,
            filters,
            [instant(ArtifactRow.updated_at).desc(), ArtifactRow.id],
            limit + 1,
        )

    def sessions(self, limit):
        filters = [
            WorkSessionRow.project_id == self.project_id,
            WorkSessionRow.actor_type == "AI_AGENT",
        ]
        self._valid_times(WorkSessionRow, filters, ("updated_at",))
        return self._rows(
            WorkSessionRow,
            filters,
            [instant(WorkSessionRow.updated_at).desc(), WorkSessionRow.id.desc()],
            limit,
        )

    def explicit_session(self, session_id):
        rows = self._rows(WorkSessionRow, [WorkSessionRow.id == str(session_id)], [], 1)
        if not rows:
            raise NotFoundError("Work Session was not found.")
        row = rows[0]
        if row["project_id"] != self.project_id or row["actor_type"] != "AI_AGENT":
            raise ValidationError("Invalid explicit Work Session selection.")
        return row

    def context_selections(self, session_id, limit):
        # Do not hide inconsistent rows with an inner/project-filtering join.
        valid = (
            select(ContextRow.id)
            .where(
                ContextRow.id == WorkSessionContextItemRow.context_id,
                ContextRow.project_id == self.project_id,
            )
            .exists()
        )
        invalid = self.session.scalar(
            select(WorkSessionContextItemRow.context_id)
            .where(
                WorkSessionContextItemRow.work_session_id == session_id,
                ~valid,
            )
            .limit(1)
        )
        if invalid:
            raise ValidationError("Invalid Context Selection relation.")
        model = WorkSessionContextItemRow
        filters = [model.work_session_id == session_id]
        bad_time = self.session.scalar(
            select(model.context_id)
            .where(
                *filters,
                or_(instant(model.selected_at).is_(None), instant(model.freshness).is_(None)),
            )
            .limit(1)
        )
        if bad_time:
            raise ValidationError("Invalid Context Selection timestamp.")
        return self._rows(
            model, filters, [instant(model.selected_at).desc(), model.context_id], limit + 1
        )

    def entity_changes(self, session_id, limit):
        model = WorkSessionEntityChangeRow
        valid = (
            select(ActivityRow.id)
            .where(ActivityRow.id == model.activity_id, ActivityRow.project_id == self.project_id)
            .exists()
        )
        filters = [model.work_session_id == session_id]
        invalid = self.session.scalar(
            select(model.id)
            .where(*filters, or_(model.project_id != self.project_id, ~valid))
            .limit(1)
        )
        if invalid:
            raise ValidationError("Invalid Entity Change / Activity relation.")
        self._valid_times(model, filters, ("created_at",))
        return self._rows(
            model, filters, [instant(model.created_at).desc(), model.id.desc()], limit + 1
        )

    def references(self, references):
        """One metadata-only query per Entity type, never one query per item."""
        grouped = {}
        for kind, entity_id in references:
            kind = kind.upper()
            if kind not in ENTITY_MODELS:
                raise ValidationError("Unknown Entity Reference type.")
            grouped.setdefault(kind, set()).add(entity_id)
        result = {}
        for kind, ids in grouped.items():
            model = ENTITY_MODELS[kind]
            project = model.id if model is ProjectRow else model.project_id
            columns = [model.id, project.label("project_id")]
            if hasattr(model, "archived_at"):
                columns.append(model.archived_at)
            rows = self.session.execute(
                select(*columns).where(model.id.in_(sorted(ids))).limit(len(ids))
            ).mappings()
            for row in rows:
                if row["project_id"] != self.project_id:
                    raise ValidationError("Entity Reference must belong to the same Project.")
                result[(kind, row["id"])] = "ARCHIVED" if row.get("archived_at") else "AVAILABLE"
        return result
