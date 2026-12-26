"""A guess of the bits collected at the keyboard, to encourage the player (R-STIMA-1).

Human input cannot be measured, so this is not a measurement: nothing depends on
it, and `assurance` never reads it.
"""

from collections import Counter

HABIT = 2  # times the same pair of keys still counts as a surprise


class Estimate:
    """`bits` only grows."""

    def __init__(self) -> None:
        self.bits = 0
        self._key: int | None = None
        self._pairs: Counter = Counter()

    def key(self, code: int) -> None:
        """One bit for the moment, one for the choice until it becomes a habit; a repeated key gives none."""
        if code != self._key:
            pair = self._key, code
            self._pairs[pair] += 1
            self.bits += 2 if self._pairs[pair] <= HABIT else 1
        self._key = code
