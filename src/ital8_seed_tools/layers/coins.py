"""Rounding with a coin: where a hidden bit finds its place without leaving a trace (R-STEGO-3).

A reduced picture has values such as 87.3, and a file only holds whole ones: 87.3 becomes 87. With 87.4998 or 87.5003 it
depends on how each program counts: there a fair coin decides, always, whether something is hidden or not. To hide something
the coins are chosen, among all the ways that say it, by chance: the picture that comes out could have come out by itself.
"""

import secrets
from array import array
from collections.abc import Iterable

from ..base.errors import UsageError

ENOUGH = 640  # coins in each block of 512 bits: with 128 to spare, a way is always found
FARTHEST = 0.05  # from halfway: in an ordinary photograph 0.005 is enough
SKIPPED, PERIOD = 3, 24  # of each eight pixels the first one carries nothing

Coin = tuple[int, int]  # which value, and the lower of the two it can have


def rounded(values: array, blocks: int) -> tuple[bytearray, list[list[Coin]]]:
    """The whole values, and the coins of each block: the values that are nearest to halfway, already tossed."""
    pixels, near = bytearray(len(values)), [[] for _ in range(blocks)]
    for index, value in enumerate(values):
        value = min(max(value, 0.0), 255.0)
        lower = int(value)
        distance = abs(value - lower - 0.5)
        pixels[index] = lower + (value - lower >= 0.5)
        if distance < FARTHEST and index % PERIOD >= SKIPPED and not _grey(values, index):
            near[number_of(index) % blocks].append((distance, index, lower))
    coins = [[(index, lower) for _, index, lower in sorted(block)[:ENOUGH]] for block in near]
    if any(len(block) < ENOUGH for block in coins):
        raise UsageError("image-too-plain")
    for block in coins:
        lay(pixels, block, secrets.randbits(ENOUGH))
    return pixels, coins


def _grey(values: array, index: int) -> bool:
    """A grey pixel stays grey: three coins would give it a tint that no other program gives."""
    first = index - index % 3
    return values[first] == values[first + 1] == values[first + 2]


def number_of(index: int) -> int:
    """The values that carry something have numbers of their own, without gaps."""
    return index // PERIOD * (PERIOD - SKIPPED) + index % PERIOD - SKIPPED


def lay(pixels: bytearray, coins: Iterable[Coin], sides: int) -> None:
    """Coin number n makes its value odd if bit n of `sides` is 1."""
    for place, (index, lower) in enumerate(coins):
        pixels[index] = lower + ((lower ^ sides >> place) & 1)


def choose(pieces: list[int], wanted: int) -> int | None:
    """Which pieces to add up (without carry) to get what is wanted: one of all the possible ways, each as likely as the others.

    It starts from sides chosen by chance; what is missing is made up with a system of equations, one for each bit.
    """
    sides = secrets.randbits(len(pieces))
    solved: dict[int, tuple[int, int]] = {}  # number of bits -> a sum of pieces that long, and which ones
    for place, piece in enumerate(pieces):
        which = 1 << place
        if sides & which:
            wanted ^= piece
        while piece and (known := solved.get(piece.bit_length())):
            piece, which = piece ^ known[0], which ^ known[1]
        if piece:
            solved[piece.bit_length()] = piece, which
    while wanted:
        if not (known := solved.get(wanted.bit_length())):
            return None
        wanted, sides = wanted ^ known[0], sides ^ known[1]
    return sides
