"""A page of a path: it is shown, collects something, and finishes once with a result."""

import time
from collections.abc import Callable

from gi.repository import Gdk, Gtk

from ..base.messages import text
from . import board
from .themes import Theme, piece
from .widgets import HORIZONTAL, VERTICAL, bar_button, box, label, narrow, sentence

PAGE_WIDTH = 880
BOARD = 960, 540  # size of the board in the units of the drawings; ordinary pages keep its proportions


class Page(Gtk.Box):
    """The window shows the page, and its `actions` in the bar below."""

    explains = False  # whether « Perché? » is offered
    leave: str | None = "stop"  # button that closes the program: "stop", "quit", or none
    asks = True  # whether closing needs a confirmation

    def __init__(self, title: str) -> None:
        super().__init__(orientation=VERTICAL)
        self.title = title
        self.on_done: Callable[[object], None] | None = None
        self.default: Gtk.Button | None = None  # activated by Enter when nothing else uses it
        self.actions = box(HORIZONTAL)
        self.finished = False

    @property
    def theme(self) -> Theme:
        return self.get_root().theme

    def action(self, value: str, run: Callable[[], None], kind: str = "quiet", note: str = "", picture: Gtk.Widget | None = None) -> Gtk.Button:
        result = bar_button(value, run, kind, note, picture)
        self.actions.append(result)
        return result

    def next(self, run: Callable[[], None], value: str | None = None) -> Gtk.Button:
        self.default = self.action(value or text("gui.next"), run, "main")
        return self.default

    def finish(self, result: object = None) -> None:
        if not self.finished and self.on_done:
            self.finished = True
            for part in (self, self.actions):  # it can stay in sight for a moment more, but it has nothing left to say
                part.set_can_target(False)
            if window := self.get_root():
                window.set_focus(None)
                window.set_default_widget(None)
            self.closed()
            self.on_done(result)

    def key(self, kind: int, value: int, code: int, milliseconds: int) -> bool:
        """Every key of the window arrives here first; the games keep it by returning True."""
        return False

    def shown(self) -> None:
        """Called when the page becomes visible: the keyboard starts from its first control."""
        self.child_focus(Gtk.DirectionType.TAB_FORWARD)

    def pause(self) -> None:
        """Called when something covers the page: nothing should go on by itself."""

    def closed(self) -> None:
        """Called when the page finishes or is abandoned."""


class FormPage(Page):
    """An ordinary page: title, introduction, controls and a line for the problems."""

    def __init__(self, title: str, intro: str = "", problem: str = "") -> None:
        super().__init__(title)
        self.body = box(VERTICAL, spacing=14)
        self._problem = label("", "problem")
        column = box(VERTICAL, label(title, "title"), spacing=14)
        column.set_margin_start(4)  # room for the outline of what has the focus
        column.set_margin_end(4)
        if intro:
            column.append(label(intro, "intro"))
        column.append(self.body)
        column.append(self._problem)
        panel = Gtk.ScrolledWindow(child=narrow(column, PAGE_WIDTH), hscrollbar_policy=Gtk.PolicyType.NEVER, css_classes=["board"])
        whole = narrow(panel, ratio=BOARD[0] / BOARD[1])
        whole.set_hexpand(True)
        whole.set_vexpand(True)
        self.append(whole)
        self.problem(problem)

    def add(self, *widgets: Gtk.Widget) -> None:
        for widget in widgets:
            self.body.append(widget)

    def problem(self, value: str) -> None:
        self._problem.set_label(sentence(value))
        self._problem.set_visible(bool(value))

    def problem_first(self) -> None:
        """Right below the title: a page that is taller than the window must not hide what went wrong."""
        column = self._problem.get_parent()
        column.reorder_child_after(self._problem, column.get_first_child())


class BusyPage(FormPage):
    """The computer is working: its tiles go down one after the other."""

    TILES, TILES_PER_SECOND = 5, 3

    def __init__(self, message: str) -> None:
        super().__init__(message)
        area = Gtk.DrawingArea(width_request=200, height_request=44, halign=Gtk.Align.START)
        area.set_draw_func(self._draw)
        area.add_tick_callback(lambda *_: area.queue_draw() or True)
        self.add(area)

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        now = time.monotonic() * self.TILES_PER_SECOND % self.TILES
        for index in range(self.TILES):
            pressed = max(0.0, 1 - 2 * abs(now - index - 0.5))
            board.tile(c, 2 + index * 38, 4, 30, 28, piece(*self.theme.machine), self.theme, depth=7, radius=7, pressed=pressed)

    def shown(self) -> None:
        """Nothing to press."""


class ConfirmPage(FormPage):
    """One or more warnings, with an explicit choice."""

    def __init__(self, title: str, warnings: list[str], yes: str, no: str) -> None:
        super().__init__(title)
        self.add(*(label(warning, "warning") for warning in warnings))
        self.action(no, lambda: self.finish(False))
        self.next(lambda: self.finish(True), yes)


Drawing = Callable[[object, float, float, Theme], None]  # drawn in a square of the given side


class ChoicePage(FormPage):
    """Large buttons, each with a line of explanation. The result is the key of the choice."""

    def __init__(self, title: str, intro: str, choices: list[tuple[str, str, str]], pictures: dict[str, Drawing] | None = None) -> None:
        super().__init__(title, intro)
        many = len(choices) > 3  # closer together, so that they are all in sight even in the smallest window
        self.body.set_spacing(9 if many else 14)
        for key, name, explanation in choices:
            words = box(VERTICAL, label(name, "choice-name"), label(explanation, "choice-text"), spacing=3)
            words.set_valign(Gtk.Align.CENTER)
            content = box(HORIZONTAL, words, spacing=18)
            if pictures:
                content.prepend(self._picture(pictures[key], 52 if many else 62))
            choice = Gtk.Button(child=content, css_classes=["choice"] + ["close"] * many)
            choice.connect("clicked", lambda _, value=key: self.finish(value))
            self.add(choice)

    def _picture(self, draw: Drawing, side: int) -> Gtk.DrawingArea:
        area = Gtk.DrawingArea(width_request=side, height_request=side, valign=Gtk.Align.CENTER)
        area.set_draw_func(lambda _, c, width, height: draw(c, width, height, self.theme))
        return area


def modifiers(state: Gdk.ModifierType) -> bool:
    """Combinations with these keys are commands for the system, not moves of a game."""
    return bool(state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK))
