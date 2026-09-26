from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Protocol
from uuid import UUID

from app.domain.common import ActorType, NotFoundError
from app.domain.project import Project
from app.domain.status import ProjectStatus


class ProjectRepository(Protocol):
    def add(self, project: Project) -> None: ...

    def get(self, project_id: UUID) -> Project | None: ...

    def list(
        self,
        *,
        status: ProjectStatus | None,
        query: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Project], int]: ...

    def save(self, project: Project) -> None: ...


class ProjectUnitOfWork(Protocol):
    projects: ProjectRepository

    def __enter__(self) -> ProjectUnitOfWork: ...

    def __exit__(self, exc_type, exc_value, traceback) -> None: ...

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
    ) -> None: ...


UnitOfWorkFactory = Callable[[], ProjectUnitOfWork]


def _snapshot(project: Project) -> dict:
    value = asdict(project)
    value["id"] = str(project.id)
    value["status"] = project.status.value
    for field in ("created_at", "updated_at", "archived_at"):
        timestamp = value[field]
        value[field] = None if timestamp is None else timestamp.isoformat().replace("+00:00", "Z")
    return value


class ProjectService:
    def __init__(self, uow_factory: UnitOfWorkFactory):
        self._uow_factory = uow_factory

    def create(
        self,
        *,
        name: str,
        description: str | None,
        actor_type: ActorType = ActorType.OWNER,
        request_id: str | None = None,
    ) -> Project:
        project = Project.create(name=name, description=description)
        with self._uow_factory() as uow:
            uow.projects.add(project)
            uow.record_activity(
                actor_type=actor_type,
                operation="PROJECT_CREATE",
                project_id=str(project.id),
                target_type="PROJECT",
                target_id=str(project.id),
                before=None,
                after=_snapshot(project),
                request_id=request_id,
            )
        return project

    def get(self, project_id: UUID) -> Project:
        with self._uow_factory() as uow:
            project = uow.projects.get(project_id)
        if project is None:
            raise NotFoundError("Project was not found.")
        return project

    def list(
        self,
        *,
        status: ProjectStatus | None = None,
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Project], int]:
        with self._uow_factory() as uow:
            return uow.projects.list(status=status, query=query, limit=limit, offset=offset)

    def update(
        self,
        project_id: UUID,
        *,
        name: str | None,
        description: str | None,
        update_description: bool,
        status: ProjectStatus | None,
        actor_type: ActorType = ActorType.OWNER,
        request_id: str | None = None,
    ) -> Project:
        with self._uow_factory() as uow:
            current = uow.projects.get(project_id)
            if current is None:
                raise NotFoundError("Project was not found.")
            updated = current.update(
                name=name,
                description=description,
                update_description=update_description,
                status=status,
            )
            uow.projects.save(updated)
            uow.record_activity(
                actor_type=actor_type,
                operation="PROJECT_UPDATE",
                project_id=str(updated.id),
                target_type="PROJECT",
                target_id=str(updated.id),
                before=_snapshot(current),
                after=_snapshot(updated),
                request_id=request_id,
            )
        return updated

    def archive(
        self,
        project_id: UUID,
        *,
        actor_type: ActorType = ActorType.OWNER,
        request_id: str | None = None,
    ) -> Project:
        with self._uow_factory() as uow:
            current = uow.projects.get(project_id)
            if current is None:
                raise NotFoundError("Project was not found.")
            archived = current.archive()
            if archived != current:
                uow.projects.save(archived)
                uow.record_activity(
                    actor_type=actor_type,
                    operation="PROJECT_ARCHIVE",
                    project_id=str(archived.id),
                    target_type="PROJECT",
                    target_id=str(archived.id),
                    before=_snapshot(current),
                    after=_snapshot(archived),
                    request_id=request_id,
                )
        return archived
