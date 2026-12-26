"""Steganography, method lsb-perm version 1 (Format §7.2): only read, for the images made before 0.0.6."""

from collections.abc import Iterator

from ..base.errors import CorruptError
from . import kdf, png
from .detect import layer_of
from .keystream import pieces

PARAMS = {"memory_kib": 65536, "passes": 3, "lanes": 4, "version": 19}
_CLEAR_LSB = bytes(value & 0xFE for value in range(256))


def salt_of(picture: png.Picture) -> bytes:
    """It does not depend on the hidden bits, so that the reader can compute it again."""
    return picture.digest(picture.values.translate(_CLEAR_LSB))


def key_of(picture: png.Picture, password: str) -> bytes:
    return kdf.derive(kdf.ARGON2ID, PARAMS, password, salt_of(picture))


def order(key: bytes, total: int) -> Iterator[int]:
    """Partial Fisher-Yates shuffle that stores only the positions already moved."""
    words = (int.from_bytes(piece, "big") for piece in pieces(key, 4))
    moved: dict[int, int] = {}
    for i in range(total):
        n = total - i
        limit = 2**32 // n * n
        word = next(words)
        while word >= limit:
            word = next(words)
        j = i + word % n
        chosen = moved.get(j, j)
        moved[j] = moved.pop(i, i)
        yield chosen


def extract(picture: png.Picture, password: str) -> bytes:
    """Length and payload, most significant bit first, from the least significant bits of the chosen values."""
    places, limit = order(key_of(picture, password), len(picture.values)), len(picture.values) // 100

    def take(count: int) -> bytes:
        bits = "".join(str(picture.values[next(places)] & 1) for _ in range(8 * count))
        return int(bits or "0", 2).to_bytes(count, "big")

    length = int.from_bytes(take(4), "big") if limit >= 32 else limit
    if 32 + 8 * length > limit:
        raise CorruptError("nothing-hidden")
    payload = take(length)
    if layer_of(payload) is None:
        raise CorruptError("nothing-hidden")
    return payload
