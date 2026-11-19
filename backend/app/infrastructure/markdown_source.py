from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

MAX_ENTRIES = 512
MAX_DOCUMENTS = 32
MAX_DOCUMENT_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 1024 * 1024


class MarkdownSourceError(ValueError):
    """Source could not be read safely. The message is safe for callers."""

    def __init__(self, message: str, code: str = "READ_FAILED"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class MarkdownDocument:
    relative_path: str
    content: str
    modified_at: datetime
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class MarkdownSnapshot:
    retrieved_at: datetime
    documents: tuple[MarkdownDocument, ...]


def _is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _checked_root(path: Path) -> os.stat_result:
    if not path.is_absolute() or ".." in path.parts:
        raise MarkdownSourceError("The Markdown folder must be an absolute local path.")
    if os.name == "nt" and (len(path.drive) != 2 or path.drive[1] != ":"):
        raise MarkdownSourceError("The Markdown folder must be on a local drive.")
    for directory in (*reversed(path.parents), path):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or _is_link(info):
            raise MarkdownSourceError(
                "Links and reparse points are not allowed in the folder path."
            )
    return info


def _file_identity(info: os.stat_result) -> tuple[int, int, int, int]:
    # Windows path and descriptor stats can use different meanings for ctime.
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _read_document(path: Path, root_info: os.stat_result, limit: int) -> MarkdownDocument:
    before = path.lstat()
    if _is_link(before) or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise MarkdownSourceError("Markdown entries must be regular files without links.")
    if not before.st_ino:
        raise MarkdownSourceError("The Markdown file identity could not be checked.")
    if before.st_size > limit:
        raise MarkdownSourceError("The Markdown source exceeds its size limit.", "LIMIT_EXCEEDED")
    flags = os.O_RDONLY
    flags |= getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        current = path.lstat()
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or _is_link(current)
            or _file_identity(opened) != _file_identity(before)
            or _file_identity(opened) != _file_identity(current)
            or not os.path.samestat(_checked_root(path.parent), root_info)
        ):
            raise MarkdownSourceError("A Markdown file changed while it was being opened.")
        data = stream.read(limit + 1)
        if len(data) > limit or _file_identity(os.fstat(stream.fileno())) != _file_identity(opened):
            raise MarkdownSourceError("A Markdown file changed or exceeded the size limit.")
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise MarkdownSourceError(
            "Markdown documents must use UTF-8.", "INVALID_ENCODING"
        ) from None
    return MarkdownDocument(
        relative_path=path.name,
        content=content,
        modified_at=datetime.fromtimestamp(opened.st_mtime, UTC),
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


def read_markdown_folder(path: Path) -> MarkdownSnapshot:
    """Read explicitly registered top-level .md documents without writing to the source."""
    try:
        root_info = _checked_root(path)
        candidates = []
        with os.scandir(path) as entries:
            for count, entry in enumerate(entries, start=1):
                if count > MAX_ENTRIES:
                    raise MarkdownSourceError(
                        "The Markdown folder has too many entries.", "LIMIT_EXCEEDED"
                    )
                if entry.name.startswith(".") or not entry.name.lower().endswith(".md"):
                    continue
                candidates.append(entry.name)
                if len(candidates) > MAX_DOCUMENTS:
                    raise MarkdownSourceError(
                        "The Markdown folder has too many documents.", "LIMIT_EXCEEDED"
                    )

        documents = []
        remaining = MAX_TOTAL_BYTES
        for name in sorted(candidates, key=lambda value: (value.casefold(), value)):
            doc = _read_document(path / name, root_info, min(remaining, MAX_DOCUMENT_BYTES))
            documents.append(doc)
            remaining -= doc.size_bytes
        if not os.path.samestat(_checked_root(path), root_info):
            raise MarkdownSourceError("The Markdown source folder changed while being read.")
        return MarkdownSnapshot(datetime.now(UTC), tuple(documents))
    except FileNotFoundError:
        raise MarkdownSourceError(
            "A Markdown source or document is missing.", "NOT_FOUND"
        ) from None
    except PermissionError:
        raise MarkdownSourceError(
            "The Markdown source cannot be accessed.", "ACCESS_DENIED"
        ) from None
    except OSError:
        raise MarkdownSourceError("The Markdown source could not be read.") from None
