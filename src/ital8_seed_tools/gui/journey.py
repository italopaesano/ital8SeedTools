"""A journey in stages: where we are, the pages with a map, and the strip in the header (R-GUI-9)."""

import math
import time
from dataclasses import dataclass, replace

from gi.repository import GLib, Gtk

from ..seed.generation import COMPUTER, SKIPPED, USER
from . import board
from .board import disc, mix
from .figures import coast
from .table import BoardPage
from .themes import Theme, rgb

SHEET = 40, 97, 880, 274  # the map
BAND = 40, 378, 880, 137  # what is below it


@dataclass(frozen=True)
class Stop:
    name: str = ""
    note: str = ""
    mark: str = ""  # its number, if nothing else is written


def numbered(stops: list[Stop]) -> list[Stop]:
    return [stop if stop.mark else replace(stop, mark=str(number)) for number, stop in enumerate(stops, 1)]


class Journey:
    """`stops[0]` is where it starts. The maps and the strip read it; the path writes it."""

    title = ""

    def __init__(self, stops: list[Stop]) -> None:
        self.stops = stops
        self.place = 0  # the last stop reached
        self.current: int | None = None  # the stop whose page is open
        self.played: dict[int, str] = {}  # stop -> who did it
        self.changed = lambda: None

    @property
    def now(self) -> int:
        return self.place if self.current is None else self.current

    @property
    def visible(self) -> int:
        """How many stops the strip shows."""
        return len(self.stops) - 1

    def finish(self, stop: int, player: str = USER) -> None:
        self.played[stop] = player

    def mark(self, stop: int) -> str:
        if stop in self.played:
            return "–" if self.played[stop] == SKIPPED else "✓"
        return self.stops[stop].mark

    def draw(self, c, theme: Theme) -> None:
        """What the journey has gathered, or closed, so far: below the map, and below the games."""


def sheet(c, theme: Theme, rose: tuple[float, float]) -> None:
    """Background of a map: a graduated frame, and the lines that start from the compass rose."""
    (x, y, w, h), shore, frame = SHEET, coast(theme), 8
    board.panel(c, x, y, w, h, theme.hollow, 10)
    c.save()
    board.rounded(c, x, y, w, h, 10)
    c.clip()
    for k in range(16):
        board.line(c, rose, (rose[0] + 1200 * math.cos(k * math.pi / 8), rose[1] + 1200 * math.sin(k * math.pi / 8)))
    board.stroke(c, shore, 0.8, 0.13)
    c.restore()
    for inset in (5, 5 + frame):
        board.rounded(c, x + inset, y + inset, w - 2 * inset, h - 2 * inset, 4)
        board.stroke(c, shore, 1, 0.45)
    # Alternate marks, like the degrees on the edge of a real chart.
    inner = 5 + frame
    width, height = w - 2 * inner, h - 2 * inner
    count = round(width / 23)
    for k in range(0, count, 2):
        for top in (y + 6.5, y + h - inner + 1.5):
            c.rectangle(x + inner + k * width / count, top, width / count, frame - 3)
    count = round(height / 23)
    for k in range(0, count, 2):
        for left in (x + 6.5, x + w - inner + 1.5):
            c.rectangle(left, y + inner + k * height / count, frame - 3, height / count)
    board.fill(c, shore, 0.40)


def stamp(c, theme: Theme, journey: Journey, stop: int, x: float, y: float, target: int, there: bool = True) -> None:
    """The mark of a stop: its colour says who did it."""
    who = journey.played.get(stop)
    done = who not in (None, SKIPPED)
    disc(c, x, y, 13.5, rgb(theme.accent[0]) if stop == target else coast(theme), 1 if there else 0.5)
    disc(c, x, y, 11.3, (theme.machine if who == COMPUTER else theme.accent)[0] if done else theme.board)
    board.mark(c, journey.mark(stop), x, y, 14, theme.muted if who == SKIPPED or not there else theme.ink if done else theme.text)


class MapPage(BoardPage):
    """Between one stop and the next: where we are, what has been done, where we go now."""

    explains = True
    SECONDS = 1.15  # for each stop

    def __init__(self, journey: Journey, target: int, hint: str) -> None:
        super().__init__(journey.title, hint)
        self.journey, self._target = journey, target
        self._from = self._to = float(journey.place)
        self._left_at, self._lasts, self._timer = 0.0, 1.0, 0
        self._ending: object = None
        journey.current = None

    def travel(self, target: int, ending: object = "go", pause: float = 0) -> None:
        """Move to a stop, after a pause in seconds; `landed` receives the ending."""
        if self._timer or self.finished:
            return
        self._from, self._to, self._ending = float(self.journey.place), float(target), ending
        self._left_at = time.monotonic() + pause
        self._lasts = self.SECONDS * (1 + 0.4 * (target - self.journey.place - 1))
        self.actions.set_sensitive(False)
        self.animate(self._lasts + pause + 0.3)
        self._timer = GLib.timeout_add(int(1000 * (self._lasts + pause)), self._land)

    def _land(self) -> bool:
        self._timer = 0
        self.journey.place = int(self._to)
        self.actions.set_sensitive(True)
        self.landed(self._ending)
        self.journey.changed()
        return False

    def landed(self, ending: object) -> None:
        self.finish(ending)

    @property
    def here(self) -> float:
        """The position on the journey: 2.5 is half way between the second stop and the third."""
        if not self._timer:
            return float(self.journey.place)
        t = max(0.0, min(1.0, (time.monotonic() - self._left_at) / self._lasts))
        return self._from + (self._to - self._from) * (t * t * (3 - 2 * t))

    @property
    def moving(self) -> bool:
        return bool(self._timer) and time.monotonic() > self._left_at

    def pause(self) -> None:
        """If something covers the map, back to where the leg started: nothing goes on by itself."""
        if self._timer:
            self.closed()
            self.actions.set_sensitive(True)

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0


class Strip(Gtk.DrawingArea):
    """The map, very small, always in the header: only the current stop has its name."""

    def __init__(self) -> None:
        super().__init__(width_request=346, height_request=38, valign=Gtk.Align.CENTER)
        self._journey: Journey | None = None
        self.theme: Theme | None = None
        self.set_draw_func(self._draw)

    def follow(self, journey: Journey | None) -> None:
        self._journey = journey
        self.set_visible(journey is not None)
        if journey:
            journey.changed = self.queue_draw
        self.queue_draw()

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        theme, journey, y = self.theme, self._journey, height / 2
        if not journey or not theme or not (count := journey.visible):
            return
        now = journey.now
        name = journey.stops[now].name.split(" ", 1)[-1].capitalize() if 0 < now <= count else ""
        c.select_font_face("Rubik", 0, 1)
        c.set_font_size(14)
        extra = c.text_extents(name).x_advance + 14 if name else 0
        gap = min(62.0, (width - 30 - extra) / max(1, count - 1))
        x, places = (width - gap * (count - 1) - extra) / 2, []
        for stop in range(1, count + 1):
            places.append(x)
            x += gap + extra * (stop == now)
        c.set_line_cap(1)
        for stop, (start, end) in enumerate(zip(places, places[1:]), 1):
            board.line(c, (start + 14 + extra * (stop == now), y), (end - 14, y))
            done = stop < now
            board.stroke(c, theme.accent[0] if done else theme.muted, 2, 1 if done else 0.8, () if done else (1, 5))
        c.set_line_cap(0)
        for stop, x in enumerate(places, 1):
            good, current = journey.played.get(stop) not in (None, SKIPPED), stop == now
            disc(c, x, y, 11.5, theme.accent[0] if current else theme.good if good else mix(rgb(theme.table[0]), rgb(theme.muted), 0.25))
            ink = theme.ink if current else (theme.table[1] if theme.dark else "#ffffff") if good else theme.text
            board.mark(c, journey.stops[stop].mark if current else journey.mark(stop), x, y, 13, ink)
            if current:
                board.write(c, name, x + 19, y, 14, theme.text, bold=True, align=0)
