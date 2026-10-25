from __future__ import annotations

from functools import lru_cache

from app.application.approvals import ApprovalService
from app.application.backup import BackupService
from app.application.owner_review import OwnerReviewService
from app.application.phase3 import Phase3Service
from app.application.phase5 import Phase5Service
from app.application.project_overview import ProjectOverviewService
from app.application.projects import ProjectService
from app.application.restore_api import RestoreAPIService
from app.application.resume import ResumePackageService
from app.application.today import TodayService
from app.application.top_action import TopActionService
from app.application.work import GoalService, TaskService
from app.application.work_sessions import WorkSessionService
from app.config import Settings
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork


@lru_cache(maxsize=1)
def get_session_factory():
    settings = Settings.load()
    return make_session_factory(create_sqlite_engine(settings.paths.database))


def _settings():
    return Settings.load()


def get_search_session():
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


@lru_cache(maxsize=1)
def get_project_service() -> ProjectService:
    factory = get_session_factory()
    return ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_goal_service() -> GoalService:
    factory = get_session_factory()
    return GoalService(lambda: SqlAlchemyWorkUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_task_service() -> TaskService:
    factory = get_session_factory()
    return TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_phase3_service() -> Phase3Service:
    settings = _settings()
    return Phase3Service(get_session_factory(), settings.paths)


@lru_cache(maxsize=1)
def get_phase5_service() -> Phase5Service:
    settings = _settings()
    return Phase5Service(get_session_factory(), settings.paths)


@lru_cache(maxsize=1)
def get_approval_service() -> ApprovalService:
    return ApprovalService(get_session_factory(), get_phase5_service().decisions_service)


@lru_cache(maxsize=1)
def get_backup_service() -> BackupService:
    settings = _settings()
    return BackupService(settings.paths.database, settings.paths.artifacts, settings.paths.backups)


@lru_cache(maxsize=1)
def get_restore_api_service() -> RestoreAPIService:
    return RestoreAPIService(_settings().paths)


@lru_cache(maxsize=1)
def get_project_overview_service() -> ProjectOverviewService:
    return ProjectOverviewService(get_session_factory())


@lru_cache(maxsize=1)
def get_resume_package_service() -> ResumePackageService:
    return ResumePackageService(get_session_factory())


@lru_cache(maxsize=1)
def get_work_session_service() -> WorkSessionService:
    return WorkSessionService(get_session_factory())


@lru_cache(maxsize=1)
def get_today_service() -> TodayService:
    return TodayService(get_session_factory())


@lru_cache(maxsize=1)
def get_owner_review_service() -> OwnerReviewService:
    return OwnerReviewService(get_session_factory())


@lru_cache(maxsize=1)
def get_top_action_service() -> TopActionService:
    return TopActionService(get_session_factory())
