"""Whom the result depends on (§6.6).

Entropy cannot be measured from the output: it is counted by construction. The
kernel is always there; a hardware generator is a second, separate one; enough
real dice do without both. The estimate shown during the games never enters
here (R-STIMA-1).
"""

from collections.abc import Iterable
from dataclasses import dataclass

DICE, TWO_GENERATORS, COMPUTER = "dice", "two-generators", "computer"

# Words -> real rolls, worth log2(6) bits each, that reach the target alone:
# 128 bits, 256 bits and, for the inner password, 88 bits.
ENOUGH_ROLLS = {12: 50, 24: 100, 8: 35}


@dataclass(frozen=True)
class Trust:
    whom: str
    missing_rolls: int  # real rolls still needed to depend on the dice alone


def assess(word_count: int, hardware_sources: Iterable[str], real_rolls: int) -> Trust:
    """`hardware_sources` are the sources actually read: `hwrng`, `tpm` or `kernel`.

    A fallback to the kernel is not a second generator. A virtual die is thrown
    by the kernel, so it is not a real roll.
    """
    missing = max(ENOUGH_ROLLS[word_count] - real_rolls, 0)
    if not missing:
        return Trust(DICE, 0)
    second = any(source != "kernel" for source in hardware_sources)
    return Trust(TWO_GENERATORS if second else COMPUTER, missing)
