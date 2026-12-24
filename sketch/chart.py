"""Disegni del bozzetto: carta nautica, isole, rotta, barca, forziere, lucchetti e corsie."""

import math
from dataclasses import dataclass

import cairo

from ital8_seed_tools.gui import board
from ital8_seed_tools.gui.themes import Colour, Piece, Theme, piece, rgb

WOOD = piece("#8f6b43", "#5d4429")
STEEL = piece("#b9bfc9", "#7f8794")


def mix(first: Colour, second: Colour, share: float) -> Colour:
    return tuple(a + (b - a) * share for a, b in zip(first, second))


@dataclass(frozen=True)
class Inks:
    sea: Colour
    land: Colour
    coast: Colour


def inks(theme: Theme) -> Inks:
    """I colori della carta nascono da quelli del tema: non serve un tema nuovo."""
    sea, ivory, accent = rgb(theme.hollow), theme.ivory[0], rgb(theme.accent[0])
    if theme.dark:
        return Inks(sea, mix(mix(sea, ivory, 0.30), accent, 0.20), mix(sea, ivory, 0.62))
    return Inks(sea, mix(mix(sea, ivory, 0.45), accent, 0.34), mix(sea, rgb(theme.text), 0.55))


# --- linee morbide ----------------------------------------------------------------

def _bezier(before, start, end, after):
    """Catmull-Rom: una curva che passa per tutti i punti."""
    return ((start[0] + (end[0] - before[0]) / 6, start[1] + (end[1] - before[1]) / 6),
            (end[0] - (after[0] - start[0]) / 6, end[1] - (after[1] - start[1]) / 6), end)


def smooth_loop(c, points) -> None:
    n = len(points)
    c.new_path()
    c.move_to(*points[0])
    for i in range(n):
        one, two, end = _bezier(points[i - 1], points[i], points[(i + 1) % n], points[(i + 2) % n])
        c.curve_to(*one, *two, *end)
    c.close_path()


class Route:
    """La rotta, tappa dopo tappa; `at(2.5)` è a metà strada tra la tappa 2 e la 3."""

    STEPS = 40

    def __init__(self, stops) -> None:
        self.stops, self.legs = stops, []
        for i in range(len(stops) - 1):
            before, start, end, after = stops[max(i - 1, 0)], stops[i], stops[i + 1], stops[min(i + 2, len(stops) - 1)]
            one, two, _ = _bezier(before, start, end, after)
            leg = []
            for k in range(self.STEPS + 1):
                t, u = k / self.STEPS, 1 - k / self.STEPS
                leg.append(tuple(u**3 * start[a] + 3 * u * u * t * one[a] + 3 * u * t * t * two[a] + t**3 * end[a] for a in (0, 1)))
            self.legs.append(leg)

    def at(self, place: float) -> tuple[float, float]:
        leg = min(int(place), len(self.legs) - 1)
        k = (place - leg) * self.STEPS
        low = min(int(k), self.STEPS - 1)
        return mix(self.legs[leg][low], self.legs[leg][low + 1], k - low)

    def trace(self, c, start: float, end: float) -> None:
        c.new_path()
        c.move_to(*self.at(start))
        steps = max(2, int((end - start) * self.STEPS))
        for k in range(1, steps + 1):
            c.line_to(*self.at(start + (end - start) * k / steps))


# --- la carta ---------------------------------------------------------------------

def sheet(c, x: float, y: float, w: float, h: float, theme: Theme, rose: tuple[float, float]) -> None:
    """Mare, cornice graduata e linee di rotta che partono dalla rosa dei venti."""
    colours = inks(theme)
    board.panel(c, x, y, w, h, theme.hollow, 10)
    c.save()
    board.rounded(c, x, y, w, h, 10)
    c.clip()
    c.set_line_width(0.8)
    c.set_source_rgba(*colours.coast, 0.13)
    for k in range(16):
        c.move_to(*rose)
        c.line_to(rose[0] + 1200 * math.cos(k * math.pi / 8), rose[1] + 1200 * math.sin(k * math.pi / 8))
        c.stroke()
    c.restore()
    frame = 8
    c.set_source_rgba(*colours.coast, 0.45)
    c.set_line_width(1)
    for inset in (5, 5 + frame):
        board.rounded(c, x + inset, y + inset, w - 2 * inset, h - 2 * inset, 4)
        c.stroke()
    # Tacche alterne, come i gradi sul bordo di una carta vera.
    left, top, width, height = x + 5 + frame, y + 5 + frame, w - 2 * (5 + frame), h - 2 * (5 + frame)
    for total, place in ((width, lambda s, l: ((left + s, y + 6.5, l, frame - 3), (left + s, y + h - 5 - frame + 1.5, l, frame - 3))),
                         (height, lambda s, l: ((x + 6.5, top + s, frame - 3, l), (x + w - 5 - frame + 1.5, top + s, frame - 3, l)))):
        count = max(1, round(total / 23))
        for k in range(0, count, 2):
            for box in place(k * total / count, total / count):
                c.rectangle(*box)
                c.set_source_rgba(*colours.coast, 0.40)
                c.fill()


WAVES = ((118, 176), (150, 352), (252, 330), (398, 164), (404, 214), (452, 352), (560, 200), (548, 352), (690, 148), (742, 358), (884, 262), (84, 214))


def waves(c, theme: Theme) -> None:
    """Qualche onda, dove non c'è altro."""
    c.set_line_width(1.2)
    c.set_line_cap(1)
    c.set_source_rgba(*inks(theme).coast, 0.32)
    for x, y in WAVES:
        c.new_path()
        c.move_to(x - 9, y)
        for side in (0, 1):
            c.curve_to(x - 7 + side * 9, y - 4, x - 2 + side * 9, y - 4, x + side * 9, y)
        c.stroke()
    c.set_line_cap(0)


def mark(c, kind: str, x: float, y: float, size: float, colour) -> None:
    """Il segno dentro un timbro. Stella e spunta sono disegnate: il carattere non le ha."""
    c.new_path()
    if kind == "★":
        for k in range(10):
            r = size * (0.62 if k % 2 == 0 else 0.27)
            c.line_to(x + r * math.sin(k * math.pi / 5), y - r * math.cos(k * math.pi / 5))
        c.close_path()
        board.fill(c, colour)
    elif kind == "✕":
        c.set_source_rgb(*(rgb(colour) if isinstance(colour, str) else colour))
        c.set_line_width(size * 0.2)
        c.set_line_cap(1)
        for side in (-1, 1):
            c.move_to(x - 0.32 * size, y - 0.32 * size * side)
            c.line_to(x + 0.32 * size, y + 0.32 * size * side)
        c.stroke()
        c.set_line_cap(0)
    elif kind in "✓–":
        for px, py in (((-0.36, 0.02), (-0.10, 0.28), (0.38, -0.26)) if kind == "✓" else ((-0.3, 0), (0.3, 0))):
            c.line_to(x + px * size, y + py * size)
        c.set_source_rgb(*(rgb(colour) if isinstance(colour, str) else colour))
        c.set_line_width(size * 0.17)
        c.set_line_cap(1)
        c.set_line_join(1)
        c.stroke()
        c.set_line_cap(0)
    else:
        board.write(c, kind, x, y, size, colour, bold=True)


def compass(c, x: float, y: float, radius: float, theme: Theme) -> None:
    colours = inks(theme)
    c.save()
    c.translate(x, y)
    c.set_line_width(1)
    c.set_source_rgba(*colours.coast, 0.5)
    for r in (radius * 0.62, radius * 0.68):
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.stroke()
    for k in range(8):
        length = radius if k % 2 == 0 else radius * 0.58
        c.save()
        c.rotate(k * math.pi / 4)
        for side, alpha in ((1, 0.95), (-1, 0.35)):
            c.move_to(0, -length)
            c.line_to(side * radius * 0.13, -radius * 0.16)
            c.line_to(0, 0)
            c.close_path()
            colour = rgb(theme.accent[0]) if k == 0 else colours.coast
            c.set_source_rgba(*colour, alpha)
            c.fill()
        c.restore()
    c.restore()
    board.write(c, "N", x, y - radius - 9, 11, theme.muted, theme.title_font, theme.title_bold)


def island(c, x: float, y: float, radius: float, bumps: tuple[float, ...], theme: Theme, awake: float = 1, there: bool = True) -> None:
    """Costa irregolare con le linee di profondità; senza `there` è solo un contorno: lì non si approda."""
    colours, n = inks(theme), len(bumps)
    coast = lambda scale: [(x + radius * scale * bumps[k] * math.cos(2 * math.pi * k / n),
                            y + radius * scale * bumps[k] * 0.86 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    c.set_line_width(1)
    for scale, alpha in ((1.50, 0.12), (1.33, 0.20), (1.16, 0.32)):
        smooth_loop(c, coast(scale))
        c.set_source_rgba(*colours.coast, alpha * (1 if there else 0.5))
        c.stroke()
    smooth_loop(c, coast(1))
    if there:
        c.set_source_rgb(*mix(colours.land, theme.ivory[0], 0.10 * awake))
        c.fill_preserve()
    else:
        c.set_dash([4, 5])
    c.set_source_rgba(*colours.coast, 0.85 if there else 0.6)
    c.set_line_width(1.5)
    c.stroke()
    c.set_dash([])


def boat(c, x: float, y: float, size: float, theme: Theme, left: bool = False, roll: float = 0) -> None:
    """Una barca a vela, semplice come il simbolo di una carta."""
    c.save()
    c.translate(x, y)
    c.rotate(roll)
    c.scale(-size if left else size, size)
    c.move_to(-0.95, 0.10)
    c.curve_to(-0.55, 0.72, 0.55, 0.72, 1.05, 0.05)
    c.close_path()
    c.set_source_rgb(*WOOD[0])
    c.fill_preserve()
    c.set_source_rgb(*WOOD[1])
    c.set_line_width(0.10)
    c.stroke()
    c.move_to(0, 0.08)
    c.line_to(0, -1.62)
    c.set_line_width(0.09)
    c.stroke()
    for points, colour in ((((0.10, -1.55), (0.95, -0.12), (0.10, -0.12)), theme.ivory[0]), (((-0.10, -1.25), (-0.72, -0.12), (-0.10, -0.12)), rgb(theme.accent[0]))):
        c.move_to(*points[0])
        for point in points[1:]:
            c.line_to(*point)
        c.close_path()
        c.set_source_rgb(*colour)
        c.fill()
    c.restore()


# --- forziere e lucchetti ------------------------------------------------------------

def chest(c, x: float, y: float, width: float, theme: Theme, opened: float = 0, shake: float = 0) -> None:
    """Visto di fronte, con (x, y) al centro della base; `opened` va da 0 a 1."""
    body, lid = width * 0.40, width * 0.26
    c.save()
    c.translate(x + shake, y)
    if opened > 0:
        # Il coperchio si alza dietro la cassa: se ne vede l'interno, e la luce che esce.
        height, lean = lid * (0.55 + 0.75 * opened), width * 0.035
        c.new_path()
        c.move_to(-width / 2, -body + 2)
        c.line_to(-width / 2 + lean, -body - height * 0.72)
        c.curve_to(-width / 2 + lean * 2, -body - height * 1.12, width / 2 - lean * 2, -body - height * 1.12, width / 2 - lean, -body - height * 0.72)
        c.line_to(width / 2, -body + 2)
        c.close_path()
        c.set_source_rgb(*mix(WOOD[1], (0, 0, 0), 0.25))
        c.fill_preserve()
        c.set_source_rgb(*WOOD[0])
        c.set_line_width(width * 0.03)
        c.stroke()
        light = cairo.RadialGradient(0, -body, width * 0.04, 0, -body, width * 0.52)
        light.add_color_stop_rgba(0, *rgb(theme.accent[0]), 0.85 * opened)
        light.add_color_stop_rgba(1, *rgb(theme.accent[0]), 0)
        c.set_source(light)
        c.rectangle(-width * 0.52, -body - width * 0.52, width * 1.04, width * 0.52)
        c.fill()
    else:
        c.new_path()
        c.move_to(-width / 2, -body)
        c.curve_to(-width / 2, -body - lid * 1.25, width / 2, -body - lid * 1.25, width / 2, -body)
        c.close_path()
        c.set_source_rgb(*mix(WOOD[0], (1, 1, 1), 0.06))
        c.fill_preserve()
        c.set_source_rgb(*WOOD[1])
        c.set_line_width(width * 0.014)
        c.stroke()
    # cassa, assi e bande
    board.rounded(c, -width / 2, -body, width, body, width * 0.03)
    c.set_source_rgb(*WOOD[0])
    c.fill_preserve()
    c.set_source_rgb(*WOOD[1])
    c.set_line_width(width * 0.014)
    c.stroke()
    c.set_line_width(width * 0.008)
    for share in (0.36, 0.68):
        c.move_to(-width / 2, -body * share)
        c.line_to(width / 2, -body * share)
        c.stroke()
    for place in (-0.38, 0.38):
        board.panel(c, (place - 0.035) * width, -body - (lid * 0.62 if not opened else 0), width * 0.07, body + (lid * 0.62 if not opened else 0), theme.accent[1], width * 0.012)
    board.panel(c, -width / 2, -body - width * 0.022, width, width * 0.044, theme.accent[1], width * 0.012)
    c.restore()


def lock(c, x: float, y: float, size: float, theme: Theme, colour: Piece, closed: float = 1, level: float = 1,
         striped: bool = False, broken: bool = False, absent: bool = False, badly: bool = False) -> None:
    """Lucchetto con (x, y) al centro del corpo. `level` è quanto è pieno: a strisce se è una stima.

    `badly` è chiuso male: l'arco è appoggiato di traverso, a prima vista sembra a posto.
    """
    w, h = size * 0.92, size * 0.74
    c.save()
    c.translate(x, y)
    if broken:
        c.rotate(0.16)
    metal = STEEL[0] if theme.dark else mix(STEEL[1], rgb(theme.text), 0.12)
    steel = rgb(theme.stop[0]) if broken or badly else mix(metal, rgb(theme.hollow), 0.55 if absent else 0.05)
    c.save()
    lift = size * (0.06 if badly else 0.13 * (1 - closed))
    c.translate(size * 0.27, -h / 2 - lift)
    c.rotate(0.30 if badly else (1 - closed) * 0.62)
    c.translate(-size * 0.27, 0)
    c.set_line_width(size * 0.125)
    c.set_source_rgb(*steel)
    c.new_path()
    c.move_to(-size * 0.27, size * 0.06)
    c.arc(0, -size * 0.15, size * 0.27, math.pi, 0)
    c.line_to(size * 0.27, size * 0.12)
    c.stroke()
    c.restore()
    board.rounded(c, -w / 2, -h / 2 + size * 0.07, w, h, size * 0.15)
    board.fill(c, mix(colour[1], rgb(theme.hollow), 0.55) if absent or not level else colour[1])
    board.rounded(c, -w / 2, -h / 2, w, h, size * 0.15)
    board.fill(c, mix(rgb(theme.edge), rgb(theme.hollow), 0.45))
    if level and not absent:
        c.save()
        c.rectangle(-w / 2, h / 2 - h * min(level, 1), w, h)
        c.clip()
        if striped:
            board.stripes(c, -w / 2, -h / 2, w, h, size * 0.15, "#%02x%02x%02x" % tuple(round(v * 255) for v in colour[0]), step=size * 0.17)
        else:
            board.rounded(c, -w / 2, -h / 2, w, h, size * 0.15)
            board.fill(c, colour[0])
        c.restore()
    if not level or absent:  # vuoto: resta il contorno, perché si veda che manca
        board.rounded(c, -w / 2 + 0.6, -h / 2 + 0.6, w - 1.2, h - 1.2, size * 0.15)
        c.set_source_rgba(*metal, 0.45 if absent else 0.9)
        c.set_line_width(max(1.1, size * 0.045))
        c.stroke()
    c.new_path()
    c.arc(0, -h * 0.06, size * 0.085, 0, 2 * math.pi)
    board.fill(c, theme.ink, 0.35 if absent else 0.9)
    c.move_to(-size * 0.035, -h * 0.02)
    c.line_to(size * 0.035, -h * 0.02)
    c.line_to(size * 0.06, h * 0.24)
    c.line_to(-size * 0.06, h * 0.24)
    c.close_path()
    board.fill(c, theme.ink, 0.35 if absent else 0.9)
    c.restore()


def lighthouse(c, x: float, y: float, size: float, theme: Theme, light: float) -> None:
    """Il computer: un faro, che si accende quando pesca."""
    if light > 0:
        for side in (-1, 1):
            c.move_to(x, y - size * 0.86)
            c.line_to(x + side * size * 1.7, y - size * 1.25)
            c.line_to(x + side * size * 1.7, y - size * 0.45)
            c.close_path()
            c.set_source_rgba(*rgb(theme.accent[0]), 0.28 * light)
            c.fill()
    machine = piece(*theme.machine)
    c.move_to(x - size * 0.24, y)
    c.line_to(x - size * 0.14, y - size * 0.72)
    c.line_to(x + size * 0.14, y - size * 0.72)
    c.line_to(x + size * 0.24, y)
    c.close_path()
    c.set_source_rgb(*theme.ivory[0])
    c.fill()
    for low, high in ((0.16, 0.34), (0.50, 0.66)):
        half = lambda t: size * (0.24 - 0.10 * t / 0.72)
        c.move_to(x - half(low), y - size * low)
        c.line_to(x - half(high), y - size * high)
        c.line_to(x + half(high), y - size * high)
        c.line_to(x + half(low), y - size * low)
        c.close_path()
        c.set_source_rgb(*machine[1])
        c.fill()
    board.panel(c, x - size * 0.12, y - size * 0.98, size * 0.24, size * 0.26, theme.accent[0], size * 0.04)
    c.move_to(x - size * 0.19, y - size * 0.98)
    c.line_to(x, y - size * 1.18)
    c.line_to(x + size * 0.19, y - size * 0.98)
    c.close_path()
    c.set_source_rgb(*machine[1])
    c.fill()


def cave(c, x: float, y: float, size: float, theme: Theme) -> None:
    """Il nascondiglio: una grotta sulla costa."""
    c.new_path()
    c.move_to(x - size * 0.52, y)
    c.curve_to(x - size * 0.52, y - size * 0.95, x + size * 0.52, y - size * 0.95, x + size * 0.52, y)
    c.close_path()
    c.set_source_rgb(*mix(inks(theme).coast, inks(theme).land, 0.35))
    c.fill()
    c.move_to(x - size * 0.32, y)
    c.curve_to(x - size * 0.32, y - size * 0.62, x + size * 0.32, y - size * 0.62, x + size * 0.32, y)
    c.close_path()
    c.set_source_rgb(*mix(rgb(theme.hollow), (0, 0, 0), 0.35 if theme.dark else 0.55))
    c.fill()


def microchip(c, x: float, y: float, size: float, theme: Theme, light: float, there: bool = True) -> None:
    """Il generatore hardware: un chip con i suoi piedini."""
    ink = inks(theme).coast
    if light > 0:
        c.new_path()
        c.arc(x, y, size * 1.05, 0, 2 * math.pi)
        board.fill(c, theme.accent[0], 0.30 * light)
    c.set_line_width(size * 0.10)
    c.set_source_rgba(*(mix(STEEL[0], ink, 0.2) if there else ink), 1 if there else 0.5)
    for k in range(3):
        at = (k - 1) * size * 0.30
        for one, two in (((at, -size * 0.66), (at, size * 0.66)), ((-size * 0.66, at), (size * 0.66, at))):
            c.move_to(x + one[0], y + one[1])
            c.line_to(x + two[0], y + two[1])
            c.stroke()
    board.rounded(c, x - size * 0.48, y - size * 0.48, size * 0.96, size * 0.96, size * 0.12)
    board.fill(c, theme.machine[1] if there else theme.hollow)
    if not there:
        board.rounded(c, x - size * 0.48, y - size * 0.48, size * 0.96, size * 0.96, size * 0.12)
        c.set_source_rgba(*ink, 0.5)
        c.set_line_width(1.2)
        c.stroke()
        return
    board.rounded(c, x - size * 0.26, y - size * 0.26, size * 0.52, size * 0.52, size * 0.08)
    board.fill(c, mix(rgb(theme.machine[0]), rgb(theme.accent[0]), 0.9 * light))


@dataclass(frozen=True)
class Lane:
    """Una fonte: la sua corsia, quanto è piena, e il lucchetto in fondo."""

    name: str
    said: str
    squares: float  # quante caselle piene su 24
    style: str  # solid, striped, pale
    machine: bool
    closed: float = 0
    badly: bool = False
    absent: bool = False
    active: bool = False


def lanes(c, x: float, y: float, w: float, h: float, rows: list[Lane], theme: Theme) -> None:
    """Le corsie lunghe di prima, una per fonte; quando la tappa finisce, in fondo scatta il lucchetto."""
    board.panel(c, x, y, w, h, theme.hollow, 14)
    left, pitch, side, step = x + 100, 30.5, 20, 23.2
    top = y + h - pitch * len(rows)
    square = lambda i: left + i * step
    for i, row in enumerate(rows):
        middle = top + i * pitch + pitch / 2
        if row.active:
            board.panel(c, x + 5, middle - pitch / 2 + 1, w - 10, pitch - 3, active_row(theme), 8)
        board.write(c, row.name, x + 16, middle, 14.5, theme.muted if row.absent else theme.text, bold=True, align=0)
        colour = piece(*(theme.machine if row.machine else theme.accent))
        for k in range(board.SQUARES):
            full = row.squares >= k + 0.99
            if full and row.style == "solid":
                board.tile(c, square(k), middle - side / 2, side, side - 2, colour, theme, depth=2.5, radius=4.5, shadow=False)
            elif full and row.style == "striped":
                board.stripes(c, square(k), middle - side / 2, side, side, 4.5, theme.accent[0], step=7)
            else:
                board.panel(c, square(k), middle - side / 2, side, side, theme.board if not row.absent else theme.hollow, 4.5)
                if full:  # riempita dal computer al posto dell'utente: si vede, ma è pallida
                    board.rounded(c, square(k), middle - side / 2, side, side, 4.5)
                    board.fill(c, colour[0], 0.32)
                if row.absent:
                    board.rounded(c, square(k) + 0.5, middle - side / 2 + 0.5, side - 1, side - 1, 4.5)
                    c.set_source_rgba(*rgb(theme.muted), 0.35)
                    c.set_line_width(1)
                    c.stroke()
        lock(c, square(24) + 17, middle + 4.5, 20, theme, colour, closed=row.closed, level=0.42 if row.badly else 0 if row.absent else 1 if row.squares >= 1 else 0,
             striped=row.style == "striped", badly=row.badly, absent=row.absent)
        board.write(c, row.said, square(24) + 44, middle, 12.5, theme.muted, align=0)
    for words in (12, 24):
        end = square(words - 1)
        board.write(c, f"{words} parole", end + side, y + 8, 11.5, theme.good, bold=True, align=1)
        board.rounded(c, end - 2.5, top + 1.5, side + 5, pitch * len(rows) - 5, 7)
        c.set_source_rgb(*rgb(theme.good))
        c.set_line_width(1.6)
        c.stroke()


def active_row(theme: Theme) -> str:
    """Lo sfondo della corsia che si sta riempiendo."""
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.20))
