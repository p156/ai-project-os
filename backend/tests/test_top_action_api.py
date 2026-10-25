import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http.client import HTTPConnection
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import event
from test_phase10_api import AUTH
from test_phase10_api import api as api
from test_phase10_http_security import running_server
from test_phase10_services import DAY, snapshot
from test_phase10_services import case as case
from test_top_action_services import corrupt, save, track_connections

from app.api.dependencies import get_top_action_service
from app.application.top_action import TopActionService
from app.domain.common import ConflictError
from app.infrastructure.restore_gate import STATE_FILE, drain
from app.main import app


@pytest.fixture
def top_api(api, monkeypatch):
    api.top = TopActionService(api.factory, clock=api.today.clock)
    monkeypatch.setitem(app.dependency_overrides, get_top_action_service, lambda: api.top)
    track_connections(api)
    api.url = f"/api/v1/projects/{api.a}/top-action"
    return api


def test_success_empty_maturity_dto_read_only(top_api):
    c = top_api
    assert c.client.get(c.url, params={"date": str(DAY)}).json()["empty_reason"] == "NO_SELECTED"
    tid = save(c, ownership="AI", block_reason="過去の理由", next_action="次の行動")
    before = snapshot(c)
    response = c.client.get(c.url, params={"date": str(DAY)}, headers={"X-Request-ID": "top-read"})
    assert response.status_code == 200
    dto = response.json()
    assert set(dto) == {
        "project_id",
        "plan_date",
        "timezone",
        "snapshot_at",
        "selection_method",
        "target",
        "empty_reason",
    }
    assert set(dto["target"]) == {"selection", "task"}
    assert dto["target"]["task"]["id"] == tid and dto["empty_reason"] is None
    assert dto["target"]["task"]["ownership"] == "AI"
    assert "task" not in dto["target"]["selection"]
    assert response.headers["X-Request-ID"] == "top-read"
    assert snapshot(c) == before


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?date=20261015",
        "?date=2026-02-30",
        "?date=bad",
        "?date=2026-10-15&extra=1",
        "?date=2026-10-15&date=2026-10-15",
        "?date=2026-10-15&timezone=UTC&timezone=UTC",
        "?date=2026-10-15&timezone=bad/zone",
    ],
)
def test_strict_query(top_api, query):
    before = snapshot(top_api)
    result = top_api.client.get(top_api.url + query)
    assert result.status_code == 422 and result.json()["error"]["code"] == "VALIDATION_ERROR"
    assert result.json()["error"]["request_id"] == result.headers["X-Request-ID"]
    assert snapshot(top_api) == before


def test_uuid_missing_reference_and_day_conflict(top_api):
    c = top_api
    assert c.client.get(c.url.replace(c.a, "bad"), params={"date": str(DAY)}).status_code == 422
    missing = c.client.get(c.url.replace(c.a, str(uuid4())), params={"date": str(DAY)})
    assert missing.status_code == 404 and "Project" in missing.json()["error"]["message"]
    stale = c.client.get(c.url, params={"date": str(DAY - timedelta(days=1))})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "CONFLICT"
    tid = save(c)
    corrupt(c, "DELETE FROM tasks WHERE id=?", (tid,))
    missing = c.client.get(c.url, params={"date": str(DAY)})
    assert missing.status_code == 404 and "Task" in missing.json()["error"]["message"]


@pytest.mark.parametrize("failure", ["corrupt", "unknown", "serialization"])
def test_failed_get_sanitized_no_write_and_released(top_api, monkeypatch, failure):
    c = top_api
    tid = save(c)
    if failure == "corrupt":
        corrupt(c, "UPDATE tasks SET ownership='INVALID' WHERE id=?", (tid,))
    elif failure == "unknown":
        from sqlalchemy.exc import SQLAlchemyError

        from app.infrastructure.today import TodayRepository

        def fail(*args):
            raise SQLAlchemyError("private SQL/path/body")

        monkeypatch.setattr(TodayRepository, "saved", fail)
    else:
        monkeypatch.setattr(c.top, "read", lambda *a, **k: {"bad": float("nan")})
    before = snapshot(c)
    response = c.client.get(c.url, params={"date": str(DAY)})
    assert response.status_code == (422 if failure == "corrupt" else 500)
    assert "private" not in response.text and "SQL" not in response.text
    assert snapshot(c) == before
    assert not c.open_connections
    drain(c.paths.root, 0.1)
    assert not list((c.paths.root / "runtime" / "data-leases").glob("*"))


@pytest.mark.parametrize("error", [False, True])
def test_get_holds_both_leases_and_releases_on_success_or_failure(top_api, error):
    c = top_api
    if error:
        tid = save(c)
        corrupt(c, "UPDATE tasks SET ownership='INVALID' WHERE id=?", (tid,))
    ready, release = Event(), Event()
    statements = []
    before = snapshot(c)

    def pause(conn, cursor, statement, parameters, context, many):
        statements.append(statement)
        if statement.lstrip().startswith("SELECT") and not ready.is_set():
            ready.set()
            assert release.wait(10)

    event.listen(c.engine, "after_cursor_execute", pause)
    try:
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(c.client.get, c.url, params={"date": str(DAY)})
            assert ready.wait(10)
            try:
                assert len(list((c.paths.root / "runtime" / "data-leases").glob("*"))) == 2
                with pytest.raises(ConflictError):
                    drain(c.paths.root, 0.02)
            finally:
                release.set()
            assert future.result(10).status_code == (422 if error else 200)
    finally:
        release.set()
        event.remove(c.engine, "after_cursor_execute", pause)
    drain(c.paths.root, 0.1)
    assert snapshot(c) == before and not c.open_connections
    assert not any(
        s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE")) for s in statements
    )


@pytest.mark.parametrize("protocol", ["h11", "httptools"])
def test_live_http_auth_host_origin_restore_and_no_writes(top_api, protocol):
    c = top_api
    save(c)
    before = snapshot(c)
    # Real listening socket and real middleware/DB leases; no TestClient transport.
    with running_server(app, protocol):
        port = app.state.local_http_port

        def get(headers=None, path=None):
            connection = HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                connection.request("GET", path or c.url + f"?date={DAY}", headers=headers or AUTH)
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        assert get()[0] == 200
        assert get({"Authorization": "Bearer invalid"})[0] == 401
        assert get({**AUTH, "Host": "evil.example"})[0] == 421
        # Existing GET policy does not impose mutation Origin restrictions.
        assert get({**AUTH, "Origin": "https://foreign.example"})[0] == 200
        status, body = get(path=c.url + f"?date={DAY - timedelta(days=1)}")
        assert status == 409 and body["error"]["code"] == "CONFLICT"
        (c.paths.root / "runtime" / STATE_FILE).write_text(
            '{"status":"RESTORING"}', encoding="utf-8"
        )
        try:
            status, body = get()
            assert status == 409 and body["error"]["code"] == "CONFLICT"
            assert "Restore maintenance" in body["error"]["message"]
        finally:
            (c.paths.root / "runtime" / STATE_FILE).unlink()
        assert get()[0] == 200
    assert snapshot(c) == before and not c.open_connections
    drain(c.paths.root, 0.1)
    assert not list((c.paths.root / "runtime" / "data-leases").glob("*"))
