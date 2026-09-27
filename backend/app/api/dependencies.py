from __future__ import annotations

from functools import lru_cache

from app.application.phase3 import Phase3Service
from app.application.phase5 import Phase5Service
from app.application.projects import ProjectService
from app.application.work import GoalService, TaskService
from app.config import Settings
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork


def get_search_session():
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    factory = make_session_factory(engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@lru_cache(maxsize=1)
def get_project_service() -> ProjectService:
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    factory = make_session_factory(engine)
    return ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_goal_service() -> GoalService:
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    factory = make_session_factory(engine)
    return GoalService(lambda: SqlAlchemyWorkUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_task_service() -> TaskService:
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    factory = make_session_factory(engine)
    return TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))


@lru_cache(maxsize=1)
def get_phase3_service() -> Phase3Service:
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    return Phase3Service(make_session_factory(engine), settings.paths)


@lru_cache(maxsize=1)
def get_phase5_service() -> Phase5Service:
    settings = Settings.load()
    engine = create_sqlite_engine(settings.paths.database)
    return Phase5Service(make_session_factory(engine), settings.paths)
