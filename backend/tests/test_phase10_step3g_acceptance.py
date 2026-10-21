"""Final Gate supplements; disposable DB only, no production contract changes."""

import asyncio

import pytest
from test_phase10_api import api as api
from test_phase10_api import owner_payload, today_payload
from test_phase10_services import DAY, snapshot
from test_phase10_services import case as case

from app.mcp import server


@pytest.mark.parametrize("kind", ["today", "review", "write", "decide"])
@pytest.mark.parametrize("authorization", [None, "", "wrong", "Basic bad", "Bearer wrong"])
def test_sec05_sec06_four_routes_reject_without_mutation(api, kind, authorization):
    before = snapshot(api)
    url, method, body = {
        "today": (api.today_url + f"?date={DAY}", "GET", None),
        "review": (api.review_url, "GET", None),
        "write": (api.write_url, "PUT", today_payload()),
        "decide": (api.decide_url, "POST", owner_payload(api)),
    }[kind]
    headers = dict(api.client.headers)
    headers.pop("authorization", None)
    if authorization is not None:
        headers["authorization"] = authorization
    request = api.client.build_request(method, url, **({"json": body} if body else {}))
    request.headers.pop("authorization", None)
    request.headers.update(headers)
    response = api.client.send(request)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert snapshot(api) == before


@pytest.mark.parametrize(
    "field",
    [
        "actor",
        "actor_type",
        "user_approved",
        "proposal",
        "history",
        "decision_history",
        "decided_at",
        "status",
    ],
)
def test_sec02_each_authority_field_is_rejected(api, field):
    before = snapshot(api)
    response = api.client.post(api.decide_url, json=owner_payload(api, **{field: "forged"}))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert snapshot(api) == before


@pytest.mark.parametrize("value", [True, False, 0.5, "", None])
def test_sec16_handoff_revision_strict_types(api, value):
    before = snapshot(api)
    response = api.client.post(
        api.decide_url, json=owner_payload(api, expected_handoff_revision=value)
    )
    assert response.status_code == 422
    assert snapshot(api) == before


@pytest.mark.parametrize("name", ["write_today", "owner_decisions", "set_owner_decision"])
def test_sec04_unregistered_owner_write_is_unknown(name):
    # Owner-approved dedicated classification; no dispatch or database mutation.
    with pytest.raises(Exception, match="Unknown tool"):
        asyncio.run(server.mcp._tool_manager.call_tool(name, {}))
    result = asyncio.run(server.mcp.call_tool(name, {}))
    assert result.isError
    assert result.structuredContent["error"]["code"] == "TOOL_NOT_FOUND"


@pytest.mark.parametrize("outcome", ["approve", "reject", "fingerprint"])
def test_sec18_accepted_does_not_bypass_approval(api, outcome):
    from app.application.approvals import ApprovalService
    from app.application.decisions import DecisionService

    decisions = DecisionService(api.factory)
    approvals = ApprovalService(api.factory, decisions)
    draft = decisions.create_draft(api.a, "Draft", "Original")
    approval = approvals.request(draft.id, "ACTIVATE")
    response = api.client.post(api.decide_url, json=owner_payload(api))
    assert response.status_code == 200
    assert approvals.get(approval.id).status == "PENDING"
    assert decisions.decision(draft.id).status == "DRAFT"
    before = snapshot(api)
    for name in ("activate_decision", "supersede_decision", "approve"):
        rejected = asyncio.run(server.mcp.call_tool(name, {"decision_id": str(draft.id)}))
        assert rejected.isError
    forged = asyncio.run(
        server.mcp.call_tool(
            "create_decision_draft",
            {
                "payload": {
                    "project_id": api.a,
                    "title": "Forged",
                    "decision": "Forged",
                    "status": "ACTIVE",
                    "user_approved": True,
                }
            },
        )
    )
    assert forged.isError
    assert snapshot(api) == before
    if outcome == "reject":
        assert approvals.reject(approval.id).status == "REJECTED"
        assert decisions.decision(draft.id).status == "DRAFT"
    elif outcome == "fingerprint":
        decisions.edit_draft(draft.id, {"decision": "Changed after request"})
        assert approvals.approve(approval.id).status == "CONFLICTED"
        assert decisions.decision(draft.id).status == "DRAFT"
    else:
        assert approvals.approve(approval.id).status == "EXECUTED"
        assert decisions.decision(draft.id).status == "ACTIVE"
