"""Steganography, method lsb-perm version 2 (Format §7): an image that hides something is made like one that does not.

The key gives a piece of 64 bytes to each value of the image. The hidden bytes are the sum, without carry, of the pieces of
the odd values: no single value says anything, and `coins` finds which ones to make odd.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

from ..base.errors import CorruptError, UsageError, VerifyError
from . import coins, cover, kdf, png
from .detect import layer_of

METHOD, METHOD_VERSION = "lsb-perm", 2
PARAMS = {"memory_kib": 1048576, "passes": 1, "lanes": 4, "version": 19}  # to try passwords on an image must be slow
BLOCK, PIXELS_PER_BLOCK = 64, 24_000
MAX_PAYLOAD = 18_000  # the photograph of a phone, 12 million pixels, holds them; more would be slow


@dataclass(frozen=True)
class Canvas:
    """The copy of the cover, ready to hide something; as it is, it hides nothing."""

    picture: png.Picture
    coins: list[list[coins.Coin]]


def _copied_pixels(payload_length: int) -> int:
    if payload_length > MAX_PAYLOAD:
        raise UsageError("too-much-to-hide", limit=MAX_PAYLOAD)
    return PIXELS_PER_BLOCK * -(-(4 + payload_length) // BLOCK)


def min_pixels(payload_length: int, stricter: int = 0) -> int:
    """Smallest cover for a payload; settings can only raise it (R-SET-3)."""
    return max(cover.min_pixels(_copied_pixels(payload_length)), stricter)


def prepare(data: bytes, payload_length: int) -> Canvas:
    """Make the copy, and refuse it if there are too few coins: in a flat drawing, or in one without colours."""
    copy = cover.reduced(data, _copied_pixels(payload_length))
    pixels, found = coins.rounded(copy.values, copy.width * copy.height // PIXELS_PER_BLOCK)
    return Canvas(png.Picture(copy.width, copy.height, pixels, copy.profile), found)


def salt_of(picture: png.Picture) -> bytes:
    """It comes from the pixels that carry nothing: what is hidden does not change it."""
    return picture.digest(b"".join(picture.values[start : start + coins.SKIPPED] for start in range(0, len(picture.values), coins.PERIOD)))


def key_of(picture: png.Picture, password: str) -> bytes:
    return kdf.derive(kdf.ARGON2ID, PARAMS, password, salt_of(picture))


def pieces(key: bytes) -> Iterator[bytes]:
    """ChaCha20 from counter 0 and a zero nonce, a block at a time: what it makes of zeros is the keystream."""
    source, zeros = Cipher(algorithms.ChaCha20(key, bytes(16)), mode=None).encryptor(), bytes(1024 * BLOCK)
    while True:
        chunk = source.update(zeros)
        for start in range(0, len(chunk), BLOCK):
            yield chunk[start : start + BLOCK]


def sums(picture: png.Picture, key: bytes, kept: dict[int, int]) -> list[int]:
    """The hidden blocks. The values in `kept` are left out: for them it receives their piece."""
    blocks = picture.width * picture.height // PIXELS_PER_BLOCK
    if not blocks:
        raise CorruptError("nothing-hidden")
    carriers = b"".join(picture.values[start + coins.SKIPPED : start + coins.PERIOD] for start in range(0, len(picture.values), coins.PERIOD))
    source = pieces(key)
    result = [int.from_bytes(next(source), "big") for _ in range(blocks)]
    for number, (value, piece) in enumerate(zip(carriers, source)):
        if number in kept:
            kept[number] = int.from_bytes(piece, "big")
        elif value & 1:
            result[number % blocks] ^= int.from_bytes(piece, "big")
    return result


def extract(picture: png.Picture, key: bytes) -> bytes:
    data = b"".join(block.to_bytes(BLOCK, "big") for block in sums(picture, key, {}))
    length = int.from_bytes(data[:4], "big")
    payload = data[4 : 4 + length]
    if len(payload) != length or layer_of(payload) is None:
        raise CorruptError("nothing-hidden")
    return payload


def embed(canvas: Canvas, payload: bytes, key: bytes) -> None:
    """Only the blocks that are needed; of the last one, only the bits that are needed: the rest is left to chance."""
    content = len(payload).to_bytes(4, "big") + payload
    wanted = [content[start : start + BLOCK] for start in range(0, len(content), BLOCK)]
    kept = {coins.number_of(index): 0 for block in canvas.coins[: len(wanted)] for index, _ in block}
    for part, found, mine in zip(wanted, sums(canvas.picture, key, kept), canvas.coins):
        surplus = 8 * (BLOCK - len(part))
        sides = coins.choose([kept[coins.number_of(index)] >> surplus for index, _ in mine], found >> surplus ^ int.from_bytes(part, "big"))
        if sides is None:
            raise UsageError("image-too-plain")
        coins.lay(canvas.picture.values, mine, sides)


def hide(canvas: Canvas, payload: bytes, password: str) -> bytes:
    """Return the new image, after having read it back."""
    if layer_of(payload) is None:
        raise UsageError("not-hideable")
    embed(canvas, payload, key_of(canvas.picture, password))
    image = png.write(canvas.picture)
    if reveal(image, password) != payload:
        raise VerifyError("read-back")
    return image


def reveal(image: bytes, password: str) -> bytes:
    picture = png.read(image)
    return extract(picture, key_of(picture, password))
