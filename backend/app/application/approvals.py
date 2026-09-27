from __future__ import annotations

import hashlib
import json

from sqlalchemy import select

from app.application.activity import record_activity
from app.domain.common import (
    ActorType,
    ConflictError,
    NotFoundError,
    ValidationError,
    new_id,
    utc_now,
)
from app.infrastructure.models import ApprovalRequestRow, DecisionRow


def _now() -> str:
    return utc_now().isoformat().replace("+00:00", "Z")


def decision_fingerprint(row: DecisionRow) -> str:
    payload = {
        "id": row.id,
        "project_id": row.project_id,
        "goal_id": row.goal_id,
        "title": row.title,
        "decision": row.decision,
        "reason": row.reason,
        "status": row.status,
        "supersedes_decision_id": row.supersedes_decision_id,
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _decision_snapshot(row: DecisionRow, status: str | None = None) -> dict:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "goal_id": row.goal_id,
        "title": row.title,
        "decision": row.decision,
        "reason": row.reason,
        "status": status or row.status,
        "supersedes_decision_id": row.supersedes_decision_id,
    }


def _operation_snapshot(session, row: DecisionRow, status: str | None = None) -> dict:
    snapshot = {"decision": _decision_snapshot(row, status)}
    if row.supersedes_decision_id:
        previous = session.get(DecisionRow, row.supersedes_decision_id)
        if previous is not None:
            snapshot["superseded_decision"] = _decision_snapshot(previous)
    return snapshot


class ApprovalService:
    def __init__(self, factory, decision_service):
        self.factory = factory
        self.decisions = decision_service

    def request(self, decision_id, operation, reason=None):
        with self.factory.begin() as session:
            decision = session.get(DecisionRow, str(decision_id))
            if decision is None:
                raise NotFoundError("decision was not found.")
            if operation not in {"ACTIVATE", "SUPERSEDE"}:
                raise ValidationError("Unsupported protected operation.")
            if decision.status != "DRAFT":
                raise ConflictError("Only a draft decision can be requested.")
            now = _now()
            row = ApprovalRequestRow(
                id=str(new_id()),
                project_id=decision.project_id,
                decision_id=decision.id,
                operation=operation,
                target_fingerprint=decision_fingerprint(decision),
                status="PENDING",
                reason=reason,
                requested_by="AI_AGENT",
                decided_at=None,
                executed_at=None,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
            record_activity(
                session,
                actor_type=ActorType.AI_AGENT,
                operation="APPROVAL_REQUEST",
                project_id=decision.project_id,
                target_type="APPROVAL",
                target_id=row.id,
                before=_operation_snapshot(session, decision),
                after=_operation_snapshot(session, decision, "ACTIVE"),
            )
            return row

    def approve(self, approval_id, request_id=None):
        with self.factory.begin() as session:
            approval = session.get(ApprovalRequestRow, str(approval_id))
            if approval is None:
                raise NotFoundError("approval request was not found.")
            if approval.status != "PENDING":
                raise ConflictError("Only a pending approval can be approved.")
            decision = session.get(DecisionRow, approval.decision_id)
            if decision is None:
                raise NotFoundError("decision was not found.")
            before = _operation_snapshot(session, decision)
            approval.decided_at = _now()
            approval.updated_at = approval.decided_at
            if decision_fingerprint(decision) != approval.target_fingerprint:
                approval.status = "CONFLICTED"
                record_activity(
                    session,
                    actor_type=ActorType.OWNER,
                    operation="APPROVAL_CONFLICT",
                    project_id=approval.project_id,
                    target_type="APPROVAL",
                    target_id=approval.id,
                    before=before,
                    after=_operation_snapshot(session, decision),
                    request_id=request_id,
                    user_approved=1,
                )
                return approval
            self.decisions.activate_in_session(session, decision, request_id=request_id)
            approval.status = "EXECUTED"
            approval.executed_at = _now()
            approval.updated_at = approval.executed_at
            after = _operation_snapshot(session, decision, "ACTIVE")
            if decision.supersedes_decision_id:
                previous = session.get(DecisionRow, decision.supersedes_decision_id)
                if previous is not None:
                    after["superseded_decision"] = _decision_snapshot(previous, "SUPERSEDED")
            record_activity(
                session,
                actor_type=ActorType.OWNER,
                operation="APPROVAL_EXECUTED",
                project_id=approval.project_id,
                target_type="APPROVAL",
                target_id=approval.id,
                before=before,
                after=after,
                request_id=request_id,
                user_approved=1,
            )
            return approval

    def reject(self, approval_id, request_id=None):
        with self.factory.begin() as session:
            approval = session.get(ApprovalRequestRow, str(approval_id))
            if approval is None:
                raise NotFoundError("approval request was not found.")
            if approval.status != "PENDING":
                raise ConflictError("Only a pending approval can be rejected.")
            decision = session.get(DecisionRow, approval.decision_id)
            if decision is None:
                raise NotFoundError("decision was not found.")
            before = _operation_snapshot(session, decision)
            approval.status = "REJECTED"
            approval.decided_at = _now()
            approval.updated_at = approval.decided_at
            record_activity(
                session,
                actor_type=ActorType.OWNER,
                operation="APPROVAL_REJECTED",
                project_id=approval.project_id,
                target_type="APPROVAL",
                target_id=approval.id,
                before=before,
                after=before,
                request_id=request_id,
                user_approved=0,
            )
            return approval

    def get(self, approval_id):
        with self.factory() as session:
            row = session.get(ApprovalRequestRow, str(approval_id))
            if row is None:
                raise NotFoundError("approval request was not found.")
            return row

    def list(self, status=None):
        with self.factory() as session:
            query = select(ApprovalRequestRow).order_by(
                ApprovalRequestRow.created_at.desc(), ApprovalRequestRow.id
            )
            if status:
                query = query.where(ApprovalRequestRow.status == status)
            return list(session.scalars(query))
