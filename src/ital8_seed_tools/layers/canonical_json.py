"""Conventions of Format §2: canonical JSON and UTC timestamps."""

import json
from datetime import UTC, datetime

from ..base.errors import CorruptError


def dump(value: object) -> bytes:
    """Sorted keys, no spaces, UTF-8 without escapes."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def load_object(data: bytes) -> dict:
    """Parse any valid JSON object, canonical or not."""

    def refuse(constant: str) -> None:
        raise ValueError(constant)  # NaN and Infinity are not JSON

    try:
        value = json.loads(bytes(data).decode("utf-8"), parse_constant=refuse)
        dump(value)  # neither half characters, written as escapes, nor numbers too large to be written again
    except (ValueError, RecursionError):
        raise CorruptError("json") from None
    if not isinstance(value, dict):
        raise CorruptError("json")
    return value


def timestamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_timestamp(value: object) -> datetime:
    try:
        moment = datetime.fromisoformat(value)
        return moment.astimezone(UTC) if moment.tzinfo else moment.replace(tzinfo=UTC)
    except (TypeError, ValueError, OverflowError):
        raise CorruptError("json") from None
