from sqlalchemy import text

from app.application.search import build_context_package, search
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import Base


def _session(tmp_path):
    engine = create_sqlite_engine(tmp_path / "search.db")
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """CREATE VIRTUAL TABLE search_index USING fts5(
            entity_type UNINDEXED, entity_id UNINDEXED, project_id UNINDEXED,
            goal_id UNINDEXED, status UNINDEXED, updated_at UNINDEXED,
            title, content, tokenize='unicode61')"""
        )
    return make_session_factory(engine)()


def test_search_ranking_and_context_budget(tmp_path):
    session = _session(tmp_path)
    try:
        session.execute(
            text("""INSERT INTO projects VALUES (:id, :name, :description, 'ACTIVE',
            '2026-09-27T00:00:00Z', '2026-09-27T00:00:00Z', NULL)"""),
            {"id": "p1", "name": "Search Project", "description": "context"},
        )
        session.execute(
            text("""INSERT INTO decisions VALUES
            ('d1','p1',NULL,'Decision','context',NULL,'DRAFT',NULL,'OWNER',NULL,'2026-09-27T00:00:00Z','2026-09-27T00:00:00Z'),
            ('d2','p1',NULL,'Decision','context',NULL,'ACTIVE',NULL,'OWNER','2026-09-27T00:00:00Z','2026-09-27T00:00:00Z','2026-09-27T00:00:00Z')""")
        )
        session.commit()
        results, _ = search(session, "context", "p1")
        assert [item.entity_id for item in results[:2]] == ["d2", "d1"]
        package = build_context_package(session, "p1", "context", None, 1, 20)
        assert len(package["items"]) == 1
        assert package["metadata"]["truncated"] is True
        assert package["items"][0]["selection"]["reasons"]
    finally:
        session.close()
