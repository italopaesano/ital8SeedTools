"""The look of a board game: tiles, dice and the two lanes of the key, drawn with cairo.

Shapes and rules are the same in every theme; only colours, materials and type change.
"""

import math
from dataclasses import dataclass, replace

Colour = tuple[float, float, float]
Piece = tuple[Colour, Colour]  # face, and the darker side that gives thickness


def rgb(value: str) -> Colour:
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


def piece(face: str, side: str) -> Piece:
    return rgb(face), rgb(side)


@dataclass(frozen=True)
class Theme:
    name: str
    dark: bool
    table: tuple[str, str]  # background, top and bottom
    board: str
    edge: str
    hollow: str  # trays and empty squares
    text: str
    muted: str
    ink: str  # on light pieces
    ivory: Piece
    colours: tuple[Piece, ...]  # five, as the grid requires (R-F2-1)
    light: tuple[int, ...]  # which of the five need dark text
    accent: tuple[str, str]  # what comes from the user, and the main button
    stop: tuple[str, str]
    machine: tuple[str, str]  # what comes from the computer
    good: str
    title_font: str
    title_bold: bool
    gloss: float  # light on the pieces
    tilt: float  # how untidy the pieces fall, in radians
    depth: float
    grain: bool = False  # wood


TABLE = Theme(
    "Tavolo", True, ("#1d2538", "#10141f"), "#273149", "#354262", "#1a2132", "#f5f0e6", "#aeb7cc", "#1c2333",
    piece("#f3ead7", "#c9bb9b"),
    (piece("#c8614f", "#94402f"), piece("#dba745", "#a27424"), piece("#5f9e7c", "#3d7254"),
     piece("#5a89b8", "#385f88"), piece("#8f78aa", "#665180")), (1,),
    ("#e2ad48", "#a67a26"), ("#c8614f", "#94402f"), ("#8fa3c4", "#5f7397"), "#7cc29b", "Rubik Black", False, 0.10, 0.12, 0.8,
)
TABLE_LIGHT = replace(
    TABLE, name="Tavolo chiaro", dark=False, table=("#eef1f6", "#d9e0ea"), board="#ffffff", edge="#c6cfde", hollow="#e8ecf3",
    text="#1f2738", muted="#5d6880", ivory=piece("#fffaf0", "#d6c9ad"), machine=("#7189b0", "#4e648a"), good="#2f7d57",
)
CHESS = Theme(
    "Scacchi", True, ("#2b1d14", "#150e09"), "#3b291c", "#5e4430", "#23180f", "#f6ecd9", "#c6ae8d", "#2a1c12",
    piece("#f1e4cb", "#bfa980"),
    (piece("#e6d3ae", "#b39c70"), piece("#c0925a", "#8b6336"), piece("#7b5334", "#53351e"),
     piece("#4f7058", "#334c3b"), piece("#8a4640", "#5f2b27")), (0, 1),
    ("#cda650", "#8f6d29"), ("#8a4640", "#5f2b27"), ("#a99b87", "#776a58"), "#9dbf8f", "Libre Baskerville", True, 0.05, 0.03, 0.65, True,
)
CHESS_LIGHT = replace(
    CHESS, name="Scacchi chiaro", dark=False, table=("#efe4d1", "#d8c4a1"), board="#fbf5e9", edge="#c9b088", hollow="#ebdfc8",
    text="#33241a", muted="#79624a", ivory=piece("#fffaf0", "#cbb68b"), accent=("#b88f3c", "#836325"),
    machine=("#8d7f6b", "#645845"), good="#4f7440",
)
THEMES = (TABLE, TABLE_LIGHT, CHESS, CHESS_LIGHT)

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


SQUARES = 24
SQUARE_BITS = 256 / SQUARES


def lanes(c, x: float, y: float, width: float, estimated: float, counted: float, theme: Theme) -> None:
    """One square for each word. The computer starts full; the user's lane is the insurance.

    In the user's lane stripes are estimated bits, full squares are bits counted from
    real dice. The two are never added: an estimate encourages, it does not guarantee.
    """
    left, gap = 118, 5
    side = (width - left - gap * (SQUARES - 1)) / SQUARES
    square = lambda i: x + left + i * (side + gap)
    for i, name in ((11, "12 parole"), (23, "24 parole")):
        write(c, name, square(i) + side, y - 14, 12.5, theme.good, bold=True, align=1)
        rounded(c, square(i) - 2.5, y - 2.5, side + 5, side * 2 + 17, 9)
        c.set_source_rgb(*rgb(theme.good))
        c.set_line_width(1.8)
        c.stroke()
    second = y + side + 10
    write(c, "Il computer", x, y + side / 2, 14.5, theme.text, bold=True, align=0)
    write(c, "Tu", x, second + side / 2, 14.5, theme.text, bold=True, align=0)
    machine, user = piece(*theme.machine), piece(*theme.accent)
    for i in range(SQUARES):
        tile(c, square(i), y, side, side - 2, machine, theme, depth=3, radius=6, shadow=False)
        reached = (i + 1) * SQUARE_BITS - 0.01
        if counted >= reached:
            tile(c, square(i), second, side, side - 2, user, theme, depth=3, radius=6, shadow=False)
        elif estimated >= reached:
            stripes(c, square(i), second, side, side, 6, theme.accent[0])
        else:
            panel(c, square(i), second, side, side, theme.hollow, 6)


def css(theme: Theme) -> str:
    shade = "255,255,255" if theme.dark else "0,0,0"
    button = lambda face, side, text: f"background: {face}; color: {text}; box-shadow: 0 4px 0 {side};"
    return f"""
window {{ font-family: Rubik; font-size: 15px; background: linear-gradient({theme.table[0]}, {theme.table[1]}); color: {theme.text}; }}
headerbar {{ background: transparent; box-shadow: none; border: none; min-height: 56px; padding: 0 14px; color: inherit; }}
headerbar .title {{ font-weight: 700; }}
.step {{ border-radius: 999px; padding: 5px 14px 5px 7px; font-weight: 500; opacity: 0.55; }}
.step .number {{ border-radius: 999px; min-width: 24px; min-height: 24px; font-weight: 700; background: rgba({shade},0.14); }}
.step.now {{ opacity: 1; background: rgba({shade},0.08); }}
.step.now .number {{ background: {theme.accent[0]}; color: {theme.ink}; }}
.step.done {{ opacity: 0.9; }}
.step.done .number {{ background: {theme.good}; color: {theme.table[1] if theme.dark else '#ffffff'}; }}
windowcontrols button {{ color: {theme.text}; }}
windowcontrols button image {{ background: rgba({shade},0.12); border-radius: 999px; }}
windowcontrols button.close image {{ background: {theme.stop[0]}; color: #ffffff; }}
button.piece {{ border: none; background-image: none; border-radius: 11px; font-weight: 600; font-size: 15.5px; padding: 10px 22px; margin-bottom: 4px; }}
button.piece.main {{ {button(*theme.accent, theme.ink)} }}
button.piece.stop {{ {button(*theme.stop, '#ffffff')} }}
button.piece.quiet {{ {button(f'rgba({shade},0.09)', f'rgba({shade},0.09)', 'inherit')} }}
button.piece:hover {{ filter: brightness(1.08); }}
button.piece:active {{ margin-top: 3px; margin-bottom: 1px; box-shadow: none; }}
button.piece:disabled {{ {button(f'rgba({shade},0.06)', f'rgba({shade},0.05)', f'rgba({shade},0.35)')} }}
button.piece .small {{ font-size: 11.5px; font-weight: 400; opacity: 0.8; }}
button.round {{ border: none; box-shadow: none; background: rgba({shade},0.09); color: inherit; border-radius: 999px; padding: 6px 14px; font-weight: 500; }}
menubutton > button {{ border: none; box-shadow: none; background: rgba({shade},0.09); color: inherit; border-radius: 999px; padding: 4px 14px; font-weight: 500; }}
menubutton.piece > button {{ border-radius: 11px; font-weight: 600; font-size: 15.5px; padding: 10px 20px; margin-bottom: 4px; box-shadow: 0 4px 0 rgba({shade},0.09); }}
popover > contents {{ background: {theme.board}; color: {theme.text}; border-radius: 14px; border: 1px solid {theme.edge}; padding: 8px; }}
popover {{ font-family: Rubik; font-size: 15px; }}
.question {{ font-size: 17px; font-weight: 700; }}
popover button {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 9px; padding: 8px 14px; font-weight: 500; }}
popover button:hover {{ background: rgba({shade},0.09); }}
.switch {{ background: rgba({shade},0.08); border-radius: 13px; padding: 4px; }}
.switch button {{ border: none; box-shadow: none; background: transparent; color: inherit; border-radius: 10px; padding: 6px 16px; font-weight: 600; }}
.switch button:checked {{ background: rgba({shade},0.17); }}
"""
