"""Drawing primitives shared by games and maps: panels, texts, tiles, dice and marks, with cairo."""

import math

from .themes import Colour, Piece, Theme, rgb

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


def mix(first: Colour, second: Colour, share: float) -> Colour:
    """From the first colour, or point, to the second."""
    return tuple(a + (b - a) * share for a, b in zip(first, second))


def ink(c, colour: Colour | str, alpha: float = 1) -> None:
    c.set_source_rgba(*(rgb(colour) if isinstance(colour, str) else colour), alpha)


def fill(c, colour: Colour | str, alpha: float = 1) -> None:
    ink(c, colour, alpha)
    c.fill()


def stroke(c, colour: Colour | str, width: float, alpha: float = 1, dash: tuple[float, ...] = ()) -> None:
    ink(c, colour, alpha)
    c.set_line_width(width)
    c.set_dash(dash)
    c.stroke()
    c.set_dash([])


def panel(c, x: float, y: float, w: float, h: float, colour: Colour | str, radius: float = 20) -> None:
    rounded(c, x, y, w, h, radius)
    fill(c, colour)


def circle(c, x: float, y: float, radius: float, flat: float = 1) -> None:
    """The path of a circle, or of an ellipse when `flat` is not 1."""
    c.save()
    c.translate(x, y)
    c.scale(1, flat)
    c.new_path()
    c.arc(0, 0, radius, 0, 2 * math.pi)
    c.restore()


def disc(c, x: float, y: float, radius: float, colour: Colour | str, alpha: float = 1, flat: float = 1) -> None:
    circle(c, x, y, radius, flat)
    fill(c, colour, alpha)


def line(c, *points: tuple[float, float]) -> None:
    """Adds an open line to the path."""
    c.move_to(*points[0])
    for point in points[1:]:
        c.line_to(*point)


def polygon(c, colour: Colour | str, *points: tuple[float, ...]) -> None:
    """A filled shape; a point of six numbers is reached by a curve."""
    c.new_path()
    for point in points:
        (c.curve_to if len(point) == 6 else c.line_to)(*point)
    c.close_path()
    fill(c, colour)


def mark(c, kind: str, x: float, y: float, size: float, colour: Colour | str) -> None:
    """What is written inside a stamp. The type of the themes has no star, tick or cross: they are drawn."""
    c.set_line_cap(1)
    c.set_line_join(1)
    if kind == "★":
        points = [(size * (0.27 if k % 2 else 0.62), k * math.pi / 5) for k in range(10)]
        polygon(c, colour, *((x + r * math.sin(turn), y - r * math.cos(turn)) for r, turn in points))
    elif kind == "✕":
        reach = 0.32 * size
        line(c, (x - reach, y - reach), (x + reach, y + reach))
        line(c, (x - reach, y + reach), (x + reach, y - reach))
        stroke(c, colour, size * 0.2)
    elif kind in ("✓", "–"):
        points = ((-0.36, 0.02), (-0.10, 0.28), (0.38, -0.26)) if kind == "✓" else ((-0.3, 0), (0.3, 0))
        line(c, *((x + px * size, y + py * size) for px, py in points))
        stroke(c, colour, size * 0.17)
    else:
        write(c, kind, x, y, size, colour, bold=True)
    c.set_line_cap(0)
    c.set_line_join(0)


def width(c, value: str, size: float, font: str = "Rubik", bold: bool = False) -> float:
    c.select_font_face(font, 0, 1 if bold else 0)
    c.set_font_size(size)
    return c.text_extents(value).x_advance


def write(c, value: str, x: float, y: float, size: float, colour: Colour | str, font: str = "Rubik", bold: bool = False,
          align: float = 0.5, alpha: float = 1, room: float = 0) -> float:
    """Centred vertically on y; `align` 0 is left, 1 is right. Returns the width.

    Where there is only so much `room`, a longer text has smaller letters: some languages need more words than others.
    """
    if room:
        size *= min(1, room / width(c, value, size, font, bold))
    c.select_font_face(font, 0, 1 if bold else 0)
    c.set_font_size(size)
    height = c.text_extents("H").height
    # The heavy face is drawn with tight spaces: a little more air between the words.
    words, space = value.split(" "), c.text_extents(" ").x_advance + (size * 0.09 if "Black" in font else 0)
    widths = [c.text_extents(word).x_advance for word in words]
    total = sum(widths) + space * (len(words) - 1)
    x -= total * align
    ink(c, colour, alpha)
    for word, wide in zip(words, widths):
        c.move_to(x, y + height / 2)
        c.show_text(word)
        x += wide + space
    return total


def paragraph(c, value: str, x: float, y: float, width: float, size: float, colour: Colour | str, bold: bool = False, lead: str = "") -> float:
    """Wrapped text from the left, after a `lead` in bold if there is one; returns the y below it."""
    start = write(c, lead + " ", x, y, size, colour, bold=True, align=0) if lead else 0
    c.select_font_face("Rubik", 0, 1 if bold else 0)
    c.set_font_size(size)
    lines, line, room = [], "", width - start
    for word in value.split(" "):  # not at any space: in French one keeps « : » next to the word before it
        longer = f"{line} {word}".strip()
        if line and c.text_extents(longer).x_advance > room:
            lines.append(line)
            longer, room = word, width
        line = longer
    for number, found in enumerate([*lines, line]):
        write(c, found, x if number else x + start, y, size, colour, bold=bold, align=0)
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
        disc(c, px * size * 0.25, py * size * 0.25 + down, size * 0.088, dots)
    c.restore()


def stripes(c, x: float, y: float, w: float, h: float, radius: float, colour: Colour | str, step: float = 9) -> None:
    c.save()
    rounded(c, x, y, w, h, radius)
    c.clip()
    ink(c, colour, 0.28)
    c.paint()
    ink(c, colour)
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
