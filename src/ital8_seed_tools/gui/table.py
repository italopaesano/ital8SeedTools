"""Pages drawn on the playing table instead of being made of ordinary controls."""

import time

from gi.repository import Gtk

from . import board
from .page import BOARD, Page
from .themes import Theme

ANIMATION = 0.6  # seconds


class BoardPage(Page):
    """Sizes are those of a board of 960 x 540, scaled to the window."""

    WIDTH, HEIGHT = BOARD
    LANES = 48, 421, 864

    def __init__(self, title: str, hint: str = "") -> None:
        super().__init__(title)
        self.hint = hint
        self._until, self._tick = 0.0, 0
        self._origin, self._scale = (0.0, 0.0), 1.0
        self.area = Gtk.DrawingArea(hexpand=True, vexpand=True, focusable=True)
        self.area.set_draw_func(self._draw)
        click = Gtk.GestureClick()
        click.connect("pressed", self._pressed)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _, x, y: self.finished or self.moved(*self._on_board(x, y)))
        self.area.add_controller(click)
        self.area.add_controller(motion)
        self.append(self.area)

    # What each page redefines; coordinates are on the board.

    def draw(self, c, theme: Theme) -> None: ...

    def clicked(self, x: float, y: float, milliseconds: int) -> None: ...

    def moved(self, x: float, y: float) -> None: ...

    def shown(self) -> None:
        self.area.grab_focus()  # so that no key can press a button of the bar
        self.animate()

    def animate(self, seconds: float = ANIMATION) -> None:
        """Redraw at every frame for a while; when nothing moves, nothing is redrawn."""
        self._until = max(self._until, time.monotonic() + seconds)
        if not self._tick:
            self._tick = self.area.add_tick_callback(self._frame)

    def _frame(self, *_: object) -> bool:
        self.area.queue_draw()
        if time.monotonic() < self._until:
            return True
        self._tick = 0
        return False

    def _pressed(self, gesture: Gtk.GestureClick, _: int, x: float, y: float) -> None:
        self.area.grab_focus()
        if not self.finished:  # its data may already be in use
            self.clicked(*self._on_board(x, y), gesture.get_current_event_time())

    def _on_board(self, x: float, y: float) -> tuple[float, float]:
        return (x - self._origin[0]) / self._scale, (y - self._origin[1]) / self._scale

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        theme = self.theme
        board.wood(c, width, height, theme)
        self._scale = min(width / self.WIDTH, height / self.HEIGHT)
        self._origin = (width - self.WIDTH * self._scale) / 2, (height - self.HEIGHT * self._scale) / 2
        c.translate(*self._origin)
        c.scale(self._scale, self._scale)
        board.panel(c, 14, 13, self.WIDTH - 28, self.HEIGHT - 24, theme.edge, 24)
        board.panel(c, 14, 8, self.WIDTH - 28, self.HEIGHT - 24, theme.board, 24)
        size = 27 if theme.title_font.startswith("Rubik") else 24
        board.write(c, self.title, 48, 50, size, theme.text, theme.title_font, theme.title_bold, 0)
        if self.hint:
            board.write(c, self.hint, 48, 82, 15, theme.muted, align=0)
        self.draw(c, theme)
