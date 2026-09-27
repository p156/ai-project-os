from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class Candidate:
    entity_type: str
    entity_id: str
    project_id: str
    goal_id: str | None
    title: str
    content: str
    status: str | None
    updated_at: str
    score: float = 0
    reasons: list[str] | None = None

    @property
    def key(self) -> str:
        return f"{self.entity_type}:{self.entity_id}"


_SOURCES = {
    "project": ("projects", "id", "name", "description", "status", "NULL"),
    "goal": ("goals", "id", "title", "description", "status", "NULL"),
    "task": ("tasks", "id", "title", "description", "status", "goal_id"),
    "decision": (
        "decisions",
        "id",
        "title",
        "decision || ' ' || COALESCE(reason, '')",
        "status",
        "goal_id",
    ),
    "context": ("contexts", "id", "title", "content", "type", "goal_id"),
    "note": ("notes", "id", "title", "content", "status", "NULL"),
    "artifact": ("artifacts", "id", "name", "description", "artifact_type", "NULL"),
}


def _terms(query: str) -> list[str]:
    return [term for term in re.findall(r"[\w一-龯ぁ-んァ-ヶー]+", query.lower()) if term]


def _interpret(query: str) -> tuple[str, set[str], bool]:
    raw = query.strip()
    lowered = raw.lower()
    types: set[str] = set()
    for hint, entity_type in (("decision", "decision"), ("task", "task"), ("artifact", "artifact")):
        if hint in lowered or hint in raw:
            types.add(entity_type)
    recent = any(word in lowered or word in raw for word in ("recent", "latest", "最近", "直近"))
    return raw, types, recent


def rebuild_index(session: Session) -> None:
    session.execute(text("DELETE FROM search_index"))
    for entity_type, (
        table,
        _id_col,
        title_col,
        content_col,
        status_col,
        goal_expr,
    ) in _SOURCES.items():
        timestamp = (
            "updated_at"
            if table
            in {
                "projects",
                "goals",
                "tasks",
                "decisions",
                "contexts",
                "notes",
                "artifacts",
            }
            else "created_at"
        )
        project_expr = "id" if table == "projects" else "project_id"
        rows = session.execute(
            text(
                f"SELECT id, {project_expr} AS project_id, {title_col} AS title, "
                f"{content_col} AS content, "
                f"{status_col} AS status, {goal_expr} AS goal_id, "
                f"{timestamp} AS updated_at FROM {table}"
            )
        )
        for row in rows:
            session.execute(
                text(
                    """INSERT INTO search_index
                    (entity_type, entity_id, project_id, goal_id, status, updated_at,
                     title, content)
                    VALUES (:entity_type, :entity_id, :project_id, :goal_id, :status,
                             :updated_at, :title, :content)"""
                ),
                {
                    "entity_type": entity_type,
                    "entity_id": row.id,
                    "project_id": row.project_id,
                    "goal_id": row.goal_id,
                    "status": row.status,
                    "updated_at": row.updated_at,
                    "title": row.title or "",
                    "content": row.content or "",
                },
            )


def search(
    session: Session,
    query: str,
    project_id: str | None = None,
    types: set[str] | None = None,
    limit: int = 20,
    offset: int = 0,
    goal_id: str | None = None,
) -> tuple[list[Candidate], int]:
    rebuild_index(session)
    interpreted, hinted_types, recent = _interpret(query)
    selected_types = types or hinted_types
    terms = _terms(interpreted)
    params: dict[str, Any] = {}
    clauses = []
    if project_id:
        clauses.append("project_id = :project_id")
        params["project_id"] = project_id
    if selected_types:
        clauses.append(
            "entity_type IN (" + ",".join(f":type{i}" for i in range(len(selected_types))) + ")"
        )
        params.update({f"type{i}": value for i, value in enumerate(selected_types)})
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    if terms:
        match = " AND ".join('"' + term.replace('"', " ") + '"' for term in terms)
        rows = (
            session.execute(
                text(
                    "SELECT * FROM search_index WHERE search_index MATCH :match AND "
                    f"{where[7:] if where else '1=1'}"
                ),
                {**params, "match": match},
            )
            .mappings()
            .all()
        )
    else:
        rows = session.execute(text(f"SELECT * FROM search_index{where}"), params).mappings().all()
    candidates = []
    now = datetime.now(UTC)
    for row in rows:
        haystack = f"{row['title']} {row['content']}".lower()
        score = sum(4 for term in terms if term in haystack)
        reasons = ["text match"] if score else ["candidate"]
        if goal_id and row["goal_id"] == goal_id:
            score += 10
            reasons.append("same goal")
        if row["entity_type"] == "decision":
            score += 8 if row["status"] == "ACTIVE" else 2 if row["status"] == "DRAFT" else 0
            reasons.append(f"decision status: {row['status']}")
        if row["entity_type"] == "task":
            score += 7 if row["status"] in {"TODO", "IN_PROGRESS", "BLOCKED"} else 1
            reasons.append(f"task status: {row['status']}")
        try:
            age_days = max(
                0, (now - datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))).days
            )
            score += max(0, 5 - age_days / 30)
            if recent:
                score += max(0, 10 - age_days)
        except (ValueError, TypeError):
            pass
        candidates.append(
            Candidate(
                row["entity_type"],
                row["entity_id"],
                row["project_id"],
                row["goal_id"],
                row["title"],
                row["content"],
                row["status"],
                row["updated_at"],
                score,
                reasons,
            )
        )
    dedup: dict[str, Candidate] = {}
    for candidate in candidates:
        if candidate.key not in dedup or candidate.score > dedup[candidate.key].score:
            dedup[candidate.key] = candidate
    ordered = sorted(
        dedup.values(), key=lambda item: (-item.score, item.updated_at, item.entity_id)
    )
    total = len(ordered)
    return ordered[offset : offset + limit], total


def build_context_package(
    session: Session,
    project_id: str,
    query: str,
    goal_id: str | None,
    max_items: int,
    max_characters: int,
) -> dict[str, Any]:
    results, total = search(session, query, project_id, limit=max_items * 3, goal_id=goal_id)
    items = []
    used = 0
    truncated = False
    for candidate in results:
        content = f"{candidate.title}\n{candidate.content}".strip()
        if len(items) >= max_items or used + len(content) > max_characters:
            truncated = True
            continue
        used += len(content)
        items.append(
            {
                "entity_type": candidate.entity_type,
                "entity_id": candidate.entity_id,
                "title": candidate.title,
                "status": candidate.status,
                "content": content,
                "updated_at": candidate.updated_at,
                "selection": {
                    "mandatory": False,
                    "reasons": candidate.reasons or [],
                    "score": candidate.score,
                },
                "hash": hashlib.sha256(content.encode()).hexdigest(),
            }
        )
    return {
        "project_id": project_id,
        "request": {"query": query, "goal_id": goal_id},
        "items": items,
        "metadata": {
            "candidate_count": total,
            "selected_count": len(items),
            "characters": used,
            "truncated": truncated,
            "selection_reasons": True,
        },
    }
