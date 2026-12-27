"""The second journey, under the ground: a hideout built with the rooms that were chosen (§9)."""

import math
import time
from collections.abc import Collection

import cairo

from ..base.messages import text
from . import board
from .board import circle, disc, line, mix, stroke
from .figures import BLACK, STEEL, WHITE, WOOD, cavity, chest, coast, explorer, lock, painting, parchment
from .journey import SHEET, sheet, stamp
from .themes import Theme, piece, rgb

START, CRYPT, WALL, HATCH, FILE, MAP = range(6)
STAGES = {CRYPT: "crypt", WALL: "wall", HATCH: "hatch", FILE: "file", MAP: "map"}
Leg = list[tuple[float, float]]

SURFACE = 151
INSIDE = 53, 110, 854, 248  # within the frame of the map
ROOMS = {CRYPT: (318, 346), WALL: (520, 292), HATCH: (704, 238)}  # the floor of each
SIZES = {CRYPT: (47, 34), WALL: (50, 31), HATCH: (38, 27)}
BESIDE = {CRYPT: 46, WALL: 46, HATCH: 30}  # one stops on the right of a door, so that it can be seen
MARKED = 318, SURFACE  # the cross of the map: just above the treasure
STRATA = 206, 264, 324
STONES = ((78, 232, 5), (128, 284, 4), (96, 350, 6), (258, 246, 4), (300, 296, 5), (356, 222, 5), (470, 226, 4), (560, 352, 6), (640, 338, 4),
          (690, 302, 5), (744, 356, 6), (838, 252, 4), (872, 316, 6), (806, 346, 4), (520, 206, 3), (642, 196, 3), (250, 372, 3), (900, 206, 4))


def _length(way: Leg) -> float:
    return sum(math.dist(start, end) for start, end in zip(way, way[1:]))


def along(legs: list[Leg], place: float) -> tuple[float, float, str]:
    """Where one is, 1.5 being half way along the second leg, and how one moves there: ladder, left or right."""
    leg = min(int(place), len(legs) - 1)
    pieces = list(zip(legs[leg], legs[leg][1:]))
    left = (place - leg) * _length(legs[leg])
    for number, (start, end) in enumerate(pieces, 1):
        length = math.dist(start, end)
        if left <= length or number == len(pieces):
            way = "ladder" if start[0] == end[0] else "left" if end[0] < start[0] else "right"
            return *mix(start, end, min(left / length, 1)), way
        left -= length
    raise AssertionError("unreachable")


class Site:
    """Only the rooms that were chosen, with the tunnels they need.

    The chest always has its cave: the crypt is what closes it. `legs` is the way to hide the treasure, `back` the one
    to take it again: they stop only where there is something to do.
    """

    def __init__(self, rooms: Collection[int] = (CRYPT, WALL, HATCH)) -> None:
        self.rooms = sorted(rooms)
        self.bare = CRYPT not in self.rooms
        self.image_alone = WALL in self.rooms and HATCH not in self.rooms  # nothing around it keeps it as it is
        self.order = [*self.rooms, FILE, MAP]
        caves = [CRYPT, *(room for room in self.rooms if room != CRYPT)]
        # The shaft that goes up from each cave; the last one comes out in the open.
        self.shafts = {CRYPT: 420 if len(caves) > 1 else 614, WALL: 614, HATCH: 762}
        self.exit = self.shafts[caves[-1]]
        self.file = 584 if HATCH in self.rooms else 470, SURFACE  # where the file is saved
        x, y = ROOMS[CRYPT]
        self.entry: Leg = [(190, SURFACE), (190, y), (x + BESIDE[CRYPT], y)]
        self.tunnels: list[Leg] = []  # from each cave to the next one, and then out
        x += BESIDE[CRYPT]
        for before, room in zip(caves, caves[1:]):
            shaft, (px, py) = self.shafts[before], ROOMS[room]
            self.tunnels.append([(x, y), (shaft, y), (shaft, py), (px + BESIDE[room], py)])
            x, y = self.tunnels[-1][-1]
        self.tunnels.append([(x, y), (self.exit, y), (self.exit, SURFACE)])
        self.legs = [[(104, SURFACE), *self.entry], *self.tunnels[:-1], [*self.tunnels[-1], self.file], [self.file, MARKED]]
        self.laid = 1.0  # how much of the first leg is done when the chest is put down
        if self.bare:  # on the way, without stopping
            before = _length([*self.legs[0][:-1], ROOMS[CRYPT]])
            self.legs[:2] = [self.legs[0] + self.legs[1][1:]]
            self.laid = before / _length(self.legs[0])
        self.back = self._way_back(caves)

    def _way_back(self, caves: list[int]) -> list[Leg]:
        """One stops in front of every door, on the side one comes from; the last leg reaches the chest."""
        legs, way, y, shaft = [], [MARKED], SURFACE, self.exit
        for number, room in enumerate(reversed(caves), 1):
            x, level = ROOMS[room]
            if room == HATCH:  # it closes the shaft: the stop is in the open
                way.append((shaft - 40, SURFACE))
                legs.append(way)
                way = [way[-1]]
            way += [(shaft, y), (shaft, level), (x if room == HATCH else x + BESIDE[room], level)]
            if room in self.rooms and room != HATCH:
                legs.append(way)
                way = [way[-1]]
            if number < len(caves):
                y, shaft = level, self.shafts[caves[-number - 1]]
        x, level = ROOMS[CRYPT]
        return [*legs, [*way, (x + 27, level)]]

    def index(self, stage: int) -> int:
        """The number of a stage in the journey: only the chosen ones count."""
        return self.order.index(stage) + 1


# --- the ground --------------------------------------------------------------------

def soils(theme: Theme) -> list:
    """Four layers, darker and darker."""
    if theme.dark:
        return [mix(rgb(theme.hollow), WOOD[0], share) for share in (0.44, 0.35, 0.27, 0.19)]
    return [mix(theme.ivory[0], WOOD[0], share) for share in (0.22, 0.33, 0.44, 0.55)]


def _section(c, theme: Theme) -> None:
    """Sky, grass and layers of soil."""
    (x, y, w, h), shore = SHEET, coast(theme)
    c.save()
    board.rounded(c, x + 13, y + 13, w - 26, h - 26, 4)
    c.clip()
    sun = cairo.RadialGradient(852, 126, 6, 852, 126, 60)
    sun.add_color_stop_rgba(0, *rgb(theme.accent[0]), 0.55)
    sun.add_color_stop_rgba(1, *rgb(theme.accent[0]), 0)
    c.set_source(sun)
    c.rectangle(x, y, w, h)
    c.fill()
    disc(c, 852, 126, 9, theme.accent[0], 0.9)
    for number, (level, colour) in enumerate(zip((SURFACE, *STRATA), soils(theme))):
        height = 5 if number else 0.88
        profile = [(px, level + height * math.sin(px / (37 + 9 * number) + number * 1.7)) for px in range(x, x + w + 12, 12)]
        c.new_path()
        line(c, (x, y + h), *profile, (x + w, y + h))
        board.fill(c, colour)
        line(c, *profile)
        stroke(c, *((shore, 1.2, 0.35) if number else (theme.good, 3, 0.9)))
    for px, py, r in STONES:
        disc(c, px, py, r * 1.5, shore, 0.22, flat=0.53)
    c.restore()


def _tunnels(c, theme: Theme, site: Site, shaft_open: bool) -> None:
    """The shaft used to go down is filled up once the chest is there for good."""
    c.save()
    c.rectangle(*INSIDE)
    c.clip()
    c.set_line_join(1)
    c.set_line_cap(1)
    x, y = ROOMS[CRYPT]
    routes = [site.entry if shaft_open else [(x - 44, y), site.entry[-1]], *site.tunnels]
    for width, colour in ((41, mix(cavity(theme), soils(theme)[3], 0.55)), (36, cavity(theme))):
        for route in routes:
            line(c, *((px, py - 17 if py > SURFACE else 158) for px, py in route))
        stroke(c, colour, width)
    c.set_line_cap(0)
    c.set_line_join(0)
    ladders = [(190, SURFACE, ROOMS[CRYPT][1])] if shaft_open else []
    for leg in site.tunnels:
        ladders += [(a[0], b[1], a[1]) for a, b in zip(leg, leg[1:]) if a[0] == b[0]]
    for px, high, low in ladders:
        high = max(high, SURFACE + 2)
        for side in (-5, 5):
            line(c, (px + side, high - 4), (px + side, low - 2))
        for py in range(int(high) + 4, int(low) - 2, 8):
            line(c, (px - 5, py), (px + 5, py))
    stroke(c, mix(WOOD[0], WHITE, 0.1), 1.8, 0.85)
    for k, (dx, dy) in enumerate(() if shaft_open else ((-9, 0), (6, 6), (-3, 14), (9, 20), (-8, 26))):
        disc(c, 190 + dx, 162 + dy, 4.5 - k * 0.3, coast(theme), 0.45)
    c.restore()


def _oval(c, room: int) -> None:
    (x, y), (rx, ry) = ROOMS[room], SIZES[room]
    circle(c, x, y - ry * 0.62, rx, flat=ry / rx)


def room_at(x: float, y: float) -> int | None:
    """The room, there or not, under a point of the map."""
    for room, (px, py) in ROOMS.items():
        rx, ry = SIZES[room]
        if ((x - px) / (rx + 5)) ** 2 + ((y - py + ry * 0.62) / (ry + 5)) ** 2 < 1:
            return room
    return None


def _missing_rooms(c, theme: Theme, site: Site) -> None:
    """While planning: where the rooms not chosen would be. The cave of the crypt is there anyway, and it is dark."""
    for room in ROOMS:
        if room not in site.rooms:
            colour, alpha = (theme.ivory[0], 0.9) if room == CRYPT else (theme.text, 0.55)
            _oval(c, room)
            stroke(c, colour, 1.6, alpha, (5, 5))
            x, y = ROOMS[room][0], ROOMS[room][1] - SIZES[room][1] * 0.62
            line(c, (x - 8, y), (x + 8, y))
            line(c, (x, y - 8), (x, y + 8))
            stroke(c, colour, 2.4, alpha)


def _rooms(c, theme: Theme, site: Site, laid: bool, closed: set[int], opened: set[int] = frozenset(), lid: float = 0) -> None:
    """`laid` tells whether the chest is in its cave, `closed` and `opened` what has been done to each door."""
    c.save()
    c.rectangle(*INSIDE)
    c.clip()
    for room in {CRYPT, *site.rooms}:
        _oval(c, room)
        board.fill(c, cavity(theme))
    c.restore()

    x, y = ROOMS[CRYPT]
    if not site.bare:  # an arch of stone, with a gate and a lock
        c.new_path()
        c.move_to(x - 21, y + 1)
        c.arc(x, y - 21, 21, math.pi, 0)
        c.line_to(x + 21, y + 1)
        stroke(c, mix(STEEL[0], WOOD[0], 0.35), 5)
    if laid:
        chest(c, x, y, 30, theme, opened=lid)
    if CRYPT in closed:
        for bar in (-14.8, -7.4, 0, 7.4, 14.8):
            line(c, (x + bar, y), (x + bar, y - 21 - math.sqrt(19**2 - bar**2)))
        stroke(c, STEEL[0], 1.6, 0.9)
        lock(c, x, y - 14, 15, theme, piece(*theme.accent))

    if WALL in site.rooms:
        x, y = ROOMS[WALL]
        c.save()
        if WALL in opened:  # the picture moves aside, and shows the passage
            c.translate(x - 24, y - 8)
            c.rotate(-0.42)
            c.translate(6 - x, 8 - y)
        if WALL in closed | opened:
            painting(c, x, y)
        else:
            c.rectangle(x - 27, y - 39, 54, 34)
            stroke(c, STEEL[0], 1.2, 0.35, (3, 4))
        c.restore()

    if HATCH in closed | opened:
        c.save()
        c.translate(site.exit - 21, 176)
        if HATCH in opened:
            c.rotate(-1.15)
        board.panel(c, 0, -5, 42, 10, WOOD[0], 2)
        for side in (14, 28):
            line(c, (side, -5), (side, 5))
        stroke(c, WOOD[1], 1.5)
        circle(c, 21, 0, 3)
        stroke(c, STEEL[0], 1.5)
        c.restore()


def _small_map(c, theme: Theme) -> None:
    x, y = MARKED
    parchment(c, x - 42, y - 34, 28, 24, 3)
    board.mark(c, "✕", x - 28, y - 22, 12, theme.stop[0])


def darkness(c, theme: Theme, lights: list[tuple[float, float, float]]) -> None:
    """Without the map one only sees where the lantern has been; each light is x, y and radius."""
    x, _, w, _ = INSIDE
    c.push_group()
    c.rectangle(x, 160, w, 198)
    board.fill(c, mix(cavity(theme), BLACK, 0.25))
    c.set_operator(cairo.OPERATOR_DEST_OUT)
    for px, py, radius in lights:
        hole = cairo.RadialGradient(px, py, radius * 0.35, px, py, radius)
        hole.add_color_stop_rgba(0, 0, 0, 0, 1)
        hole.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(hole)
        circle(c, px, py, radius)
        c.fill()
    c.pop_group_to_source()
    c.paint()


# --- the maps ------------------------------------------------------------------------

def name_place(site: Site, room: int) -> tuple[float, float]:
    """The name of a room is on the right of the shaft that goes up from it."""
    return site.shafts[room] + 26, ROOMS[room][1] - 22


def above(room: int) -> tuple[float, float]:
    x, y = ROOMS[room]
    return x, y - {CRYPT: 56, WALL: 52, HATCH: 44}[room]


def write_place(c, theme: Theme, name: str, note: str, x: float, y: float, dark: bool = False) -> None:
    colour, room = theme.ivory[0] if dark else theme.text, SHEET[0] + SHEET[2] - 16 - x  # up to the frame
    board.write(c, name, x, y, 15, colour, theme.title_font, theme.title_bold, 0, room=room)
    board.write(c, note, x, y + 17, 12.5, colour, align=0, alpha=0.8, room=room)


def write_bare(c, theme: Theme, site: Site, dark: bool = False) -> None:
    """Without the crypt, the chest itself has a name on the map."""
    write_place(c, theme, text("gui.ground.chest"), text("gui.ground.note.chest"), *name_place(site, CRYPT), dark=dark)


def draw_ground(c, theme: Theme, dig, here: float, target: int = 0, names: bool = True, walking: bool = False, planning: bool = False) -> None:
    """The way to hide the treasure; while `planning`, the rooms that can still be added too."""
    site, closed = dig.site, dig.closed
    laid = here >= site.laid if site.bare else CRYPT in closed
    sheet(c, theme, SHEET[:2])
    _section(c, theme)
    _tunnels(c, theme, site, shaft_open=here < 1 if site.bare else not laid)
    _rooms(c, theme, site, laid, closed)
    if planning:
        _missing_rooms(c, theme, site)
    x, y, way = along(site.legs, here)
    explorer(c, x, y, theme, time.monotonic() if walking else 0, ladder=way == "ladder" and here % 1 > 0.02, loaded=not laid, left=way == "left")
    if names and laid and site.bare:
        write_bare(c, theme, site)
    for stop, stage in enumerate(site.order, 1) if names else ():
        in_the_open = stage in (FILE, MAP)
        px, py = {FILE: site.file, MAP: MARKED}.get(stage, (0, 0))
        stamp(c, theme, dig, stop, *((px, py + 21) if in_the_open else above(stage)), target)
        note = text(f"gui.ground.done.{STAGES[stage]}") if stop in dig.played else dig.stops[stop].note
        write_place(c, theme, dig.stops[stop].name, note, *((px + 20, py + 17) if in_the_open else name_place(site, stage)))
    if names and here <= 0.3 and not planning:
        board.write(c, text("gui.sea.chest.name"), 104, SURFACE + 21, 15, theme.text, theme.title_font, theme.title_bold)


def draw_return(c, theme: Theme, back, here: float, target: int, walking: bool, lid: float) -> None:
    """The way back to the treasure; in the dark, if there is no map."""
    site, opened = back.site, back.opened
    sheet(c, theme, SHEET[:2])
    _section(c, theme)
    _tunnels(c, theme, site, shaft_open=False)
    _rooms(c, theme, site, True, set(site.rooms) - opened, opened, lid)
    if back.known:
        _small_map(c, theme)
    x, y, way = along(site.back, here)
    if not back.known:
        trail = [along(site.back, here * k / 40)[:2] for k in range(41)]
        darkness(c, theme, [*((px, py - 17, 46) for px, py in trail if py > 200), (x + 6, y - 15, 88)])
    for number, room in enumerate(back.rooms[: back.found], 1):
        hatch = room == HATCH
        note = text("gui.ground.open") if room in opened else back.stops[number].note
        write_place(c, theme, back.stops[number].name, note, *((site.exit + 58, 169) if hatch else name_place(site, room)), dark=not back.known)
        stamp(c, theme, back, number, *((site.exit + 38, 176) if hatch else above(room)), target)
    if back.bare:
        write_bare(c, theme, site, dark=not back.known)
    explorer(c, x, y, theme, time.monotonic() if walking else 0, ladder=way == "ladder" and here % 1 > 0.02, left=way == "left" and here > 0)
