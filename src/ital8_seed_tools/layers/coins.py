"""Rounding with a coin: where a hidden bit finds its place without leaving a trace (R-STEGO-3).

A reduced picture has values such as 87.3, and a file only holds whole ones: 87.3 becomes 87. A value about halfway, such as
87.48 or 87.51, could go either way: there a coin decides, always, whether something is hidden or not. To hide a bit, some
coins are tossed again until they fall the right way: the picture that comes out could have come out by itself.
"""

import secrets
import struct
from array import array
from collections.abc import Iterable, Iterator

from cryptography.hazmat.primitives.ciphers import Cipher, CipherContext, algorithms

EDGE = 0.05  # how far from halfway a coin is still tossed; with 0.1 the copy itself would begin to look unusual
_ONE = 2**32


def stream(key: bytes) -> CipherContext:
    """ChaCha20 from counter 0 and a zero nonce: what it makes of zeros is the keystream."""
    return Cipher(algorithms.ChaCha20(key, bytes(16)), mode=None).encryptor()


def words(source: CipherContext) -> Iterator[int]:
    """What is left of the keystream, 4 bytes at a time, as big-endian integers."""
    while True:
        yield from struct.unpack(">1024I", source.update(bytes(4096)))


class Coins:
    """The rounded values, and the ones that can still be tossed."""

    def __init__(self, values: array) -> None:
        self.pixels = bytearray(len(values))
        self.free: dict[int, int] = {}  # index -> the lower value and the chance of the higher one, as one number times 2^32
        self._random = words(stream(secrets.token_bytes(32)))
        for index, value in enumerate(values):
            if value >= 255:
                self.pixels[index] = 255
            elif value > 0:
                lower = int(value)
                chance = 0.5 + (value - lower - 0.5) / (2 * EDGE)
                if 0 < chance < 1 and not _grey(values, index):
                    self.free[index] = int((lower + chance) * _ONE)
                else:
                    self.pixels[index] = lower + (chance >= 0.5)
        self.toss(self.free)

    def chance(self, index: int) -> float:
        return self.free[index] % _ONE / _ONE

    def toss(self, indexes: Iterable[int]) -> None:
        """Every value goes up as often as it is near to the higher one."""
        for index in indexes:
            self.pixels[index] = self.free[index] + next(self._random) >> 32


def _grey(values: array, index: int) -> bool:
    """A grey pixel stays grey: three coins would give it a tint that no other program gives."""
    first = index - index % 3
    return values[first] == values[first + 1] == values[first + 2]
