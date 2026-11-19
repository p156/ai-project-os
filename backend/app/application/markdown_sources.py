from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.domain.common import ConflictError, NotFoundError, ValidationError
from app.infrastructure.markdown_source import (
    MarkdownSourceError,
    _checked_root,
    read_markdown_folder,
)
from app.infrastructure.models import MarkdownSourceRow, ProjectRow


def _snapshot(root: str) -> dict[str, str]:
    snapshot = read_markdown_folder(Path(root))
    return {
        "retrieved_at": snapshot.retrieved_at.isoformat(),
        "documents_json": json.dumps(
            [
                {
                    "path": doc.relative_path,
                    "content": doc.content,
                    "modified_at": doc.modified_at.isoformat(),
                    "size_bytes": doc.size_bytes,
                    "sha256": doc.sha256,
                }
                for doc in snapshot.documents
            ],
            ensure_ascii=False,
        ),
    }


def _check_project(db: Session, project_id: str) -> None:
    if db.get(ProjectRow, project_id) is None:
        raise NotFoundError("Project was not found.")


def _catalog(row: MarkdownSourceRow) -> dict:
    age_days = max(0, (datetime.now(UTC) - datetime.fromisoformat(row.retrieved_at)).days)
    if row.last_error:
        status = "UNAVAILABLE" if row.last_error in {"NOT_FOUND", "ACCESS_DENIED"} else "FAILED"
    elif row.last_attempt_at is None:
        status = "UNVERIFIED"
    else:
        status = "CHANGED" if row.changed else "SUCCESS"
    return {
        "source_id": row.source_id,
        "project_id": row.project_id,
        "retrieved_at": row.retrieved_at,
        "last_attempt_at": row.last_attempt_at,
        "status": status,
        "retrieval_error": row.last_error,
        "age_days": age_days,
        "possibly_stale": bool(row.last_error) or age_days >= 7,
        "original_freshness": "UNVERIFIED",
        "untrusted_data": True,
        "documents": [
            {key: value for key, value in doc.items() if key != "content"}
            for doc in json.loads(row.documents_json)
        ],
    }


def owner_source(db: Session, project_id: str) -> dict | None:
    _check_project(db, project_id)
    row = db.get(MarkdownSourceRow, project_id)
    return None if row is None else {"root_path": row.root_path, **_catalog(row)}


def open_source_folder(db: Session, project_id: str) -> None:
    _check_project(db, project_id)
    row = db.get(MarkdownSourceRow, project_id)
    if row is None:
        raise NotFoundError("Register the project's material folder first.")
    if os.name != "nt":
        raise ValidationError("Opening the material folder requires Windows.")
    folder = Path(row.root_path)
    try:
        _checked_root(folder)
        os.startfile(str(folder), "explore")
    except (OSError, MarkdownSourceError, ValueError):
        raise ValidationError("The registered material folder could not be opened.") from None


def register_source(db: Session, project_id: str, root_path: str) -> dict:
    _check_project(db, project_id)
    if db.get(MarkdownSourceRow, project_id) is not None:
        raise ConflictError("Unregister the existing Markdown source before registering another.")
    if "\0" in root_path:
        raise ValidationError("The Markdown folder path is invalid.")
    attempted_at = datetime.now(UTC).isoformat()
    try:
        values = _snapshot(root_path)
    except MarkdownSourceError as exc:
        raise ValidationError(str(exc)) from None
    result = db.execute(
        insert(MarkdownSourceRow)
        .values(
            project_id=project_id,
            source_id=str(uuid4()),
            root_path=root_path,
            last_attempt_at=attempted_at,
            **values,
        )
        .on_conflict_do_nothing(index_elements=["project_id"])
    )
    if result.rowcount != 1:
        raise ConflictError("Unregister the existing Markdown source before registering another.")
    registered = owner_source(db, project_id)
    db.commit()
    return registered


def reload_source(db: Session, project_id: str) -> dict:
    _check_project(db, project_id)
    row = db.get(MarkdownSourceRow, project_id)
    if row is None:
        raise NotFoundError("Markdown source was not found.")
    attempted_at = datetime.now(UTC).isoformat()
    error = None
    try:
        values = _snapshot(row.root_path)
    except MarkdownSourceError as exc:
        error = exc
        values = {"last_error": exc.code}
    else:
        fields = ("path", "modified_at", "size_bytes", "sha256")
        previous = [{key: doc[key] for key in fields} for doc in json.loads(row.documents_json)]
        current = [
            {key: doc[key] for key in fields} for doc in json.loads(values["documents_json"])
        ]
        values.update(last_error=None, changed=int(previous != current))
    values["last_attempt_at"] = attempted_at
    result = db.execute(
        update(MarkdownSourceRow)
        .where(
            MarkdownSourceRow.project_id == project_id,
            MarkdownSourceRow.source_id == row.source_id,
            MarkdownSourceRow.last_attempt_at == row.last_attempt_at,
        )
        .values(**values)
    )
    if result.rowcount != 1:
        raise ConflictError("The Markdown source changed during reload.")
    refreshed = {"root_path": row.root_path, **_catalog(row)}
    db.commit()
    if error is not None:
        raise ValidationError(str(error)) from None
    return refreshed


def unregister_source(db: Session, project_id: str) -> None:
    _check_project(db, project_id)
    db.execute(delete(MarkdownSourceRow).where(MarkdownSourceRow.project_id == project_id))
    db.commit()


def attach_external_context(
    db: Session, package: dict, paths: list[str], max_items: int, max_characters: int
) -> dict:
    project_id = package["project_id"]
    _check_project(db, project_id)
    row = db.get(MarkdownSourceRow, project_id)
    if row is None:
        package["external_markdown"] = {
            "source": None,
            "items": [],
            "missing": paths,
            "omitted_due_to_budget": [],
        }
        return package

    available = {entry["path"]: entry for entry in json.loads(row.documents_json)}
    missing = []
    items = []
    omitted = []
    meta = package["metadata"]
    for path in paths:
        entry = available.get(path)
        if entry is None:
            missing.append(path)
            continue
        if meta["selected_count"] >= max_items or meta["characters"] >= max_characters:
            meta["truncated"] = True
            omitted.append(path)
            continue
        limit = max_characters - meta["characters"]
        body = entry["content"][:limit]
        truncated = len(body) < len(entry["content"])
        items.append({**entry, "content": body, "truncated": truncated, "untrusted_data": True})
        meta["selected_count"] += 1
        meta["characters"] += len(body)
        meta["truncated"] = meta["truncated"] or truncated
    meta["candidate_count"] += len(paths) - len(missing)
    package["external_markdown"] = {
        "source": _catalog(row),
        "items": items,
        "missing": missing,
        "omitted_due_to_budget": omitted,
    }
    return package
