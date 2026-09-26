import json

import pytest
from sqlalchemy import select

from app.application.activity import record_activity
from app.domain.common import ActorType
from app.infrastructure.db import create_sqlite_engine, make_session_factory, session_scope
from app.infrastructure.models import ActivityRow, Base


def test_activity_sanitizes_and_rolls_back(tmp_path):
    engine = create_sqlite_engine(tmp_path / "test.db")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with session_scope(factory) as s:
        record_activity(
            s,
            actor_type=ActorType.OWNER,
            operation="TEST",
            before={"password": "never-store-me", "blob": b"abc"},
            request_id="req-1",
        )
    with session_scope(factory) as s:
        row = s.scalars(select(ActivityRow)).one()
        payload = json.loads(row.before_json)
        assert payload["password"] == "[REDACTED]"
        assert payload["blob"] == "[BINARY OMITTED]"
        assert row.request_id == "req-1"
    with pytest.raises(RuntimeError):
        with session_scope(factory) as s:
            record_activity(s, actor_type=ActorType.OWNER, operation="WILL_FAIL")
            raise RuntimeError("fail")
    with session_scope(factory) as s:
        assert len(s.scalars(select(ActivityRow)).all()) == 1
