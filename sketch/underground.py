"""Il secondo viaggio: lo spaccato del terreno, l'esploratore, e la mappa del tesoro su pergamena."""

import math

import cairo

from ital8_seed_tools.gui import board
from ital8_seed_tools.gui.themes import Theme, piece, rgb

from chart import STEEL, WOOD, chest, inks, lock, mix

START, CRYPT, WALL, HATCH, FILE, MAP = range(6)
SURFACE = 151
PLACES = {CRYPT: (318, 346), WALL: (520, 292), HATCH: (704, 238)}
STANDS = {CRYPT: 46, WALL: 46, HATCH: 30}  # chiusa una porta, ci si ferma alla sua destra: così si vede
MARKED = 318, SURFACE  # il punto della mappa: in superficie, proprio sopra il tesoro
INSIDE = 53, 110, 854, 248  # dentro la cornice della carta
STRATA = (206, 264, 324)
STONES = ((78, 232, 5), (128, 284, 4), (96, 350, 6), (258, 246, 4), (300, 296, 5), (356, 222, 5), (470, 226, 4), (560, 352, 6), (640, 338, 4),
          (690, 302, 5), (744, 356, 6), (838, 252, 4), (872, 316, 6), (806, 346, 4), (520, 206, 3), (642, 196, 3), (250, 372, 3), (900, 206, 4))


def along(legs: list[list[tuple[float, float]]], place: float) -> tuple[float, float, str]:
    """Dove ci si trova: `along(legs, 1.5)` è a metà del secondo tratto. Dice anche come ci si muove."""
    leg = min(int(place), len(legs) - 1)
    pieces = list(zip(legs[leg], legs[leg][1:]))
    left = (place - leg) * sum(math.dist(start, end) for start, end in pieces)
    for number, (start, end) in enumerate(pieces):
        length = math.dist(start, end)
        if left <= length or number == len(pieces) - 1:
            way = "ladder" if start[0] == end[0] else "left" if end[0] < start[0] else "right"
            return *mix(start, end, min(left / length, 1)), way
        left -= length
    raise AssertionError


class Site:
    """Il nascondiglio costruito su misura: solo le stanze scelte, con le gallerie che servono.

    `legs` è il viaggio per nascondere, `back` quello per tornare a riprendere il tesoro.
    """

    def __init__(self, wall: bool = True, hatch: bool = True) -> None:
        self.rooms = [CRYPT] + [WALL] * wall + [HATCH] * hatch
        self.order = [*self.rooms, FILE, MAP]
        # Il pozzo con cui da ogni stanza si risale; l'ultimo sbuca in superficie.
        self.shafts = {CRYPT: 420 if len(self.rooms) > 1 else 614, WALL: 614, HATCH: 762}
        self.exit = self.shafts[self.rooms[-1]]
        x, y = PLACES[CRYPT]
        x += STANDS[CRYPT]
        self.legs = [[(104, SURFACE), (190, SURFACE), (190, y), (x, y)]]
        for before, room in zip(self.rooms, self.rooms[1:]):
            shaft, (px, py) = self.shafts[before], PLACES[room]
            self.legs.append([(x, y), (shaft, y), (shaft, py), (px + STANDS[room], py)])
            x, y = self.legs[-1][-1]
        surface = {762: 584, 614: 470}[self.exit]
        self.legs.append([(x, y), (self.exit, y), (self.exit, SURFACE), (surface, SURFACE)])
        self.legs.append([(surface, SURFACE), MARKED])
        self.stops = {START: (104, SURFACE), **{room: PLACES[room] for room in self.rooms}, FILE: (surface, SURFACE), MAP: MARKED}
        self.back = self._way_back()

    def _way_back(self) -> list[list[tuple[float, float]]]:
        """Ci si ferma davanti a ogni porta, dalla parte da cui si arriva; l'ultimo tratto porta al forziere."""
        legs, way, y, shaft = [], [MARKED], SURFACE, self.exit
        for room in reversed(self.rooms):
            x, level = PLACES[room]
            if room == HATCH:
                way.append((shaft - 40, SURFACE))
                legs.append(way)
                way = [way[-1]]
            way += [(shaft, y), (shaft, level)]
            if room == HATCH:
                way.append((x, level))
            else:
                way.append((x + STANDS[room], level))
                legs.append(way)
                way = [way[-1]]
            below = [other for other in self.rooms if other < room]
            y, shaft = level, self.shafts[below[-1]] if below else 0
        x, level = PLACES[CRYPT]
        return [*legs, [(x + STANDS[CRYPT], level), (x + 27, level)]]

    def index(self, stage: int) -> int:
        return self.order.index(stage) + 1


def soils(theme: Theme):
    """Quattro strati, sempre più scuri verso il fondo."""
    if theme.dark:
        return [mix(rgb(theme.hollow), WOOD[0], share) for share in (0.44, 0.35, 0.27, 0.19)]
    return [mix(theme.ivory[0], WOOD[0], share) for share in (0.22, 0.33, 0.44, 0.55)]


def cavity(theme: Theme):
    return mix(rgb(theme.hollow), (0, 0, 0), 0.55) if theme.dark else mix(WOOD[1], (0, 0, 0), 0.42)


def section(c, x: float, y: float, w: float, h: float, theme: Theme) -> None:
    """Cielo, erba e strati, dentro la stessa cornice della carta nautica."""
    ink = inks(theme)
    c.save()
    board.rounded(c, x + 13, y + 13, w - 26, h - 26, 4)
    c.clip()
    sun = cairo.RadialGradient(852, 126, 6, 852, 126, 60)
    sun.add_color_stop_rgba(0, *rgb(theme.accent[0]), 0.55)
    sun.add_color_stop_rgba(1, *rgb(theme.accent[0]), 0)
    c.set_source(sun)
    c.rectangle(x, y, w, h)
    c.fill()
    c.new_path()
    c.arc(852, 126, 9, 0, 2 * math.pi)
    board.fill(c, theme.accent[0], 0.9)
    for number, (level, colour) in enumerate(zip((151, *STRATA), soils(theme))):
        wave = lambda px: level + (2.2 if number == 0 else 5) * math.sin(px / (37 + 9 * number) + number * 1.7) * (0.4 if number == 0 else 1)
        c.new_path()
        c.move_to(x, y + h)
        for px in range(int(x), int(x + w) + 12, 12):
            c.line_to(px, wave(px))
        c.line_to(x + w, y + h)
        c.close_path()
        c.set_source_rgb(*colour)
        c.fill()
        c.new_path()
        for px in range(int(x), int(x + w) + 12, 12):
            c.line_to(px, wave(px))
        c.set_source_rgba(*(rgb(theme.good) if number == 0 else ink.coast), 0.9 if number == 0 else 0.35)
        c.set_line_width(3 if number == 0 else 1.2)
        c.stroke()
    for px, py, r in STONES:
        c.save()
        c.translate(px, py)
        c.scale(1.5, 0.8)
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(*ink.coast, 0.22)
        c.fill()
    c.restore()


def tunnels(c, theme: Theme, site: Site, shaft_open: bool) -> None:
    """Le gallerie scavate. Quella della discesa, una volta usata, si richiude."""
    c.save()
    c.rectangle(*INSIDE)
    c.clip()
    for width, colour in ((41, mix(cavity(theme), soils(theme)[3], 0.55)), (36, cavity(theme))):
        c.set_line_width(width)
        c.set_line_join(1)
        c.set_line_cap(1)
        c.set_source_rgb(*colour)
        for number, leg in enumerate(site.legs[:-1]):
            points = leg[1:] if number == 0 else leg[:-1] if number == len(site.legs) - 2 else leg
            if number == 0 and not shaft_open:
                points = [(274, 346), (364, 346)]
            c.new_path()
            for px, py in points:
                c.line_to(px, py - 17 if py > SURFACE else 158)
            c.stroke()
    c.set_line_cap(0)
    c.set_line_join(0)
    c.set_source_rgba(*mix(WOOD[0], (1, 1, 1), 0.1), 0.85)
    c.set_line_width(1.8)
    ladders = [(190, 153, 346)] if shaft_open else []
    for leg in site.legs[1:-1]:
        ladders += [(a[0], max(b[1], 153), a[1]) for a, b in zip(leg, leg[1:]) if a[0] == b[0]]
    for px, high, low in ladders:
        for side in (-5, 5):
            c.move_to(px + side, high - 4)
            c.line_to(px + side, low - 2)
        for py in range(int(high) + 4, int(low) - 2, 8):
            c.move_to(px - 5, py)
            c.line_to(px + 5, py)
        c.stroke()
    if not shaft_open:  # il pozzo da cui è sceso si richiude alle sue spalle
        c.set_source_rgba(*inks(theme).coast, 0.45)
        for k, (dx, dy) in enumerate(((-9, 0), (6, 6), (-3, 14), (9, 20), (-8, 26))):
            c.new_path()
            c.arc(190 + dx, 162 + dy, 4.5 - k * 0.3, 0, 2 * math.pi)
            c.fill()
    c.restore()


def ghosts(c, theme: Theme, site: Site) -> None:
    """Mentre si progetta: il posto delle stanze che ancora non ci sono."""
    for room, rx, ry in ((WALL, 50, 31), (HATCH, 38, 27)):
        if room not in site.rooms:
            px, py = PLACES[room]
            c.save()
            c.translate(px, py - ry * 0.62)
            c.scale(rx, ry)
            c.new_path()
            c.arc(0, 0, 1, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgba(*rgb(theme.text), 0.55)
            c.set_line_width(1.6)
            c.set_dash([5, 5])
            c.stroke()
            c.set_dash([])
            c.move_to(px - 8, py - ry * 0.62)
            c.line_to(px + 8, py - ry * 0.62)
            c.move_to(px, py - ry * 0.62 - 8)
            c.line_to(px, py - ry * 0.62 + 8)
            c.set_line_width(2.4)
            c.stroke()


def rooms(c, theme: Theme, site: Site, closed: set[int], opened: set[int] = frozenset(), chest_open: float = 0, with_map: bool = False) -> None:
    """Le stanze che ci sono: `closed` quelle già chiuse, `opened` quelle riaperte al ritorno."""
    dark = cavity(theme)
    c.save()
    c.rectangle(*INSIDE)
    c.clip()
    for room, rx, ry in ((CRYPT, 47, 34), (WALL, 50, 31), (HATCH, 38, 27)):
        if room in site.rooms:
            px, py = PLACES[room]
            c.save()
            c.translate(px, py - ry * 0.62)
            c.scale(rx, ry)
            c.new_path()
            c.arc(0, 0, 1, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(*dark)
            c.fill()
    c.restore()
    # Cripta: un arco di pietra con dentro il tesoro, e una grata con il lucchetto.
    x, y = PLACES[CRYPT]
    c.new_path()
    c.move_to(x - 21, y + 1)
    c.line_to(x - 21, y - 21)
    c.arc(x, y - 21, 21, math.pi, 0)
    c.line_to(x + 21, y + 1)
    c.set_source_rgb(*mix(STEEL[0], WOOD[0], 0.35))
    c.set_line_width(5)
    c.stroke()
    if CRYPT in closed or CRYPT in opened:
        chest(c, x, y, 30, theme, opened=chest_open)
    if CRYPT in closed:
        c.set_source_rgba(*STEEL[0], 0.9)
        c.set_line_width(1.6)
        for bar in range(-2, 3):
            c.move_to(x + bar * 7.4, y)
            c.line_to(x + bar * 7.4, y - 21 - math.sqrt(max(0, 19**2 - (bar * 7.4) ** 2)))
        c.stroke()
        lock(c, x, y - 14, 15, theme, piece(*theme.accent))
    if WALL in site.rooms:
        x, y = PLACES[WALL]
        if WALL in closed or WALL in opened:
            c.save()
            if WALL in opened:  # il quadro si sposta e scopre il passaggio
                board.panel(c, x - 19, y - 37, 38, 34, dark, 4)
                c.translate(x - 24, y - 8)
                c.rotate(-0.42)
                c.translate(-x + 6, -y + 8)
            painting(c, x, y)
            c.restore()
        else:
            c.set_source_rgba(*STEEL[0], 0.35)
            c.set_line_width(1.2)
            c.set_dash([3, 4])
            c.rectangle(x - 27, y - 39, 54, 34)
            c.stroke()
            c.set_dash([])
    if HATCH in site.rooms and (HATCH in closed or HATCH in opened):
        x, y = site.exit, 176
        c.save()
        c.translate(x - 21, y)
        if HATCH in opened:
            c.rotate(-1.15)
        board.panel(c, 0, -5, 42, 10, WOOD[0], 2)
        c.set_source_rgb(*WOOD[1])
        c.set_line_width(1.5)
        for side in (14, 28):
            c.move_to(side, -5)
            c.line_to(side, 5)
        c.stroke()
        c.new_path()
        c.arc(21, 0, 3, 0, 2 * math.pi)
        c.set_source_rgb(*STEEL[0])
        c.stroke()
        c.restore()
    if with_map:
        x, y = site.stops[MAP]
        parchment(c, x - 42, y - 34, 28, 24, 3)
        c.set_source_rgb(*rgb(theme.stop[0]))
        c.set_line_width(2)
        for side in (-1, 1):
            c.move_to(x - 32, y - 22 - 4 * side)
            c.line_to(x - 24, y - 22 + 4 * side)
        c.stroke()


def painting(c, x: float, y: float) -> None:
    board.panel(c, x - 27, y - 39, 54, 34, WOOD[0], 2)
    c.save()
    c.rectangle(x - 23, y - 35, 46, 26)
    c.clip()
    board.panel(c, x - 23, y - 35, 46, 26, "#a9c6d8", 0)
    for peak, high, colour in ((-10, 15, "#6f8f76"), (9, 20, "#567a63")):
        c.move_to(x + peak - 20, y - 8)
        c.line_to(x + peak, y - 9 - high)
        c.line_to(x + peak + 20, y - 8)
        c.close_path()
        c.set_source_rgb(*rgb(colour))
        c.fill()
    c.new_path()
    c.arc(x - 14, y - 28, 3.6, 0, 2 * math.pi)
    board.fill(c, "#f2d06b")
    c.restore()


def darkness(c, theme: Theme, x: float, y: float, w: float, h: float, lights: list[tuple[float, float, float]]) -> None:
    """Senza la mappa il sottosuolo è buio: si vede solo dove è arrivata la lanterna."""
    c.push_group()
    c.rectangle(x, y, w, h)
    c.set_source_rgb(*mix(cavity(theme), (0, 0, 0), 0.25))
    c.fill()
    c.set_operator(cairo.OPERATOR_DEST_OUT)
    for px, py, radius in lights:
        hole = cairo.RadialGradient(px, py, radius * 0.35, px, py, radius)
        hole.add_color_stop_rgba(0, 0, 0, 0, 1)
        hole.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(hole)
        c.arc(px, py, radius, 0, 2 * math.pi)
        c.fill()
    c.pop_group_to_source()
    c.paint()


def explorer(c, x: float, y: float, theme: Theme, walking: float = 0, ladder: bool = False, loaded: bool = False, left: bool = False) -> None:
    """Cappello, zaino e lanterna. `loaded`: porta il forziere sulla schiena; `left`: cammina verso sinistra."""
    if left:
        c.save()
        c.translate(2 * x, 0)
        c.scale(-1, 1)
        explorer(c, x, y, theme, walking, ladder, loaded)
        c.restore()
        return
    glow = cairo.RadialGradient(x + 12, y - 15, 2, x + 12, y - 15, 44)
    glow.add_color_stop_rgba(0, 1, 0.86, 0.5, 0.62)
    glow.add_color_stop_rgba(1, 1, 0.86, 0.5, 0)
    c.set_source(glow)
    c.arc(x + 12, y - 15, 44, 0, 2 * math.pi)
    c.fill()
    swing = 4.5 * math.sin(walking * 11)
    c.set_line_cap(1)
    c.set_line_width(4)
    c.set_source_rgb(*rgb("#4a3a2b"))
    for side in (-1, 1):
        c.move_to(x, y - 13)
        c.line_to(x + side * (2.5 if ladder else swing), y - 1.5 - (abs(swing) if ladder and side * swing > 0 else 0))
        c.stroke()
    if loaded:
        chest(c, x - 11, y - 12, 17, theme)
    else:
        board.panel(c, x - 10, y - 25, 7, 12, "#7b5334", 2.5)
    board.panel(c, x - 5, y - 27, 10, 15, theme.stop[0], 3.5)
    c.set_source_rgb(*rgb(theme.stop[1]))
    c.set_line_width(3)
    c.move_to(x + 2, y - 23)
    c.line_to(x + 11, y - 18 - (6 if ladder else 0))
    c.stroke()
    c.new_path()
    c.arc(x + 0.5, y - 31, 4.6, 0, 2 * math.pi)
    board.fill(c, "#e9c49c")
    c.set_source_rgb(*WOOD[1])
    c.set_line_width(2.6)
    c.move_to(x - 7.5, y - 33.5)
    c.line_to(x + 8.5, y - 33.5)
    c.stroke()
    board.panel(c, x - 4, y - 39.5, 9, 6.5, WOOD[1], 2.5)
    c.set_line_cap(0)
    board.panel(c, x + 9.5, y - 18 - (6 if ladder else 0), 5, 7, "#ffe08a", 1.5)


def parchment(c, x: float, y: float, w: float, h: float, tear: float = 7) -> None:
    """Un foglio dai bordi consumati."""
    edge = []
    corners = ((x, y), (x + w, y), (x + w, y + h), (x, y + h))
    for side, (start, end) in enumerate(zip(corners, (*corners[1:], corners[0]))):
        count = max(3, int(math.dist(start, end) / (tear * 4)))
        for k in range(count):
            px, py = mix(start, end, k / count)
            push = tear * (0.5 * math.sin(k * 2.7 + side * 1.9) + 0.35 * math.sin(k * 5.3 + side))
            edge.append((px, py + push) if side % 2 == 0 else (px + push, py))
    for offset, colour, alpha in ((tear * 0.6, (0.12, 0.08, 0.04), 0.22), (0, rgb("#ecdcb8"), 1)):
        c.new_path()
        for px, py in edge:
            c.line_to(px + offset * 0.4, py + offset)
        c.close_path()
        c.set_source_rgba(*colour, alpha)
        c.fill()
    c.new_path()
    for px, py in edge:
        c.line_to(px, py)
    c.close_path()
    c.set_source_rgb(*rgb("#b2925c"))
    c.set_line_width(max(1, tear * 0.22))
    c.stroke()
