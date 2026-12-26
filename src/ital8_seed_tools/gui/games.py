"""The games of the user: keys here, dice in `dice.py` (§6.2). Both optional (R-GEN-3)."""

import time
from dataclasses import dataclass, field

from gi.repository import Gdk, GLib

from ..base.messages import text
from ..seed import sources
from ..seed.accumulator import PRESSED, key_event
from . import board
from .estimate import Estimate
from .table import BoardPage
from .themes import Theme, piece

COMPUTER_SECONDS = 1.5  # how long the computer seems to play
PAUSE = 500  # milliseconds between its last move and the next page
Rolls = list[tuple[int, int]]  # value, time


@dataclass
class Match:
    """What the two games share: the estimate of the keys, and the rolls, for the way back to the dice."""

    estimate: Estimate = field(default_factory=Estimate)
    real: Rolls = field(default_factory=list)
    virtual: Rolls = field(default_factory=list)

    def draw(self, c, theme: Theme) -> None:
        """What has been gathered so far, below the game: a journey knows how to show it."""

    def forget(self) -> None:
        """The rolls went into the key: nobody has to find them here afterwards."""
        self.real.clear()
        self.virtual.clear()


def settle(t: float) -> float:
    """From 0 to 1 with a small bounce, like a piece dropped on the table."""
    t = max(0.0, min(1.0, t))
    return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2


class GamePage(BoardPage):
    """Played by the user, by the computer or skipped: the result goes straight to `generation`."""

    explains = True
    computer_moves = 24

    def __init__(self, title: str, hint: str, match: Match, alone: bool = True) -> None:
        super().__init__(title, hint)
        self.match = match
        self.computer = False
        self._left = self._timer = 0
        if alone:
            self.action(text("gui.game.alone"), self._play_alone, note=text("gui.game.alone-note"))
        self.next(self.done)

    def done(self) -> None:
        raise NotImplementedError

    def computer_move(self) -> None:
        """Only for the eyes: what the computer plays is 32 bytes of the kernel for each record (R-ACC-3)."""
        raise NotImplementedError

    def _play_alone(self) -> None:
        if not self.computer:
            self.computer = True
            self._left = self.computer_moves
            self._timer = GLib.timeout_add(int(1000 * COMPUTER_SECONDS / self.computer_moves), self._next_move)

    def _next_move(self) -> bool:
        if self._left:
            self._left -= 1
            self.computer_move()
            self.animate()
            return True
        self._timer = GLib.timeout_add(PAUSE, self._end_alone)
        return False

    def _end_alone(self) -> bool:
        self._timer = 0
        self.done()
        return False

    def _stop(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def pause(self) -> None:
        if self._timer:
            self._stop()
            self.computer = False  # it has not finished: it can be asked again

    def closed(self) -> None:
        self._stop()


class KeysPage(GamePage):
    """F1: every key pressed and released, whatever it is, with its time (R-F1-1)."""

    TRAY = 40, 104, 880, 270
    TILES = 70  # the oldest ones fade and disappear

    def __init__(self, match: Match) -> None:
        super().__init__(text("gui.keys.title"), text("gui.keys.hint"), match)
        self._typed, self._events = bytearray(), bytearray()
        self._tiles: list[tuple] = []

    def key(self, kind: int, value: int, code: int, milliseconds: int) -> bool:
        moment = time.monotonic_ns()
        if kind == PRESSED or self._events:  # not the release of a key pressed on the page before
            self._events += key_event(kind, code, moment, milliseconds)
        if kind == PRESSED:
            character = chr(Gdk.keyval_to_unicode(value))
            if character != "\0":
                self._typed += character.encode("utf-8", "surrogatepass")
            self.match.estimate.key(code)
            colour = sources.below(5)
            self._drop(character.upper() if character.isprintable() else "", None if sources.below(6) else colour)
            self.animate()
        return True

    def _drop(self, letter: str, kind: int | str | None) -> None:
        somewhere = lambda room: sources.below(200) * room / 200
        self._tiles.append((letter, 74 + somewhere(780), 116 + somewhere(200), somewhere(2) - 1, kind, time.monotonic()))
        del self._tiles[: -self.TILES]

    def computer_move(self) -> None:
        self._drop(chr(65 + sources.below(26)), "computer")

    def done(self) -> None:
        self.finish((self._typed, self._events, self.computer))

    def closed(self) -> None:
        super().closed()
        self._tiles.clear()

    def draw(self, c, theme: Theme) -> None:
        board.panel(c, *self.TRAY, theme.hollow)
        if not self._tiles:
            board.write(c, text("gui.keys.empty"), 480, 239, 20, theme.muted, bold=True, alpha=0.75)
        c.save()
        board.rounded(c, *self.TRAY, 20)
        c.clip()
        now, count = time.monotonic(), len(self._tiles)
        for index, (letter, x, y, lean, kind, born) in enumerate(self._tiles):
            t, alpha = settle((now - born) / 0.3), min(1.0, 0.3 + (index + 14) / count)
            c.save()
            c.translate(x + 21, y + 21 - (1 - t) * 70)
            c.rotate(lean * theme.tilt * t)
            face = piece(*theme.machine) if kind == "computer" else theme.ivory if kind is None else theme.colours[kind]
            board.tile(c, -21, -21, 42, 42, face, theme, depth=6, radius=8, alpha=alpha)
            board.write(c, letter, 0, 0, 22, theme.ink if kind is None or kind in theme.light else "#ffffff", bold=True, alpha=alpha)
            c.restore()
        c.restore()
        self.match.draw(c, theme)
