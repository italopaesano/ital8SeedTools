"""Pages that show words, check their transcription and let the user type them (§6.7)."""

import segno
from gi.repository import GLib, Gtk

from .. import extract, sources
from ..messages import text
from .page import Page
from .widgets import HORIZONTAL, box, button, caption, clear, label, text_entry

SHOW_SECONDS = 120
CHECKED_WORDS = 3
MAX_SUGGESTIONS = 6


def word_grid(words: list[str], columns: int = 4) -> Gtk.Grid:
    """Numbered words, read down each column."""
    grid = Gtk.Grid(row_spacing=8, column_spacing=36, css_classes=["card"], valign=Gtk.Align.START)
    rows = -(-len(words) // columns)
    for index, word in enumerate(words):
        grid.attach(caption(f"{index + 1:2}. {word}", "words"), index // rows, index % rows, 1, 1)
    return grid


def seedqr(words: list[str]) -> Gtk.DrawingArea:
    """Standard SeedQR: numeric mode, error correction L, as in the SeedSigner specification."""
    digits = extract.seedqr_digits(words)
    code = segno.make(digits, error="l", mode="numeric", boost_error=False, micro=False)
    matrix = [bytes(row) for row in code.matrix_iter(scale=1, border=4)]

    def draw(_: Gtk.DrawingArea, context, width: int, height: int) -> None:
        cell = min(width, height) // len(matrix)
        context.set_source_rgb(1, 1, 1)
        context.paint()
        context.set_source_rgb(0, 0, 0)
        for y, row in enumerate(matrix):
            for x, dark in enumerate(row):
                if dark:
                    context.rectangle(x * cell, y * cell, cell, cell)
        context.fill()

    side = len(matrix) * 11
    area = Gtk.DrawingArea(width_request=side, height_request=side, halign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    return area


class WordsPage(Page):
    """Hidden until requested, then hidden again after two minutes or on request (R-EST-1)."""

    allows_recall = False

    def __init__(self, title: str, intro: str, words: list[str], next_label: str, with_qr: bool = False) -> None:
        super().__init__(title, intro)
        self._words, self._timer, self._left = words, 0, 0
        self._holder = Gtk.Box(halign=Gtk.Align.CENTER, height_request=290)
        self._status = label(text("gui.words.hidden"), "note")
        self._hide_button = button(text("gui.words.hide"), self.hide_words)
        controls = box(HORIZONTAL, button(text("gui.words.show"), lambda: self._reveal(word_grid(words))))
        if with_qr:
            controls.append(button(text("gui.words.show-qr"), lambda: self._reveal(seedqr(words), warn=True)))
        controls.append(self._hide_button)
        self.add(controls, self._holder, self._status)
        self._next = self.next(self.finish, next_label)
        self._next.set_sensitive(False)  # not before the words have been seen
        self._hide_button.set_sensitive(False)

    def _reveal(self, content: Gtk.Widget, warn: bool = False) -> None:
        self.hide_words()
        self._holder.append(content)
        self._left = SHOW_SECONDS
        self._photo_warning = text("gui.words.no-photos") + " " if warn else ""
        self._timer = GLib.timeout_add_seconds(1, self._tick)
        self._hide_button.set_sensitive(True)
        self._next.set_sensitive(True)
        self._show_time()

    def _show_time(self) -> None:
        self._status.set_label(self._photo_warning + text("gui.words.time-left", seconds=self._left))

    def _tick(self) -> bool:
        self._left -= 1
        if self._left > 0:
            self._show_time()
            return True
        self._timer = 0
        self.hide_words()
        return False

    def hide_words(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        clear(self._holder)
        self._hide_button.set_sensitive(False)
        self._status.set_label(text("gui.words.hidden"))

    def closed(self) -> None:
        self.hide_words()


class TranscriptionPage(Page):
    """Asks for three words in random positions; it cannot be skipped (R-EST-2, R-EST-3)."""

    allows_recall = False

    def __init__(self, words: list[str]) -> None:
        super().__init__(text("gui.check.title"), text("gui.check.intro"))
        self._expected, self._entries = [], []
        for position in sources.positions(len(words), CHECKED_WORDS):
            entry = text_entry()
            entry.connect("activate", lambda _: self._done())
            self._expected.append(words[position])
            self._entries.append(entry)
            self.add(box(HORIZONTAL, caption(text("gui.check.word", number=position + 1), width=130), entry))
        self.next(self._done, text("gui.check.verify"))

    def _done(self) -> None:
        typed = [entry.get_text().strip().lower() for entry in self._entries]
        if not all(typed):
            next(entry for entry in self._entries if not entry.get_text().strip()).grab_focus()
            return
        self.finish(typed == self._expected)

    def shown(self) -> None:
        self._entries[0].grab_focus()


class EnterWordsPage(Page):
    """An existing seed, one word at a time, completed from the BIP39 list (§9)."""

    def __init__(self) -> None:
        super().__init__(text("gui.enter.title"), text("gui.enter.intro"))
        self._words: list[str] = []
        self._entry = text_entry(text("gui.enter.placeholder"))
        self._entry.connect("changed", lambda _: self._suggest())
        self._entry.connect("activate", lambda _: self._accept())
        self._suggestions = box(HORIZONTAL)
        self._suggestions.set_size_request(-1, 46)
        self._holder = Gtk.Box(halign=Gtk.Align.CENTER)
        self._status = label("", "note")
        self.add(self._entry, self._suggestions, self._holder, self._status)
        self._undo = self.action(text("gui.enter.undo"), self._remove_last)
        self._next = self.next(lambda: self.finish(self._words))
        self._update()

    def _matches(self) -> list[str]:
        typed = self._entry.get_text().strip().lower()
        words = extract.wordlist()
        return [typed] if typed in words else [w for w in words if typed and w.startswith(typed)]

    def _suggest(self) -> None:
        clear(self._suggestions)
        for word in self._matches()[:MAX_SUGGESTIONS]:
            self._suggestions.append(button(word, lambda word=word: self._append(word)))

    def _accept(self) -> None:
        matches = self._matches()
        if len(matches) == 1:
            self._append(matches[0])
        elif not self._entry.get_text().strip() and self._next.get_sensitive():
            self.finish(self._words)
        elif not matches:
            self.problem(text("gui.enter.unknown"))

    def _append(self, word: str) -> None:
        if len(self._words) < 24:
            self._words.append(word)
        self._entry.set_text("")
        self._update()

    def _remove_last(self) -> None:
        self._words.pop()
        self._update()

    def _update(self) -> None:
        self.problem("")
        clear(self._holder)
        if self._words:
            self._holder.append(word_grid(self._words))
        count, valid = len(self._words), extract.is_valid(self._words)
        self._next.set_sensitive(valid)
        self._undo.set_sensitive(count > 0)
        state = "valid" if valid else "invalid" if count in extract.WORD_COUNTS else "partial"
        self._status.set_label(text(f"gui.enter.{state}", count=count))
        self._entry.grab_focus()

    def shown(self) -> None:
        self._entry.grab_focus()
