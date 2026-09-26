from __future__ import annotations

from datetime import datetime
from types import TracebackType
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.activity import record_activity
from app.application.projects import ProjectRepository
from app.domain.common import ActorType
from app.domain.project import Project
from app.domain.status import ProjectStatus
from app.infrastructure.models import ProjectRow


def _to_text(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat().replace("+00:00", "Z")


def _to_datetime(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value.replace("Z", "+00:00"))


def _to_domain(row: ProjectRow) -> Project:
    created_at = _to_datetime(row.created_at)
    updated_at = _to_datetime(row.updated_at)
    assert created_at is not None
    assert updated_at is not None
    return Project(
        id=UUID(row.id),
        name=row.name,
        description=row.description,
        status=ProjectStatus(row.status),
        created_at=created_at,
        updated_at=updated_at,
        archived_at=_to_datetime(row.archived_at),
    )


class SqlAlchemyProjectRepository(ProjectRepository):
    def __init__(self, session: Session):
        self._session = session

    def add(self, project: Project) -> None:
        self._session.add(
            ProjectRow(
                id=str(project.id),
                name=project.name,
                description=project.description,
                status=project.status.value,
                created_at=_to_text(project.created_at),
                updated_at=_to_text(project.updated_at),
                archived_at=_to_text(project.archived_at),
            )
        )
        # Project activities reference projects.id. Flush the parent row first while
        # keeping both writes inside the same database transaction.
        self._session.flush()

    def get(self, project_id: UUID) -> Project | None:
        row = self._session.get(ProjectRow, str(project_id))
        return None if row is None else _to_domain(row)

    def list(
        self,
        *,
        status: ProjectStatus | None,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Project], int]:
        filters = []
        if status is not None:
            filters.append(ProjectRow.status == status.value)
        if query:
            pattern = f"%{query.strip()}%"
            filters.append(
                or_(ProjectRow.name.ilike(pattern), ProjectRow.description.ilike(pattern))
            )

        count_statement = select(func.count()).select_from(ProjectRow).where(*filters)
        total = self._session.scalar(count_statement) or 0
        statement = (
            select(ProjectRow)
            .where(*filters)
            .order_by(ProjectRow.updated_at.desc(), ProjectRow.id)
            .limit(limit)
            .offset(offset)
        )
        rows = self._session.scalars(statement).all()
        return [_to_domain(row) for row in rows], total

    def save(self, project: Project) -> None:
        row = self._session.get(ProjectRow, str(project.id))
        if row is None:
            raise RuntimeError("Cannot save a project that does not exist.")
        row.name = project.name
        row.description = project.description
        row.status = project.status.value
        row.updated_at = _to_text(project.updated_at)
        row.archived_at = _to_text(project.archived_at)


class SqlAlchemyProjectUnitOfWork:
    def __init__(self, factory: sessionmaker[Session]):
        self._factory = factory
        self._session: Session | None = None
        self.projects: SqlAlchemyProjectRepository

    def __enter__(self) -> SqlAlchemyProjectUnitOfWork:
        self._session = self._factory()
        self.projects = SqlAlchemyProjectRepository(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        assert self._session is not None
        try:
            if exc_type is None:
                self._session.commit()
            else:
                self._session.rollback()
        finally:
            self._session.close()

    def record_activity(
        self,
        *,
        actor_type: ActorType,
        operation: str,
        project_id: str,
        target_type: str,
        target_id: str,
        before: dict | None,
        after: dict | None,
        request_id: str | None,
    ) -> None:
        assert self._session is not None
        record_activity(
            self._session,
            actor_type=actor_type,
            operation=operation,
            project_id=project_id,
            target_type=target_type,
            target_id=target_id,
            before=before,
            after=after,
            request_id=request_id,
        )
