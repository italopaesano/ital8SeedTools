"""The look of a board game: tiles, dice, pawns and the track, drawn with cairo."""

import math
from dataclasses import dataclass

Colour = tuple[float, float, float]


def rgb(value: str) -> Colour:
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


@dataclass(frozen=True)
class Palette:
    table: tuple[Colour, Colour]  # gradient, top and bottom
    board: Colour
    edge: Colour
    hollow: Colour  # empty squares and trays
    text: Colour
    muted: Colour


NIGHT = Palette((rgb("#2b2766"), rgb("#171437")), rgb("#332f78"), rgb("#443f97"), rgb("#262259"), rgb("#fdf7ea"), rgb("#bdb7ea"))
DAY = Palette((rgb("#fdeecd"), rgb("#f6d9a4")), rgb("#fffaf0"), rgb("#ecd3a2"), rgb("#f3e3c3"), rgb("#2a2150"), rgb("#6d6496"))

# Face and side of the pieces: the darker side gives them thickness.
IVORY = (rgb("#fff3dc"), rgb("#d8c193"))
CORAL = (rgb("#ff6f61"), rgb("#c6473c"))
SUN = (rgb("#ffc53d"), rgb("#cb9010"))
MINT = (rgb("#2ccf9f"), rgb("#169570"))
SKY = (rgb("#3ea6ff"), rgb("#1b74c5"))
LILAC = (rgb("#b98cff"), rgb("#885bd4"))
COLOURS = (CORAL, SUN, MINT, SKY, LILAC)
INK = rgb("#2a2150")

PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
        5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}


def rounded(c, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def write(c, value: str, x: float, y: float, size: float, colour: Colour, heavy: bool = False, align: float = 0.5, alpha: float = 1) -> float:
    """Centred vertically on y; `align` 0 is left, 1 is right. Returns the width."""
    c.select_font_face("Rubik Black" if heavy else "Rubik", 0, 0 if heavy else 1)
    c.set_font_size(size)
    metrics = c.text_extents("H")
    # The heavy face is drawn with tight spaces: a little more air between the words.
    words, space = value.split(" "), c.text_extents(" ").x_advance + (size * 0.09 if heavy else 0)
    widths = [c.text_extents(word).x_advance for word in words]
    total = sum(widths) + space * (len(words) - 1)
    x -= total * align
    c.set_source_rgba(*colour, alpha)
    for word, width in zip(words, widths):
        c.move_to(x, y + metrics.height / 2)
        c.show_text(word)
        x += width + space
    return total


def tile(c, x: float, y: float, w: float, h: float, piece: tuple[Colour, Colour], depth: float = 7, radius: float = 10,
         pressed: float = 0, alpha: float = 1, shadow: bool = True) -> float:
    """A thick piece. `pressed` goes from 0 to 1. Returns how far the face moved down."""
    face, side = piece
    down = depth * 0.8 * pressed
    if shadow:
        for spread, strength in ((7, 0.10), (3, 0.16)):
            c.set_source_rgba(0.03, 0.02, 0.12, strength * alpha)
            rounded(c, x - spread / 2, y + depth + spread, w + spread, h, radius + 2)
            c.fill()
    c.set_source_rgba(*side, alpha)
    rounded(c, x, y + depth, w, h, radius)
    c.fill()
    c.set_source_rgba(*face, alpha)
    rounded(c, x, y + down, w, h, radius)
    c.fill()
    c.save()
    rounded(c, x, y + down, w, h, radius)
    c.clip()
    c.set_source_rgba(1, 1, 1, 0.28 * alpha)  # light from above
    rounded(c, x + 3, y + down + 2, w - 6, h * 0.42, radius * 0.8)
    c.fill()
    c.restore()
    return down


def die(c, x: float, y: float, size: float, value: int, piece: tuple[Colour, Colour] = IVORY, angle: float = 0,
        dots: Colour = INK, pressed: float = 0) -> None:
    """Centred on (x, y)."""
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    down = tile(c, -size / 2, -size / 2, size, size, piece, depth=size * 0.1, radius=size * 0.24, pressed=pressed)
    c.set_source_rgb(*dots)
    for px, py in PIPS[value]:
        c.arc(px * size * 0.25, py * size * 0.25 + down, size * 0.092, 0, 2 * math.pi)
        c.fill()
    c.restore()


def pawn(c, x: float, y: float, size: float, piece: tuple[Colour, Colour]) -> None:
    """Standing on the point (x, y)."""
    face, side = piece
    for dy, colour in ((size * 0.09, side), (0, face)):
        c.set_source_rgb(*colour)
        c.move_to(x - size * 0.36, y + dy)
        c.curve_to(x - size * 0.34, y - size * 0.35 + dy, x - size * 0.13, y - size * 0.35 + dy, x - size * 0.13, y - size * 0.62 + dy)
        c.line_to(x + size * 0.13, y - size * 0.62 + dy)
        c.curve_to(x + size * 0.13, y - size * 0.35 + dy, x + size * 0.34, y - size * 0.35 + dy, x + size * 0.36, y + dy)
        c.close_path()
        c.fill()
        c.arc(x, y - size * 0.78 + dy, size * 0.24, 0, 2 * math.pi)
        c.fill()
    c.set_source_rgba(1, 1, 1, 0.4)
    c.arc(x - size * 0.08, y - size * 0.85, size * 0.07, 0, 2 * math.pi)
    c.fill()


def _stripes(c, x: float, y: float, w: float, h: float, radius: float, colour: Colour) -> None:
    c.save()
    rounded(c, x, y, w, h, radius)
    c.clip()
    c.set_source_rgba(*colour, 0.32)
    c.paint()
    c.set_source_rgb(*colour)
    c.set_line_width(4)
    for offset in range(-int(h), int(w) + 1, 10):
        c.move_to(x + offset, y + h)
        c.line_to(x + offset + h, y)
        c.stroke()
    c.restore()


SQUARES = 24
SQUARE_BITS = 256 / SQUARES


def track(c, x: float, y: float, width: float, estimated: float, counted: float, look: Palette) -> None:
    """24 squares, one for each word. Striped: estimated bits. Full: bits counted from real dice.

    The two are never added together: an estimate encourages, it does not guarantee.
    """
    gap = 5
    side = (width - gap * (SQUARES - 1)) / SQUARES
    place = lambda i: (x + i * (side + gap), y + 7 * math.sin(i * 0.62))
    for i in range(SQUARES):
        px, py = place(i)
        goal = i in (11, 23)
        if counted >= (i + 1) * SQUARE_BITS - 0.01:
            tile(c, px, py, side, side, SUN, depth=5, radius=8, shadow=False)
        elif estimated >= (i + 1) * SQUARE_BITS - 0.01:
            c.set_source_rgb(*look.edge)
            rounded(c, px, py + 5, side, side, 8)
            c.fill()
            _stripes(c, px, py, side, side, 8, LILAC[0])
        else:
            c.set_source_rgb(*look.hollow)
            rounded(c, px, py + 2, side, side, 8)
            c.fill()
        if goal:
            c.set_source_rgb(*MINT[0])
            c.set_line_width(3)
            rounded(c, px - 2, py - 1, side + 4, side + 7, 10)
            c.stroke()
        write(c, str(i + 1), px + side / 2, py + side / 2 + 1, side * 0.36, INK if counted >= (i + 1) * SQUARE_BITS - 0.01 else look.muted,
              alpha=1 if goal else 0.75)
    for bits, piece in ((estimated, LILAC), (counted, CORAL)):
        position = min(int(bits / SQUARE_BITS), SQUARES)
        if position:
            px, py = place(position - 1)
            pawn(c, px + side / 2 + (4 if piece is CORAL else -4), py + side * 0.42, side * 1.25, piece)
