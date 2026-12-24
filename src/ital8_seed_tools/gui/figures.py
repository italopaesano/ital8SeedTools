"""What appears on the maps: chest, locks, boat, lighthouse, chip, explorer, and the man at the crossroads."""

import math

import cairo

from . import board
from .board import circle, disc, ink, line, mix, polygon, stroke
from .themes import Colour, Piece, Theme, piece, rgb

WOOD = piece("#8f6b43", "#5d4429")
STEEL = piece("#b9bfc9", "#7f8794")
SKIN, LEATHER, LANTERN = "#d9b48c", rgb("#2c1f14"), "#ffe08a"
PAPER, PAPER_EDGE = "#ecdcb8", "#b2925c"
BLACK, WHITE = (0, 0, 0), (1, 1, 1)


def coast(theme: Theme) -> Colour:
    """The ink of the maps comes from the colours of the theme: no theme has to know about them."""
    return mix(rgb(theme.hollow), theme.ivory[0], 0.62) if theme.dark else mix(rgb(theme.hollow), rgb(theme.text), 0.55)


def land(theme: Theme) -> Colour:
    pale, warm = (0.30, 0.20) if theme.dark else (0.45, 0.34)
    return mix(mix(rgb(theme.hollow), theme.ivory[0], pale), rgb(theme.accent[0]), warm)


def cavity(theme: Theme) -> Colour:
    """The dark of the tunnels."""
    return mix(rgb(theme.hollow), BLACK, 0.55) if theme.dark else mix(WOOD[1], BLACK, 0.42)


# --- chest and locks ------------------------------------------------------------

def chest(c, x: float, y: float, width: float, theme: Theme, opened: float = 0, shake: float = 0) -> None:
    """Seen from the front, with (x, y) in the middle of its base; `opened` goes from 0 to 1."""
    body, lid = width * 0.40, width * 0.26
    c.save()
    c.translate(x + shake, y)
    if opened > 0:  # the lid rises behind the box: its inside, and the light that comes out
        height, lean = lid * (0.55 + 0.75 * opened), width * 0.035
        c.new_path()
        c.move_to(-width / 2, -body + 2)
        c.line_to(-width / 2 + lean, -body - height * 0.72)
        c.curve_to(-width / 2 + lean * 2, -body - height * 1.12, width / 2 - lean * 2, -body - height * 1.12, width / 2 - lean, -body - height * 0.72)
        c.line_to(width / 2, -body + 2)
        c.close_path()
        ink(c, mix(WOOD[1], BLACK, 0.25))
        c.fill_preserve()
        stroke(c, WOOD[0], width * 0.03)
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
        ink(c, mix(WOOD[0], WHITE, 0.06))
        c.fill_preserve()
        stroke(c, WOOD[1], width * 0.014)
    board.rounded(c, -width / 2, -body, width, body, width * 0.03)
    ink(c, WOOD[0])
    c.fill_preserve()
    stroke(c, WOOD[1], width * 0.014)
    for share in (0.36, 0.68):
        line(c, (-width / 2, -body * share), (width / 2, -body * share))
    stroke(c, WOOD[1], width * 0.008)
    top = 0 if opened else lid * 0.62
    for place in (-0.38, 0.38):
        board.panel(c, (place - 0.035) * width, -body - top, width * 0.07, body + top, theme.accent[1], width * 0.012)
    board.panel(c, -width / 2, -body - width * 0.022, width, width * 0.044, theme.accent[1], width * 0.012)
    c.restore()


def lock(c, x: float, y: float, size: float, theme: Theme, colour: Piece, closed: float = 1, full: bool = True,
         striped: bool = False, broken: bool = False, absent: bool = False, badly: bool = False) -> None:
    """A padlock with (x, y) in the middle of its body: striped when what fills it is only an estimate.

    `badly` closed is worse than open: at first sight it looks right.
    """
    w, h = size * 0.92, size * 0.74
    c.save()
    c.translate(x, y)
    if broken:
        c.rotate(0.16)
    metal = STEEL[0] if theme.dark else mix(STEEL[1], rgb(theme.text), 0.12)
    c.save()
    c.translate(size * 0.27, -h / 2 - size * (0.06 if badly else 0.13 * (1 - closed)))
    c.rotate(0.30 if badly else (1 - closed) * 0.62)
    c.translate(-size * 0.27, 0)
    c.new_path()
    c.move_to(-size * 0.27, size * 0.06)
    c.arc(0, -size * 0.15, size * 0.27, math.pi, 0)
    c.line_to(size * 0.27, size * 0.12)
    stroke(c, rgb(theme.stop[0]) if broken or badly else mix(metal, rgb(theme.hollow), 0.55 if absent else 0.05), size * 0.125)
    c.restore()
    hollow = absent or not full
    board.panel(c, -w / 2, -h / 2 + size * 0.07, w, h, mix(colour[1], rgb(theme.hollow), 0.55) if hollow else colour[1], size * 0.15)
    board.panel(c, -w / 2, -h / 2, w, h, mix(rgb(theme.edge), rgb(theme.hollow), 0.45), size * 0.15)
    if hollow:  # only an outline, so that one can see what is missing
        board.rounded(c, -w / 2 + 0.6, -h / 2 + 0.6, w - 1.2, h - 1.2, size * 0.15)
        stroke(c, metal, max(1.1, size * 0.045), 0.45 if absent else 0.9)
    else:
        top = h * 0.58 if badly else 0
        c.save()
        c.rectangle(-w / 2, -h / 2 + top, w, h)
        c.clip()
        if striped:
            board.stripes(c, -w / 2, -h / 2, w, h, size * 0.15, colour[0], step=size * 0.17)
        else:
            board.panel(c, -w / 2, -h / 2, w, h, colour[0], size * 0.15)
        c.restore()
    disc(c, 0, -h * 0.06, size * 0.085, theme.ink, 0.35 if absent else 0.9)
    c.new_path()
    line(c, (-size * 0.035, -h * 0.02), (size * 0.035, -h * 0.02), (size * 0.06, h * 0.24), (-size * 0.06, h * 0.24))
    board.fill(c, theme.ink, 0.35 if absent else 0.9)
    c.restore()


# --- at sea -----------------------------------------------------------------------

def boat(c, x: float, y: float, size: float, theme: Theme, roll: float = 0) -> None:
    c.save()
    c.translate(x, y)
    c.rotate(roll)
    c.scale(size, size)
    c.new_path()
    c.move_to(-0.95, 0.10)
    c.curve_to(-0.55, 0.72, 0.55, 0.72, 1.05, 0.05)
    c.close_path()
    ink(c, WOOD[0])
    c.fill_preserve()
    stroke(c, WOOD[1], 0.10)
    line(c, (0, 0.08), (0, -1.62))
    stroke(c, WOOD[1], 0.09)
    polygon(c, theme.ivory[0], (0.10, -1.55), (0.95, -0.12), (0.10, -0.12))
    polygon(c, theme.accent[0], (-0.10, -1.25), (-0.72, -0.12), (-0.10, -0.12))
    c.restore()


def lighthouse(c, x: float, y: float, size: float, theme: Theme, light: float) -> None:
    """The computer: it lights up when it draws."""
    dark = rgb(theme.machine[1])
    for side in (-1, 1) if light > 0 else ():
        c.new_path()
        line(c, (x, y - size * 0.86), (x + side * size * 1.7, y - size * 1.25), (x + side * size * 1.7, y - size * 0.45))
        board.fill(c, theme.accent[0], 0.28 * light)
    half = lambda height: size * (0.24 - 0.10 * height / 0.72)
    stripe = lambda low, high: [(x - half(low), y - size * low), (x - half(high), y - size * high),
                                (x + half(high), y - size * high), (x + half(low), y - size * low)]
    polygon(c, theme.ivory[0], *stripe(0, 0.72))
    for low, high in ((0.16, 0.34), (0.50, 0.66)):
        polygon(c, dark, *stripe(low, high))
    board.panel(c, x - size * 0.12, y - size * 0.98, size * 0.24, size * 0.26, theme.accent[0], size * 0.04)
    polygon(c, dark, (x - size * 0.19, y - size * 0.98), (x, y - size * 1.18), (x + size * 0.19, y - size * 0.98))


def microchip(c, x: float, y: float, size: float, theme: Theme, light: float, there: bool = True) -> None:
    """The hardware generator; only an outline when this computer has none to read."""
    shore, half = coast(theme), size * 0.48
    if light > 0:
        disc(c, x, y, size * 1.05, theme.accent[0], 0.30 * light)
    for k in (-0.30, 0, 0.30):
        line(c, (x + k * size, y - size * 0.66), (x + k * size, y + size * 0.66))
        line(c, (x - size * 0.66, y + k * size), (x + size * 0.66, y + k * size))
    stroke(c, mix(STEEL[0], shore, 0.2) if there else shore, size * 0.10, 1 if there else 0.5)
    board.panel(c, x - half, y - half, 2 * half, 2 * half, theme.machine[1] if there else theme.hollow, size * 0.12)
    if there:
        board.panel(c, x - size * 0.26, y - size * 0.26, size * 0.52, size * 0.52, mix(rgb(theme.machine[0]), rgb(theme.accent[0]), 0.9 * light), size * 0.08)
    else:
        board.rounded(c, x - half, y - half, 2 * half, 2 * half, size * 0.12)
        stroke(c, shore, 1.2, 0.5)


def compass(c, x: float, y: float, radius: float, theme: Theme) -> None:
    shore = coast(theme)
    for r in (radius * 0.62, radius * 0.68):
        circle(c, x, y, r)
        stroke(c, shore, 1, 0.5)
    c.save()
    c.translate(x, y)
    for k in range(8):
        length = radius * (0.58 if k % 2 else 1)
        for side, alpha in ((1, 0.95), (-1, 0.35)):
            c.new_path()
            line(c, (0, -length), (side * radius * 0.13, -radius * 0.16), (0, 0))
            board.fill(c, shore if k else theme.accent[0], alpha)
        c.rotate(math.pi / 4)
    c.restore()
    board.write(c, "N", x, y - radius - 9, 11, theme.muted, theme.title_font, theme.title_bold)


# --- under the ground ----------------------------------------------------------------

def explorer(c, x: float, y: float, theme: Theme, walking: float = 0, ladder: bool = False, loaded: bool = False, left: bool = False) -> None:
    """Hat, backpack and lantern. `loaded` with the chest on his back; `walking` is the time, for his steps."""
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
    circle(c, x + 12, y - 15, 44)
    c.fill()
    swing, raised = 4.5 * math.sin(walking * 11), 6 if ladder else 0
    c.set_line_cap(1)
    for side in (-1, 1):
        lift = abs(swing) if ladder and side * swing > 0 else 0
        line(c, (x, y - 13), (x + side * (2.5 if ladder else swing), y - 1.5 - lift))
        stroke(c, "#4a3a2b", 4)
    if loaded:
        chest(c, x - 11, y - 12, 17, theme)
    else:
        board.panel(c, x - 10, y - 25, 7, 12, "#7b5334", 2.5)
    board.panel(c, x - 5, y - 27, 10, 15, theme.stop[0], 3.5)
    line(c, (x + 2, y - 23), (x + 11, y - 18 - raised))
    stroke(c, theme.stop[1], 3)
    disc(c, x + 0.5, y - 31, 4.6, "#e9c49c")
    line(c, (x - 7.5, y - 33.5), (x + 8.5, y - 33.5))
    stroke(c, WOOD[1], 2.6)
    board.panel(c, x - 4, y - 39.5, 9, 6.5, WOOD[1], 2.5)
    c.set_line_cap(0)
    board.panel(c, x + 9.5, y - 18 - raised, 5, 7, LANTERN, 1.5)


def painting(c, x: float, y: float) -> None:
    """The image that hides the passage, hanging on the wall."""
    board.panel(c, x - 27, y - 39, 54, 34, WOOD[0], 2)
    c.save()
    c.rectangle(x - 23, y - 35, 46, 26)
    c.clip()
    board.panel(c, x - 23, y - 35, 46, 26, "#a9c6d8", 0)
    for peak, high, colour in ((-10, 15, "#6f8f76"), (9, 20, "#567a63")):
        polygon(c, colour, (x + peak - 20, y - 8), (x + peak, y - 9 - high), (x + peak + 20, y - 8))
    disc(c, x - 14, y - 28, 3.6, "#f2d06b")
    c.restore()


def parchment(c, x: float, y: float, w: float, h: float, tear: float = 7) -> None:
    """A sheet with worn edges."""
    edge = []
    corners = ((x, y), (x + w, y), (x + w, y + h), (x, y + h))
    for side, (start, end) in enumerate(zip(corners, (*corners[1:], corners[0]))):
        count = max(3, int(math.dist(start, end) / (tear * 4)))
        for k in range(count):
            px, py = mix(start, end, k / count)
            push = tear * (0.5 * math.sin(k * 2.7 + side * 1.9) + 0.35 * math.sin(k * 5.3 + side))
            edge.append((px, py + push) if side % 2 == 0 else (px + push, py))
    c.new_path()
    line(c, *((px + tear * 0.24, py + tear * 0.6) for px, py in edge))
    c.close_path()
    board.fill(c, (0.12, 0.08, 0.04), 0.22)
    c.new_path()
    line(c, *edge)
    c.close_path()
    ink(c, PAPER)
    c.fill_preserve()
    stroke(c, PAPER_EDGE, max(1, tear * 0.22))


# --- at the crossroads ------------------------------------------------------------------

def cactus(c, x: float, y: float, size: float, theme: Theme) -> None:
    colour = mix(rgb(theme.good), BLACK, 0.45 if theme.dark else 0.25)
    c.set_line_cap(1)
    c.set_line_join(1)
    line(c, (x, y), (x, y - size * 1.7))
    stroke(c, colour, size * 0.26)
    for side, low, high in ((-0.45, 0.75, 1.25), (0.45, 0.95, 1.5)):
        line(c, (x, y - size * low), (x + side * size, y - size * low), (x + side * size, y - size * high))
        stroke(c, colour, size * 0.18)
    c.set_line_cap(0)
    c.set_line_join(0)


def cowboy(c, x: float, y: float, height: float, theme: Theme) -> None:
    """From behind, hands on his hips, looking at the signs. The same man then goes under the ground."""
    shirt, jeans = rgb(theme.stop[0]), rgb("#3f5470")
    c.save()
    c.translate(x, y)
    c.scale(height / 100, height / 100)
    for side in (-1, 1):  # boots and jeans, legs a little apart
        polygon(c, LEATHER, (side * 5.5, -15), (side * 13, -15), (side * 13.5, -4), (side * 17, -1.5), (side * 17, 0), (side * 6.5, 0), (side * 6.5, -5))
        polygon(c, WOOD[1], (side * 5, -17), (side * 13.4, -17), (side * 13.2, -13.5), (side * 5.4, -13.5))
        polygon(c, mix(jeans, BLACK, 0.10 if side > 0 else 0),
                (0, -49), (side * 11.5, -49), (side * 13.6, -30), (side * 12.6, -16), (side * 5.8, -16), (side * 4.4, -30), (0, -39))
    c.set_line_cap(1)
    c.set_line_join(1)
    for side in (-1, 1):  # from the shoulder to the elbow, and the hand on the hip
        line(c, (side * 14, -73), (side * 25, -61), (side * 14.5, -51.5))
        stroke(c, mix(shirt, BLACK, 0.12), 7.2)
        disc(c, side * 13.5, -50.5, 3.1, SKIN)
    c.set_line_cap(0)
    c.set_line_join(0)
    polygon(c, shirt, (-11, -48), (-17.5, -74), (-15.5, -78, -9, -80, -5, -81), (5, -81), (9, -80, 15.5, -78, 17.5, -74), (11, -48))
    polygon(c, WOOD[1], (-11.6, -50), (-13.6, -72), (-6.5, -79.5), (6.5, -79.5), (13.6, -72), (11.6, -50))
    line(c, (0, -74), (0, -51))
    stroke(c, LEATHER, 0.8, 0.55)
    polygon(c, LEATHER, (-11.8, -50.5), (11.8, -50.5), (11.8, -46.8), (-11.8, -46.8))
    for radius in (6.6, 4.9):  # the lasso on his belt
        circle(c, 10.5, -40, radius)
        stroke(c, mix(WOOD[0], (1, 0.95, 0.8), 0.45), 1.3)
    board.panel(c, -3.6, -86, 7.2, 8, SKIN, 2)
    polygon(c, theme.accent[0], (-7, -81.5), (0, -83.5), (7, -81.5), (0, -70.5))
    polygon(c, "#3a2a1c", (-6, -90), (6, -90), (5.2, -83.5), (-5.2, -83.5))
    crown, brim = mix(WOOD[1], WOOD[0], 0.45), mix(WOOD[1], WOOD[0], 0.12)
    polygon(c, crown, (-10.6, -88), (-11, -97, -9, -103, -5.4, -102.6), (-3, -102.4, -1.5, -100, 0, -100),
            (1.5, -100, 3, -102.4, 5.4, -102.6), (9, -103, 11, -97, 10.6, -88))
    polygon(c, LEATHER, (-10.8, -91.6), (10.8, -91.6), (10.7, -88), (-10.7, -88))
    polygon(c, brim, (-23, -93), (-15, -90, -8, -89.4, 0, -89.4), (8, -89.4, 15, -90, 23, -93),
            (17, -85.6, 8, -84.6, 0, -84.6), (-8, -84.6, -17, -85.6, -23, -93))
    c.restore()
