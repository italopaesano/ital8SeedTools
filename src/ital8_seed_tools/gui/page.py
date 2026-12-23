"""A page of a path: it is shown, collects something, and finishes once with a result."""

from collections.abc import Callable

from gi.repository import Gtk

from ..messages import text
from .widgets import VERTICAL, box, button, label, sentence


class Page(Gtk.Box):
    allows_recall = True  # whether the words of the session can be shown over this page
    can_cancel = True

    def __init__(self, title: str, intro: str = "", problem: str = "") -> None:
        super().__init__(orientation=VERTICAL, spacing=20, css_classes=["page"])
        self.title = title
        self.on_done: Callable[[object], None] | None = None
        self.default: Gtk.Button | None = None  # activated by Enter when nothing else uses it
        self._finished = False
        self.append(label(title, "title"))
        if intro:
            self.append(label(intro, "intro"))
        self.body = box(VERTICAL, spacing=16)
        self.append(self.body)
        self._problem = label("", "problem")
        self.problem(problem)
        self.append(self._problem)
        self.actions = Gtk.Box(spacing=12, halign=Gtk.Align.END, css_classes=["actions"])
        self.append(self.actions)

    def add(self, *widgets: Gtk.Widget) -> None:
        for widget in widgets:
            self.body.append(widget)

    def action(self, value: str, run: Callable[[], None], primary: bool = False) -> Gtk.Button:
        result = button(value, run, *(["primary"] if primary else []))
        self.actions.append(result)
        return result

    def next(self, run: Callable[[], None], value: str | None = None) -> Gtk.Button:
        self.default = self.action(value or text("gui.next"), run, primary=True)
        return self.default

    def problem(self, value: str) -> None:
        self._problem.set_label(sentence(value))
        self._problem.set_visible(bool(value))

    def finish(self, result: object = None) -> None:
        if not self._finished and self.on_done:
            self._finished = True
            self.closed()
            self.on_done(result)

    def shown(self) -> None:
        """Called when the page becomes visible: the keyboard starts from its first control."""
        self.child_focus(Gtk.DirectionType.TAB_FORWARD)

    def closed(self) -> None:
        """Called when the page finishes or is abandoned."""


class BusyPage(Page):
    allows_recall = False

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.add(Gtk.Spinner(spinning=True, width_request=48, height_request=48, halign=Gtk.Align.START))


class ConfirmPage(Page):
    """One or more warnings, with an explicit choice."""

    def __init__(self, title: str, warnings: list[str], yes: str, no: str) -> None:
        super().__init__(title)
        self.add(*(label(warning, "warning") for warning in warnings))
        self.action(no, lambda: self.finish(False))
        self.next(lambda: self.finish(True), yes)


class ChoicePage(Page):
    """Large buttons, each with a line of explanation. The result is the key of the choice."""

    def __init__(self, title: str, intro: str, choices: list[tuple[str, str, str]]) -> None:
        super().__init__(title, intro)
        for key, name, explanation in choices:
            content = box(VERTICAL, label(name, "choice-name"), label(explanation, "choice-text"), spacing=4)
            choice = Gtk.Button(child=content, css_classes=["choice"])
            choice.connect("clicked", lambda _, value=key: self.finish(value))
            self.add(choice)
