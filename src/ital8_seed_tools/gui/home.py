"""First page: what the program can do, each thing with its picture (§9)."""

import math

from gi.repository import Gtk

from ..base.messages import LANGUAGES, spoken, text
from . import board
from .figures import parchment
from .page import ChoicePage
from .themes import Theme, piece
from .widgets import HORIZONTAL, box, caption


def draw_generate(c, width: float, height: float, theme: Theme) -> None:
    board.die(c, width / 2, height / 2 - 2, 46, 5, piece(*theme.accent), theme.ink, theme, angle=-0.12)


def _tile(c, width: float, height: float, theme: Theme, colour: int) -> str:
    """A tile of the grid; returns the colour for what goes on it."""
    board.tile(c, width / 2 - 23, height / 2 - 25, 46, 46, theme.colours[colour], theme, radius=9)
    return theme.ink if colour in theme.light else "#ffffff"


def draw_protect(c, width: float, height: float, theme: Theme) -> None:
    """A padlock."""
    ink, x, y = _tile(c, width, height, theme, 3), width / 2, height / 2
    c.new_path()
    c.arc(x, y - 5, 6.5, math.pi, 0)
    board.stroke(c, ink, 3.2)
    board.panel(c, x - 10.5, y - 5, 21, 16, ink, 3.5)


def draw_recover(c, width: float, height: float, theme: Theme) -> None:
    """An arrow that comes back."""
    ink, x, y = _tile(c, width, height, theme, 2), width / 2, height / 2 - 2
    c.new_path()
    c.arc(x, y, 9.5, -0.75 * math.pi, 0.8 * math.pi)
    board.stroke(c, ink, 3.6)
    board.polygon(c, ink, (x - 13.5, y - 6), (x - 2.5, y - 10.5), (x - 10, y + 1.5))


def draw_print(c, width: float, height: float, theme: Theme) -> None:
    """The map of a treasure."""
    parchment(c, width / 2 - 23, height / 2 - 19, 46, 37, 4)
    board.mark(c, "✕", width / 2, height / 2, 20, theme.stop[0])


def _italy(c, w: float, h: float) -> None:
    for number, colour in enumerate(("#008c45", "#f4f5f0", "#cd212a")):
        c.rectangle(number * w / 3, 0, w / 3 + 0.5, h)
        board.fill(c, colour)


def _britain(c, w: float, h: float) -> None:
    c.rectangle(0, 0, w, h)
    board.fill(c, "#012169")
    for colour, wide in (("#ffffff", h / 5), ("#c8102e", h / 13)):  # first the crosses on the slant
        board.line(c, (0, 0), (w, h))
        board.line(c, (0, h), (w, 0))
        board.stroke(c, colour, wide)
    for colour, wide in (("#ffffff", h / 3), ("#c8102e", h / 5)):
        board.line(c, (w / 2, 0), (w / 2, h))
        board.line(c, (0, h / 2), (w, h / 2))
        board.stroke(c, colour, wide)


FLAGS = {"it": (_italy, "Italiano"), "en": (_britain, "English")}  # each language calls itself by its own name


def _flag(language: str) -> Gtk.DrawingArea:
    def draw(_: Gtk.DrawingArea, c, width: int, height: int) -> None:
        c.save()
        board.rounded(c, 0, 0, width, height, 3)
        c.clip()
        FLAGS[language][0](c, width, height)
        c.restore()
        board.rounded(c, 0.5, 0.5, width - 1, height - 1, 3)
        board.stroke(c, "#808080", 1, 0.6)

    area = Gtk.DrawingArea(width_request=33, height_request=22, valign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    return area


class HomePage(ChoicePage):
    leave, asks = "quit", False

    def __init__(self, problem: str = "") -> None:
        pictures = {"generate": draw_generate, "protect": draw_protect, "recover": draw_recover, "print": draw_print}
        super().__init__(text("gui.home.title"), "", [
            (key, text(f"gui.home.{key}"), text(f"gui.home.{key}-text")) for key in pictures], pictures)
        self.problem(problem)
        for language in LANGUAGES:
            classes = ["language"] + ["current"] * (language == spoken())
            choice = Gtk.Button(child=box(HORIZONTAL, _flag(language), caption(FLAGS[language][1]), spacing=9), css_classes=classes, valign=Gtk.Align.CENTER)
            choice.connect("clicked", lambda _, language=language: self.finish(language))
            self.actions.append(choice)
