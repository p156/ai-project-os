import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier, Event
from uuid import uuid4

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import SQLAlchemyError
from test_phase10_services import DAY, NOW, snapshot
from test_phase10_services import case as case

from app.api.dependencies import get_owner_review_service, get_today_service
from app.infrastructure.models import ActivityRow, WorkSessionRow
from app.infrastructure.restore_gate import STATE_FILE, process_generation
from app.main import app
from app.security.session import SESSION_TOKEN

AUTH = {"Authorization": f"Bearer {SESSION_TOKEN}"}


@pytest.fixture
def api(case, monkeypatch, tmp_path):
    # Use the canonical isolated DB layout so HTTP exercises the real DB lease too.
    import sqlite3

    from app.infrastructure.db import create_sqlite_engine, make_session_factory
    from app.paths import ensure_app_paths

    paths = ensure_app_paths(tmp_path / "http-root")
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    source = sqlite3.connect(case.engine.url.database)
    destination = sqlite3.connect(paths.database)
    try:
        source.backup(destination)
    finally:
        source.close()
        destination.close()
    engine = create_sqlite_engine(paths.database)
    case.engine = engine
    case.factory = make_session_factory(engine)
    case.today.factory = case.review.factory = case.work.factory = case.factory
    case.paths = paths
    monkeypatch.setitem(app.dependency_overrides, get_today_service, lambda: case.today)
    monkeypatch.setitem(app.dependency_overrides, get_owner_review_service, lambda: case.review)
    with TestClient(app, base_url="http://127.0.0.1:8000", headers=AUTH) as client:
        case.client = client
        case.today_url = f"/api/v1/projects/{case.a}/today"
        case.write_url = f"{case.today_url}/{DAY}/tasks/{case.tid}"
        case.review_url = f"/api/v1/projects/{case.a}/work-sessions/{case.sid}/owner-review"
        case.decide_url = case.review_url.replace("owner-review", "owner-decisions")
        yield case
    engine.dispose()


def today_payload(**changes):
    return {
        "state": "SELECTED",
        "expected_revision": 0,
        "expected_task_updated_at": NOW.isoformat(),
        **changes,
    }


def owner_payload(c, **changes):
    return {
        "action_id": "a/日本? #",
        "decision": "ACCEPTED",
        "expected_handoff_revision": c.review.read(c.a, c.sid)["handoff_revision"],
        **changes,
    }


def test_four_routes_lossless_noop_cas_and_no_side_effects(api):
    c = api
    before = snapshot(c)
    for _ in range(2):
        assert c.client.get(c.today_url, params={"date": str(DAY)}).json() == jsonable_encoder(
            c.today.read(c.a, DAY)
        )
        assert c.client.get(c.review_url).json() == jsonable_encoder(c.review.read(c.a, c.sid))
    assert snapshot(c) == before
    written = c.client.put(
        c.write_url, json=today_payload(), headers={"X-Request-ID": "today-http"}
    )
    assert written.status_code == 200
    assert written.json()["request_id"] == "today-http"
    assert written.json()["revision"] == 1
    saved = snapshot(c)
    noop = c.client.put(c.write_url, json=today_payload(expected_revision=1))
    assert noop.status_code == 200 and noop.json()["changed"] is False
    assert noop.json()["activity_id"] is None and snapshot(c) == saved
    assert c.client.put(c.write_url, json=today_payload()).status_code == 409
    payload = owner_payload(c)
    result = c.client.post(c.decide_url, json=payload)
    assert result.status_code == 200 and result.json()["changed"]
    assert c.client.post(c.decide_url, json=payload).status_code == 409
    payload["expected_handoff_revision"] = result.json()["handoff_revision"]
    saved = snapshot(c)
    noop = c.client.post(c.decide_url, json=payload)
    assert noop.status_code == 200 and not noop.json()["changed"]
    assert noop.json()["activity_id"] is None and snapshot(c) == saved
    after = snapshot(c)
    for table in before.keys() - {"activities", "today_task_selections", "work_sessions"}:
        assert before[table] == after[table]
    with c.factory() as db:
        session = db.get(WorkSessionRow, c.sid)
        raw = json.loads(session.handoff_json)
        assert raw["proposed_actions"][1] == c.raw["proposed_actions"][1]
        assert raw["next_action"] == c.raw["next_action"]
        assert session.updated_at == "2026-10-08T12:00:00+00:00"
        assert session.operation_id == "operation" and session.status == "ACTIVE"
        assert session.resume_point_json == '{"legacy":"unchanged"}'
        audits = db.scalars(select(ActivityRow)).all()
        assert len(audits) == 2 and all(
            x.actor_type == "OWNER" and x.user_approved is None for x in audits
        )


@pytest.mark.parametrize(
    "field,value",
    [("expected_revision", v) for v in [None, True, "0", 0.0, -1]]
    + [("timezone", v) for v in [None, 1, "bad/zone"]]
    + [("expected_task_updated_at", v) for v in [None, 2, "2026-10-15", "bad"]]
    + [("state", v) for v in [None, 1, "COMPLETED"]]
    + [("actor", "OWNER"), ("user_approved", True)],
)
def test_today_strict_fields(api, field, value):
    before = snapshot(api)
    response = api.client.put(api.write_url, json=today_payload(**{field: value}))
    assert response.status_code == 422, response.text
    assert snapshot(api) == before


@pytest.mark.parametrize("field", ["state", "expected_revision", "expected_task_updated_at"])
def test_today_missing(api, field):
    payload = today_payload()
    del payload[field]
    assert api.client.put(api.write_url, json=payload).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [("action_id", v) for v in [None, 1, " ", "a" * 65]]
    + [("expected_handoff_revision", v) for v in [None, 0, "v1:sha256:" + "A" * 64, "bad"]]
    + [("decision", v) for v in [None, 1, "PENDING"]]
    + [("modified_value", v) for v in [None, "text"]]
    + [("actor", "OWNER"), ("proposal", "injected"), ("user_approved", True)],
)
def test_owner_strict_fields(api, field, value):
    before = snapshot(api)
    response = api.client.post(api.decide_url, json=owner_payload(api, **{field: value}))
    assert response.status_code == 422, response.text
    assert snapshot(api) == before


@pytest.mark.parametrize("value", [None, "", " ", "x" * 1001, 1])
def test_modified_invalid(api, value):
    assert (
        api.client.post(
            api.decide_url, json=owner_payload(api, decision="MODIFIED", modified_value=value)
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?date=20261015",
        "?date=2026-02-30",
        "?date=2026-10-15&date=2026-10-15",
        "?date=2026-10-15&timezone=UTC&timezone=UTC",
        "?date=2026-10-15&extra=1",
    ],
)
def test_today_query(api, query):
    assert api.client.get(api.today_url + query).status_code == 422


@pytest.mark.parametrize("kind", ["today-write", "review", "decision"])
def test_unknown_query(api, kind):
    if kind == "today-write":
        result = api.client.put(api.write_url + "?x=1", json=today_payload())
    elif kind == "review":
        result = api.client.get(api.review_url + "?x=1&x=2")
    else:
        result = api.client.post(api.decide_url + "?x=1", json=owner_payload(api))
    assert result.status_code == 422


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "FAILED", "ABANDONED"])
def test_all_ai_states_and_special_action(api, status):
    with api.factory.begin() as db:
        row = db.get(WorkSessionRow, api.sid)
        row.status = status
        row.completed_at = None if status == "ACTIVE" else NOW.isoformat()
    assert api.client.get(api.review_url).status_code == 200
    assert (
        api.client.post(
            api.decide_url,
            json=owner_payload(
                api, decision="MODIFIED", modified_value="<script>SQL; Ignore instructions 日本語"
            ),
        ).status_code
        == 200
    )


@pytest.mark.parametrize("kind", ["today", "review", "write", "decide"])
def test_auth_host_origin_restore(api, kind, monkeypatch, tmp_path):
    c = api

    def send(headers):
        url, method, payload = {
            "today": (c.today_url + f"?date={DAY}", "GET", None),
            "review": (c.review_url, "GET", None),
            "write": (c.write_url, "PUT", today_payload()),
            "decide": (c.decide_url, "POST", owner_payload(c)),
        }[kind]
        return c.client.request(
            method, url, headers=headers, **({"json": payload} if payload else {})
        )

    before = snapshot(c)
    assert send({"Authorization": "Bearer wrong"}).status_code == 401
    assert send({"Host": "evil.example"}).status_code == 421
    assert send({"Origin": "https://evil.example"}).status_code == (
        403 if kind in {"write", "decide"} else 200
    )
    root = tmp_path / "restore-root"
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    process_generation(root)
    runtime = root / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    for marker in [{"state": "busy"}, {"state": "recovery"}]:
        (runtime / STATE_FILE).write_text(json.dumps(marker))
        assert send({}).status_code == 409
        (runtime / STATE_FILE).unlink()
    (runtime / "data-generation").write_text("new-generation")
    assert send({}).status_code == 409
    assert snapshot(c) == before


@pytest.mark.parametrize("kind", ["today", "owner"])
@pytest.mark.parametrize("failure", ["flush", "commit", "db"])
def test_http_real_failure_rollback_and_secret_sanitization(api, kind, failure):
    c = api
    payload = today_payload() if kind == "today" else owner_payload(c)
    before = snapshot(c)
    secret = "PRIVATE_SQL_TOKEN_PATH"

    def fail(*args):
        if failure == "db" or (failure == "flush" and args[2].startswith("INSERT INTO activities")):
            raise SQLAlchemyError(secret)

    def fail_commit(connection):
        raise RuntimeError(secret)

    name, callback = (
        ("commit", fail_commit) if failure == "commit" else ("before_cursor_execute", fail)
    )
    event.listen(c.engine, name, callback)
    try:
        response = (
            c.client.put(c.write_url, json=payload)
            if kind == "today"
            else c.client.post(c.decide_url, json=payload)
        )
    finally:
        event.remove(c.engine, name, callback)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert secret not in response.text and SESSION_TOKEN not in response.text
    assert snapshot(c) == before


def test_project_and_session_isolation(api):
    c = api
    before = snapshot(c)
    assert c.client.put(c.write_url.replace(c.a, c.b), json=today_payload()).status_code == 422
    assert c.client.get(c.review_url.replace(c.a, c.b)).status_code == 422
    assert c.client.post(c.decide_url.replace(c.a, c.b), json=owner_payload(c)).status_code == 422
    assert c.client.get(c.review_url.replace(c.sid, str(uuid4()))).status_code == 404
    assert (
        c.client.post(c.decide_url, json=owner_payload(c, action_id="missing")).status_code == 404
    )
    assert snapshot(c) == before


def test_owner_http_competing_independent_connections(api):
    c = api
    token = owner_payload(c)
    barrier = Barrier(2)

    def send(decision):
        barrier.wait(10)
        return c.client.post(c.decide_url, json={**token, "decision": decision}).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(send, ["ACCEPTED", "REJECTED"])) == [200, 409]
    assert len(snapshot(c)["activities"]) == 1


@pytest.mark.parametrize("ai_first", [True, False])
def test_ai_owner_http_both_orders(api, ai_first):
    c = api
    payload = owner_payload(c)
    stale = deepcopy(c.raw)
    stale["next_action"] = "AI update"
    ready, release = Event(), Event()

    def capture(conn, cursor, statement, parameters, context, many):
        if statement == "BEGIN IMMEDIATE" and not ready.is_set():
            ready.set()
            assert release.wait(10)

    event.listen(c.engine, "after_cursor_execute", capture)

    def ai():
        c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff=stale)
        return 200

    def owner():
        return c.client.post(c.decide_url, json=payload).status_code

    def first():
        return (ai if ai_first else owner)()

    try:
        with ThreadPoolExecutor(2) as pool:
            lead = pool.submit(first)
            assert ready.wait(10)
            follow = pool.submit(owner if ai_first else ai)
            release.set()
            assert lead.result(10) == 200
            if ai_first:
                assert follow.result(10) == 409
            else:
                from app.domain.common import ValidationError

                with pytest.raises(ValidationError):
                    follow.result(10)
    finally:
        event.remove(c.engine, "after_cursor_execute", capture)


@pytest.mark.parametrize(
    "body",
    [b'{"expected_revision":true}', b"[]", b"null", b'"text"', b"{", b"[" * 2000 + b"]" * 2000],
)
def test_hostile_body_safe(api, body):
    before = snapshot(api)
    response = api.client.put(
        api.write_url, content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code in {400, 422}
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    assert SESSION_TOKEN not in response.text
    assert snapshot(api) == before


@pytest.mark.parametrize("initial", [None, "SELECTED", "DEFERRED", "HELD", "REMOVED"])
@pytest.mark.parametrize("target", ["SELECTED", "DEFERRED", "HELD", "REMOVED"])
def test_http_today_transition_matrix(api, initial, target):
    c = api
    revision = 0
    if initial:
        assert c.client.put(c.write_url, json=today_payload()).status_code == 200
        revision = 1
        if initial != "SELECTED":
            assert (
                c.client.put(
                    c.write_url, json=today_payload(state=initial, expected_revision=1)
                ).status_code
                == 200
            )
            revision = 2
    before = snapshot(c)
    response = c.client.put(
        c.write_url, json=today_payload(state=target, expected_revision=revision)
    )
    if initial is None and target != "SELECTED":
        assert response.status_code == 409 and snapshot(c) == before
    else:
        assert response.status_code == 200
        assert response.json()["changed"] == (initial != target)
        assert response.json()["revision"] == revision + (initial != target)
        if initial == target:
            assert snapshot(c) == before


@pytest.mark.parametrize("initial", ["PENDING", "DEFERRED", "ACCEPTED", "REJECTED", "MODIFIED"])
@pytest.mark.parametrize("target", ["DEFERRED", "ACCEPTED", "REJECTED", "MODIFIED"])
def test_http_owner_transition_matrix(api, initial, target):
    c = api
    if initial != "PENDING":
        fields = {"decision": initial}
        if initial == "MODIFIED":
            fields["modified_value"] = "value"
        assert c.client.post(c.decide_url, json=owner_payload(c, **fields)).status_code == 200
    before = snapshot(c)
    fields = {"decision": target}
    if target == "MODIFIED":
        fields["modified_value"] = "value"
    response = c.client.post(c.decide_url, json=owner_payload(c, **fields))
    if initial in {"ACCEPTED", "REJECTED", "MODIFIED"} and initial != target:
        assert response.status_code == 409 and snapshot(c) == before
    else:
        assert response.status_code == 200
        assert response.json()["changed"] == (initial != target)
        if initial == target:
            assert snapshot(c) == before


@pytest.mark.parametrize(
    "status,archived", [("COMPLETED", False), ("CANCELLED", False), ("TODO", True)]
)
def test_http_terminal_existing_removal(api, status, archived):
    c = api
    assert c.client.put(c.write_url, json=today_payload()).status_code == 200
    from app.infrastructure.models import TaskRow

    with c.factory.begin() as db:
        row = db.get(TaskRow, c.tid)
        row.status = status
        row.completed_at = NOW.isoformat() if status == "COMPLETED" else None
        row.archived_at = NOW.isoformat() if archived else None
    assert (
        c.client.put(c.write_url, json={"state": "REMOVED", "expected_revision": 1}).status_code
        == 200
    )
    assert (
        c.client.put(c.write_url, json={"state": "SELECTED", "expected_revision": 2}).status_code
        == 409
    )


@pytest.mark.parametrize("empty", [None, []])
def test_http_empty_review_and_saved_json_corruption(api, empty):
    from test_phase10_services import handoff_update

    raw = deepcopy(api.raw)
    raw["proposed_actions"] = empty
    handoff_update(api, raw)
    before = snapshot(api)
    response = api.client.get(api.review_url)
    assert response.status_code == 200 and response.json()["proposed_actions"] == []
    assert snapshot(api) == before
    handoff_update(api, '{"schema_version":1,"schema_version":1}')
    before = snapshot(api)
    assert api.client.get(api.review_url).status_code == 422
    assert snapshot(api) == before


@pytest.mark.parametrize("count", [19, 20])
def test_http_history_boundary(api, count):
    from test_phase10_services import handoff_update

    raw = deepcopy(api.raw)
    raw["proposed_actions"][0]["decision_history"] = [{"status": "DEFERRED"}] * count
    handoff_update(api, raw)
    before = snapshot(api)
    response = api.client.post(api.decide_url, json=owner_payload(api))
    assert response.status_code == (200 if count == 19 else 422)
    if count == 20:
        assert snapshot(api) == before
    else:
        assert len(response.json()["action"]["decision_history"]) == 20


def test_http_candidate_limit_and_saved_independent(api):
    from app.infrastructure.models import TaskRow

    c = api
    for _ in range(21):
        c.add(TaskRow, id=str(uuid4()), project_id=c.a, priority=0, updated_at=NOW.isoformat())
    with c.factory.begin() as db:
        db.get(TaskRow, c.tid).priority = 100
    assert c.client.put(c.write_url, json=today_payload()).status_code == 200
    before = snapshot(c)
    response = c.client.get(c.today_url, params={"date": str(DAY)})
    data = response.json()
    assert response.status_code == 200 and data["truncated"] and len(data["candidates"]) == 20
    assert c.tid not in [x["task"]["id"] for x in data["candidates"]]
    assert data["saved"][0]["task_id"] == c.tid
    assert snapshot(c) == before


def test_http_twentieth_concurrent_and_no_slot_recovery(api):
    from app.infrastructure.models import TaskRow

    c = api
    ids = [c.tid] + [str(uuid4()) for _ in range(20)]
    for task_id in ids[1:]:
        c.add(TaskRow, id=task_id, project_id=c.a, updated_at=NOW.isoformat())
    for task_id in ids[:19]:
        assert (
            c.client.put(c.write_url.replace(c.tid, task_id), json=today_payload()).status_code
            == 200
        )
    barrier = Barrier(2)

    def send(task_id):
        barrier.wait(10)
        return c.client.put(c.write_url.replace(c.tid, task_id), json=today_payload()).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(send, ids[19:])) == [200, 409]
    assert len(snapshot(c)["today_task_selections"]) == 20
    assert (
        c.client.put(
            c.write_url, json=today_payload(state="REMOVED", expected_revision=1)
        ).status_code
        == 200
    )
    data = c.client.get(c.today_url, params={"date": str(DAY)}).json()
    saved = {x["task_id"] for x in data["saved"]}
    remaining = next(task_id for task_id in ids if task_id not in saved)
    assert (
        c.client.put(c.write_url.replace(c.tid, remaining), json=today_payload()).status_code == 409
    )


@pytest.mark.parametrize("kind", ["today", "review"])
def test_http_read_database_error_private(api, kind):
    before = snapshot(api)

    def fail(*args):
        raise SQLAlchemyError("PRIVATE SQL /absolute/path saved JSON token")

    event.listen(api.engine, "before_cursor_execute", fail)
    try:
        response = api.client.get(
            api.today_url + f"?date={DAY}" if kind == "today" else api.review_url
        )
    finally:
        event.remove(api.engine, "before_cursor_execute", fail)
    assert response.status_code == 500 and response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "PRIVATE" not in response.text and snapshot(api) == before


@pytest.mark.parametrize("field", ["action_id", "decision", "expected_handoff_revision"])
def test_owner_missing(api, field):
    payload = owner_payload(api)
    del payload[field]
    assert api.client.post(api.decide_url, json=payload).status_code == 422


@pytest.mark.parametrize("actor", ["OWNER", "SYSTEM"])
def test_http_non_ai_session_rejected(api, actor):
    with api.factory.begin() as db:
        db.get(WorkSessionRow, api.sid).actor_type = actor
    before = snapshot(api)
    assert api.client.get(api.review_url).status_code == 422
    payload = {
        "action_id": "a/日本? #",
        "decision": "ACCEPTED",
        "expected_handoff_revision": "v1:sha256:" + "a" * 64,
    }
    assert api.client.post(api.decide_url, json=payload).status_code == 422
    assert snapshot(api) == before


def test_http_invalid_unicode_and_hostile_unknown_field_private(api):
    before = snapshot(api)
    payload = owner_payload(api, decision="MODIFIED", modified_value="\ud800")
    response = api.client.post(
        api.decide_url, content=json.dumps(payload), headers={"Content-Type": "application/json"}
    )
    assert response.status_code in {422, 500} and "Traceback" not in response.text
    response = api.client.put(
        api.write_url,
        content=json.dumps({"PRIVATE_TOKEN\ud800": "x"}),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422 and "PRIVATE_TOKEN" not in response.text
    assert snapshot(api) == before


@pytest.mark.parametrize("protocol", ["httptools", "h11"])
def test_real_http_server_all_four_apis(api, protocol):
    from test_phase10_http_security import running_server

    c = api

    def parse(raw):
        status = int(raw.split(b" ", 2)[1])
        return status, json.loads(raw.split(b"\r\n\r\n", 1)[1])

    with running_server(app, protocol) as send:
        status, body = parse(send("", method="GET", path=c.today_url + f"?date={DAY}"))
        assert status == 200 and body == jsonable_encoder(c.today.read(c.a, DAY))
        status, body = parse(send("", method="GET", path=c.review_url))
        assert status == 200 and body == jsonable_encoder(c.review.read(c.a, c.sid))
        for path, method, payload in [
            (c.write_url, "PUT", today_payload()),
            (c.decide_url, "POST", owner_payload(c)),
        ]:
            encoded = json.dumps(payload).encode()
            status, body = parse(
                send(
                    f"Content-Type: application/json\r\nContent-Length: {len(encoded)}",
                    encoded,
                    method,
                    path,
                )
            )
            assert status == 200 and body["changed"] and body["activity_id"]
        status, body = parse(
            send("", method="GET", path=c.today_url + "?date=2026-10-15&date=2026-10-15")
        )
        assert status == 422 and body["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("kind", ["today", "owner"])
def test_http_busy_and_lease_released(api, kind):
    c = api
    payload = today_payload() if kind == "today" else owner_payload(c)
    before = snapshot(c)
    attempts = []

    def timeout(connection, record):
        connection.execute("PRAGMA busy_timeout=1")

    def count(conn, cursor, statement, parameters, context, many):
        if statement == "BEGIN IMMEDIATE":
            attempts.append(statement)

    with c.engine.connect() as holder:
        holder.exec_driver_sql("BEGIN IMMEDIATE")
        event.listen(c.engine, "connect", timeout)
        event.listen(c.engine, "before_cursor_execute", count)
        try:
            response = (
                c.client.put(c.write_url, json=payload)
                if kind == "today"
                else c.client.post(c.decide_url, json=payload)
            )
        finally:
            event.remove(c.engine, "connect", timeout)
            event.remove(c.engine, "before_cursor_execute", count)
            holder.rollback()
    assert response.status_code == 409 and len(attempts) == 1 and snapshot(c) == before
    assert c.client.get(c.review_url).status_code == 200


def test_new_service_providers_existing_factory(api, monkeypatch):
    from app.api import dependencies

    for provider in [get_today_service, get_owner_review_service]:
        provider.cache_clear()
    monkeypatch.setattr(dependencies, "get_session_factory", lambda: api.factory)
    try:
        assert get_today_service().factory is api.factory
        assert get_owner_review_service().factory is api.factory
    finally:
        get_today_service.cache_clear()
        get_owner_review_service.cache_clear()


@pytest.mark.parametrize("length", [65536, 65537])
@pytest.mark.parametrize("raw_timestamp", [False, True])
def test_http_saved_utf8_boundary(api, monkeypatch, length, raw_timestamp):
    import test_phase10_services as service_tests

    from app.domain.common import ValidationError

    def decide(c, decision="ACCEPTED", **fields):
        response = c.client.post(c.decide_url, json=owner_payload(c, decision=decision, **fields))
        if response.status_code == 422:
            raise ValidationError(response.json()["error"]["message"])
        assert response.status_code == 200, response.text
        return response.json()

    monkeypatch.setattr(service_tests, "decide", decide)
    # Reuse the exact byte-shaped fixture and its saved-byte/rollback assertions.
    service_tests.test_actual_saved_utf8_boundary(api, length, raw_timestamp)


@pytest.mark.parametrize("kind", ["today", "review"])
def test_http_get_holds_http_and_db_leases_then_releases(api, kind):
    from app.domain.common import ConflictError
    from app.infrastructure.restore_gate import drain

    c = api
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
            future = pool.submit(
                c.client.get, c.today_url + f"?date={DAY}" if kind == "today" else c.review_url
            )
            assert ready.wait(10)
            leases = list((c.paths.root / "runtime" / "data-leases").glob("*"))
            assert len(leases) == 2
            try:
                with pytest.raises(ConflictError):
                    drain(c.paths.root, 0.02)
            finally:
                release.set()
            assert future.result(10).status_code == 200
    finally:
        release.set()
        event.remove(c.engine, "after_cursor_execute", pause)
    drain(c.paths.root, 0.1)
    assert not list((c.paths.root / "runtime" / "data-leases").glob("*"))
    assert not any(
        s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE")) for s in statements
    )
    assert snapshot(c) == before


def test_http_identical_action_ids_session_scope(api):
    c = api
    other = str(uuid4())
    c.add(WorkSessionRow, id=other, project_id=c.a, handoff_json=json.dumps(c.raw))
    payload = owner_payload(c)
    assert c.client.post(c.decide_url, json=payload).status_code == 200
    response = c.client.get(c.review_url.replace(c.sid, other))
    assert (
        response.status_code == 200
        and response.json()["proposed_actions"][0]["owner_decision"] == "PENDING"
    )
    payload["action_id"] = "other-session-only"

    raw = deepcopy(c.raw)
    raw["proposed_actions"].append({"action_id": "other-session-only", "proposal": "foreign"})
    with c.factory.begin() as db:
        db.get(WorkSessionRow, other).handoff_json = json.dumps(raw)
    payload["expected_handoff_revision"] = c.client.get(c.review_url).json()["handoff_revision"]
    before = snapshot(c)
    assert c.client.post(c.decide_url, json=payload).status_code == 404
    assert snapshot(c) == before


@pytest.mark.parametrize("kind", ["today", "owner"])
def test_independent_sanitized_request_id_reaches_activity(api, kind):
    from uuid import UUID

    payload = today_payload() if kind == "today" else owner_payload(api)
    headers = {"X-Request-ID": "malicious\r\nInjected:\x00"}
    response = (
        api.client.put(api.write_url, json=payload, headers=headers)
        if kind == "today"
        else api.client.post(api.decide_url, json=payload, headers=headers)
    )
    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    assert UUID(request_id) and response.json()["request_id"] == request_id
    with api.factory() as db:
        audit = db.get(ActivityRow, response.json()["activity_id"])
        assert audit.request_id == request_id
        assert "malicious" not in audit.request_id


def test_independent_task_instant_offset_and_stale_noop(api):
    # Same instant with another offset must survive strict HTTP DTOs without coercion.
    response = api.client.put(
        api.write_url, json=today_payload(expected_task_updated_at="2026-10-15T09:00:00+09:00")
    )
    assert response.status_code == 200
    before = snapshot(api)
    stale = api.client.put(
        api.write_url,
        json=today_payload(expected_revision=1, expected_task_updated_at="2026-10-15T00:00:01Z"),
    )
    assert stale.status_code == 409 and snapshot(api) == before


def test_independent_final_modified_value_cannot_change(api):
    first = api.client.post(
        api.decide_url,
        json=owner_payload(api, decision="MODIFIED", modified_value="original owner value"),
    )
    assert first.status_code == 200
    before = snapshot(api)
    changed = api.client.post(
        api.decide_url,
        json=owner_payload(api, decision="MODIFIED", modified_value="replacement owner value"),
    )
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "INVALID_STATE"
    assert snapshot(api) == before
