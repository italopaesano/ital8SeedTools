"""Il bivio: il deserto, due strade, un cartello con due frecce e un uomo che lo guarda."""

import math

import cairo

from ital8_seed_tools.gui import board
from ital8_seed_tools.gui.themes import Theme, rgb

from chart import WOOD, mix
from underground import soils

SCENE = 40, 97, 880, 330
HORIZON = 268
# Le due frecce: punta, lato opposto, altezza del centro, inclinazione.
SIGNS = {"stay": (206, 462, 166, -0.035), "hide": (764, 498, 203, 0.03)}


def _far(theme: Theme, share: float):
    """Più è lontano, più prende il colore del cielo."""
    sky = mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.30)
    return mix(sky, WOOD[1] if not theme.dark else mix(WOOD[1], (0, 0, 0), 0.35), share)


def scene(c, theme: Theme) -> None:
    x, y, w, h = SCENE
    c.save()
    board.rounded(c, x, y, w, h, 12)
    c.clip()
    top, low = (rgb(theme.table[1]), mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.42)) if theme.dark else (
        mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.10), mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.62))
    sky = cairo.LinearGradient(0, y, 0, HORIZON)
    sky.add_color_stop_rgb(0, *top)
    sky.add_color_stop_rgb(1, *low)
    c.set_source(sky)
    c.rectangle(x, y, w, h)
    c.fill()
    if theme.dark:
        for k in range(38):
            c.arc(x + 23 * k + 11, y + 12 + (k * 53) % 96, 0.9 + (k % 3) * 0.35, 0, 2 * math.pi)
            board.fill(c, theme.ivory[0], 0.75)
            c.new_path()
    halo = cairo.RadialGradient(480, HORIZON - 12, 20, 480, HORIZON - 12, 190)
    halo.add_color_stop_rgba(0, *(theme.ivory[0] if theme.dark else (1, 0.95, 0.8)), 0.75)
    halo.add_color_stop_rgba(1, *(theme.ivory[0] if theme.dark else (1, 0.95, 0.8)), 0)
    c.set_source(halo)
    c.rectangle(x, y, w, h)
    c.fill()
    c.new_path()
    c.arc(480, HORIZON - 12, 40, 0, 2 * math.pi)
    board.fill(c, theme.ivory[0] if theme.dark else mix(rgb(theme.accent[0]), (1, 1, 1), 0.80))
    for share, shapes in ((0.30, ((96, 232, 150, 66), (742, 226, 190, 70), (300, 246, 90, 34))), (0.52, ((30, 220, 118, 92), (836, 208, 130, 104), (640, 244, 62, 40)))):
        for left, high, wide, _ in shapes:  # tavolati di roccia
            c.new_path()
            for px, py in ((left - 26, HORIZON + 6), (left - 5, high + 20), (left, high), (left + wide * 0.62, high - 3), (left + wide * 0.66, high + 11),
                           (left + wide, high + 12), (left + wide + 8, high + 26), (left + wide + 30, HORIZON + 6)):
                c.line_to(px, py)
            c.close_path()
            c.set_source_rgb(*_far(theme, share))
            c.fill()
    ground = cairo.LinearGradient(0, HORIZON, 0, y + h)
    ground.add_color_stop_rgb(0, *mix(soils(theme)[0], rgb(theme.accent[0]), 0.12))
    ground.add_color_stop_rgb(1, *soils(theme)[2])
    c.set_source(ground)
    c.rectangle(x, HORIZON, w, h)
    c.fill()
    # Le due strade: partono da un tratto solo e si allontanano.
    road = mix(soils(theme)[0], (1, 1, 1), 0.35 if not theme.dark else 0.10)
    for side in (-1, 1):
        c.new_path()
        c.move_to(480 - 118 * side * -1, y + h + 4)
        c.curve_to(480 + side * 60, 372, 480 + side * 150, 326, 480 + side * 436, HORIZON + 17)
        c.line_to(480 + side * 436, HORIZON + 11)
        c.curve_to(480 + side * 190, 300, 480 + side * 20, 318, 480 - side * 60, y + h + 4)
        c.close_path()
        c.set_source_rgb(*road)
        c.fill()
    for px, py, size in ((176, 330, 1.0), (806, 344, 1.25), (650, 298, 0.55), (300, 292, 0.45)):
        cactus(c, px, py, 40 * size, theme)
    for px, py, r in ((250, 392, 7), (720, 396, 9), (610, 340, 4), (120, 372, 6), (872, 380, 7), (344, 336, 4)):
        c.save()
        c.translate(px, py)
        c.scale(1.7, 0.8)
        c.new_path()
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(*_far(theme, 0.75), 0.55)
        c.fill()
    c.set_source_rgba(0.10, 0.06, 0.03, 0.22)  # ombre del palo, dell'uomo e del forziere
    for px, py, wide in ((482, 344, 20), (424, 415, 46), (540, 416, 42)):
        c.save()
        c.translate(px, py)
        c.scale(1, 0.16)
        c.new_path()
        c.arc(0, 0, wide, 0, 2 * math.pi)
        c.restore()
        c.fill()
    c.restore()


def cactus(c, x: float, y: float, size: float, theme: Theme) -> None:
    c.set_source_rgb(*mix(rgb(theme.good), (0, 0, 0), 0.25 if not theme.dark else 0.45))
    c.set_line_cap(1)
    c.set_line_join(1)
    c.set_line_width(size * 0.26)
    c.move_to(x, y)
    c.line_to(x, y - size * 1.7)
    c.stroke()
    c.set_line_width(size * 0.18)
    for side, low, high in ((-1, 0.75, 1.25), (1, 0.95, 1.5)):
        c.move_to(x, y - size * low)
        c.line_to(x + side * size * 0.45, y - size * low)
        c.line_to(x + side * size * 0.45, y - size * high)
        c.stroke()
    c.set_line_cap(0)
    c.set_line_join(0)


def signpost(c, theme: Theme, words: dict[str, tuple[str, str]], hot: str | None) -> None:
    """Un palo e due assi a freccia; quella sotto il puntatore si illumina."""
    board.panel(c, 473, 140, 14, 210, mix(WOOD[1], (0, 0, 0), 0.10), 3)
    for key, (tip, back, y, lean) in SIGNS.items():
        side, half = (1 if tip > back else -1), 27
        c.save()
        c.translate(480, y)
        c.rotate(lean)
        for drop, colour in ((4, mix(WOOD[1], (0, 0, 0), 0.15)), (0, mix(WOOD[0], (1, 0.92, 0.75), 0.42 if key == hot else 0.12))):
            c.new_path()
            for px, py in ((back - 480 - side * 34, -half), (tip - 480 - side * 30, -half), (tip - 480, 0), (tip - 480 - side * 30, half), (back - 480 - side * 34, half), (back - 480 - side * 26, 0)):
                c.line_to(px, py + drop)
            c.close_path()
            c.set_source_rgb(*colour)
            c.fill()
        c.set_source_rgba(*WOOD[1], 0.35)
        c.set_line_width(1)
        for grain in (-14, 5, 17):
            c.move_to(back - 480, grain)
            c.line_to(tip - 480 - side * 36, grain + 2)
        c.stroke()
        for nail in (-12, 12):
            c.new_path()
            c.arc(0, nail, 2.2, 0, 2 * math.pi)
            board.fill(c, "#3a2a1c", 0.8)
        middle = (tip + back) / 2 - 480 + side * -2
        board.write(c, words[key][0], middle, -8, 18, "#2a1c12", theme.title_font, theme.title_bold)
        board.write(c, words[key][1], middle, 12, 12.5, "#2a1c12")
        c.restore()


def cowboy(c, x: float, y: float, height: float, theme: Theme) -> None:
    """Di spalle, mani sui fianchi, che guarda il cartello. È lo stesso uomo che poi scende sotto terra."""
    shirt, jeans, leather, dark = rgb(theme.stop[0]), rgb("#3f5470"), WOOD[1], rgb("#2c1f14")

    def shape(colour, *points) -> None:
        c.new_path()
        for point in points:
            (c.curve_to if len(point) == 6 else c.line_to)(*point)
        c.close_path()
        c.set_source_rgb(*colour)
        c.fill()

    c.save()
    c.translate(x, y)
    c.scale(height / 100, height / 100)
    for side in (-1, 1):  # stivali e jeans, a gambe un po' larghe
        shape(dark, (side * 5.5, -15), (side * 13, -15), (side * 13.5, -4), (side * 17, -1.5), (side * 17, 0), (side * 6.5, 0), (side * 6.5, -5))
        shape(leather, (side * 5, -17), (side * 13.4, -17), (side * 13.2, -13.5), (side * 5.4, -13.5))
        shape(mix(jeans, (0, 0, 0), 0.10 if side > 0 else 0), (0, -49), (side * 11.5, -49), (side * 13.6, -30), (side * 12.6, -16), (side * 5.8, -16), (side * 4.4, -30), (0, -39))
    for side in (-1, 1):  # maniche: dalla spalla al gomito, e la mano sul fianco
        c.set_line_cap(1)
        c.set_line_join(1)
        c.set_source_rgb(*mix(shirt, (0, 0, 0), 0.12))
        c.set_line_width(7.2)
        c.new_path()
        for px, py in ((side * 14, -73), (side * 25, -61), (side * 14.5, -51.5)):
            c.line_to(px, py)
        c.stroke()
        c.new_path()
        c.arc(side * 13.5, -50.5, 3.1, 0, 2 * math.pi)
        board.fill(c, "#d9b48c")
        c.set_line_cap(0)
        c.set_line_join(0)
    shape(shirt, (-11, -48), (-17.5, -74), (-15.5, -78, -9, -80, -5, -81), (5, -81), (9, -80, 15.5, -78, 17.5, -74), (11, -48))
    shape(leather, (-11.6, -50), (-13.6, -72), (-6.5, -79.5), (6.5, -79.5), (13.6, -72), (11.6, -50))  # gilet
    c.set_source_rgba(*dark, 0.55)
    c.set_line_width(0.8)
    c.move_to(0, -74)
    c.line_to(0, -51)
    c.stroke()
    shape(dark, (-11.8, -50.5), (11.8, -50.5), (11.8, -46.8), (-11.8, -46.8))
    c.set_source_rgb(*mix(WOOD[0], (1, 0.95, 0.8), 0.45))  # il lazo appeso alla cintura
    c.set_line_width(1.3)
    for radius in (6.6, 4.9):
        c.new_path()
        c.arc(10.5, -40, radius, 0, 2 * math.pi)
        c.stroke()
    board.panel(c, -3.6, -86, 7.2, 8, "#d9b48c", 2)
    shape(rgb(theme.accent[0]), (-7, -81.5), (0, -83.5), (7, -81.5), (0, -70.5))  # fazzoletto
    shape(rgb("#3a2a1c"), (-6, -90), (6, -90), (5.2, -83.5), (-5.2, -83.5))
    crown, brim = mix(WOOD[1], WOOD[0], 0.45), mix(WOOD[1], WOOD[0], 0.12)
    shape(crown, (-10.6, -88), (-11, -97, -9, -103, -5.4, -102.6), (-3, -102.4, -1.5, -100, 0, -100), (1.5, -100, 3, -102.4, 5.4, -102.6), (9, -103, 11, -97, 10.6, -88))
    shape(dark, (-10.8, -91.6), (10.8, -91.6), (10.7, -88), (-10.7, -88))
    shape(brim, (-23, -93), (-15, -90, -8, -89.4, 0, -89.4), (8, -89.4, 15, -90, 23, -93), (17, -85.6, 8, -84.6, 0, -84.6), (-8, -84.6, -17, -85.6, -23, -93))
    c.restore()
