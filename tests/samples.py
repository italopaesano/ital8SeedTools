"""Inputs shared by the tests. The seeds are published test values: never use them."""

import functools
import hashlib
import io
import struct
import zlib

from PIL import Image

FAST = {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
FAST_SCRYPT = {"log2_n": 10, "r": 8, "p": 1}
WORDS_12 = ("abandon " * 11 + "about").split()


def noise(length: int, seed: int = 1) -> bytes:
    """Repeatable bytes without any order: as an image, something full of colours."""
    return hashlib.shake_256(bytes([seed])).digest(length)


@functools.cache
def picture(width=500, height=420, mode="RGB", **save) -> bytes:
    size = {"RGB": 3, "RGBA": 4, "L": 1, "P": 1, "LA": 2}[mode]
    image = Image.frombytes(mode, (width, height), noise(width * height * size))
    output = io.BytesIO()
    image.save(output, "PNG", **save)
    return output.getvalue()


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def raw_png(width: int, height: int, depth: int, colour: int, rows: bytes, extra: bytes = b"", interlace: int = 0) -> bytes:
    header = struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, interlace)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + extra
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def photograph() -> bytes:
    """Large enough to hide a seed, or a short file: the copy that is really used is smaller."""
    return picture(1700, 1600)
