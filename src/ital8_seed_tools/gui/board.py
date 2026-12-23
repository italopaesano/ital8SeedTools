"""Drawing primitives of the board game: tiles, dice and the two lanes of the key, with cairo."""

import math

from ..messages import text
from .themes import Colour, Piece, Theme, piece, rgb

PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
        5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}


def rounded(c, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2, h / 2)
    c.new_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def fill(c, colour: Colour | str, alpha: float = 1) -> None:
    c.set_source_rgba(*(rgb(colour) if isinstance(colour, str) else colour), alpha)
    c.fill()


def panel(c, x: float, y: float, w: float, h: float, colour: str, radius: float = 20) -> None:
    rounded(c, x, y, w, h, radius)
    fill(c, colour)


def write(c, value: str, x: float, y: float, size: float, colour: Colour | str, font: str = "Rubik", bold: bool = False,
          align: float = 0.5, alpha: float = 1) -> float:
    """Centred vertically on y; `align` 0 is left, 1 is right. Returns the width."""
    c.select_font_face(font, 0, 1 if bold else 0)
    c.set_font_size(size)
    height = c.text_extents("H").height
    # The heavy face is drawn with tight spaces: a little more air between the words.
    words, space = value.split(" "), c.text_extents(" ").x_advance + (size * 0.09 if "Black" in font else 0)
    widths = [c.text_extents(word).x_advance for word in words]
    total = sum(widths) + space * (len(words) - 1)
    x -= total * align
    c.set_source_rgba(*(rgb(colour) if isinstance(colour, str) else colour), alpha)
    for word, width in zip(words, widths):
        c.move_to(x, y + height / 2)
        c.show_text(word)
        x += width + space
    return total


def paragraph(c, value: str, x: float, y: float, width: float, size: float, colour: str, bold: bool = False) -> float:
    """Wrapped text from the left; returns the y below it."""
    c.select_font_face("Rubik", 0, 1 if bold else 0)
    c.set_font_size(size)
    lines, line = [], ""
    for word in value.split():
        longer = f"{line} {word}".strip()
        if line and c.text_extents(longer).x_advance > width:
            lines.append(line)
            longer = word
        line = longer
    for line in [*lines, line]:
        write(c, line, x, y, size, colour, bold=bold, align=0)
        y += size * 1.45
    return y


def tile(c, x: float, y: float, w: float, h: float, kind: Piece, theme: Theme, depth: float = 7, radius: float = 10,
         pressed: float = 0, alpha: float = 1, shadow: bool = True) -> float:
    """A thick piece. `pressed` goes from 0 to 1. Returns how far the face moved down."""
    depth *= theme.depth
    down = depth * 0.8 * pressed
    if shadow:
        for spread, strength in ((7, 0.10), (3, 0.14)):
            rounded(c, x - spread / 2, y + depth + spread, w + spread, h, radius + 2)
            fill(c, (0.03, 0.02, 0.05), strength * alpha)
    rounded(c, x, y + depth, w, h, radius)
    fill(c, kind[1], alpha)
    rounded(c, x, y + down, w, h, radius)
    fill(c, kind[0], alpha)
    if theme.gloss:
        rounded(c, x + 2, y + down + 1.5, w - 4, h * 0.45, radius * 0.85)
        fill(c, (1, 1, 1), theme.gloss * alpha)
    return down


def die(c, x: float, y: float, size: float, value: int, kind: Piece, dots: str, theme: Theme, angle: float = 0, pressed: float = 0) -> None:
    """Centred on (x, y)."""
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    down = tile(c, -size / 2, -size / 2, size, size, kind, theme, depth=size * 0.11, radius=size * 0.2, pressed=pressed)
    for px, py in PIPS[value]:
        c.new_path()
        c.arc(px * size * 0.25, py * size * 0.25 + down, size * 0.088, 0, 2 * math.pi)
        fill(c, dots)
    c.restore()


def stripes(c, x: float, y: float, w: float, h: float, radius: float, colour: str, step: float = 9) -> None:
    c.save()
    rounded(c, x, y, w, h, radius)
    c.clip()
    c.set_source_rgba(*rgb(colour), 0.28)
    c.paint()
    c.set_source_rgb(*rgb(colour))
    c.set_line_width(step * 0.36)
    offset = -h
    while offset < w:
        c.move_to(x + offset, y + h)
        c.line_to(x + offset + h, y)
        c.stroke()
        offset += step
    c.restore()


def wood(c, width: float, height: float, theme: Theme) -> None:
    """Faint grain, for the themes made of wood."""
    if not theme.grain:
        return
    c.set_line_width(1.2)
    for i in range(26):
        c.set_source_rgba(*rgb(theme.edge), 0.10 + 0.05 * (i % 3))
        y = i * height / 25
        c.move_to(0, y)
        c.curve_to(width * 0.3, y + 9 * math.sin(i * 1.7), width * 0.6, y - 11 * math.cos(i * 2.3), width, y + 6 * math.sin(i))
        c.stroke()


SQUARES = 24  # one for each word
SQUARE_BITS = 256 / SQUARES


def lanes(c, x: float, y: float, width: float, estimated: float, counted: float, theme: Theme) -> None:
    """The computer's lane starts full; the user's lane is the insurance.

    In the user's lane stripes are estimated bits, full squares are bits counted from
    real dice. The two are never added: an estimate encourages, it does not guarantee
    (R-STIMA-1).
    """
    left, gap = 118, 5
    side = (width - left - gap * (SQUARES - 1)) / SQUARES
    square = lambda i: x + left + i * (side + gap)
    for words in (12, 24):
        end = square(words - 1)
        write(c, text(f"gui.lanes.{words}"), end + side, y - 14, 12.5, theme.good, bold=True, align=1)
        rounded(c, end - 2.5, y - 2.5, side + 5, side * 2 + 17, 9)
        c.set_source_rgb(*rgb(theme.good))
        c.set_line_width(1.8)
        c.stroke()
    second = y + side + 10
    write(c, text("gui.lanes.computer"), x, y + side / 2, 14.5, theme.text, bold=True, align=0)
    write(c, text("gui.lanes.user"), x, second + side / 2, 14.5, theme.text, bold=True, align=0)
    for i in range(SQUARES):
        tile(c, square(i), y, side, side - 2, piece(*theme.machine), theme, depth=3, radius=6, shadow=False)
        reached = (i + 1) * SQUARE_BITS - 0.01
        if counted >= reached:
            tile(c, square(i), second, side, side - 2, piece(*theme.accent), theme, depth=3, radius=6, shadow=False)
        elif estimated >= reached:
            stripes(c, square(i), second, side, side, 6, theme.accent[0])
        else:
            panel(c, square(i), second, side, side, theme.hollow, 6)
    below = second + side + 23
    stripes(c, x + left, below - 7, 14, 14, 3, theme.accent[0])
    after = x + left + 22
    after += write(c, text("gui.lanes.estimated", bits=round(estimated)), after, below, 13, theme.muted, align=0) + 26
    panel(c, after, below - 7, 14, 14, theme.accent[0], 3)
    write(c, text("gui.lanes.counted", bits=int(counted)), after + 22, below, 13, theme.muted, align=0)
