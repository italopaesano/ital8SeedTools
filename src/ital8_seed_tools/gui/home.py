"""First page: what the program can do, each thing with its picture (§9)."""

import math

from ..messages import text
from . import board
from .figures import parchment
from .page import ChoicePage
from .themes import Theme, piece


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


class HomePage(ChoicePage):
    leave, asks = "quit", False

    def __init__(self, problem: str = "") -> None:
        pictures = {"generate": draw_generate, "protect": draw_protect, "recover": draw_recover, "print": draw_print}
        super().__init__(text("gui.home.title"), "", [
            (key, text(f"gui.home.{key}"), text(f"gui.home.{key}-text")) for key in pictures], pictures)
        self.problem(problem)
