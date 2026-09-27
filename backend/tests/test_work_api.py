from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import (
    get_goal_service,
    get_project_service,
    get_task_service,
)
from app.application.projects import ProjectService
from app.application.work import GoalService, TaskService
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ActivityRow, Base
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork
from app.main import app
from app.security.session import SESSION_TOKEN


def test_project_goal_task_api_flow_and_integrity(tmp_path):
    engine = create_sqlite_engine(tmp_path / "api.db")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    projects = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory))
    goals = GoalService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    tasks = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))

    app.dependency_overrides[get_project_service] = lambda: projects
    app.dependency_overrides[get_goal_service] = lambda: goals
    app.dependency_overrides[get_task_service] = lambda: tasks

    try:
        with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
            p1 = client.post("/api/v1/projects", json={"name": "P1"}).json()
            p2 = client.post("/api/v1/projects", json={"name": "P2"}).json()

            root_response = client.post(
                f"/api/v1/projects/{p1['id']}/goals",
                json={"title": "Root", "priority": 100},
            )
            assert root_response.status_code == 201
            root = root_response.json()

            child_response = client.post(
                f"/api/v1/projects/{p1['id']}/goals",
                json={
                    "title": "Child",
                    "parent_goal_id": root["id"],
                    "priority": 50,
                },
            )
            assert child_response.status_code == 201
            child = child_response.json()

            tree_response = client.get(f"/api/v1/projects/{p1['id']}/goals/tree")
            assert tree_response.status_code == 200
            tree = tree_response.json()
            assert tree[0]["id"] == root["id"]
            assert tree[0]["children"][0]["id"] == child["id"]

            task_response = client.post(
                f"/api/v1/projects/{p1['id']}/tasks",
                json={"title": "Task", "goal_id": child["id"], "priority": 10},
            )
            assert task_response.status_code == 201
            task = task_response.json()

            update_response = client.patch(
                f"/api/v1/tasks/{task['id']}",
                json={"status": "IN_PROGRESS"},
            )
            assert update_response.status_code == 200
            assert update_response.json()["status"] == "IN_PROGRESS"

            complete_response = client.post(f"/api/v1/tasks/{task['id']}/complete")
            assert complete_response.status_code == 200
            assert complete_response.json()["status"] == "COMPLETED"
            assert complete_response.json()["completed_at"] is not None

            other_goal = client.post(
                f"/api/v1/projects/{p2['id']}/goals",
                json={"title": "Other", "priority": 1},
            ).json()
            cross_project = client.post(
                f"/api/v1/goals/{child['id']}/move",
                json={"parent_goal_id": other_goal["id"], "sort_order": 0},
            )
            assert cross_project.status_code == 422
            assert cross_project.json()["error"]["code"] == "VALIDATION_ERROR"

            cycle = client.post(
                f"/api/v1/goals/{root['id']}/move",
                json={"parent_goal_id": child["id"], "sort_order": 0},
            )
            assert cycle.status_code == 422
            assert cycle.json()["error"]["code"] == "VALIDATION_ERROR"

            task_archive = client.post(f"/api/v1/tasks/{task['id']}/archive")
            assert task_archive.status_code == 200
            assert task_archive.json()["archived_at"] is not None

            goal_archive = client.post(f"/api/v1/goals/{child['id']}/archive")
            assert goal_archive.status_code == 200
            assert goal_archive.json()["status"] == "ARCHIVED"
            assert goal_archive.json()["archived_at"] is not None

        with factory() as session:
            operations = {row.operation for row in session.scalars(select(ActivityRow)).all()}
        assert {
            "PROJECT_CREATE",
            "GOAL_CREATE",
            "TASK_CREATE",
            "TASK_UPDATE",
            "TASK_COMPLETE",
            "TASK_ARCHIVE",
            "GOAL_ARCHIVE",
        } <= operations
    finally:
        app.dependency_overrides.clear()
