"""Inputs shared by the tests. The seeds are published test values: never use them."""

import io
import struct
import zlib

from PIL import Image

FAST = {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
FAST_SCRYPT = {"log2_n": 10, "r": 8, "p": 1}
WORDS_12 = ("abandon " * 11 + "about").split()


def noise(length: int, seed: int = 1) -> bytes:
    """Repeatable bytes, good enough to look like a photo."""
    state, output = seed, bytearray()
    while len(output) < length:
        state = state * 6364136223846793005 + 1442695040888963407 & 2**64 - 1
        output += (state >> 16).to_bytes(6, "big")
    return bytes(output[:length])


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
