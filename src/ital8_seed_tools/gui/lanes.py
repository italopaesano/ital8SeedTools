"""The four lanes of the key, one for each source, with a lock at the end (R-GUI-10)."""

from dataclasses import dataclass

from ..base.messages import text
from ..seed.extract import WORD_COUNTS
from . import board
from .board import mix
from .figures import lock
from .themes import Theme, piece, rgb

SQUARES = 24  # one for each word
SQUARE_BITS = 256 / SQUARES
COUNTED, ESTIMATED, PALE = "counted", "estimated", "pale"  # how a full square is drawn


@dataclass(frozen=True)
class Lane:
    """How full a source is, and whether its lock is closed: well, badly, or not at all.

    Squares of a lane drawn by the computer light up in a random `order`.
    """

    name: str
    said: str
    full: float = 0  # squares
    kind: str = COUNTED
    machine: bool = False
    closed: float = 0
    badly: bool = False
    absent: bool = False
    active: bool = False
    order: tuple[int, ...] = tuple(range(SQUARES))


def lanes(c, x: float, y: float, w: float, h: float, rows: list[Lane], theme: Theme) -> None:
    """Estimates are striped, what can be counted is solid: the two never look the same (R-STIMA-1)."""
    board.panel(c, x, y, w, h, theme.hollow, 14)
    left, pitch, side, step = x + 100, 30.5, 20, 23.2
    top = y + h - pitch * len(rows)
    square = lambda place: left + place * step
    for number, row in enumerate(rows):
        middle = top + (number + 0.5) * pitch
        high = middle - side / 2
        if row.active:
            board.panel(c, x + 5, middle - pitch / 2 + 1, w - 10, pitch - 3, mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.20), 8)
        board.write(c, row.name, x + 16, middle, 14.5, theme.muted if row.absent else theme.text, bold=True, align=0, room=left - x - 21)
        colour = piece(*(theme.machine if row.machine else theme.accent))
        for place in range(SQUARES):
            full = row.full >= row.order[place] + 0.99
            if full and row.kind == COUNTED:
                board.tile(c, square(place), high, side, side - 2, colour, theme, depth=2.5, radius=4.5, shadow=False)
            elif full and row.kind == ESTIMATED:
                board.stripes(c, square(place), high, side, side, 4.5, colour[0], step=7)
            else:
                board.panel(c, square(place), high, side, side, theme.hollow if row.absent else theme.board, 4.5)
                if full:  # filled by the computer in the place of the user: it shows, but pale
                    board.rounded(c, square(place), high, side, side, 4.5)
                    board.fill(c, colour[0], 0.32)
                if row.absent:
                    board.rounded(c, square(place) + 0.5, high + 0.5, side - 1, side - 1, 4.5)
                    board.stroke(c, theme.muted, 1, 0.35)
        lock(c, square(SQUARES) + 17, middle + 4.5, 20, theme, colour, closed=row.closed, full=row.badly or row.full >= 1,
             striped=row.kind == ESTIMATED, badly=row.badly, absent=row.absent)
        board.write(c, row.said, square(SQUARES) + 44, middle, 12.5, theme.muted, align=0, room=x + w - 12 - square(SQUARES) - 44)
    for words in WORD_COUNTS:
        end = square(words - 1)
        board.write(c, text(f"gui.lanes.{words}"), end + side, y + 8, 11.5, theme.good, bold=True, align=1)
        board.rounded(c, end - 2.5, top + 1.5, side + 5, pitch * len(rows) - 5, 7)
        board.stroke(c, theme.good, 1.6)
