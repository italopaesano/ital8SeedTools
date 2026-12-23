"""The three games: keys, tiles and dice (§6.2). Every one of them is optional (R-GEN-3)."""

import math
import time
from dataclasses import dataclass, field

from gi.repository import Gdk, GLib

from .. import generation, sources
from ..accumulator import PRESSED, grid_click, key_event, pointer_motion
from ..estimate import Estimate
from ..messages import text
from . import board
from .table import BoardPage
from .themes import Theme, piece, rgb
from .widgets import switch

COMPUTER_SECONDS = 1.5  # how long the computer seems to play
PAUSE = 500  # milliseconds between its last move and the next page
Rolls = list[tuple[int, int]]  # value, time


@dataclass
class Match:
    """What the three games share: the two quantities of the lanes, and the rolls for the way back to the dice."""

    estimate: Estimate = field(default_factory=Estimate)
    real: Rolls = field(default_factory=list)
    virtual: Rolls = field(default_factory=list)

    def draw(self, c, theme: Theme) -> None:
        board.lanes(c, *BoardPage.LANES, self.estimate.bits, len(self.real) * math.log2(6), theme)


def settle(t: float) -> float:
    """From 0 to 1 with a small bounce, like a piece dropped on the table."""
    t = max(0.0, min(1.0, t))
    return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2


class WhyPage(BoardPage):
    """Purpose and logic in a few lines, before starting and behind « Perché? » (R-GUI-8)."""

    allows_recall = False
    asks = False

    def __init__(self, match: Match, again: bool = False) -> None:
        super().__init__(text("gui.why.title"))
        self._match, self.leave = match, None if again else "quit"
        if again:
            self.next(self.finish, text("gui.why.back"))
        else:
            self.action(text("gui.why.skip"), lambda: self.finish("skip"))
            self.next(lambda: self.finish("play"), text("gui.why.start"))

    def draw(self, c, theme: Theme) -> None:
        y = 114
        for key, size, colour in (("first", 19.5, theme.text), ("second", 16, theme.muted), ("third", 16, theme.muted)):
            y = board.paragraph(c, text(f"gui.why.{key}"), 48, y, 850, size, colour, bold=key == "first") + 14
        self._match.draw(c, theme)


class GamePage(BoardPage):
    """Played by the user, by the computer or skipped: the result goes straight to `generation`."""

    explains, allows_recall = True, False
    computer_moves = 24

    def __init__(self, title: str, hint: str, match: Match, alone: bool = True) -> None:
        super().__init__(title, hint)
        self.match = match
        self.computer = False
        self._timer = 0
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

    def pause(self) -> None:
        if self._timer:
            self.closed()
            self.computer = False

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0


class KeysPage(GamePage):
    """F1: every key pressed and released, whatever it is, with its time (R-F1-1)."""

    step = "keys"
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


class GridPage(GamePage):
    """F2: clicks on a shuffled grid; from the first one, movements too (R-F2-1, R-F2-2)."""

    step = "grid"
    X, Y, STEP, SIZE, SIDE = 60, 112, 51.5, 45, 5
    TRAIL_SECONDS, TRAIL_POINTS = 2.5, 160

    def __init__(self, match: Match) -> None:
        super().__init__(text("gui.grid.title"), text("gui.grid.hint"), match)
        self._cells = generation.new_grid()
        self._clicks, self._motions = bytearray(), bytearray()
        self._count = [0] * len(self._cells)
        self._pressed_at = [0.0] * len(self._cells)
        self._trail: list[tuple[float, float, float]] = []

    def _touch(self, cell: int) -> None:
        self._count[cell] += 1
        self._pressed_at[cell] = time.monotonic()
        self.animate()

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        moment = time.monotonic_ns()
        column, row = int((x - self.X) // self.STEP), int((y - self.Y) // self.STEP)
        if 0 <= column < self.SIDE and 0 <= row < self.SIDE:
            cell = row * self.SIDE + column
            self._clicks += grid_click(cell, x - self.X, y - self.Y, moment, milliseconds)
            self.match.estimate.click(cell)
            self._touch(cell)

    def moved(self, x: float, y: float) -> None:
        moment = time.monotonic_ns()
        if self._clicks and len(self._motions) < generation.EVENTS_LIMIT:
            self._motions += pointer_motion(x - self.X, y - self.Y, moment)
            self.match.estimate.motion(x, y)
            self._trail.append((x, y, time.monotonic()))
            del self._trail[: -self.TRAIL_POINTS]
            self.animate(self.TRAIL_SECONDS)

    def computer_move(self) -> None:
        self._touch(sources.below(len(self._cells)))

    def done(self) -> None:
        self.finish((self._cells, self._clicks, self._motions, self.computer))

    def draw(self, c, theme: Theme) -> None:
        now = time.monotonic()
        board.panel(c, 46, 101, 279, 279, theme.hollow)
        for cell, (number, colour) in enumerate(self._cells):
            x, y = self.X + cell % self.SIDE * self.STEP, self.Y + cell // self.SIDE * self.STEP
            pressed = max(0.0, 1 - (now - self._pressed_at[cell]) / 0.25)
            down = board.tile(c, x, y, self.SIZE, self.SIZE, theme.colours[colour], theme, depth=6, radius=9, pressed=pressed, shadow=False)
            ink = theme.ink if colour in theme.light else "#ffffff"
            board.write(c, str(number), x + self.SIZE / 2, y + self.SIZE / 2 - 1 + down, 18, ink, bold=True)
            for dot in range(min(self._count[cell], 5)):
                c.new_path()
                c.arc(x + 9 + dot * 7, y + self.SIZE - 6 + down, 2, 0, 7)
                board.fill(c, ink, 0.85)
        board.panel(c, 346, 101, 568, 279, theme.hollow)
        for value, name, x in ((sum(self._count), "clicks", 384), (len(self._motions) // generation.MOTION_SIZE, "motions", 520)):
            board.write(c, str(value), x, 152, 44, theme.text, theme.title_font, theme.title_bold, 0)
            board.write(c, text(f"gui.grid.{name}"), x, 188, 15, theme.muted, align=0)
        board.write(c, text("gui.grid.note"), 384, 226, 14.5, theme.muted, align=0)
        c.set_line_width(3.5)
        for (x0, y0, _), (x1, y1, born) in zip(self._trail, self._trail[1:]):
            if (fade := 1 - (now - born) / self.TRAIL_SECONDS) > 0:
                c.set_source_rgba(*rgb(theme.accent[0]), fade * 0.8)
                c.move_to(x0, y0)
                c.line_to(x1, y1)
                c.stroke()
        self.match.draw(c, theme)


class DicePage(GamePage):
    """F3: real dice, typed with six buttons or the keys 1 to 6, and virtual ones (R-F3-1, R-F3-2).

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
