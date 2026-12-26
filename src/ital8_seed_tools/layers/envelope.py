"""Envelope: signature, cleartext header, inner archive (Format §4)."""

import re
from dataclasses import dataclass

from ..base.errors import CorruptError, I8stError
from . import canonical_json, kdf
from .detect import ENVELOPE, layer_of

MAGIC = b"I8ST"
FORMAT = 1
TYPE = "wrap-c"
KEY_ENCODING = "hex-lower"
SALT_LENGTH = 16


@dataclass(frozen=True)
class Envelope:
    header: dict
    payload: bytes

    @property
    def salt(self) -> bytes:
        return bytes.fromhex(self.header["salt"])


def build(payload: bytes, kdf_name: str, params: dict, salt: bytes, created: str, program: dict) -> bytes:
    if len(salt) != SALT_LENGTH:
        raise ValueError("salt length")
    header = canonical_json.dump({
        "format": FORMAT,
        "type": TYPE,
        "created": created,
        "program": program,
        "kdf": kdf_name,
        "params": kdf.check(kdf_name, params),
        "salt": salt.hex(),
        "key_encoding": KEY_ENCODING,
        "payload_length": len(payload),
    })
    return MAGIC + len(header).to_bytes(4, "big") + header + payload


def check_format(value: object, highest: int) -> None:
    """Refuse a version newer than the ones this program reads (Format §10)."""
    if type(value) is not int or value < 1:
        raise CorruptError("header")
    if value > highest:
        raise I8stError("newer-format", version=value)


def parse(data: bytes) -> Envelope:
    if layer_of(data) != ENVELOPE or len(data) < 8:
        raise CorruptError("header")
    end = 8 + int.from_bytes(data[4:8], "big")
    if end > len(data):
        raise CorruptError("truncated")
    header, payload = canonical_json.load_object(data[8:end]), bytes(data[end:])
    check_format(header.get("format"), FORMAT)
    valid = (
        header.get("type") == TYPE
        and header.get("key_encoding") == KEY_ENCODING
        and isinstance(header.get("salt"), str)
        and re.fullmatch(r"[0-9a-f]{32}", header["salt"])
        and isinstance(header.get("program"), dict)
    )
    if not valid:
        raise CorruptError("header")
    canonical_json.parse_timestamp(header.get("created"))
    kdf.check(header.get("kdf"), header.get("params"))
    if header.get("payload_length") != len(payload):
        raise CorruptError("truncated")
    return Envelope(header, payload)
