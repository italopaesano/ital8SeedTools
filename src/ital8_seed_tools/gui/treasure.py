"""The recipe drawn as a treasure map: on the screen, and on a page to print (R-RIC-6)."""

import io
import math

import cairo

from .. import recipe
from ..buildinfo import NAME
from ..kdf import memory_needed
from ..messages import text
from . import board
from .figures import PAPER, parchment
from .table import BoardPage
from .themes import CHESS_LIGHT, Theme

INK, RED = "#3d2c1c", "#a5432f"
PAGE = 595, 842  # A4, in points
DOORS = {recipe.SEVEN_ZIP: "hatch", recipe.ZIP: "hatch", recipe.PNG: "wall", recipe.ENVELOPE: "crypt"}
Step = tuple[str, str, str]  # mark, what to do, what is needed


def steps(value: recipe.Recipe) -> list[Step]:
    """The doors in the order in which they are opened, then the treasure."""
    result = []
    for item in value.layers:
        if door := DOORS.get(item["type"]):
            if item["type"] == recipe.ENVELOPE:
                need = text("gui.treasure.encryption", kdf=item["kdf"].capitalize(), memory=f"{memory_needed(item['kdf'], item['params']) / 2**30:g}")
                need += " " + text(f"gui.treasure.kind.{item['password']}")
            else:
                need = text(f"gui.treasure.need.{item['type']}")
            result.append((str(len(result) + 1), text(f"gui.treasure.{door}"), need))
    content = text("gui.treasure.seed" if value.layers[-1]["type"] == recipe.SEED else "gui.treasure.file")
    if value.fingerprint:
        content += " " + text("gui.treasure.fingerprint", fingerprint=value.fingerprint)
    return [*result, ("✕", text("gui.treasure.treasure"), content)]


def _section(c, doors: int, background: str) -> None:
    """The ground cut open, drawn with a pen: only the doors that are really there. It takes 264 x 290."""
    grass = lambda px: 28 + 3 * math.sin((px + 92) / 19)
    board.line(c, *((px, grass(px)) for px in range(0, 265, 8)))
    for px in (20, 44, 208, 230, 248):
        for lean in (-4, 0, 4):
            board.line(c, (px, grass(px)), (px + lean, 18 + abs(lean) / 2))
    board.stroke(c, INK, 2, 0.85)
    gap = 220 / (doors + 0.35)
    places = [(130 + (22 if number % 2 else -22), 28 + gap * (number + 0.5)) for number in range(doors)]
    board.line(c, (130, 0), *places, (130, 264))
    board.stroke(c, RED, 2.6, dash=(7, 6))
    for number, (px, py) in enumerate(places):
        if number < doors - 1:
            board.line(c, *((qx, py + gap * 0.5 + 3 * math.sin((qx + 92) / 23 + number * 2)) for qx in range(0, 265, 8)))
            board.stroke(c, INK, 1.2, 0.35)
        board.disc(c, px, py, 14, background)
        board.circle(c, px, py, 14)
        board.stroke(c, INK, 2)
        board.mark(c, str(number + 1), px, py, 15, INK)
    board.mark(c, "✕", 130, 270, 34, RED)


def _write_steps(c, found: list[Step], x: float, y: float, pitch: float, width: float, size: float, theme: Theme) -> None:
    for mark, name, need in found:
        board.disc(c, x, y, size * 1.1, RED if mark == "✕" else INK)
        board.mark(c, mark, x, y, size * 1.1, PAPER)
        board.write(c, name, x + size * 2.2, y - size * 0.8, size * 1.26, INK, theme.title_font, theme.title_bold, 0)
        board.paragraph(c, need, x + size * 2.2, y + size * 0.9, width, size, INK)
        y += pitch


class TreasurePage(BoardPage):
    def __init__(self, value: recipe.Recipe) -> None:
        super().__init__(text("gui.treasure.title"), text("gui.treasure.hint"))
        self._steps = steps(value)
        self.next(self.finish, text("gui.treasure.save"))

    def draw(self, c, theme: Theme) -> None:
        parchment(c, 56, 104, 848, 352, 8)
        c.save()
        c.translate(92, 140)
        _section(c, len(self._steps) - 1, PAPER)
        c.restore()
        pitch = min(72, 300 / len(self._steps))
        _write_steps(c, self._steps, 420, 280 - pitch * (len(self._steps) - 1) / 2, pitch, 440, 13.5, theme)
        board.write(c, text("gui.treasure.warning"), 480, 484, 15.5, theme.text, bold=True)


def page_to_print(value: recipe.Recipe) -> bytes:
    """The same map on a white A4 page, with the details for those who open the backup without the program."""
    output, theme, left, wide = io.BytesIO(), CHESS_LIGHT, 48, PAGE[0] - 96
    surface = cairo.PDFSurface(output, *PAGE)
    for key, content in ((cairo.PDFMetadata.TITLE, text("gui.treasure.title-page")), (cairo.PDFMetadata.CREATOR, NAME),
                         (cairo.PDFMetadata.CREATE_DATE, value.created), (cairo.PDFMetadata.MOD_DATE, value.created)):
        surface.set_metadata(key, content)
    c = cairo.Context(surface)
    board.write(c, text("gui.treasure.title-page"), left, 62, 22, INK, theme.title_font, theme.title_bold, 0)
    y = board.paragraph(c, text("gui.treasure.intro-page"), left, 88, wide, 10, INK)

    c.save()
    c.translate(left, y + 14)
    c.scale(0.8, 0.8)
    found = steps(value)
    _section(c, len(found) - 1, "#ffffff")
    c.restore()
    pitch = 230 / len(found)
    _write_steps(c, found, left + 250, y + 14 + pitch * 0.45, pitch, 226, 9.5, theme)

    y += 278
    for line in filter(None, (value.location and text("recipe.location", location=value.location), text("gui.treasure.warning"))):
        y = board.paragraph(c, line, left, y, wide, 10.5, RED, bold=True) + 2
    board.write(c, text("gui.treasure.by-hand"), left, y + 16, 13, INK, theme.title_font, theme.title_bold, 0)
    y = board.paragraph(c, text("gui.treasure.by-hand-text"), left, y + 36, wide, 9, INK) + 6
    for number, item in enumerate(value.layers, 1):
        title, *details = (line.replace("`", "").replace("**", "") for line in recipe.describe(item))
        y = board.paragraph(c, f"{number}. {title}", left, y, wide, 9, INK, bold=True)
        for line in details:
            y = board.paragraph(c, line, left + 12, y, wide - 12, 8, INK)
        y += 3
    made = text("gui.treasure.made", created=value.created, version=value.author["version"], commit=value.author["commit"])
    board.paragraph(c, made, left, PAGE[1] - 40, wide, 7.5, INK)
    surface.finish()
    return output.getvalue()
