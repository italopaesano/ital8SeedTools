"""A guess of the bits collected by the games, to encourage the player (R-STIMA-1).

Human input cannot be measured, so this is not a measurement: nothing depends on
it, and `assurance` never reads it.
"""

import math
from collections import Counter

HABIT = 2  # times the same pair of keys still counts as a surprise
CLICK, SAME_CLICK = 4, 1
MOTION, MOTIONS, STEP = 0.02, 2000, 2  # bits, how many movements count, pixels of each


class Estimate:
    """Shared by the three games: `bits` only grows."""

    def __init__(self) -> None:
        self.bits = 0.0
        self._key: int | None = None
        self._pairs: Counter = Counter()
        self._cell: int | None = None
        self._position = (-math.inf, -math.inf)
        self._motions = 0

    def key(self, code: int) -> None:
        """One bit for the moment, one for the choice until it becomes a habit; a repeated key gives none."""
        if code != self._key:
            pair = self._key, code
            self._pairs[pair] += 1
            self.bits += 2 if self._pairs[pair] <= HABIT else 1
        self._key = code

    def click(self, cell: int) -> None:
        self.bits += SAME_CLICK if cell == self._cell else CLICK
        self._cell = cell

    def motion(self, x: float, y: float) -> None:
        if self._motions < MOTIONS and math.dist(self._position, (x, y)) >= STEP:
            self._position = x, y
            self._motions += 1
            self.bits += MOTION

    def virtual_roll(self) -> None:
        """The value comes from the kernel: the player chooses only the moment."""
        self.bits += 1
