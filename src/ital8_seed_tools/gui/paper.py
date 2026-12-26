"""Sheets of paper of any size: texts and drawings, one below the other, divided into pages (R-RIC-6).

The pages are the same in the window, in a PDF and on a printer.
"""

import io
from collections.abc import Callable
from dataclasses import dataclass

import cairo
from gi.repository import GLib, Pango, PangoCairo

from ..base.buildinfo import NAME
from . import board

LEFT, CENTRE, RIGHT = Pango.Alignment.LEFT, Pango.Alignment.CENTER, Pango.Alignment.RIGHT


@dataclass(frozen=True)
class Sheet:
    """A size of paper, in points."""

    width: float
    height: float

    @property
    def margin(self) -> float:
        return 0.08 * min(self.width, self.height)

    @property
    def scale(self) -> float:
        """Of texts and drawings: on a smaller sheet they shrink, but less than the sheet."""
        return (min(self.width, self.height) / 595) ** 0.35


SHEETS = {"a4": Sheet(595.28, 841.89), "a5": Sheet(419.53, 595.28), "a6": Sheet(297.64, 419.53), "letter": Sheet(612, 792)}


@dataclass
class Block:
    """Something as wide as the page allows; `draw` receives the height it has been given."""

    height: float
    draw: Callable[[cairo.Context, float], None]
    gap: float = 0  # above it, unless it opens a page
    stretch: float = 0  # how much it can grow, when there is room left
    keep: bool = False  # never at the end of a page
    rest: bool = False  # from here on everything stays together, if one page is enough


Background = Callable[[cairo.Context, "Paper", int], None]  # the number is that of the page, from 0


class Paper:
    """The pages, ready to be drawn."""

    def __init__(self, sheet: Sheet, pages: list[list[tuple[Block, float, float]]], background: Background) -> None:
        self.sheet, self._pages, self._background = sheet, pages, background

    def __len__(self) -> int:
        return len(self._pages)

    def draw(self, c: cairo.Context, number: int) -> None:
        self._background(c, self, number)
        for block, top, height in self._pages[number]:
            c.save()
            c.translate(self.sheet.margin, self.sheet.margin + top)
            block.draw(c, height)
            c.restore()

    def pdf(self, title: str, created: str) -> bytes:
        output = io.BytesIO()
        surface = cairo.PDFSurface(output, self.sheet.width, self.sheet.height)
        for key, value in ((cairo.PDFMetadata.TITLE, title), (cairo.PDFMetadata.CREATOR, NAME),
                           (cairo.PDFMetadata.CREATE_DATE, created), (cairo.PDFMetadata.MOD_DATE, created)):
            surface.set_metadata(key, value)
        c = cairo.Context(surface)
        for number in range(len(self)):
            self.draw(c, number)
            c.show_page()
        surface.finish()
        return output.getvalue()


class Writer:
    """Collects the blocks of a document. Sizes and distances of texts are in lines of the body, not in points."""

    def __init__(self, sheet: Sheet, family: str, size: float, colour: str, spacing: float = 1.25) -> None:
        self.sheet, self.family, self.colour = sheet, family, colour
        self.size = size * sheet.scale
        self.width = sheet.width - 2 * sheet.margin
        self.blocks: list[Block] = []
        self._spacing = spacing
        # Without hinting a text takes the same room at any scale, on any device.
        options = cairo.FontOptions()
        options.set_hint_style(cairo.HINT_STYLE_NONE)
        options.set_hint_metrics(cairo.HINT_METRICS_OFF)
        self._context = PangoCairo.FontMap.get_default().create_context()
        PangoCairo.context_set_font_options(self._context, options)
        PangoCairo.context_set_resolution(self._context, 72)  # one unit is one point
        self._context.set_round_glyph_positions(False)

    def lay(self, value: str, size: float = 1, width: float | None = None, family: str = "", align: Pango.Alignment = LEFT, hang: float = 0) -> Pango.Layout:
        """`value` is marked up: whoever writes it has already escaped what comes from outside. `hang` moves in the lines after the first."""
        layout = Pango.Layout.new(self._context)
        font = Pango.FontDescription.from_string(family or self.family)
        font.set_absolute_size(self.size * size * Pango.SCALE)
        layout.set_font_description(font)
        layout.set_line_spacing(self._spacing)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        layout.set_alignment(align)
        layout.set_width(int((width or self.width) * Pango.SCALE))
        layout.set_indent(int(-hang * Pango.SCALE))
        layout.set_markup(f'<span insert_hyphens="false">{value}</span>', -1)  # a hyphen could be taken for a part of a name
        return layout

    def say(self, value: str, size: float = 1, gap: float = 0.7, family: str = "", colour: str = "", align: Pango.Alignment = LEFT,
            indent: float = 0, hang: float = 0, keep: bool = False, rest: bool = False) -> None:
        """A paragraph; one that takes a good part of the page can be divided between two."""
        layout, left = self.lay(value, size, self.width - indent, family, align, hang), indent
        above, height = gap * self.size, tall(layout)
        if height < self.sheet.height / 3:
            self.blocks.append(Block(height, lambda c, _: show(c, layout, left, 0, colour or self.colour), above, keep=keep, rest=rest))
            return
        for number, line in enumerate(layout.get_lines_readonly()):
            _, place = line.get_extents()

            def draw(c: cairo.Context, _: float, line=line, down=-place.y / Pango.SCALE, alive=layout) -> None:
                """A line does not keep its layout `alive`, and without it a PDF would no longer know which letters it shows."""
                show_line(c, line, left, down, colour or self.colour)

            self.blocks.append(Block(place.height / Pango.SCALE * self._spacing, draw, 0 if number else above))

    def picture(self, height: float, draw: Callable[[cairo.Context, float], None], gap: float = 0, stretch: float = 0, keep: bool = False) -> None:
        self.blocks.append(Block(height, draw, gap * self.size, stretch, keep))

    def finish(self, background: Background) -> Paper:
        room = self.sheet.height - 2 * self.sheet.margin
        pages: list[list[Block]] = [[]]
        used = 0.0
        for number, block in enumerate(self.blocks):
            following = self.blocks[number + 1:] if block.rest else self.blocks[number + 1:number + 2] if block.keep else []
            if pages[-1] and used + sum(b.gap + b.height for b in (block, *following)) > room + 0.01:
                pages.append([])
                used = 0
            used += block.height + (block.gap if pages[-1] else 0)
            pages[-1].append(block)
        return Paper(self.sheet, [_spread(page, room) for page in pages], background)


def _spread(page: list[Block], room: float) -> list[tuple[Block, float, float]]:
    """Blocks, tops and heights; those that can grow share the room left."""
    left = room - sum(block.height + block.gap * (number > 0) for number, block in enumerate(page))
    share = max(0.0, min(1.0, left / (sum(block.stretch for block in page) or 1)))
    result, top = [], 0.0
    for number, block in enumerate(page):
        top += block.gap * (number > 0)
        height = block.height + block.stretch * share
        result.append((block, top, height))
        top += height
    return result


def tall(layout: Pango.Layout) -> float:
    return layout.get_extents()[1].height / Pango.SCALE


def escape(value: str) -> str:
    return GLib.markup_escape_text(value, -1)


def show(c: cairo.Context, layout: Pango.Layout, x: float, y: float, colour: str) -> None:
    board.ink(c, colour)
    c.move_to(x, y)
    PangoCairo.show_layout(c, layout)


def show_line(c: cairo.Context, line: Pango.LayoutLine, x: float, y: float, colour: str) -> None:
    board.ink(c, colour)
    c.move_to(x, y)
    PangoCairo.show_layout_line(c, line)
