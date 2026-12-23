"""The third game: real dice, and virtual ones (R-F3-1, R-F3-2)."""

import math
import time

from gi.repository import Gdk

from .. import generation, sources
from ..accumulator import PRESSED
from ..messages import text
from . import board
from .games import GamePage, Match, settle
from .themes import Theme, piece
from .widgets import switch


class DicePage(GamePage):
    """Real rolls are typed with six buttons or the keys 1 to 6.

    With `enough` it only collects real dice, for a password of the inner layer (R-PWD-3).
    """

    step = "dice"
    computer_moves = 12
    X, STEP, SHOWN = 104, 96, 112
    ROLL_SECONDS = 0.55

    def __init__(self, match: Match, enough: int | None = None) -> None:
        super().__init__(text("gui.dice.title"), "", match, alone=not enough)
        self._enough = enough
        self._landed = [(value, "real") for value, _ in match.real] + [(value, "user") for value, _ in match.virtual]
        self._landed = [(*roll, 0.0) for roll in self._landed]
        self._pressed_at = [0.0] * 7
        self._rolling: tuple[float, int] | None = None
        if enough:
            self.step, self.explains = None, False
        else:
            self.actions.prepend(switch([text("gui.dice.real"), text("gui.dice.virtual")], 0, self._choose))
        self._choose(0)

    def _choose(self, kind: int) -> None:
        self._real = kind == 0
        self.hint = text("gui.dice.real-hint" if self._real else "gui.dice.virtual-hint", limit=generation.VIRTUAL_ROLLS)
        self.animate()

    def key(self, kind: int, value: int, code: int, milliseconds: int) -> bool:
        character = chr(Gdk.keyval_to_unicode(value))
        if not self._real or character not in "123456":
            return False
        if kind == PRESSED:
            self._add_real(int(character))
        return True

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        if self._real:
            value = int((x - self.X + self.STEP / 2) // self.STEP) + 1
            if 1 <= value <= 6 and 110 < y < 210:
                self._add_real(value)
        elif 56 < x < 470 and 100 < y < 224:
            self._throw()

    def _add_real(self, value: int) -> None:
        if len(self.match.real) < generation.REAL_ROLLS:
            self.match.real.append((value, time.monotonic_ns()))
            self._pressed_at[value] = time.monotonic()
            self._land(value, "real")

    def _throw(self) -> None:
        """The roll counts from the click; the die only takes a moment to stop."""
        moment = time.monotonic_ns()
        self._stop_rolling()
        if len(self.match.virtual) < generation.VIRTUAL_ROLLS:
            value = sources.virtual_die()
            self.match.virtual.append((value, moment))
            self.match.estimate.virtual_roll()
            self._rolling = time.monotonic(), value
            self.animate(self.ROLL_SECONDS)

    def _stop_rolling(self) -> None:
        if self._rolling:
            value, self._rolling = self._rolling[1], None
            self._land(value, "user")

    def _land(self, value: int, kind: str) -> None:
        self._landed.append((value, kind, time.monotonic()))
        self.animate()

    def computer_move(self) -> None:
        self._land(sources.virtual_die(), "computer")

    def done(self) -> None:
        self.finish((self.match.real, self.match.virtual, self.computer))

    def draw(self, c, theme: Theme) -> None:
        now = time.monotonic()
        if self._rolling and now - self._rolling[0] >= self.ROLL_SECONDS:
            self._stop_rolling()
        if self._real:
            for value in range(1, 7):
                pressed = max(0.0, 1 - (now - self._pressed_at[value]) / 0.2)
                board.die(c, self.X + (value - 1) * self.STEP, 158, 70, value, theme.ivory, theme.ink, theme, pressed=pressed)
        else:
            self._draw_virtual(c, theme, now)
        count, limit = len(self.match.real if self._real else self.match.virtual), generation.VIRTUAL_ROLLS
        board.write(c, str(count), 820, 146, 46, theme.text, theme.title_font, theme.title_bold)
        caption = text("gui.dice.password-count", enough=self._enough) if self._enough else text(
            "gui.dice.real-count" if self._real else "gui.dice.virtual-count", limit=limit)
        board.write(c, caption, 820, 184, 14.5, theme.muted)
        board.panel(c, 46, 226, 868, 150, theme.hollow)
        if not self._landed:
            board.write(c, text("gui.dice.password-empty" if self._enough else "gui.dice.empty", enough=self._enough),
                        480, 301, 15, theme.muted, alpha=0.75)
        kinds = {"real": theme.ivory, "user": piece(*theme.accent), "computer": piece(*theme.machine)}
        for index, (value, kind, born) in enumerate(self._landed[-self.SHOWN:]):
            fall = (1 - settle((now - born) / 0.28)) * 40
            board.die(c, 76 + index % 28 * 30, 252 + index // 28 * 32 - fall, 21, value, kinds[kind], theme.ink, theme)
        if not self._enough:
            self.match.draw(c, theme)

    def _draw_virtual(self, c, theme: Theme, now: float) -> None:
        face = piece(*theme.accent)
        if self._rolling:
            t = (now - self._rolling[0]) / self.ROLL_SECONDS
            hop, turn = abs(math.sin(t * math.pi * 2)) * 34 * max(0.0, 1 - t), (1 - settle(t)) * 6
            shown = 1 + int(t * 15) % 6 if t < 0.85 else self._rolling[1]
            board.die(c, 134, 162 - hop, 88, shown, face, theme.ink, theme, angle=turn)
        else:
            last = self.match.virtual[-1][0] if self.match.virtual else 5
            board.die(c, 134, 162, 88, last, face, theme.ink, theme)
        board.write(c, text("gui.dice.roll"), 206, 150, 19, theme.text, bold=True, align=0)
        board.write(c, text("gui.dice.roll-note"), 206, 176, 14.5, theme.muted, align=0)
