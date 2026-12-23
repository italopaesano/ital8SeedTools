"""First page: the three things the program can do, each with its picture (§9)."""

import math

from ..messages import text
from . import board
from .page import ChoicePage
from .themes import Theme, piece


def draw_generate(c, width: float, height: float, theme: Theme) -> None:
    board.die(c, width / 2, height / 2 - 2, 46, 5, piece(*theme.accent), theme.ink, theme, angle=-0.12)


def _tile(c, width: float, height: float, theme: Theme, colour: int) -> str:
    """A tile of the grid; returns the colour for what goes on it."""
    board.tile(c, width / 2 - 23, height / 2 - 25, 46, 46, theme.colours[colour], theme, radius=9)
    c.new_path()
    return theme.ink if colour in theme.light else "#ffffff"


def draw_protect(c, width: float, height: float, theme: Theme) -> None:
    """A padlock."""
    ink, x, y = _tile(c, width, height, theme, 3), width / 2, height / 2
    c.set_source_rgb(*board.rgb(ink))
    c.set_line_width(3.2)
    c.arc(x, y - 5, 6.5, math.pi, 0)
    c.stroke()
    board.panel(c, x - 10.5, y - 5, 21, 16, ink, 3.5)


def draw_recover(c, width: float, height: float, theme: Theme) -> None:
    """An arrow that comes back."""
    ink, x, y = _tile(c, width, height, theme, 2), width / 2, height / 2 - 2
    c.set_source_rgb(*board.rgb(ink))
    c.set_line_width(3.6)
    c.arc(x, y, 9.5, -0.75 * math.pi, 0.8 * math.pi)
    c.stroke()
    c.move_to(x - 13.5, y - 6)
    c.line_to(x - 2.5, y - 10.5)
    c.line_to(x - 10, y + 1.5)
    c.close_path()
    board.fill(c, ink)


class HomePage(ChoicePage):
    allows_recall = False
    leave, asks = "quit", False

    def __init__(self, problem: str = "") -> None:
        pictures = {"generate": draw_generate, "protect": draw_protect, "recover": draw_recover}
        super().__init__(text("gui.home.title"), "", [
            (key, text(f"gui.home.{key}"), text(f"gui.home.{key}-text")) for key in pictures], pictures)
        self.problem(problem)
