"""Steganography, method lsb-perm version 2 (Format §7): what is hidden looks like what the coins do by themselves.

Each hidden bit is the parity of about 490 values scattered over the whole image: 1 if the odd ones are odd in number. To
change it, it is enough that one of its coins falls the other way.
"""

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from ..base.errors import CorruptError, UsageError, VerifyError
from . import coins, cover, kdf, png, stego_old
from .detect import layer_of

METHOD, METHOD_VERSION = "lsb-perm", 2
PARAMS = {"memory_kib": 65536, "passes": 3, "lanes": 4, "version": 19}
PIXELS_PER_BYTE = 1500
MAX_PAYLOAD = 10_000  # an image of 15 million pixels: more would be slow, and strange
ADVANTAGE = 0.001  # how much better than guessing, at most, for whoever had the original and knew all but the password
_SALT_EVERY = 24  # values: one pixel in eight gives the salt, and never carries anything


@dataclass(frozen=True)
class Canvas:
    """The copy of the cover, ready to hide something."""

    picture: png.Picture
    rounding: coins.Coins


def _copied_pixels(payload_length: int) -> int:
    if payload_length > MAX_PAYLOAD:
        raise UsageError("too-much-to-hide", limit=MAX_PAYLOAD)
    return PIXELS_PER_BYTE * (4 + payload_length)


def min_pixels(payload_length: int, stricter: int = 0) -> int:
    """Smallest cover for a payload; settings can only raise it (R-SET-3)."""
    return max(cover.min_pixels(_copied_pixels(payload_length)), stricter)


def prepare(data: bytes, payload_length: int) -> Canvas:
    """Make the copy, and refuse it if there are too few coins: in a flat drawing, or in one without colours."""
    copy = cover.reduced(data, _copied_pixels(payload_length))
    rounding = coins.Coins(copy.values)
    canvas = Canvas(png.Picture(copy.width, copy.height, rounding.pixels, copy.profile), rounding)
    bits = 8 * _capacity(canvas.picture)
    fair = sum(1 - abs(1 - 2 * rounding.chance(index)) for index in rounding.free if _carries(index))
    if bits / 2 * math.exp(-fair / bits) > ADVANTAGE:  # how it is worked out is in the specification, §7.1
        raise UsageError("image-too-plain")
    return canvas


def _capacity(picture: png.Picture) -> int:
    return picture.width * picture.height // PIXELS_PER_BYTE


def _carries(index: int) -> bool:
    return index % _SALT_EVERY > 2


def salt_of(picture: png.Picture) -> bytes:
    return picture.digest(b"".join(picture.values[start : start + 3] for start in range(0, len(picture.values), _SALT_EVERY)))


def derive_key(password: str, salt: bytes) -> bytes:
    return kdf.derive(kdf.ARGON2ID, PARAMS, password, salt)


def layout(picture: png.Picture, key: bytes) -> tuple[bytes, Iterator[tuple[int, int]]]:
    """What the key decides: the mask of the hidden bytes; and, for each value that carries something, which bit it belongs to."""
    size = _capacity(picture)
    if size <= 4:
        raise CorruptError("nothing-hidden")
    source = coins.stream(key)
    mask, words = source.update(bytes(size)), coins.words(source)
    return mask, ((index, word % (8 * size)) for index, word in zip(range(len(picture.values)), words) if _carries(index))


def _masked(data: bytes, mask: bytes) -> bytes:
    return bytes(one ^ other for one, other in zip(data, mask, strict=True))


def extract(picture: png.Picture, key: bytes) -> bytes:
    mask, shares = layout(picture, key)
    parity = bytearray(8 * len(mask))
    for index, bit in shares:
        parity[bit] ^= picture.values[index] & 1
    data = _masked(int("".join(map(str, parity)), 2).to_bytes(len(mask), "big"), mask)
    payload = data[4 : 4 + int.from_bytes(data[:4], "big")]
    if len(payload) != int.from_bytes(data[:4], "big") or layer_of(payload) is None:
        raise CorruptError("nothing-hidden")
    return payload


def embed(canvas: Canvas, payload: bytes, key: bytes) -> None:
    """Toss again the coins of each bit that is not the wanted one, until it is."""
    values, rounding = canvas.picture.values, canvas.rounding
    mask, shares = layout(canvas.picture, key)
    wanted = _masked((len(payload).to_bytes(4, "big") + payload).ljust(len(mask), b"\0"), mask)
    parity = bytearray(8 * len(mask))
    free: list[list[int]] = [[] for _ in parity]
    for index, bit in shares:
        if index in rounding.free:
            free[bit].append(index)
        else:
            parity[bit] ^= values[index] & 1

    def odd(indexes: Iterable[int]) -> int:
        return sum(values[index] for index in indexes) & 1

    for bit, indexes in enumerate(free):
        missing = parity[bit] ^ wanted[bit // 8] >> 7 - bit % 8 & 1
        while odd(indexes) != missing:
            if not indexes:
                raise UsageError("image-too-plain")
            rounding.toss(indexes)


def hide(canvas: Canvas, payload: bytes, password: str) -> bytes:
    """Return the new image, after having read it back."""
    if layer_of(payload) is None:
        raise UsageError("not-hideable")
    embed(canvas, payload, derive_key(password, salt_of(canvas.picture)))
    image = png.write(canvas.picture)
    if reveal(image, password) != payload:
        raise VerifyError("read-back")
    return image


def reveal(image: bytes, password: str) -> bytes:
    """The image does not say how it was made: first the method of today, then the old one."""
    picture = png.read(image)
    try:
        return extract(picture, derive_key(password, salt_of(picture)))
    except CorruptError:
        return stego_old.extract(picture, derive_key(password, stego_old.salt_of(picture)))
