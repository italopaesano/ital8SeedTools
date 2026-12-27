"""The words of a seed in the clipboard: only if somebody asks for it, and only for a while (R-EST-6).

The clipboard belongs to every program. The desktop wants it to outlive the program it came from: GNOME reads it as soon as it
changes and puts its copy back afterwards, MATE asks for it when the program is closed. With both, the ordinary way leaves the
words there (measured on 2026-12-27). The tools that remember everything that has been copied read it at once too.

So the words are not handed over, they are given each time somebody pastes. Whoever asks in the first half second is a
program, not a person, and gets nothing; when the time is over, nobody gets anything any more.
"""

import time
from collections.abc import Callable

from gi.repository import Gdk, GLib, GObject

SECONDS = 60
HURRY = 0.5  # seconds: nobody can change window and paste in less


class Loan(GObject.Object):
    """What is given to whoever pastes."""

    def __init__(self, value: str) -> None:
        super().__init__()
        self.value, self.since = value, time.monotonic()


_loan: Loan | None = None
_timer = 0
when_over: Callable[[], None] | None = None  # whoever is showing that the words are in the clipboard


def _give(serializer: Gdk.ContentSerializer, *_: object) -> None:
    """GTK calls it when a program, this one or another, asks for the text."""
    loan = serializer.get_value()
    value = loan.value if time.monotonic() - loan.since >= HURRY else ""
    try:
        serializer.get_output_stream().write_all(value.encode("utf-8"), None)
        serializer.return_success()
    except GLib.Error as error:  # who asked has gone away
        serializer.return_error(error)


for kind in ("text/plain;charset=utf-8", "text/plain"):
    Gdk.content_register_serializer(Loan.__gtype__, kind, _give, None)


def lent() -> bool:
    return _loan is not None


def lend(value: str) -> None:
    global _loan, _timer
    take_back()
    _loan = Loan(value)
    secret = Gdk.ContentProvider.new_for_bytes("x-kde-passwordManagerHint", GLib.Bytes.new(b"secret"))  # « do not remember this »
    content = Gdk.ContentProvider.new_for_value(GObject.Value(Loan.__gtype__, _loan))
    Gdk.Display.get_default().get_clipboard().set_content(Gdk.ContentProvider.new_union([content, secret]))
    _timer = GLib.timeout_add(1000 * SECONDS, _time_is_over)


def _time_is_over() -> bool:
    global _timer
    _timer = 0  # ends by itself
    take_back()
    return False


def take_back() -> None:
    """At once, whatever window is being used: the system may refuse to empty the clipboard, but it has nothing to give."""
    global _loan, _timer
    if _timer:
        GLib.source_remove(_timer)
        _timer = 0
    if not _loan:
        return
    _loan.value, _loan = "", None
    clipboard = Gdk.Display.get_default().get_clipboard()
    if clipboard.is_local():
        clipboard.set_content(None)
    if when_over:
        when_over()
