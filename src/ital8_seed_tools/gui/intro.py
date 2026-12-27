"""Before the journeys: what the program does, in plain words, then the two maps (R-GUI-8)."""

import math
import time

from gi.repository import GLib

from ..base.messages import text
from ..seed import sources
from ..seed.generation import COMPUTER, USER
from . import board
from .board import disc
from .figures import chest, coast, lock
from .games import settle
from .ground import draw_ground
from .hideout import Dig
from .journey import SHEET
from .sea import CHIP, DICE, KEYS, MACHINE, NAMES, Trip, draw_sea
from .table import BoardPage
from .themes import Theme, piece
from .widgets import rename

STAGES = ("crypt", "wall", "hatch", "map")


class Intro(BoardPage):
    """Two pages that can be skipped. Behind « Perché? » there is a third one: locks to break."""

    asks = False
    BOX, COLUMNS, ROWS = (40, 23, 880, 73), 44, 3
    EVERY, GLOW = 330, 1.8  # milliseconds between a light and the next, seconds a light lasts
    LOCKS = (("machine", False), ("chip", False), ("keys", True), ("dice", False))  # striped: only an estimate

    def __init__(self, again: bool = False) -> None:
        super().__init__("")
        self.leave = None if again else "quit"
        self._again, self._card = again, 0
        self._lights: list[tuple[int, int, float]] = []
        self._broken: set[int] = set()
        self._hit = self._opened_at = 0.0
        self._trip, self._dig = Trip(chip=True), Dig()
        self._trip.played = {MACHINE: COMPUTER, CHIP: COMPUTER, KEYS: USER}
        self._timer = GLib.timeout_add(self.EVERY, self._light)
        self._back = self.action(text("gui.intro.back"), lambda: self._turn(-1))
        self._skip = self.action(text("gui.intro.return" if again else "gui.intro.skip"), self.finish)
        self.next(lambda: self._turn(1))
        self._turn(0)

    def _turn(self, step: int) -> None:
        last = 2 if self._again else 1
        if self._card + step > last:
            self.finish()
            return
        self._card += step
        self.title = text(f"gui.intro.{('title', 'maps', 'locks')[self._card]}") if self._card else ""
        self._back.set_visible(self._card > 0)
        self._skip.set_visible(self._card < last if self._again else self._card == 0)
        rename(self.default, text("gui.next" if self._card < last else "gui.intro.return" if self._again else "gui.intro.start"))
        self.animate()

    def _light(self) -> bool:
        """Any light, every time: nobody knows which one is next."""
        if self._card == 0:
            self._lights = [*self._lights[-6:], (sources.below(self.COLUMNS), sources.below(self.ROWS), time.monotonic())]
            self.animate(self.GLOW)
        return True

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def draw(self, c, theme: Theme) -> None:
        (self._purpose, self._two_maps, self._break_the_locks)[self._card](c, theme)

    def _purpose(self, c, theme: Theme) -> None:
        self._draw_lights(c, theme)
        for y, key in ((126, "title"), (160, "title-end")):
            board.write(c, text(f"gui.intro.{key}"), 48, y, 26.5, theme.text, theme.title_font, theme.title_bold, 0)
        board.write(c, text("gui.intro.rule"), 48, 196, 17, theme.accent[0 if theme.dark else 1], bold=True, align=0, room=864)
        board.write(c, text("gui.intro.entropy"), 48, 221, 14, theme.muted, align=0, room=864)
        for left, name, steps in ((48, "key", NAMES[:4]), (494, "hide", STAGES)):
            board.write(c, text(f"gui.intro.{name}"), left, 259, 18, theme.text, theme.title_font, theme.title_bold, 0)
            for number, step in enumerate(steps):
                y = 291 + number * 47
                self._bullet(c, theme, str(number + 1), left + 12, y)
                board.paragraph(c, text(f"gui.intro.{step}-text"), left + 34, y, 384, 13.8, theme.text, lead=text(f"gui.intro.{step}"))
            board.write(c, text(f"gui.intro.{name}-end"), left, 488, 14, theme.text, bold=True, align=0, room=424)

    def _draw_lights(self, c, theme: Theme) -> None:
        x, y, w, h = self.BOX
        board.panel(c, x, y, w, h, theme.hollow, 14)
        spot = lambda column, row: (x + 35.8 + column * 18.8, y + 17 + row * 19.3)
        shore, now = coast(theme), time.monotonic()
        for column in range(self.COLUMNS):
            for row in range(self.ROWS):
                disc(c, *spot(column, row), 2.4, shore, 0.32)
        for column, row, born in self._lights:
            glow = min(1.0, (now - born) / 0.09) * max(0.0, 1 - (now - born) / self.GLOW)
            for radius, alpha in ((15, 0.14), (9.5, 0.24), (5.4, 1)):
                disc(c, *spot(column, row), radius, theme.accent[0], alpha * glow)

    @staticmethod
    def _bullet(c, theme: Theme, mark: str, x: float, y: float) -> None:
        disc(c, x, y, 11.5, theme.accent[0])
        board.mark(c, mark, x, y, 13, theme.ink)

    def _two_maps(self, c, theme: Theme) -> None:
        marks = ("1", "2", "3", "4", "★"), ("1", "2", "3", "✕", "★")
        scale = 426 / SHEET[2]
        for number, (left, journey, steps) in enumerate(((44, "sea", NAMES), (490, "ground", (*STAGES, "back")))):
            board.write(c, text(f"gui.intro.{journey}.title"), left + 6, 86, 18, theme.text, theme.title_font, theme.title_bold, 0)
            c.save()
            c.translate(left, 104)
            c.scale(scale, scale)
            c.translate(-SHEET[0], -SHEET[1])
            if number:
                draw_ground(c, theme, self._dig, 0.62, names=False, walking=True)
            else:
                draw_sea(c, theme, self._trip, 3.45, DICE, leg=(3, 4), names=False)
            c.restore()
            for row, step in enumerate(steps):
                y = 268 + row * 41
                self._bullet(c, theme, marks[number][row], left + 17, y)
                board.write(c, text(f"gui.intro.{journey}.{step}"), left + 38, y - 8, 14.5, theme.text, bold=True, align=0, room=400)
                board.write(c, text(f"gui.intro.{journey}.{step}-text"), left + 38, y + 10, 12.5, theme.muted, align=0, room=400)
        board.write(c, text("gui.intro.crossroads"), 480, 496, 14.5, theme.text, bold=True, room=864)

    def _break_the_locks(self, c, theme: Theme) -> None:
        """As long as one lock is left, the chest is closed: the rule of the whole first journey."""
        board.panel(c, 40, 86, 880, 290, theme.hollow)
        now, broken = time.monotonic(), len(self._broken)
        whole = [name for number, (name, _) in enumerate(self.LOCKS) if number not in self._broken]
        shake = math.sin(now * 50) * 5 * max(0.0, 1 - (now - self._hit) / 0.35) if whole and broken else 0
        chest(c, 262, 340, 270, theme, opened=0 if whole else settle((now - self._opened_at) / 0.5), shake=shake)
        for number, (name, striped) in enumerate(self.LOCKS):
            x, ruined = 520 + number * 108, number in self._broken
            colour = piece(*(theme.machine if name in ("machine", "chip") else theme.accent))
            lock(c, x, 196, 66, theme, colour, closed=not ruined, full=not ruined, striped=striped, broken=ruined)
            board.write(c, text(f"gui.lanes.{name}"), x, 250, 14.5, theme.muted if ruined else theme.text, bold=True)
        said = text("gui.intro.locks-start" if not broken else "gui.intro.locks-open" if not whole else
                    "gui.intro.locks-keys" if whole == ["keys"] else "gui.intro.locks-one" if broken == 1 else "gui.intro.locks-many", broken=broken)
        board.write(c, said, 682, 304, 16, theme.accent[0 if theme.dark else 1] if broken else theme.muted, bold=True)
        y = board.paragraph(c, text("gui.intro.locks-first"), 48, 412, 864, 21, theme.text, bold=True)
        board.paragraph(c, text("gui.intro.locks-second"), 48, y + 2, 864, 16, theme.muted)

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        if self._card == 2 and 140 < y < 262 and 466 < x < 898:
            self._broken ^= {int((x - 466) // 108)}
            self._hit = time.monotonic()
            if len(self._broken) == len(self.LOCKS):
                self._opened_at = self._hit
            self.animate(0.8)
