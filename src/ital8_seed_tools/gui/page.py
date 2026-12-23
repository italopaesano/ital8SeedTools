"""A page of a path: it is shown, collects something, and finishes once with a result."""

from collections.abc import Callable

from gi.repository import Gdk, Gtk

from ..messages import text
from .themes import Theme
from .widgets import HORIZONTAL, VERTICAL, Clamp, box, label, piece, sentence

PAGE_WIDTH = 880


class Page(Gtk.Box):
    """The window shows the page, and its `actions` in the bar below."""

    step: str | None = None  # the one of the header the page belongs to
    explains = False  # whether « Perché? » is offered
    allows_recall = True  # whether the words of the session can be shown over this page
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

    def action(self, value: str, run: Callable[[], None], kind: str = "quiet", note: str = "") -> Gtk.Button:
        result = piece(value, run, kind, note)
        self.actions.append(result)
        return result

    def next(self, run: Callable[[], None], value: str | None = None) -> Gtk.Button:
        self.default = self.action(value or text("gui.next"), run, "main")
        return self.default

    def finish(self, result: object = None) -> None:
        if not self.finished and self.on_done:
            self.finished = True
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
        if intro:
            column.append(label(intro, "intro"))
        column.append(self.body)
        column.append(self._problem)
        self.append(Gtk.ScrolledWindow(
            child=Clamp(column, PAGE_WIDTH), hscrollbar_policy=Gtk.PolicyType.NEVER, hexpand=True, vexpand=True, css_classes=["board"]))
        self.problem(problem)

    def add(self, *widgets: Gtk.Widget) -> None:
        for widget in widgets:
            self.body.append(widget)

    def problem(self, value: str) -> None:
        self._problem.set_label(sentence(value))
        self._problem.set_visible(bool(value))


class BusyPage(FormPage):
    allows_recall = False

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.add(Gtk.Spinner(spinning=True, width_request=44, height_request=44, halign=Gtk.Align.START))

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
        for key, name, explanation in choices:
            words = box(VERTICAL, label(name, "choice-name"), label(explanation, "choice-text"), spacing=3)
            words.set_valign(Gtk.Align.CENTER)
            content = box(HORIZONTAL, words, spacing=18)
            if pictures:
                content.prepend(self._picture(pictures[key]))
            choice = Gtk.Button(child=content, css_classes=["choice"])
            choice.connect("clicked", lambda _, value=key: self.finish(value))
            self.add(choice)

    def _picture(self, draw: Drawing) -> Gtk.DrawingArea:
        area = Gtk.DrawingArea(width_request=62, height_request=62, valign=Gtk.Align.CENTER)
        area.set_draw_func(lambda _, c, width, height: draw(c, width, height, self.theme))
        return area


def modifiers(state: Gdk.ModifierType) -> bool:
    """Combinations with these keys are commands for the system, not moves of a game."""
    return bool(state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK))
