"""Canonical JSON and base64 helpers.

The signing input is JSON with sorted keys and no whitespace. That is close to
RFC 8785 (JCS) and identical for the value types this schema allows: strings,
integers, booleans, and null. Floats are not allowed anywhere in a mandate, so
the one place JCS and `json.dumps` disagree cannot occur here.
"""

from __future__ import annotations

import base64
import json
from typing import Any


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def b64encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def b64decode(text: str) -> bytes:
    try:
        return base64.b64decode(text, validate=True)
    except Exception as exc:
        raise ValueError("value is not valid base64") from exc
