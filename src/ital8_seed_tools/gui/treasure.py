"""What the recipe says on paper, in three styles: a treasure map, a typed letter and a plain sheet (R-RIC-6)."""

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

import cairo

from ..base.errors import I8stError
from ..base.messages import printable, text
from ..layers import canonical_json, kdf, recipe
from ..seed.password import KINDS
from . import board
from .board import mix, stroke
from .figures import STEEL, WHITE, WOOD, chest, compass, explorer, lock, painting
from .paper import CENTRE, RIGHT, Paper, Sheet, Writer, escape, show, tall
from .themes import CHESS_LIGHT, piece, rgb

MAP, LETTER, PLAIN = STYLES = "map", "letter", "plain"
INK, RED, BLACK = "#3d2c1c", "#a5432f", "#1f1f1f"
SKIN_LIGHT, SKIN_DARK = rgb("#f6ead0"), rgb("#c9a26a")  # of the parchment
DOORS = {recipe.SEVEN_ZIP: "hatch", recipe.ZIP: "hatch", recipe.PNG: "wall", recipe.ENVELOPE: "crypt"}
TREASURE = "treasure"


@dataclass(frozen=True)
class Step:
    """A door, or the treasure behind the last one. The texts are already marked up."""

    door: str
    name: str
    need: str


def _safe(value: object) -> str:
    """Names, places and dates come from a file."""
    return escape(printable(str(value)))


def steps(value: recipe.Recipe, in_a_letter: bool = False) -> list[Step]:
    """The doors in the order in which they are opened, then the treasure."""
    result = [Step(door, text(f"gui.paper.{door}"), _need(item)) for item in value.layers if (door := DOORS.get(item["type"]))]
    if value.image_alone:
        result[0] = replace(result[0], need=result[0].need + " " + text("gui.paper.image-alone"))
    last = value.layers[-1]["type"] if value.layers else ""
    content = text("gui.paper.letter.words") if last == recipe.SEED and in_a_letter else text(
        f"gui.paper.content.{last}" if last in recipe.CONTENTS else "gui.paper.content.unknown")
    if value.fingerprint:
        content += " " + text("gui.paper.fingerprint", fingerprint=_safe(value.fingerprint))
    if any(item["type"] == recipe.OPEN_ZIP for item in value.layers):
        content += " " + text("gui.paper.bare")
    return [*result, Step(TREASURE, text("gui.paper.treasure"), content)]


def _need(item: dict) -> str:
    if item["type"] != recipe.ENVELOPE:
        return text(f"gui.paper.need.{item['type']}")
    kind = item.get("password")
    need = text(f"gui.paper.kind.{kind}") if kind in KINDS else text("gui.paper.kind.unknown")
    try:
        memory = kdf.memory_needed(item["kdf"], kdf.check(item["kdf"], item["params"])) / 2**30
    except (I8stError, KeyError, TypeError):  # not written by this program: the details below say what there is
        return need
    return need + " " + text("gui.paper.encryption", kdf=item["kdf"].capitalize(), memory=f"{memory:g}")


def _file(value: recipe.Recipe) -> str:
    """The name of the outermost file, if the recipe has it."""
    return _safe(value.layers[0].get("file") or "") if value.layers else ""


def _date(value: recipe.Recipe) -> str:
    moment = canonical_json.parse_timestamp(value.created)
    return text("gui.paper.date", day=moment.day, month=text("gui.paper.months").split()[moment.month - 1], year=moment.year)


def _marked(line: str) -> str:
    """From the Markdown of the recipe to the markup of the sheets."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _safe(line).replace("`", ""))


def _by_hand(writer: Writer, value: recipe.Recipe, title: str, size: float, title_size: float = 1.3, family: str = "") -> None:
    """For those who have no program: the same details written in the recipe."""
    writer.say(title, title_size, gap=1.6, family=family, keep=True, rest=True)
    writer.say(text("gui.paper.by-hand-text"), size, gap=0.5)
    for number, item in enumerate(value.layers, 1):
        name, *details = (_marked(line) for line in recipe.describe(item))
        writer.say(f"{number}. {name}", size, gap=0.55, hang=1.4 * writer.size, keep=bool(details))
        for detail in details:
            writer.say(detail, size * 0.92, gap=0.12, indent=1.4 * writer.size, keep=detail is not details[-1])
    author = {name: _safe(value.author.get(name, "?")) for name in ("version", "commit")}
    made = text("gui.paper.made", created=_safe(value.created), **author)
    if value.made_with:
        made += " " + text("gui.paper.libraries", libraries=_safe(value.made_with))
    writer.say(made, size * 0.86, gap=1.1)


def _page_number(c: cairo.Context, paper: Paper, number: int, family: str, colour: str) -> None:
    if len(paper) > 1:
        sheet = paper.sheet
        board.write(c, f"{number + 1}/{len(paper)}", sheet.width / 2, sheet.height - sheet.margin * 0.62, 8.5 * sheet.scale, colour, family)


# --- the plain sheet ------------------------------------------------------------------

def _plain(value: recipe.Recipe, sheet: Sheet) -> Paper:
    """Little ink, everything in sight."""
    writer = Writer(sheet, "Rubik", 10.5, BLACK)
    writer.say(f"<b>{text('gui.paper.plain-title')}</b>", 1.9)
    writer.say(text("gui.paper.intro"), gap=0.5)
    _where(writer, value)
    for number, step in enumerate(found := steps(value), 1):
        name = f"{number}. {step.name}" if step.door != TREASURE else step.name
        writer.say(f"<b>{name}</b>", 1.12, gap=0.9 if number > 1 else 1.3, keep=True)
        writer.say(step.need, gap=0.15, keep=step is not found[-1])
    writer.say(f"<b>{text('gui.paper.warning')}</b>", gap=1.3)
    _by_hand(writer, value, f"<b>{text('gui.paper.by-hand')}</b>", 0.84)
    return writer.finish(lambda c, paper, number: _page_number(c, paper, number, "Rubik", BLACK))


def _where(writer: Writer, value: recipe.Recipe) -> None:
    if name := _file(value):
        writer.say(text("gui.paper.file", file=name), gap=0.9)
    if value.location:
        writer.say(text("gui.paper.location", location=_safe(value.location)), gap=0.3)


# --- the letter -----------------------------------------------------------------------

TYPEWRITER = "TT2020 Style E"


def _letter(value: recipe.Recipe, sheet: Sheet) -> Paper:
    """Typed, for whoever will come back: perhaps the same person, after years."""
    writer, found = Writer(sheet, TYPEWRITER, 12, "#26231f", spacing=1.3), steps(value, in_a_letter=True)  # ten letters to the inch, as it used to be
    doors, treasure = found[:-1], found[-1]
    writer.say(_date(value), align=RIGHT)
    writer.say(text("gui.paper.letter.greeting"), gap=1.6)
    name = _file(value)
    writer.say(text("gui.paper.letter.named" if name else "gui.paper.letter.unnamed", file=name), gap=1.1)
    if value.location:
        writer.say(text("gui.paper.letter.location", location=_safe(value.location)), gap=0.5)
    writer.say(text("gui.paper.letter.passwords"), gap=0.5)
    if doors:
        writer.say(text("gui.paper.letter.one-door" if len(doors) == 1 else "gui.paper.letter.doors", count=_in_letters(len(doors))), gap=1.1, keep=True)
    for number, step in enumerate(doors, 1):
        writer.say(f"{number}. {step.name}. {step.need}", gap=0.5, indent=1.8 * writer.size, hang=1.8 * writer.size)
    writer.say(text("gui.paper.letter.treasure", treasure=treasure.need[0].lower() + treasure.need[1:]), gap=1.1)
    writer.say(text("gui.paper.letter.program"), gap=0.5)
    writer.say(text("gui.paper.letter.warning"), gap=0.5)
    writer.say(text("gui.paper.letter.farewell"), gap=1.3, keep=True)
    writer.say(text("gui.paper.letter.signature"), gap=0.2)
    _by_hand(writer, value, text("gui.paper.letter.postscript"), 0.74, title_size=1)
    return writer.finish(lambda c, paper, number: _page_number(c, paper, number, TYPEWRITER, "#26231f"))


def _in_letters(count: int) -> str:
    names = text("gui.paper.numbers").split()
    return names[count - 1] if count <= len(names) else str(count)


# --- the map --------------------------------------------------------------------------

def _map(value: recipe.Recipe, sheet: Sheet) -> Paper:
    """The ground cut open, drawn with a pen: beside every door, what opens it."""
    writer = Writer(sheet, text("gui.font.serif"), 9.6, INK, spacing=1.2)
    rose, title = 66 * sheet.scale, writer.lay(f"<b>{text('gui.paper.map-title')}</b>", 2.3)
    intro = writer.lay(f"<i>{text('gui.paper.intro')}</i>", 1, writer.width - rose - writer.size)

    def heading(c: cairo.Context, _: float) -> None:
        show(c, title, 0, 0, INK)
        show(c, intro, 0, tall(title) + 0.4 * writer.size, INK)
        c.translate(writer.width - rose * 0.42, rose * 0.62)
        c.scale(rose / 64, rose / 64)
        compass(c, 0, 0, 24, CHESS_LIGHT)  # with its N it goes from -39 to 24

    writer.picture(max(tall(title) + tall(intro) + 0.4 * writer.size, rose), heading, keep=True)
    _ground(writer, value)
    writer.say(f"<b>{text('gui.paper.warning')}</b>", 1.05, gap=1.1, colour=RED, align=CENTRE)
    _by_hand(writer, value, f"<b>{text('gui.paper.by-hand')}</b>", 0.8, title_size=1.1)
    return writer.finish(_parchment)


def _ground(writer: Writer, value: recipe.Recipe) -> None:
    """One strip of ground for each step: they can be divided between two pages, and they grow to fill the sheet."""
    found, wide, size = steps(value), writer.width, writer.size
    drawn = 0.34 * wide  # what the drawings take; the texts have the rest
    where = text("gui.paper.location", location=_safe(value.location)) if value.location else ""
    long = bool(where) and tall(writer.lay(where, 1, wide - drawn - size)) > writer.sheet.height / 5  # a whole story: below the drawing
    name = text("gui.paper.file", file=_file(value)) if _file(value) else ""
    strips = [Step("start", text("gui.paper.start"), " ".join(filter(None, (name, "" if long else where)))), *found]
    middle = lambda number: drawn * (0.5 + (0 if number in (0, len(strips) - 1) else 0.14 if number % 2 else -0.14))
    for number, step in enumerate(strips):
        mark = "" if step.door in ("start", TREASURE) else f"{number}. "
        head = writer.lay(f"<b>{mark}{step.name}</b>", 1.25, wide - drawn - size)
        need = writer.lay(step.need or " ", 1, wide - drawn - size)
        height = max(tall(head) + tall(need) + 1.6 * size, 0.24 * drawn + 2.2 * size)
        path = (middle(max(number - 1, 0)) + middle(number)) / 2, middle(number), (middle(number) + middle(min(number + 1, len(strips) - 1))) / 2

        def strip(c, tall_now, number=number, step=step, head=head, need=need, path=path) -> None:
            unit = min(drawn * 0.46, tall_now * 0.86) / 60
            _soil(c, number, wide, drawn, tall_now, size, step.door != TREASURE)
            _path(c, number, len(strips), path, tall_now, size, unit)
            c.save()
            c.translate(path[1], tall_now / 2)
            c.scale(unit, unit)
            FIGURES[step.door](c)
            c.restore()
            top = (tall_now - tall(head) - tall(need)) / 2
            show(c, head, drawn + size, top, RED if step.door == TREASURE else INK)
            show(c, need, drawn + size, top + tall(head) + 0.15 * size, INK)

        writer.picture(height, strip, gap=1.3 if number == 0 else 0, stretch=1.6 * height, keep=number < 2)
    if long:
        writer.say(where, gap=0.9)


def _wave(number: int, wide: float, size: float) -> list[tuple[float, float]]:
    """The line between two strips: both of them draw the same one."""
    return [(x, size * 0.28 * math.sin(x / (size * (3.1 + number * 0.6)) + number * 1.9)) for x in (wide * k / 48 for k in range(49))]


def _soil(c: cairo.Context, number: int, wide: float, drawn: float, height: float, size: float, free: bool) -> None:
    """The first strip is the open air; the others are darker and darker."""
    if number:
        c.new_path()
        board.line(c, *_wave(number, wide, size), *((x, y + height) for x, y in reversed(_wave(number + 1, wide, size))))
        c.close_path()
        board.fill(c, WOOD[0], 0.07 + 0.05 * number)
    if number == 0:
        grass = [(x, y + height) for x, y in _wave(1, wide, size)]
        board.line(c, *grass)
        stroke(c, INK, 0.13 * size, 0.9)
        for x, y in grass[2::5]:
            for lean in (-0.32, 0, 0.32):
                board.line(c, (x, y), (x + lean * size, y - (0.75 - abs(lean)) * size))
        stroke(c, INK, 0.09 * size, 0.8)
    else:
        board.line(c, *((x, y + height) for x, y in _wave(number + 1, wide, size)))
        stroke(c, INK, 0.08 * size, 0.35)
        for k, side in enumerate((0.05, 0.10, 0.93, 0.98) if free else (0.05, 0.10)):  # stones, where the drawing leaves room
            place = height * (0.24 + 0.17 * ((k * 3 + number * 2) % 5))
            board.circle(c, side * drawn, place, (0.24 + 0.05 * (k % 2)) * size, flat=0.6)
            stroke(c, INK, 0.06 * size, 0.4)


def _path(c: cairo.Context, number: int, count: int, path: tuple[float, float, float], height: float, size: float, unit: float) -> None:
    """In red, from the feet of the explorer to the cross."""
    above, here, below = path
    points = [(above, 0), (here, height / 2)] if number else [(here, height / 2 + 27 * unit)]
    points += [(below, height)] if number < count - 1 else []
    board.line(c, *points)
    stroke(c, RED, 0.24 * size, dash=(0.75 * size, 0.6 * size))


# Each drawing is about 60 units wide, around (0, 0).

def _draw_start(c: cairo.Context) -> None:
    c.translate(0, 26)
    c.scale(1.25, 1.25)
    explorer(c, 0, 0, CHESS_LIGHT, walking=0.14)


def _draw_hatch(c: cairo.Context) -> None:
    """A trapdoor seen from above, with its ring."""
    board.polygon(c, mix(WOOD[0], WHITE, 0.12), (-23, -13), (23, -13), (30, 14), (-30, 14))
    for share in (-0.5, 0, 0.5):
        board.line(c, (share * 46, -13), (share * 60, 14))
    stroke(c, WOOD[1], 1.6)
    board.line(c, (-23, -13), (23, -13), (30, 14), (-30, 14), (-23, -13), (23, -13))
    stroke(c, INK, 2.2)
    for side in (-1, 1):
        board.panel(c, side * 15 - 3.5, -17, 7, 9, STEEL[1], 1.5)
    board.circle(c, 0, 5, 5.5, flat=0.7)
    stroke(c, STEEL[1], 2.4)


def _draw_wall(c: cairo.Context) -> None:
    board.line(c, (-15, -17), (0, -27), (15, -17))
    stroke(c, INK, 1.2)
    c.translate(0, 23)
    painting(c, 0, 0)
    c.rectangle(-27, -39, 54, 34)
    stroke(c, INK, 1.4)


def _draw_crypt(c: cairo.Context) -> None:
    """An arch of stone, with a gate and a lock."""
    c.new_path()
    c.move_to(-21, 26)
    c.arc(0, -5, 21, math.pi, 0)
    c.line_to(21, 26)
    c.close_path()
    board.ink(c, mix(WOOD[1], rgb(INK), 0.6))
    c.fill_preserve()
    stroke(c, mix(STEEL[0], WOOD[0], 0.35), 6)
    for bar in (-14, -7, 0, 7, 14):
        board.line(c, (bar, 26), (bar, -5 - math.sqrt(18**2 - bar**2)))
    stroke(c, STEEL[0], 1.7)
    lock(c, 0, 9, 19, CHESS_LIGHT, piece(*CHESS_LIGHT.accent))


def _draw_treasure(c: cairo.Context) -> None:
    board.mark(c, "✕", 0, 0, 52, RED)
    chest(c, 41, 20, 36, CHESS_LIGHT, opened=0.9)


FIGURES: dict[str, Callable[[cairo.Context], None]] = {
    "start": _draw_start, "hatch": _draw_hatch, "wall": _draw_wall, "crypt": _draw_crypt, TREASURE: _draw_treasure}


def _parchment(c: cairo.Context, paper: Paper, number: int) -> None:
    """An old skin with worn edges, light enough not to waste the ink of a printer."""
    sheet = paper.sheet
    w, h, m = sheet.width, sheet.height, sheet.margin
    c.save()
    edge, corners = [], ((0, 0), (w, 0), (w, h), (0, h))
    for side, (start, end) in enumerate(zip(corners, (*corners[1:], corners[0]))):
        count = int(math.dist(start, end) / (0.32 * m))
        for k in range(count):
            x, y = mix(start, end, k / count)
            push = m * (0.24 + 0.07 * math.sin(k * 2.7 + side * 1.9 + number) + 0.05 * math.sin(k * 5.3 + side))
            edge.append((min(max(x, push), w - push), min(max(y, push), h - push)))
    board.line(c, *edge)
    c.close_path()
    board.ink(c, SKIN_LIGHT)
    c.fill_preserve()
    stroke(c, SKIN_DARK, 0.03 * m, 0.9)
    board.line(c, *edge)
    c.close_path()
    c.clip()
    shade = cairo.RadialGradient(w / 2, h / 2, 0.42 * min(w, h), w / 2, h / 2, 0.62 * math.hypot(w, h))
    shade.add_color_stop_rgba(0, *SKIN_DARK, 0)
    shade.add_color_stop_rgba(1, *SKIN_DARK, 0.55)
    c.set_source(shade)
    c.paint()
    c.restore()
    for inset in (0.52, 0.66):  # the frame of a chart
        c.rectangle(inset * m, inset * m, w - 2 * inset * m, h - 2 * inset * m)
        stroke(c, INK, 0.018 * m, 0.75)
    for start, length, place in ((0.66 * m, w - 1.32 * m, lambda at, long: ((at, 0.52 * m, long, 0.14 * m), (at, h - 0.66 * m, long, 0.14 * m))),
                                 (0.66 * m, h - 1.32 * m, lambda at, long: ((0.52 * m, at, 0.14 * m, long), (w - 0.66 * m, at, 0.14 * m, long)))):
        count = round(length / (0.8 * m)) // 2 * 2 + 1
        for k in range(0, count, 2):
            for spot in place(start + k * length / count, length / count):
                c.rectangle(*spot)
    board.fill(c, INK, 0.6)
    if len(paper) > 1:
        board.disc(c, w / 2, h - 0.59 * m, 0.24 * m, SKIN_LIGHT)
        board.write(c, f"{number + 1}/{len(paper)}", w / 2, h - 0.59 * m, 8.5 * sheet.scale, INK, text("gui.font.serif"))


# --------------------------------------------------------------------------------------

def compose(value: recipe.Recipe, style: str, sheet: Sheet) -> Paper:
    return {MAP: _map, LETTER: _letter, PLAIN: _plain}[style](value, sheet)
