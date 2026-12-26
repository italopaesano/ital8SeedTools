"""The first journey, by sea: the sources of the key, one island each (§9)."""

import math
import time

from ..base.messages import text
from ..seed import assurance, sources
from ..seed.generation import COMPUTER, SKIPPED, USER
from . import board
from .board import mix
from .figures import boat, chest, coast, compass, land, lighthouse, microchip
from .games import Match, settle
from .journey import BAND, Journey, MapPage, Stop, numbered, sheet, stamp
from .lanes import COUNTED, ESTIMATED, PALE, SQUARES, SQUARE_BITS, Lane, lanes
from .themes import Theme
from .widgets import rename

PORT, MACHINE, CHIP, KEYS, DICE, CHEST = range(6)
NAMES = ("machine", "chip", "keys", "dice", "chest")
GOAL = 24  # words the lanes are made for
POUR = 0.95  # seconds the computer takes to fill a lane


class Trip(Match, Journey):
    """Four sources, four lanes with a lock at the end, and a chest."""

    def __init__(self, chip: bool) -> None:
        Match.__init__(self)
        Journey.__init__(self, [Stop()] + numbered([
            Stop(text(f"gui.sea.{name}.name"), text(f"gui.sea.{name}.note"), "★" if name == "chest" else "") for name in NAMES]))
        self.title = text("gui.sea.title")
        self.chip = chip  # without it the boat skips the island, and that lock stays open
        self.seen = False  # the words have been looked at: from then on they cannot change
        self._closed_at: dict[int, float] = {}
        self._orders = {}
        for stop in (MACHINE, CHIP, KEYS, DICE):
            order = list(range(SQUARES))
            sources.shuffle(order)
            self._orders[stop] = tuple(order)

    def finish(self, stop: int, player: str = USER) -> None:
        super().finish(stop, player)
        self._closed_at[stop] = time.monotonic()

    def meet_chip(self, drew: bool) -> None:
        """The boat is on its island; but the chip may have failed just now, and then the kernel took its place (R-G-3)."""
        self.chip = drew
        self.finish(CHIP, COMPUTER if drew else SKIPPED)
        self.changed()

    def _drawn(self, stop: int, name: str, ready: str) -> Lane:
        """A lane filled by the computer: its squares light up at random, then the lock snaps."""
        since = time.monotonic() - self._closed_at[stop] if stop in self._closed_at else 0
        return Lane(text(f"gui.lanes.{name}"), text("gui.lanes.drawn") if stop in self.played else ready, (SQUARES + 0.01) * min(1, since / POUR),
                    machine=True, closed=settle((since - POUR) / 0.35), order=self._orders[stop])

    def _replaced(self, stop: int, name: str, said: str) -> Lane:
        """The computer in the place of the user: the same generator again, so the lock closes badly."""
        since = time.monotonic() - self._closed_at[stop]
        full = (SQUARES + 0.01) * min(1, since / POUR)
        return Lane(text(f"gui.lanes.{name}"), said, full, PALE, True, badly=True, order=self._orders[stop])

    def lanes(self) -> list[Lane]:
        rows = [self._drawn(MACHINE, "machine", text("gui.lanes.first"))]
        rows.append(self._drawn(CHIP, "chip", text("gui.lanes.alone")) if self.chip else
                    Lane(text("gui.lanes.chip"), text("gui.lanes.absent"), machine=True, absent=True))
        shut = lambda stop: settle((time.monotonic() - self._closed_at[stop] - 0.35) / 0.35) if self.played.get(stop) == USER else 0

        who, bits = self.played.get(KEYS), self.estimate.bits
        said = text("gui.lanes.skipped" if who == SKIPPED else "gui.lanes.estimate" if bits or self.current == KEYS else "gui.lanes.optional", bits=bits)
        rows.append(self._replaced(KEYS, "keys", text("gui.lanes.by-computer")) if who == COMPUTER else
                    Lane(text("gui.lanes.keys"), said, bits / SQUARE_BITS, ESTIMATED, closed=shut(KEYS), active=self.current == KEYS))

        who, real, enough = self.played.get(DICE), len(self.real), assurance.ENOUGH_ROLLS[GOAL]
        if who == COMPUTER and not real and not self.virtual:
            rows.append(self._replaced(DICE, "dice", text("gui.lanes.virtual")))
        elif self.virtual and not real:
            rows.append(Lane(text("gui.lanes.dice"), text("gui.lanes.virtual"), len(self.virtual) / 4, PALE, True, badly=bool(who), active=self.current == DICE))
        else:
            said = text("gui.lanes.skipped" if who == SKIPPED else "gui.lanes.optional" if not real and self.current != DICE else
                        "gui.lanes.rolls" if real < enough else "gui.lanes.enough", done=real, enough=enough)
            rows.append(Lane(text("gui.lanes.dice"), said, real * math.log2(6) / SQUARE_BITS, COUNTED,
                             closed=shut(DICE) if real else 0, active=self.current == DICE))
        return rows

    def draw(self, c, theme: Theme) -> None:
        lanes(c, *BAND, self.lanes(), theme)


# --- the chart ---------------------------------------------------------------------

def _bezier(before, start, end, after):
    """Catmull-Rom: the curve that goes through every point."""
    return ((start[0] + (end[0] - before[0]) / 6, start[1] + (end[1] - before[1]) / 6),
            (end[0] - (after[0] - start[0]) / 6, end[1] - (after[1] - start[1]) / 6), end)


class Route:
    """`at(2.5)` is half way between the second stop and the third."""

    STEPS = 40

    def __init__(self, *stops: tuple[float, float]) -> None:
        self.stops, self._legs = stops, []
        for i, (start, end) in enumerate(zip(stops, stops[1:])):
            one, two, _ = _bezier(stops[max(i - 1, 0)], start, end, stops[min(i + 2, len(stops) - 1)])
            leg = []
            for k in range(self.STEPS + 1):
                t, u = k / self.STEPS, 1 - k / self.STEPS
                leg.append(tuple(u**3 * start[a] + 3 * u * u * t * one[a] + 3 * u * t * t * two[a] + t**3 * end[a] for a in (0, 1)))
            self._legs.append(leg)

    def at(self, place: float) -> tuple[float, float]:
        leg = min(int(place), len(self._legs) - 1)
        k = (place - leg) * self.STEPS
        low = min(int(k), self.STEPS - 1)
        return mix(self._legs[leg][low], self._legs[leg][low + 1], k - low)

    def trace(self, c, start: float, end: float) -> None:
        steps = max(2, int((end - start) * self.STEPS))
        c.new_path()
        board.line(c, *(self.at(start + (end - start) * k / steps) for k in range(steps + 1)))


ISLANDS = {MACHINE: (186, 172, 38), CHIP: (318, 316, 36), KEYS: (478, 170, 38), DICE: (628, 314, 38), CHEST: (802, 186, 50)}
BUMPS = {  # how irregular each coast is
    MACHINE: (1.0, 0.86, 1.12, 0.95, 1.08, 0.84, 1.05, 0.93, 1.10),
    CHIP: (0.92, 1.10, 0.90, 1.08, 0.96, 1.12, 0.88, 1.04),
    KEYS: (0.96, 1.12, 0.88, 1.06, 0.97, 1.10, 0.90, 1.02),
    DICE: (1.08, 0.90, 1.02, 1.13, 0.87, 1.00, 1.09, 0.91, 0.98),
    CHEST: (1.02, 0.92, 1.10, 0.88, 1.06, 1.00, 0.90, 1.12, 0.95, 1.04),
}
LABELS = {MACHINE: (244, 152, 0), CHIP: (374, 316, 0), KEYS: (536, 150, 0), DICE: (686, 318, 0), CHEST: (806, 262, 0.5)}
WAVES = ((118, 176), (150, 352), (252, 330), (398, 164), (404, 214), (452, 352), (560, 200), (548, 352), (690, 148), (742, 358), (884, 262), (84, 214))
WITH_CHIP = Route((84, 322), (196, 240), (322, 256), (474, 238), (620, 254), (742, 236))
WITHOUT_CHIP = Route((84, 322), (196, 240), (334, 206), (474, 238), (620, 254), (742, 236))
CHIP_STAMP = 322, 258
ROSE = 866, 336


def _island(c, theme: Theme, stop: int, awake: bool, there: bool) -> None:
    """An irregular coast with lines of depth; only a dashed outline where nobody can land."""
    (x, y, radius), bumps, shore = ISLANDS[stop], BUMPS[stop], coast(theme)
    n = len(bumps)

    def outline(scale: float) -> None:
        points = [(x + radius * scale * bump * math.cos(2 * math.pi * k / n), y + radius * scale * bump * 0.86 * math.sin(2 * math.pi * k / n))
                  for k, bump in enumerate(bumps)]
        c.new_path()
        c.move_to(*points[0])
        for k in range(n):
            one, two, end = _bezier(points[k - 1], points[k], points[(k + 1) % n], points[(k + 2) % n])
            c.curve_to(*one, *two, *end)
        c.close_path()

    for scale, alpha in ((1.50, 0.12), (1.33, 0.20), (1.16, 0.32)):
        outline(scale)
        board.stroke(c, shore, 1, alpha if there else alpha / 2)
    outline(1)
    if there:
        board.ink(c, mix(land(theme), theme.ivory[0], 0.10 if awake else 0))
        c.fill_preserve()
    board.stroke(c, shore, 1.5, 0.85 if there else 0.6, () if there else (4, 5))


def draw_sea(c, theme: Theme, trip: Trip, here: float, target: int, leg: tuple[float, float] | None = None, drawn_at: float = 0, names: bool = True) -> None:
    """The whole chart. `leg` is where the boat comes from and where it is going, while it moves."""
    now, shore, route = time.monotonic(), coast(theme), WITH_CHIP if trip.chip else WITHOUT_CHIP
    there = lambda stop: stop != CHIP or trip.chip
    sheet(c, theme, ROSE)
    compass(c, *ROSE, 24, theme)
    c.set_line_cap(1)
    for x, y in WAVES:
        c.move_to(x - 9, y)
        for side in (0, 9):
            c.curve_to(x - 7 + side, y - 4, x - 2 + side, y - 4, x + side, y)
    board.stroke(c, shore, 1.2, 0.32)
    for stop in ISLANDS:
        _island(c, theme, stop, stop == target, there(stop))
    c.set_line_cap(1)
    route.trace(c, here, CHEST)
    board.stroke(c, shore, 2.4, 0.95, (1, 8.5))
    if here > 0:
        route.trace(c, 0, here)
        board.stroke(c, theme.accent[0], 3)
    c.set_line_cap(0)

    flash = max(0.0, 1 - (now - drawn_at) / 1.8) if drawn_at else 0
    lighthouse(c, 186, 188, 42, theme, flash if trip.place == MACHINE else 0.3 * (MACHINE in trip.played))
    microchip(c, 318, 314, 30, theme, flash if trip.place == CHIP else 0.5 * (CHIP in trip.played), trip.chip)
    for i, letter in enumerate("AB"):
        board.tile(c, 451 + i * 28, 156 + i * 6, 24, 24, theme.ivory, theme, depth=4, radius=5)
        board.write(c, letter, 463 + i * 28, 168 + i * 6, 14, theme.ink, bold=True)
    board.die(c, 617, 318, 26, 5, theme.ivory, theme.ink, theme, angle=-0.14)
    board.die(c, 645, 306, 21, 2, theme.ivory, theme.ink, theme, angle=0.12)
    chest(c, 802, 210, 68, theme)

    for stop, (left, top, align) in LABELS.items():
        stamp(c, theme, trip, stop, *(CHIP_STAMP if stop == CHIP else route.stops[stop]), target, there(stop))
        if names:
            who = trip.played.get(stop)
            note = (text("gui.lanes.absent") if not there(stop) else trip.stops[stop].note if who is None else
                    text("gui.sea.drawn") if stop in (MACHINE, CHIP) else text(f"gui.sea.done.{who}"))
            board.write(c, trip.stops[stop].name, left, top, 16, theme.text if there(stop) else theme.muted, theme.title_font, theme.title_bold, align)
            board.write(c, note, left, top + 18, 12.5, theme.muted, align=align)
    # In a harbour the boat stays above the stamp, without covering it; while it sails it goes down to the route.
    x, y = route.at(here)
    docked = max(0.0, 1 - 6 * min(here - leg[0], leg[1] - here)) if leg else 1
    boat(c, x, y - 9 - 19 * docked * (here >= 0.5), 17, theme, roll=0.07 * math.sin(now * 7) if leg else 0)


class SeaMap(MapPage):
    """The computer has already drawn, and here one sees it happen; from there on the boat moves only when told to (R-GUI-9)."""

    def __init__(self, trip: Trip, target: int) -> None:
        met = trip.place == CHIP and target == KEYS
        super().__init__(trip, target, text(("gui.sea.both-drew" if trip.chip else "gui.sea.chip-failed") if met else f"gui.sea.{NAMES[target - 1]}.hint"))
        self._drawn_at = time.monotonic() if met else 0.0
        self._automatic = trip.place == PORT
        self._skip = self.action(text("gui.sea.skip"), lambda: self.travel(CHEST, "skip"))
        self._skip.set_visible(target in (KEYS, DICE))
        self.next(lambda: self.travel(self._target), text(f"gui.sea.{NAMES[target - 1]}.go"))

    def shown(self) -> None:
        """Also after something has covered the map: the boat starts again from where it was."""
        super().shown()
        if self._automatic:
            self.default.set_sensitive(False)
            self.travel(self._target, "draw", pause=0.35)
        else:
            self.animate(2)

    def landed(self, ending: object) -> None:
        if ending != "draw":
            self.finish(ending)
            return
        trip, self._drawn_at = self.journey, time.monotonic()
        trip.finish(MACHINE, COMPUTER)
        self.animate(2)
        self._automatic = False
        if trip.chip:
            self.hint, self._target = text("gui.sea.chip.hint"), CHIP
        else:
            trip.played[CHIP] = SKIPPED
            self.hint, self._target = text("gui.sea.chip-denied" if sources.chip() == sources.DENIED else "gui.sea.no-chip"), KEYS
        rename(self.default, text(f"gui.sea.{NAMES[self._target - 1]}.go"))
        self.default.set_sensitive(True)
        self._skip.set_visible(not trip.chip)  # nobody skips the chip: it costs a click, and it is a second generator

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        """The island where the boat goes next can be touched too."""
        left, top, radius = ISLANDS[self._target]
        if self.default.get_sensitive() and math.dist((x, y), (left, top)) < radius * 1.4:
            self.travel(self._target)

    def draw(self, c, theme: Theme) -> None:
        draw_sea(c, theme, self.journey, self.here, self._target, (self._from, self._to) if self.moving else None, self._drawn_at)
        self.journey.draw(c, theme)
