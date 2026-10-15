"""Pre-implementation characterization of existing shared HTTP boundaries.

These assertions verify the approved boundary repairs.
No application database or restore gate is used.
"""

import socket
import threading
import time
from contextlib import contextmanager
from uuid import UUID

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.api.middleware import LocalHTTPSecurityMiddleware, RequestIdMiddleware
from app.security.session import MAX_JSON_BODY_BYTES, SESSION_TOKEN


def probe_client():
    app = FastAPI()
    app.state.received_sizes = []
    app.add_middleware(LocalHTTPSecurityMiddleware)
    app.add_middleware(RequestIdMiddleware)

    @app.put("/api/v1/probe")
    @app.post("/api/v1/probe")
    async def probe(request: Request):
        size = len(await request.body())
        app.state.received_sizes.append(size)
        return {"received_bytes": size}

    @app.get("/api/v1/probe")
    async def read_probe():
        return {"ok": True}

    return TestClient(app, base_url="http://127.0.0.1:8000")


def test_reproduce_underreported_content_length_bypass():
    with probe_client() as client:
        response = client.post(
            "/api/v1/probe",
            content=b" " * (MAX_JSON_BODY_BYTES + 1),
            headers={
                "Authorization": f"Bearer {SESSION_TOKEN}",
                "Content-Type": "application/json",
                "Content-Length": "1",
            },
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"


def test_reproduce_negative_content_length_accepted():
    with probe_client() as client:
        response = client.post(
            "/api/v1/probe",
            content=b"{}",
            headers={
                "Authorization": f"Bearer {SESSION_TOKEN}",
                "Content-Type": "application/json",
                "Content-Length": "-1",
            },
        )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CONTENT_LENGTH"


def test_reproduce_whitespace_request_id_reflected_on_early_error():
    with probe_client() as client:
        response = client.get("/api/v1/probe", headers={"X-Request-ID": "   "})
    assert response.status_code == 401
    assert UUID(response.headers["X-Request-ID"])
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_reproduce_huge_request_id_reflected_on_early_error():
    request_id = "x" * 100_000
    with probe_client() as client:
        response = client.get("/api/v1/probe", headers={"X-Request-ID": request_id})
    assert response.status_code == 401
    assert UUID(response.headers["X-Request-ID"])
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_reproduce_control_characters_reflected_on_early_error():
    request_id = "probe\r\nInjected: value\x00"
    with probe_client() as client:
        response = client.get("/api/v1/probe", headers={"X-Request-ID": request_id})
    assert response.status_code == 401
    assert UUID(response.headers["X-Request-ID"])
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


@contextmanager
def running_server(app, protocol="auto"):
    previous_port = getattr(app.state, "local_http_port", None)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    app.state.local_http_port = port
    server = uvicorn.Server(
        uvicorn.Config(app, log_level="critical", lifespan="off", http=protocol)
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline
        time.sleep(0.01)

    def send(headers, body=b"", method="POST", path="/api/v1/probe", authorization=None):
        auth = f"Bearer {SESSION_TOKEN}".encode() if authorization is None else authorization
        raw = (
            f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n".encode()
            + b"Authorization: "
            + auth
            + b"\r\nConnection: close\r\n"
            + (headers + "\r\n\r\n").encode()
            + body
        )
        with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
            connection.sendall(raw)
            result = bytearray()
            while True:
                try:
                    chunk = connection.recv(65536)
                except ConnectionResetError:
                    # Windows resets when the server closes with unframed tail unread.
                    break
                if not chunk:
                    break
                result.extend(chunk)
        return bytes(result)

    send.protocol = protocol
    send.downstream_sizes = getattr(app.state, "received_sizes", [])
    try:
        yield send
    finally:
        server.should_exit = True
        thread.join(10)
        sock.close()
        if previous_port is None:
            del app.state.local_http_port
        else:
            app.state.local_http_port = previous_port
        assert not thread.is_alive()


@pytest.fixture(params=["httptools", "h11"])
def live_server(request):
    with running_server(probe_client().app, request.param) as send:
        yield send


def test_live_server_size_and_framing(live_server):
    maximum = MAX_JSON_BODY_BYTES
    response = live_server(
        f"Content-Length: {maximum}\r\nContent-Type: application/json", b" " * maximum
    )
    assert response.startswith(b"HTTP/1.1 200")
    assert str(maximum).encode() in response
    assert live_server(f"Content-Length: {maximum + 1}").startswith(b"HTTP/1.1 413")
    assert live_server("Content-Length: -1", b"{}").startswith(b"HTTP/1.1 400")
    # Chunk framing lets the real server deliver more than 1 MiB without a declared length.
    body = f"{maximum + 1:x}\r\n".encode() + b"x" * (maximum + 1) + b"\r\n0\r\n\r\n"
    assert live_server("Transfer-Encoding: chunked", body).startswith(b"HTTP/1.1 413")
    assert live_server("Content-Type: application/json", method="GET").startswith(b"HTTP/1.1 411")


def test_live_server_request_id(live_server):
    response = live_server("X-Request-ID: " + "x" * 101, method="GET")
    assert response.startswith(b"HTTP/1.1 200")
    request_id = next(
        line.split(b": ", 1)[1]
        for line in response.split(b"\r\n")
        if line.lower().startswith(b"x-request-id:")
    )
    assert UUID(request_id.decode())
    assert live_server("X-Request-ID: normal", method="GET").count(b"normal") == 1
    # HTTP parser rejects a negative length before middleware; invalid NUL is also rejected.
    assert live_server("X-Request-ID: a\x00b", method="GET").startswith(b"HTTP/1.1 400")


@pytest.mark.parametrize("length", ["-1", "+2", "2.0", "1,1", "1e2", "x", "9" * 5000])
def test_strict_length(length):
    with probe_client() as client:
        response = client.post(
            "/api/v1/probe",
            content=b"{}",
            headers={"Authorization": f"Bearer {SESSION_TOKEN}", "Content-Length": length},
        )
    assert response.status_code == (413 if length.isdecimal() else 400)


def test_duplicate_length_and_small_mismatch():
    with probe_client() as client:
        for length in ("1", "3"):
            response = client.post(
                "/api/v1/probe",
                content=b"{}",
                headers={"Authorization": f"Bearer {SESSION_TOKEN}", "Content-Length": length},
            )
            assert response.status_code == 400
        response = client.post(
            "/api/v1/probe",
            content=b"{}",
            headers=[
                ("Authorization", f"Bearer {SESSION_TOKEN}"),
                ("Content-Length", "2"),
                ("Content-Length", "2"),
            ],
        )
        assert response.status_code == 400


def test_live_underreported_and_duplicate_length(live_server):
    response = live_server("Content-Length: 1", b"x" * (MAX_JSON_BODY_BYTES + 1))
    # Keep the original httptools expectation. h11 rejects the unframed tail first.
    if live_server.protocol == "httptools":
        assert response.startswith(b"HTTP/1.1 200")
        assert b'"received_bytes":1}' in response
    else:
        assert response.startswith(b"HTTP/1.1 400")
    assert all(size <= 1 for size in live_server.downstream_sizes)
    response = live_server("Content-Length: 2\r\nContent-Length: 3", b"{}")
    assert response.startswith(b"HTTP/1.1 400")
    response = live_server("X-Request-ID: " + "x" * 100_000, method="GET")
    assert response.startswith((b"HTTP/1.1 200", b"HTTP/1.1 400"))
    if response.startswith(b"HTTP/1.1 200"):
        assert b"x" * 101 not in response


def test_restarted_process_old_token_rejected_and_new_token_accepted(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    env = dict(os.environ)
    env["PYTHONPATH"] = (
        str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get("PYTHONPATH", "")
    )
    env["AI_PROJECT_OS_DATA_DIR"] = str(tmp_path / "restarted-root")
    env["TEST_PREVIOUS_PROCESS_TOKEN"] = SESSION_TOKEN
    code = r"""
import os
from fastapi.testclient import TestClient
from app.main import app
from app.security.session import SESSION_TOKEN
old=os.environ.pop("TEST_PREVIOUS_PROCESS_TOKEN")
paths=[("GET","/api/v1/projects/not-uuid/today?date=2026-10-15",None),
       ("PUT","/api/v1/projects/not-uuid/today/2026-10-15/tasks/not-uuid",{}),
       ("GET","/api/v1/projects/not-uuid/work-sessions/not-uuid/owner-review",None),
       ("POST","/api/v1/projects/not-uuid/work-sessions/not-uuid/owner-decisions",{})]
with TestClient(app,base_url="http://127.0.0.1:8000") as c:
    for method,path,payload in paths:
        kwargs={"json":payload} if payload is not None else {}
        response=c.request(method,path,headers={"Authorization":"Bearer "+old},**kwargs)
        assert response.status_code==401
        response=c.request(method,path,headers={"Authorization":"Bearer "+SESSION_TOKEN},**kwargs)
        assert response.status_code==422
    response=c.get("/api/v1/health",headers={"Authorization":"Bearer "+SESSION_TOKEN})
    assert response.status_code==200
print("old-token: 4x401; new-token: 4x422; health: 200")
"""
    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert "old-token: 4x401" in result.stdout


def test_multipart_exception_requires_actual_media_type():
    with probe_client() as client:
        response = client.post(
            "/api/v1/probe",
            content=b"x" * (MAX_JSON_BODY_BYTES + 1),
            headers={
                "Authorization": f"Bearer {SESSION_TOKEN}",
                "Content-Length": "1",
                "Content-Type": "application/json; fake=multipart/form-data",
            },
        )
        assert response.status_code == 413
        response = client.post(
            "/api/v1/probe",
            content=b"x" * (MAX_JSON_BODY_BYTES + 1),
            headers={
                "Authorization": f"Bearer {SESSION_TOKEN}",
                "Content-Type": "multipart/form-data; boundary=existing-policy",
            },
        )
        assert response.status_code == 200


def asgi_framing_probe(chunks, framing=(), content_type=b"application/octet-stream"):
    """Drive the shared boundary directly: parsers cannot hide invalid framing here."""
    import asyncio
    import hashlib
    import json
    from types import SimpleNamespace

    headers = [
        (b"host", b"127.0.0.1:8000"),
        (b"authorization", f"Bearer {SESSION_TOKEN}".encode()),
        (b"content-type", content_type),
        *framing,
    ]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/probe",
        "scheme": "http",
        "query_string": b"",
        "headers": headers,
        "app": SimpleNamespace(state=SimpleNamespace(local_http_port=8000)),
        "state": {"request_id": "independent-review"},
    }
    messages = [{"type": "http.request", "body": body, "more_body": True} for body in chunks]
    if messages and messages[-1]["body"] is None:
        messages[-1] = {"type": "http.disconnect"}
    elif messages:
        messages[-1]["more_body"] = False
    else:
        messages = [{"type": "http.request", "body": b"", "more_body": False}]
    sent, downstream = [], []

    async def receive():
        return messages.pop(0) if messages else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    async def app(scope, receive, send):
        body = bytearray()
        while True:
            message = await receive()
            body.extend(message["body"])
            if not message.get("more_body", False):
                break
        downstream.append(bytes(body))
        from starlette.responses import JSONResponse

        await JSONResponse({"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})(
            scope, receive, send
        )

    asyncio.run(LocalHTTPSecurityMiddleware(app)(scope, receive, send))
    status = next((m["status"] for m in sent if m["type"] == "http.response.start"), None)
    body = b"".join(m.get("body", b"") for m in sent)
    return status, json.loads(body) if body else None, downstream


@pytest.mark.parametrize("declared", [None, b"1", str(MAX_JSON_BODY_BYTES).encode()])
def test_independent_multichunk_overflow_never_calls_downstream(declared):
    framing = [] if declared is None else [(b"content-length", declared)]
    status, body, downstream = asgi_framing_probe([b"x" * 65536] * 16 + [b"x"], framing)
    assert status == 413 and body["error"]["code"] == "REQUEST_TOO_LARGE"
    assert downstream == []


@pytest.mark.parametrize("declared", [None, str(MAX_JSON_BODY_BYTES).encode()])
def test_independent_multichunk_exact_boundary_lossless(declared):
    import hashlib

    chunks = [bytes(range(256)) * 256] * 16
    framing = [] if declared is None else [(b"content-length", declared)]
    status, body, downstream = asgi_framing_probe(chunks, framing)
    assert status == 200 and body["bytes"] == MAX_JSON_BODY_BYTES
    assert downstream == [b"".join(chunks)]
    assert body["sha256"] == hashlib.sha256(b"".join(chunks)).hexdigest()


@pytest.mark.parametrize(
    "framing,expected",
    [
        ([(b"content-length", b"-1")], 400),
        ([(b"content-length", b"+2")], 400),
        ([(b"content-length", b" 2")], 400),
        ([(b"content-length", b"2 ")], 400),
        ([(b"content-length", b"2.0")], 400),
        ([(b"content-length", b"")], 400),
        ([(b"content-length", b"1")], 400),
        ([(b"content-length", b"3")], 400),
        ([(b"content-length", b"2"), (b"content-length", b"2")], 400),
        ([(b"content-length", b"2"), (b"transfer-encoding", b"chunked")], 400),
        ([], 411),
    ],
)
def test_independent_invalid_framing_never_calls_downstream(framing, expected):
    status, body, downstream = asgi_framing_probe([b"{", b"}"], framing, b"application/json")
    assert status == expected and downstream == []
    assert body["error"]["request_id"] == "independent-review"


def test_independent_stream_disconnect_does_not_start_mutation():
    status, body, downstream = asgi_framing_probe([b"partial", None])
    assert status is None and body is None and downstream == []


@pytest.mark.parametrize("method", ["GET", "POST", "PUT"])
@pytest.mark.parametrize("bad_request_id", [False, True])
@pytest.mark.parametrize("failure", [None, "auth", "length"])
def test_independent_request_id_on_success_and_early_errors(method, bad_request_id, failure):
    value = "safe-compatible-request" if not bad_request_id else "untrusted\r\nInjected:\x00"
    headers = {"Authorization": f"Bearer {SESSION_TOKEN}", "X-Request-ID": value}
    if failure == "auth":
        headers["Authorization"] = "Bearer wrong"
    if failure == "length":
        headers["Content-Length"] = "-1"
    with probe_client() as client:
        response = client.request(method, "/api/v1/probe", content=b"{}", headers=headers)
    assert response.status_code == {None: 200, "auth": 401, "length": 400}[failure]
    request_id = response.headers["X-Request-ID"]
    if bad_request_id:
        assert UUID(request_id) and value not in response.text
    else:
        assert request_id == value
    if failure:
        assert response.json()["error"]["request_id"] == request_id


def test_independent_duplicate_request_id_is_replaced():
    with probe_client() as client:
        response = client.get(
            "/api/v1/probe", headers=[("X-Request-ID", "first"), ("X-Request-ID", "second")]
        )
    assert response.status_code == 401
    assert UUID(response.headers["X-Request-ID"])
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize("boundary", ["bearer", "origin"])
def test_independent_malformed_auth_input_uses_existing_rejection_policy(boundary):
    headers = [(b"authorization", f"Bearer {SESSION_TOKEN}".encode())]
    if boundary == "bearer":
        headers = [(b"authorization", b"Bearer \xe9")]
    else:
        headers.append((b"origin", b"http://["))
    with probe_client() as client:
        response = client.post("/api/v1/probe", content=b"{}", headers=headers)
    expected = 401 if boundary == "bearer" else 403
    assert response.status_code == expected
    assert response.json()["error"]["code"] == (
        "UNAUTHORIZED" if boundary == "bearer" else "INVALID_ORIGIN"
    )
    assert UUID(response.headers["X-Request-ID"])


@pytest.mark.parametrize("method", ["GET", "POST", "PUT"])
@pytest.mark.parametrize("boundary", ["bearer", "origin"])
def test_live_malformed_auth_preserves_existing_policy(live_server, method, boundary):
    import json

    headers = "Content-Length: 2"
    auth = b"Bearer \xe9" if boundary == "bearer" else None
    if boundary == "origin":
        headers += "\r\nOrigin: http://["
    response = live_server(headers, b"{}", method, authorization=auth)
    expected = 401 if boundary == "bearer" else (200 if method == "GET" else 403)
    assert response.startswith(f"HTTP/1.1 {expected}".encode())
    if expected != 200:
        error = json.loads(response.split(b"\r\n\r\n", 1)[1])["error"]
        assert error["code"] == ("UNAUTHORIZED" if boundary == "bearer" else "INVALID_ORIGIN")
        assert UUID(error["request_id"])
    assert live_server("", method="GET").startswith(b"HTTP/1.1 200")
