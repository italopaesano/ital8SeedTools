"""A question in the middle of the window: until it has an answer, nothing else gives one (R-GUI-14).

It covers the page with a veil. Whoever clicks elsewhere has not seen it, or did not understand that it waits: it turns red and shakes.
"""

from collections.abc import Callable

from gi.repository import GLib, Gtk

from .widgets import HORIZONTAL, VERTICAL, bar_button, box, label

LIGHT = 1000  # milliseconds that it stays red

Answer = tuple[str, Callable[[], None], str]  # what the button says, what it does, its kind


class Question(Gtk.Box):
    def __init__(self, title: str, detail: str, reason: str, answers: list[Answer]) -> None:
        super().__init__()
        self._reason = label(reason, "reason")
        self._buttons = [bar_button(*answer) for answer in answers]
        texts = [label(title, "question"), label(detail), self._reason]
        for item in texts:
            item.set_max_width_chars(62)
        self._reason.set_visible(bool(reason))
        row = box(HORIZONTAL, *self._buttons)
        row.set_halign(Gtk.Align.END)
        row.set_margin_top(8)
        self._card = box(VERTICAL, *texts, row, spacing=8, classes=("asked",))
        for place in (self._card.set_halign, self._card.set_valign):
            place(Gtk.Align.CENTER)
        self._card.set_hexpand(True)
        self._card.set_vexpand(True)
        self.append(self._card)
        self._times, self._timer = 0, 0
        elsewhere = Gtk.GestureClick(button=0)
        elsewhere.connect("pressed", self._pressed)
        self.add_controller(elsewhere)
        self.connect("unmap", lambda _: self._calm())

    def focus(self) -> None:
        """The first answer is the prudent one."""
        self._buttons[0].grab_focus()

    def because(self, reason: str) -> None:
        """The reason can change while the question waits: a cable is pulled out."""
        self._reason.set_label(reason)

    def alarm(self) -> None:
        self._calm()
        self._times += 1
        self._card.set_css_classes(["asked", "alarm", f"shake-{self._times % 2}"])  # another name, or it would not shake again
        self._timer = GLib.timeout_add(LIGHT, self._calm)

    def _pressed(self, _: Gtk.GestureClick, _times: int, x: float, y: float) -> None:
        if self.pick(x, y, Gtk.PickFlags.DEFAULT) is self:  # the veil, and not the question on it
            self.alarm()

    def _calm(self) -> bool:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self._card.set_css_classes(["asked"])
        return False
