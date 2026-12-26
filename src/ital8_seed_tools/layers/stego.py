"""Steganography, method lsb-perm version 1 (Format §7)."""

import hashlib
import struct
from collections.abc import Iterator

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

from ..base.errors import CorruptError, UsageError, VerifyError
from . import kdf, png
from .detect import layer_of

METHOD, METHOD_VERSION = "lsb-perm", 1
PARAMS = {"memory_kib": 65536, "passes": 3, "lanes": 4, "version": 19}
_CLEAR_LSB = bytes(value & 0xFE for value in range(256))


def bits_needed(payload_length: int) -> int:
    return 32 + 8 * payload_length


def capacity(carriers: int) -> int:
    """At most 1 % of the carriers may change."""
    return carriers // 100


def min_pixels(payload_length: int, stricter: int = 0) -> int:
    """Smallest cover for a payload; settings can only raise it (R-SET-3)."""
    return max(-(-bits_needed(payload_length) * 100 // 3), stricter)


def carrier_values(picture: png.Picture) -> bytearray:
    """R, G and B of every pixel in raster order; alpha is not a carrier."""
    values = bytearray(picture.pixels)
    if picture.channels == 4:
        del values[3::4]
    return values


def derive_salt(picture: png.Picture) -> bytes:
    """Independent of the hidden bits, so that the reader can compute it again."""
    size = struct.pack(">II", picture.width, picture.height)
    return hashlib.sha256(size + carrier_values(picture).translate(_CLEAR_LSB)).digest()


def derive_key(password: str, salt: bytes) -> bytes:
    return kdf.derive(kdf.ARGON2ID, PARAMS, password, salt)


def keystream(key: bytes) -> Iterator[int]:
    """ChaCha20 from counter 0 and a zero nonce, as big-endian 32-bit integers."""
    stream = Cipher(algorithms.ChaCha20(key, bytes(16)), mode=None).encryptor()
    while True:
        for (word,) in struct.iter_unpack(">I", stream.update(bytes(4096))):
            yield word


def carrier_order(key: bytes, total: int) -> Iterator[int]:
    """Partial Fisher-Yates shuffle that stores only the positions already moved."""
    words = keystream(key)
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


def _offset(carrier: int, channels: int) -> int:
    pixel, channel = divmod(carrier, 3)
    return pixel * channels + channel


def embed(picture: png.Picture, payload: bytes, password: str) -> None:
    """Write length and payload, most significant bit first, into the chosen carriers."""
    if bits_needed(len(payload)) > capacity(picture.carriers):
        raise UsageError("image-too-small", pixels=min_pixels(len(payload)))
    stream = len(payload).to_bytes(4, "big") + payload
    order = carrier_order(derive_key(password, derive_salt(picture)), picture.carriers)
    for byte in stream:
        for shift in range(7, -1, -1):
            offset = _offset(next(order), picture.channels)
            picture.pixels[offset] = picture.pixels[offset] & 0xFE | byte >> shift & 1


def extract(picture: png.Picture, password: str) -> bytes:
    order = carrier_order(derive_key(password, derive_salt(picture)), picture.carriers)

    def take(count: int) -> bytes:
        output = bytearray()
        for _ in range(count):
            byte = 0
            for _ in range(8):
                byte = byte << 1 | picture.pixels[_offset(next(order), picture.channels)] & 1
            output.append(byte)
        return bytes(output)

    limit = capacity(picture.carriers)
    length = int.from_bytes(take(4), "big") if limit >= 32 else limit
    if bits_needed(length) > limit:
        raise CorruptError("nothing-hidden")
    payload = take(length)
    if layer_of(payload) is None:
        raise CorruptError("nothing-hidden")
    return payload


def hide(cover: bytes, payload: bytes, password: str, stricter: int = 0) -> tuple[bytes, list[str]]:
    """Return the new image and the kinds of metadata that could not be copied."""
    if layer_of(payload) is None:
        raise UsageError("not-hideable")
    picture = png.read(cover)
    png.check_cover(cover, picture.channels)
    if picture.width * picture.height < min_pixels(len(payload), stricter):
        raise UsageError("image-too-small", pixels=min_pixels(len(payload), stricter))
    embed(picture, payload, password)
    image, lost = png.write(picture)
    if reveal(image, password) != payload:
        raise VerifyError("read-back")
    return image, lost


def reveal(image: bytes, password: str) -> bytes:
    return extract(png.read(image), password)
