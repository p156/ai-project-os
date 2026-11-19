import hashlib
import os
import subprocess
from datetime import UTC
from pathlib import Path

import pytest

from app.infrastructure import markdown_source
from app.infrastructure.markdown_source import MarkdownSourceError, read_markdown_folder


def test_reads_utf8_markdown_and_preserves_original(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    raw = b"\xef\xbb\xbf" + "# 設計\n".encode()
    doc = source / "Design.MD"
    doc.write_bytes(raw)
    (source / ".private.md").write_text("ignored", encoding="utf-8")
    (source / "notes.txt").write_text("ignored", encoding="utf-8")
    (source / "nested").mkdir()
    (source / "nested" / "notes.md").write_text("ignored", encoding="utf-8")

    snapshot = read_markdown_folder(source)
    (result,) = snapshot.documents
    assert result.relative_path == "Design.MD"
    assert result.content == "# 設計\n"
    assert result.size_bytes == len(raw)
    assert result.sha256 == hashlib.sha256(raw).hexdigest()
    assert result.modified_at.tzinfo == snapshot.retrieved_at.tzinfo == UTC
    assert doc.read_bytes() == raw

    doc.write_text("updated", encoding="utf-8")
    assert read_markdown_folder(source).documents[0].content == "updated"
    assert result.content != "updated"


def test_empty_source_and_inaccessible_source_are_distinct(tmp_path):
    assert read_markdown_folder(tmp_path).documents == ()
    with pytest.raises(MarkdownSourceError, match="missing"):
        read_markdown_folder(tmp_path / "missing")
    with pytest.raises(MarkdownSourceError, match="absolute"):
        read_markdown_folder(Path("relative"))
    with pytest.raises(MarkdownSourceError, match="absolute"):
        read_markdown_folder(tmp_path / "..")


def test_hard_link_is_rejected(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("outside", encoding="utf-8")
    os.link(outside, source / "alias.md")
    with pytest.raises(MarkdownSourceError, match="without links"):
        read_markdown_folder(source)


@pytest.mark.skipif(os.name != "nt", reason="Windows junction")
def test_rejects_windows_junction_in_root_path(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (target / "outside.md").write_text("outside", encoding="utf-8")
    junction = tmp_path / "junction"
    subprocess.run(
        ["cmd.exe", "/d", "/c", "mklink", "/j", str(junction), str(target)],
        check=True,
        capture_output=True,
    )
    with pytest.raises(MarkdownSourceError, match="reparse"):
        read_markdown_folder(junction)


def test_rejects_replaced_file_before_reading(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "readme.md").write_text("original", encoding="utf-8")
    outside = tmp_path / "outside.md"
    outside.write_text("outside", encoding="utf-8")
    real_open = os.open

    def replaced_open(path, flags):
        assert path == source / "readme.md"
        return real_open(outside, flags)

    monkeypatch.setattr(markdown_source.os, "open", replaced_open)
    with pytest.raises(MarkdownSourceError, match="changed while"):
        read_markdown_folder(source)


@pytest.mark.parametrize(
    ("limit", "value", "message"),
    [
        ("MAX_ENTRIES", 1, "too many entries"),
        ("MAX_DOCUMENTS", 1, "too many documents"),
        ("MAX_DOCUMENT_BYTES", 4, "size limit"),
        ("MAX_TOTAL_BYTES", 7, "size limit"),
    ],
)
def test_source_limits(tmp_path, monkeypatch, limit, value, message):
    (tmp_path / "a.md").write_bytes(b"12345")
    (tmp_path / "b.md").write_bytes(b"67890")
    monkeypatch.setattr(markdown_source, limit, value)
    with pytest.raises(MarkdownSourceError, match=message):
        read_markdown_folder(tmp_path)


def test_invalid_utf8_is_rejected(tmp_path):
    (tmp_path / "bad.md").write_bytes(b"\xff")
    with pytest.raises(MarkdownSourceError, match="UTF-8"):
        read_markdown_folder(tmp_path)


def test_denied_source_does_not_look_empty(tmp_path, monkeypatch):
    def denied(_path):
        raise PermissionError("private filesystem error")

    monkeypatch.setattr(markdown_source.os, "scandir", denied)
    with pytest.raises(MarkdownSourceError, match="cannot be accessed") as failure:
        read_markdown_folder(tmp_path)
    assert failure.value.code == "ACCESS_DENIED"
