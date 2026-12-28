"""Memory-hard key derivation: Argon2id and scrypt (Format §4 and §5)."""

import unicodedata

from argon2.exceptions import HashingError
from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from ..base.errors import CorruptError, I8stError, UsageError

ARGON2ID, SCRYPT = "argon2id", "scrypt"
DEFAULTS = {
    ARGON2ID: {"memory_kib": 2097152, "passes": 1, "lanes": 4, "version": 19},
    SCRYPT: {"log2_n": 21, "r": 8, "p": 1},
}
KEY_LENGTH = 32
MAX_MEMORY = 4 * 2**30
MAX_COST = 64  # passes, lanes and p


def password_bytes(password: str) -> bytes:
    try:
        return unicodedata.normalize("NFKD", password).encode("utf-8")
    except UnicodeEncodeError:
        raise UsageError("password-text") from None


def memory_needed(kdf: str, params: dict) -> int:
    if kdf == ARGON2ID:
        return params["memory_kib"] * 1024
    return 128 * params["r"] * 2 ** params["log2_n"]


def check(kdf: object, params: object) -> dict:
    """Return only the known parameters, refusing the ones outside the format bounds."""
    if not isinstance(kdf, str) or kdf not in DEFAULTS or not isinstance(params, dict):
        raise CorruptError("kdf")
    known = {name: params.get(name) for name in DEFAULTS[kdf]}
    if not all(type(value) is int and value > 0 for value in known.values()):
        raise CorruptError("kdf")
    if kdf == ARGON2ID:
        valid = (
            known["version"] == 19
            and known["passes"] <= MAX_COST
            and known["lanes"] <= MAX_COST
            and known["memory_kib"] >= 8 * known["lanes"]
        )
    else:
        valid = known["log2_n"] < 64 and known["p"] <= MAX_COST
    if not valid or memory_needed(kdf, known) > MAX_MEMORY:
        raise CorruptError("kdf")
    return known


def weaker(kdf: str, params: dict) -> bool:
    """Whether trying a password costs less than with the recommended parameters."""
    default = DEFAULTS[kdf]
    return memory_needed(kdf, params) < memory_needed(kdf, default) or params.get("passes", 1) < default.get("passes", 1)


def _ensure_memory(needed: int) -> None:
    """Refuse early: on Linux a missing allocation kills the process instead of failing."""
    try:
        with open("/proc/meminfo", encoding="ascii") as file:
            fields = dict(line.split(":", 1) for line in file)
        available = int(fields["MemAvailable"].split()[0]) * 1024
    except (OSError, KeyError, ValueError, IndexError):
        return
    if needed > available:
        raise I8stError("memory", needed=needed // 2**20, available=available // 2**20)


def derive(kdf: str, params: dict, password: str, salt: bytes) -> bytes:
    params = check(kdf, params)
    secret = password_bytes(password)
    _ensure_memory(memory_needed(kdf, params))
    try:
        if kdf == ARGON2ID:
            return hash_secret_raw(
                secret, salt, params["passes"], params["memory_kib"], params["lanes"],
                KEY_LENGTH, Type.ID, params["version"],
            )
        return Scrypt(salt, KEY_LENGTH, 2 ** params["log2_n"], params["r"], params["p"]).derive(secret)
    except (HashingError, MemoryError):
        raise I8stError("memory", needed=memory_needed(kdf, params) // 2**20, available="?") from None
