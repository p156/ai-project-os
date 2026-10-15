"""Saved JSON is an opaque CAS source; validation must not replace legacy values."""

import hashlib
import json

from app.application.read_models import _decode
from app.domain.common import ValidationError
from app.domain.work_session import MAX_HANDOFF_BYTES, validate_handoff


def revision(raw):
    # The prefix versions both encoding and the distinction between SQL NULL and JSON.
    source = b"null:" if raw is None else b"utf8:" + raw.encode("utf-8")
    return "v1:sha256:" + hashlib.sha256(source).hexdigest()


def saved_handoff(raw):
    value = {"schema_version": 1} if raw is None else _decode(raw, "handoff")
    try:
        # Python JSON accepts non-finite numbers by default, unlike the storage contract.
        json.dumps(value, allow_nan=False).encode("utf-8")
        validate_handoff(value)
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        raise ValidationError("Invalid saved Handoff.") from exc
    return value


def encode_handoff(value):
    try:
        raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        if len(raw.encode("utf-8")) > MAX_HANDOFF_BYTES:
            raise ValidationError("Saved Handoff exceeds its maximum size.")
        return raw
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        raise ValidationError("Invalid Handoff encoding.") from exc
