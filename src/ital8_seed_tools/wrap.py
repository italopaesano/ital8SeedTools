"""Inner layer, the only one that carries confidentiality: wrap-c (Format §5)."""

import os

from . import archive, canonical_json, envelope, kdf, seedfile
from .archive import Entry
from .buildinfo import program
from .errors import I8stError, UsageError, VerifyError


def _archive_password(kdf_name: str, params: dict, password: str, salt: bytes) -> str:
    return kdf.derive(kdf_name, params, password, salt).hex()


def is_seed(entry: Entry) -> bool:
    return entry.name == seedfile.NAME


def wrap(entry: Entry, password: str, kdf_name: str = kdf.ARGON2ID, params: dict | None = None) -> bytes:
    """Encrypt one entry and prove that it can be read back (R-WRAP-4)."""
    archive.check_name(entry.name)
    archive.check_size(entry.content)
    if is_seed(entry):
        try:
            seedfile.parse(entry.content)
        except I8stError:
            raise UsageError("reserved-name", name=seedfile.NAME) from None
    params = params or kdf.DEFAULTS[kdf_name]
    salt = os.urandom(envelope.SALT_LENGTH)
    payload = archive.write_7z(entry, _archive_password(kdf_name, params, password, salt))
    result = envelope.build(payload, kdf_name, params, salt, canonical_json.timestamp(), program())
    if unwrap(result, password) != entry:
        raise VerifyError("read-back")
    return result


def unwrap(data: bytes, password: str) -> Entry:
    parsed = envelope.parse(data)
    key = _archive_password(parsed.header["kdf"], parsed.header["params"], password, parsed.salt)
    entry = archive.read_7z(parsed.payload, key)
    if is_seed(entry):
        seedfile.parse(entry.content)
    return entry
