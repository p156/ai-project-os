"""Bounded, non-extracting ZIP input inspection for recovery validation."""

from __future__ import annotations

import hashlib
import re
import stat
import struct
import unicodedata
from dataclasses import dataclass
from pathlib import PureWindowsPath
from typing import BinaryIO
from zipfile import ZIP_STORED, ZipFile


@dataclass(frozen=True)
class ValidationLimits:
    manifest_size: int = 8 * 1024 * 1024
    file_count: int = 10_000
    total_size: int = 20 * 1024**3
    entry_size: int = 2 * 1024**3
    artifact_size: int = 250 * 1024**2
    compression_ratio: int = 2
    central_directory_size: int = 16 * 1024**2
    sqlite_seconds: float = 10.0


class InvalidBackup(Exception):
    """Stable reason codes only; never carry attacker text or local paths."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise InvalidBackup(code)


def safe_name(name: str) -> str:
    require(isinstance(name, str) and bool(name), "UNSAFE_PATH")
    windows = PureWindowsPath(name)
    require(not windows.drive and not windows.root and "\\" not in name, "UNSAFE_PATH")
    parts = name.split("/")
    for part in parts:
        require(part not in {"", ".", ".."}, "UNSAFE_PATH")
        require(not re.search(r'[\x00-\x1f<>:"|?*%]', part), "UNSAFE_PATH")
        require(not part.endswith((".", " ")), "UNSAFE_PATH")
        require(not PureWindowsPath(part).is_reserved(), "UNSAFE_PATH")
    return unicodedata.normalize("NFC", name).casefold()


def preflight(stream: BinaryIO, limits: ValidationLimits) -> None:
    """Check EOCD before ZipFile allocates one object per directory entry."""
    stream.seek(0, 2)
    size = stream.tell()
    require(size <= limits.total_size + limits.central_directory_size, "TOTAL_SIZE_LIMIT")
    stream.seek(max(0, size - 65557))
    tail = stream.read()
    offset = tail.rfind(b"PK\x05\x06")
    require(offset >= 0 and len(tail) - offset >= 22, "INVALID_ARCHIVE")
    end = struct.unpack_from("<4s4H2LH", tail, offset)
    require(offset + 22 + end[-1] == len(tail), "INVALID_ARCHIVE")
    require(end[1] == end[2] == 0, "MULTIDISK_ARCHIVE")
    count, directory_size = end[4], end[5]
    if count == 65535 or directory_size == 0xFFFFFFFF:
        end_position = size - len(tail) + offset
        require(end_position >= 20, "INVALID_ARCHIVE")
        stream.seek(end_position - 20)
        locator = struct.unpack("<4sLQL", stream.read(20))
        require(
            locator[0] == b"PK\x06\x07" and locator[1] == 0 and locator[3] == 1, "INVALID_ARCHIVE"
        )
        stream.seek(locator[2])
        record = struct.unpack("<4sQ2H2L4Q", stream.read(56))
        require(record[0] == b"PK\x06\x06" and record[4] == record[5] == 0, "INVALID_ARCHIVE")
        count, directory_size = record[7], record[8]
    require(count <= limits.file_count, "FILE_COUNT_LIMIT")
    require(directory_size <= limits.central_directory_size, "DIRECTORY_SIZE_LIMIT")
    stream.seek(0)


def inspect_entries(archive: ZipFile, limits: ValidationLimits) -> dict:
    infos = archive.infolist()
    require(len(infos) <= limits.file_count, "FILE_COUNT_LIMIT")
    result, folded = {}, set()
    total = 0
    for info in infos:
        name = info.filename
        key = safe_name(name)
        require(info.orig_filename == name, "UNSAFE_PATH")
        require(name not in result, "DUPLICATE_ENTRY")
        require(key not in folded, "CASE_COLLISION")
        folded.add(key)
        mode = stat.S_IFMT(info.external_attr >> 16)
        require(mode in {0, stat.S_IFREG} and not info.is_dir(), "SPECIAL_ENTRY")
        require(not info.external_attr & (0x10 | 0x400), "SPECIAL_ENTRY")
        # ZIP has no standard hardlink member. Reject nonstandard linkage metadata.
        extra = info.extra
        while extra:
            require(len(extra) >= 4, "SPECIAL_ENTRY")
            tag, length = struct.unpack_from("<HH", extra)
            require(tag in {0x0001, 0x5455, 0x000A} and len(extra) >= length + 4, "SPECIAL_ENTRY")
            extra = extra[length + 4 :]
        require(not info.flag_bits & 1, "ENCRYPTED_ENTRY")
        require(info.file_size <= limits.entry_size, "ENTRY_SIZE_LIMIT")
        require(
            info.file_size <= max(1, info.compress_size) * limits.compression_ratio,
            "COMPRESSION_RATIO_LIMIT",
        )
        require(info.compress_type == ZIP_STORED, "UNSUPPORTED_COMPRESSION")
        require(info.file_size == info.compress_size, "INVALID_ARCHIVE")
        total += info.file_size
        require(total <= limits.total_size, "TOTAL_SIZE_LIMIT")
        result[name] = info
    return result


def copy_and_hash(archive: ZipFile, info, maximum: int, output: BinaryIO | None = None):
    digest, size = hashlib.sha256(), 0
    with archive.open(info) as source:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            require(size <= maximum and size <= info.file_size, "ENTRY_SIZE_LIMIT")
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
    require(size == info.file_size, "SIZE_MISMATCH")
    return size, digest.hexdigest()
