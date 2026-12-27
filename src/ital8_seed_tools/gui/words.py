"""Pages that show words and passwords, check their copy and let the user type a seed (§6.7).

Nothing moves here and nothing plays: these are the pages that count.
"""

import math
from dataclasses import dataclass

import cairo
import segno
from gi.repository import GLib, Gtk

from ..base.messages import printable, text
from ..layers import fingerprint
from ..seed import extract, sources
from ..seed.password import CODE, grouped
from . import board, clipboard
from .crossroads import way_back
from .page import FormPage
from .table import BoardPage
from .themes import Theme
from .widgets import HORIZONTAL, bar_button, box, button, caption, clear, label, menu, password_entry, rename, text_entry

SHOW_SECONDS, QR_SECONDS, MORE_SECONDS = 60, 10, 120  # the last one only for those who ask for it
CHECKED_WORDS = 3
MAX_SUGGESTIONS = 6


@dataclass(frozen=True)
class Note:
    """The strip above the words; `tone` is the colour of its edge: accent, good or stop."""

    statement: str
    detail: str
    tone: str = "accent"

    def colour(self, theme: Theme) -> str:
        return theme.good if self.tone == "good" else getattr(theme, self.tone)[0]


def draw_words(c, theme: Theme, count: int, words: list[str] | None) -> None:
    """Numbered tiles, read down each column; covered when there are no words to show."""
    rows, height, gap, size = (4, 62, 18, 23) if count <= 12 else (6, 46, 10, 18.5)
    columns = max(1, math.ceil(count / rows))
    width = (864 - 14 * (columns - 1)) / columns
    for index in range(count):
        x, y = 48 + index // rows * (width + 14), 158 + index % rows * (height + gap)
        middle = y + height / 2
        board.panel(c, x, y, width, height, theme.hollow, 10)
        board.write(c, str(index + 1), x + 22, middle, size * 0.68, theme.muted, bold=True)
        if words:
            board.write(c, printable(words[index]), x + 48, middle, size, theme.text, bold=True, align=0)
        else:
            board.panel(c, x + 48, middle - 4, min(width - 72, 200), 8, theme.edge, 4)


def draw_code(c, theme: Theme, words: list[str], kind: str) -> None:
    """The numbers of the words, as a standard SeedQR (numeric mode, error correction L), or the words themselves (R-EST-1)."""
    code = segno.make(extract.CODES[kind](words), error="l", boost_error=False, micro=False)
    matrix = [bytes(row) for row in code.matrix_iter(scale=1, border=4)]
    side = 336 / len(matrix)
    board.panel(c, 48, 158, 336, 336, "#ffffff", 6)
    c.new_path()
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                c.rectangle(48 + x * side, 158 + y * side, side, side)
    c.set_antialias(cairo.ANTIALIAS_NONE)
    board.fill(c, "#000000")
    c.set_antialias(cairo.ANTIALIAS_DEFAULT)
    below = board.paragraph(c, text(f"gui.words.code.{kind}", count=len(words)), 420, 180, 480, 16, theme.text)
    board.paragraph(c, text("gui.words.no-photos"), 420, below + 14, 480, 16, theme.text, bold=True)


class WordsPage(BoardPage):
    """Covered until asked, then covered again at the end of a silent countdown, or on request (R-EST-1).

    With a code there are other ways of looking, all offered from the start, each with its own time.

    If the copy on paper is checked, the outcome takes the place of the note: it matters more.
    """

    def __init__(self, title: str, words: list[str], note: Note, next_label: str, with_qr: bool = False, seen: bool = False,
                 outcome: Note | None = None) -> None:
        super().__init__(title)
        self.seen = seen  # at least once: only then one can go on
        self._words, self._note, self._outcome, self._with_qr = words, note, outcome, with_qr
        self._count = len(words)
        self._shown, self._code = False, ""  # which code takes the place of the words, if any
        self._timer = self._left = 0
        self._check: Gtk.Widget | None = None
        self._more = self.action(text("gui.words.more"), self._stay, note=text("gui.words.more-note", seconds=MORE_SECONDS))
        self._cover = self.action(text("gui.words.uncover"), lambda: self.cover() if self._shown and not self._code else self.uncover())
        self._codes = menu(text("gui.words.qr"), [(text(f"gui.words.codes.{kind}"), lambda kind=kind: self.uncover(kind)) for kind in extract.CODES], "piece")
        self.actions.append(self._codes)
        self._hide = self.action(text("gui.words.cover"), self.cover)
        self.next(self.finish, next_label)
        self._arrange()

    def offer_check(self, control: Gtk.Widget) -> None:
        self._check = control
        self.actions.insert_child_after(control, self._hide)
        self._arrange()

    def uncover(self, code: str = "") -> None:
        self.seen = self._shown = True
        self._code, self._outcome = code, None
        self._count_from(QR_SECONDS if code else SHOW_SECONDS)
        self._arrange()

    def _stay(self) -> None:
        self._count_from(MORE_SECONDS)
        self.area.queue_draw()

    def _count_from(self, seconds: int) -> None:
        """Starts again, so that the first second is a whole one."""
        if self._timer:
            GLib.source_remove(self._timer)
        self._left, self._timer = seconds, GLib.timeout_add(1000, self._second)

    def cover(self) -> None:
        self._shown, self._code = False, ""
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self._arrange()

    def closed(self) -> None:
        self.cover()
        self._words = []  # the page may stay in memory for a while: the words do not (R-AMB-5)

    def _arrange(self) -> None:
        self.default.set_sensitive(self.seen)
        words = self._shown and not self._code
        rename(self._cover, text("gui.words.cover" if words else "gui.words.plain" if self._with_qr else "gui.words.uncover"))
        self._codes.set_visible(self._with_qr and not self._code)
        self._hide.set_visible(bool(self._code))
        self._more.set_visible(self._shown)
        if self._check:
            self._check.set_visible(self.seen)
        self.area.queue_draw()

    def _second(self) -> bool:
        self._left -= 1
        self.area.queue_draw()
        if self._left > 0:
            return True
        self._timer = 0  # ends by itself
        self.cover()
        return False

    def draw(self, c, theme: Theme) -> None:
        note = self._outcome or self._note
        board.panel(c, 48, 76, 864, 62, theme.hollow, 14)
        board.panel(c, 48, 76, 6, 62, note.colour(theme), 3)
        board.write(c, note.statement, 72, 96, 16.5, theme.text, bold=True, align=0, room=828)
        board.write(c, note.detail, 72, 119, 14.5, theme.muted, align=0, room=828)
        if self._code:
            draw_code(c, theme, self._words, self._code)
        else:
            self.draw_words(c, theme)
        board.write(c, text("gui.words.by-itself" if self._shown else "gui.words.covered"), 48, 509, 13.5, theme.muted, align=0)
        if self._shown:  # the time left, in the corner: only numbers, no sound
            board.panel(c, 836, 22, 76, 44, theme.hollow, 12)
            board.write(c, str(self._left), 874, 44, 25, theme.text, bold=True)

    def draw_words(self, c, theme: Theme) -> None:
        draw_words(c, theme, self._count, self._words if self._shown else None)


class SeedPage(WordsPage):
    """The words of a seed. Finishes with nothing, with "back", or with how many words to check."""

    leave = "quit"

    def __init__(self, title: str, seed: list[str], note: Note, can_go_back: bool = False, damaged: bool = False,
                 seen: bool = False, outcome: Note | None = None) -> None:
        self._back: Gtk.Widget | None = None
        self._copy: Gtk.Button | None = None
        super().__init__(title, seed, note, text("gui.words.done"), with_qr=not damaged, seen=seen, outcome=outcome)
        clipboard.when_over = self._returned
        self.actions.add_css_class("crowded")  # there are many buttons, and even the smallest window must hold them
        self.actions.set_spacing(7)
        self._fingerprint = "" if damaged else fingerprint.of_words(seed)
        if can_go_back:
            self._back = way_back(self, "back")
            self.actions.reorder_child_after(self._back, None)
        if not damaged:
            self.offer_check(menu(text("gui.words.check"), [
                (text("gui.words.check-some"), lambda: self.finish(CHECKED_WORDS)),
                (text("gui.words.check-all"), lambda: self.finish(len(seed)))], "piece"))
        self._copy = bar_button(text("gui.words.copy"), self._lend, note=text("gui.words.copy-note"))
        self.actions.insert_child_after(self._copy, self._hide)
        self._arrange()

    def _lend(self) -> None:
        """Without having to show them. Whoever copies the words has them, so it counts as having seen them (R-EST-6)."""
        if clipboard.lent():
            clipboard.take_back()
            return
        clipboard.lend(" ".join(self._words))
        self.seen, self._outcome = True, Note(text("gui.words.copied", seconds=clipboard.SECONDS), text("gui.words.copied-detail"))
        self._arrange()

    def _returned(self) -> None:
        self._outcome = Note(text("gui.words.returned"), text("gui.words.returned-detail"))
        self._arrange()

    def closed(self) -> None:
        super().closed()
        clipboard.when_over = None  # the words stay for the time that was promised: they are needed in another window

    def _arrange(self) -> None:
        super()._arrange()
        if self._copy:
            lent = clipboard.lent()
            rename(self._copy, text("gui.words.take-back" if lent else "gui.words.copy"), text("gui.words.take-back-note" if lent else "gui.words.copy-note"))
        if self._back:  # first the words are covered; and there would be no room for so many buttons
            self._back.set_visible(not self._shown)

    def draw(self, c, theme: Theme) -> None:
        super().draw(c, theme)
        if self._shown and self._fingerprint:
            board.write(c, text("cli.fingerprint", fingerprint=self._fingerprint), 912, 509, 13.5, theme.muted, align=1)


class SecretPage(WordsPage):
    """What closes the crypt, as eight words or as a code: the copy can be checked while it is still known (R-PWD-4)."""

    def __init__(self, kind: str, secret: str, seen: bool = False, outcome: Note | None = None) -> None:
        self._kind = kind
        note = Note(text(f"gui.secret.{kind}"), text(f"gui.secret.{kind}-detail"))
        shown = grouped(secret) if kind == CODE else secret.split()
        super().__init__(text("gui.secret.title"), shown, note, text("gui.secret.close"), seen=seen, outcome=outcome)
        self.offer_check(bar_button(text("gui.words.check"), lambda: self.finish("check")))

    def draw_words(self, c, theme: Theme) -> None:
        if self._kind != CODE:
            super().draw_words(c, theme)
            return
        for number in range(self._count):
            x = 60 + number * 284
            board.panel(c, x, 226, 272, 92, theme.hollow, 16)
            if self._shown:
                board.write(c, self._words[number], x + 136, 272, 42, theme.text, bold=True)
            else:
                board.panel(c, x + 46, 267, 180, 10, theme.edge, 5)
        board.write(c, text("gui.secret.letters"), 480, 372, 15, theme.muted, room=864)


class RetypePage(FormPage):
    """The secret again, read from the paper: a mistake can still be corrected. Finishes with what was typed, or nothing."""

    def __init__(self) -> None:
        super().__init__(text("gui.retype.title"), text("gui.retype.intro"))
        self._entry = password_entry()
        self._entry.connect("activate", lambda _: self._done())
        self.add(self._entry)
        self.action(text("gui.retype.back"), lambda: self.finish(None))
        self.next(self._done, text("gui.check.verify"))

    def _done(self) -> None:
        if self._entry.get_text():
            self.finish(self._entry.get_text())

    def shown(self) -> None:
        self._entry.grab_focus()


class CheckPage(FormPage):
    """Some of the words, or all, typed from the written copy; the result is the wrong positions (R-EST-2)."""

    def __init__(self, words: list[str], count: int) -> None:
        super().__init__(text("gui.check.title"), text("gui.check.intro"))
        self._words, self._positions = words, sources.positions(len(words), count)
        self._entries = [text_entry() for _ in self._positions]
        rows = 6 if count > 12 else 4
        grid = Gtk.Grid(column_spacing=18, row_spacing=6 if count > 12 else 10, halign=Gtk.Align.START)
        for index, (position, entry) in enumerate(zip(self._positions, self._entries)):
            entry.set_width_chars(8)  # the longest words of the list
            entry.connect("activate", lambda _, index=index: self._entered(index))
            some = count == CHECKED_WORDS
            number = caption(text("gui.check.word", number=position + 1) if some else f"{position + 1}.", "strong", width=90 if some else 24)
            grid.attach(box(HORIZONTAL, number, entry), index // rows, index % rows, 1, 1)
        self.add(grid)
        self.action(text("gui.check.back"), lambda: self.finish(None))
        self.next(self._done, text("gui.check.verify"))

    def _entered(self, index: int) -> None:
        if index + 1 < len(self._entries):
            self._entries[index + 1].grab_focus()
        else:
            self._done()

    def _done(self) -> None:
        typed = [entry.get_text().strip().lower() for entry in self._entries]
        if "" in typed:
            self._entries[typed.index("")].grab_focus()
        else:
            self.finish([position for position, word in zip(self._positions, typed) if word != self._words[position]])

    def closed(self) -> None:
        self._words = []

    def shown(self) -> None:
        self._entries[0].grab_focus()


def word_grid(words: list[str], columns: int = 4) -> Gtk.Grid:
    """Words already typed, read down each column."""
    grid = Gtk.Grid(row_spacing=8, column_spacing=36, css_classes=["card"], halign=Gtk.Align.START)
    rows = -(-len(words) // columns)
    for index, word in enumerate(words):
        grid.attach(caption(f"{index + 1:2}. {word}", "strong"), index // rows, index % rows, 1, 1)
    return grid


class EnterWordsPage(FormPage):
    """An existing seed, one word at a time, completed from the BIP39 list (§9)."""

    def __init__(self) -> None:
        super().__init__(text("gui.enter.title"), text("gui.enter.intro"))
        self._words: list[str] = []
        self._entry = text_entry(text("gui.enter.placeholder"))
        self._entry.connect("changed", lambda _: self._suggest())
        self._entry.connect("activate", lambda _: self._accept())
        self._suggestions = box(HORIZONTAL)
        self._suggestions.set_size_request(-1, 34)
        self._holder = Gtk.Box()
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
            self._suggestions.append(button(word, lambda word=word: self._append(word), "small"))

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

    def closed(self) -> None:
        self._words = []
        clear(self._holder)
        clear(self._suggestions)

    def shown(self) -> None:
        self._entry.grab_focus()
