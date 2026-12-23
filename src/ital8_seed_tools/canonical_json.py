"""Canonical JSON (Format §2): sorted keys, no spaces, UTF-8 without escapes."""

import json

from .errors import CorruptError


def dump(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def load_object(data: bytes) -> dict:
    """Parse any valid JSON object, canonical or not."""

    def refuse(constant: str) -> None:
        raise ValueError(constant)  # NaN and Infinity are not JSON

    try:
        value = json.loads(bytes(data).decode("utf-8"), parse_constant=refuse)
    except (ValueError, RecursionError):
        raise CorruptError("json") from None
    if not isinstance(value, dict):
        raise CorruptError("json")
    return value
