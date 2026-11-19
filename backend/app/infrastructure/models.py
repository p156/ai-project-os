from uuid import uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProjectRow(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE','PAUSED','COMPLETED','ARCHIVED')", name="ck_projects_status"
        ),
        Index("idx_projects_status", "status"),
        Index("idx_projects_updated_at", "updated_at"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)


class MarkdownSourceRow(Base):
    __tablename__ = "markdown_sources"

    project_id: Mapped[str] = mapped_column(
        Text, ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    source_id: Mapped[str] = mapped_column(Text)
    root_path: Mapped[str] = mapped_column(Text)
    retrieved_at: Mapped[str] = mapped_column(Text)
    documents_json: Mapped[str] = mapped_column(Text)
    last_attempt_at: Mapped[str | None] = mapped_column(Text)
    last_error: Mapped[str | None] = mapped_column(Text)
    changed: Mapped[int | None] = mapped_column(Integer)


class GoalRow(Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PLANNED','ACTIVE','BLOCKED','COMPLETED','ARCHIVED')",
            name="ck_goals_status",
        ),
        Index("idx_goals_project_id", "project_id"),
        Index("idx_goals_parent_goal_id", "parent_goal_id"),
        Index("idx_goals_status", "status"),
        Index("idx_goals_project_status", "project_id", "status"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    parent_goal_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("goals.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    current_state: Mapped[str | None] = mapped_column(Text)
    completion_criteria: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    completed_at: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)


class TaskRow(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('TODO','IN_PROGRESS','BLOCKED','COMPLETED','CANCELLED')",
            name="ck_tasks_status",
        ),
        CheckConstraint("ownership IN ('HUMAN','AI','UNASSIGNED')", name="ck_tasks_ownership"),
        CheckConstraint("typeof(revision) = 'integer' AND revision > 0", name="ck_tasks_revision"),
        Index("idx_tasks_project_id", "project_id"),
        Index("idx_tasks_goal_id", "goal_id"),
        Index("idx_tasks_status", "status"),
        Index("idx_tasks_project_status", "project_id", "status"),
        Index("idx_tasks_due_at", "due_at"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    goal_id: Mapped[str | None] = mapped_column(Text, ForeignKey("goals.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    completed_at: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)
    block_reason: Mapped[str | None] = mapped_column(Text)
    ownership: Mapped[str] = mapped_column(Text, server_default="UNASSIGNED")
    next_action: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, server_default=text("1"))


class TodayTaskSelectionRow(Base):
    __tablename__ = "today_task_selections"
    __table_args__ = (
        CheckConstraint("state IN ('SELECTED','DEFERRED','HELD','REMOVED')", name="ck_today_state"),
        CheckConstraint("typeof(revision) = 'integer' AND revision > 0", name="ck_today_revision"),
        UniqueConstraint("project_id", "plan_date", "timezone", "task_id", name="uq_today_task"),
        Index("idx_today_plan", "project_id", "plan_date", "timezone"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    task_id: Mapped[str] = mapped_column(Text, ForeignKey("tasks.id", ondelete="RESTRICT"))
    plan_date: Mapped[str] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)


class ActivityRow(Base):
    __tablename__ = "activities"
    __table_args__ = (
        Index("idx_activities_project_id", "project_id"),
        Index("idx_activities_created_at", "created_at"),
        Index("idx_activities_target", "target_type", "target_id"),
        Index("idx_activities_request_id", "request_id"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("projects.id", ondelete="RESTRICT")
    )
    actor_type: Mapped[str] = mapped_column(Text)
    actor_name: Mapped[str | None] = mapped_column(Text)
    operation: Mapped[str] = mapped_column(Text)
    target_type: Mapped[str | None] = mapped_column(Text)
    target_id: Mapped[str | None] = mapped_column(Text)
    before_json: Mapped[str | None] = mapped_column(Text)
    after_json: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(Text)
    user_approved: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(Text)


class DecisionRow(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT','ACTIVE','SUPERSEDED','REJECTED')",
            name="ck_decisions_status",
        ),
        Index("idx_decisions_project_id", "project_id"),
        Index("idx_decisions_goal_id", "goal_id"),
        Index("idx_decisions_status", "status"),
        Index("idx_decisions_supersedes", "supersedes_decision_id"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    goal_id: Mapped[str | None] = mapped_column(Text, ForeignKey("goals.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    supersedes_decision_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("decisions.id", ondelete="RESTRICT")
    )
    created_by: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)


class ApprovalRequestRow(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','REJECTED','APPROVED','EXECUTED','CONFLICTED')",
            name="ck_approval_requests_status",
        ),
        Index("idx_approval_requests_project_id", "project_id"),
        Index("idx_approval_requests_decision_id", "decision_id"),
        Index("idx_approval_requests_status", "status"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    decision_id: Mapped[str] = mapped_column(Text, ForeignKey("decisions.id", ondelete="RESTRICT"))
    operation: Mapped[str] = mapped_column(Text)
    target_fingerprint: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[str | None] = mapped_column(Text)
    executed_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)


class ContextRow(Base):
    __tablename__ = "contexts"
    __table_args__ = (
        Index("idx_contexts_project_id", "project_id"),
        Index("idx_contexts_goal_id", "goal_id"),
        Index("idx_contexts_task_id", "task_id"),
        Index("idx_contexts_type", "type"),
        Index("idx_contexts_updated_at", "updated_at"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    goal_id: Mapped[str | None] = mapped_column(Text, ForeignKey("goals.id", ondelete="RESTRICT"))
    task_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tasks.id", ondelete="RESTRICT"))
    type: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)


class NoteRow(Base):
    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint("status IN ('INBOX','ORGANIZED','ARCHIVED')", name="ck_notes_status"),
        Index("idx_notes_project_id", "project_id"),
        Index("idx_notes_status", "status"),
        Index("idx_notes_updated_at", "updated_at"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    title: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)


class ArtifactRow(Base):
    __tablename__ = "artifacts"
    __table_args__ = (
        CheckConstraint("search_enabled IN (0,1)", name="ck_artifacts_search_enabled"),
        Index("idx_artifacts_project_id", "project_id"),
        Index("idx_artifacts_goal_id", "goal_id"),
        Index("idx_artifacts_task_id", "task_id"),
        Index("idx_artifacts_type", "artifact_type"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    goal_id: Mapped[str | None] = mapped_column(Text, ForeignKey("goals.id", ondelete="RESTRICT"))
    task_id: Mapped[str | None] = mapped_column(Text, ForeignKey("tasks.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    artifact_type: Mapped[str] = mapped_column(Text)
    current_version: Mapped[int] = mapped_column(Integer)
    search_enabled: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[str | None] = mapped_column(Text)


class ArtifactVersionRow(Base):
    __tablename__ = "artifact_versions"
    __table_args__ = (
        CheckConstraint("version > 0", name="ck_artifact_versions_version"),
        CheckConstraint("size_bytes >= 0", name="ck_artifact_versions_size_bytes"),
        UniqueConstraint("artifact_id", "version", name="uq_artifact_version"),
        Index("idx_artifact_versions_artifact_id", "artifact_id"),
        Index("idx_artifact_versions_sha256", "sha256"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    artifact_id: Mapped[str] = mapped_column(Text, ForeignKey("artifacts.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(Integer)
    file_name: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str | None] = mapped_column(Text)
    storage_path: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)


class WorkSessionRow(Base):
    __tablename__ = "work_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE','COMPLETED','FAILED','ABANDONED')",
            name="ck_work_sessions_status",
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND completed_at IS NULL) OR "
            "(status IN ('COMPLETED','FAILED','ABANDONED') AND completed_at IS NOT NULL)",
            name="ck_work_sessions_completed_at",
        ),
        Index("idx_work_sessions_project_status", "project_id", "status"),
        Index("idx_work_sessions_project_updated_at", "project_id", "updated_at"),
        Index("idx_work_sessions_project_last_seen_at", "project_id", "last_seen_at"),
        Index("idx_work_sessions_operation_id", "operation_id"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    actor_type: Mapped[str] = mapped_column(Text)
    actor_name: Mapped[str | None] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(Text)
    input_query: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[str] = mapped_column(Text)
    last_seen_at: Mapped[str] = mapped_column(Text)
    completed_at: Mapped[str | None] = mapped_column(Text)
    result_summary: Mapped[str | None] = mapped_column(Text)
    open_questions_json: Mapped[str | None] = mapped_column(Text)
    handoff_json: Mapped[str | None] = mapped_column(Text)
    resume_point_json: Mapped[str | None] = mapped_column(Text)
    operation_id: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[str] = mapped_column(Text)


class WorkSessionContextItemRow(Base):
    __tablename__ = "work_session_context_items"
    __table_args__ = (
        Index("idx_work_session_context_items_context_id", "context_id"),
        Index("idx_work_session_context_items_selected_at", "selected_at"),
    )
    work_session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("work_sessions.id", ondelete="RESTRICT"), primary_key=True
    )
    context_id: Mapped[str] = mapped_column(
        Text, ForeignKey("contexts.id", ondelete="RESTRICT"), primary_key=True
    )
    selection_reason: Mapped[str] = mapped_column(Text)
    freshness: Mapped[str] = mapped_column(Text)
    selected_at: Mapped[str] = mapped_column(Text)


class WorkSessionEntityChangeRow(Base):
    __tablename__ = "work_session_entity_changes"
    __table_args__ = (
        Index("idx_work_session_entity_changes_session_id", "work_session_id"),
        Index("idx_work_session_entity_changes_project_id", "project_id"),
        Index("idx_work_session_entity_changes_entity", "entity_type", "entity_id"),
        Index("idx_work_session_entity_changes_activity_id", "activity_id"),
    )
    id: Mapped[str] = mapped_column(Text, primary_key=True, default=lambda: str(uuid4()))
    work_session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("work_sessions.id", ondelete="RESTRICT")
    )
    project_id: Mapped[str] = mapped_column(Text, ForeignKey("projects.id", ondelete="RESTRICT"))
    entity_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(Text)
    operation: Mapped[str] = mapped_column(Text)
    activity_id: Mapped[str] = mapped_column(Text, ForeignKey("activities.id", ondelete="RESTRICT"))
    created_at: Mapped[str] = mapped_column(Text)
