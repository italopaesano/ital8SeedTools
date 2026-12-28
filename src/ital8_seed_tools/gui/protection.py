"""Pages that ask for passwords: to close the doors of the hideout, and to open them again (§9)."""

from gi.repository import Gtk

from ..base.errors import I8stError
from ..base.messages import text
from ..layers import archive, detect, kdf
from ..seed.password import CODE, OWN, OWN_LENGTH, OWN_VARIETY, WORDS, too_simple
from . import board
from .figures import explorer, lock, parchment
from .ground import CRYPT, STAGES
from .page import ChoicePage, FormPage
from .themes import Theme, piece
from .widgets import HORIZONTAL, box, caption, check, label, password_entry, rows, text_entry

# Recommended first; the others are for machines with little memory (R-WRAP-1).
STRENGTHS = [
    ("argon2id", {}), ("argon2id", {"memory_kib": 1048576}), ("argon2id", {"memory_kib": 524288}),
    ("scrypt", {}), ("scrypt", {"log2_n": 20}),
]


# --- closing -------------------------------------------------------------------------

def _draw_words(c, width: float, height: float, theme: Theme) -> None:
    for line in range(3):
        board.tile(c, 6 + line * 6, 12 + line * 13, 42, 11, theme.ivory, theme, depth=3, radius=4, shadow=False)


def _draw_code(c, width: float, height: float, theme: Theme) -> None:
    for place, letter in enumerate("7k"):
        board.tile(c, 5 + place * 27, 19, 24, 27, piece(*theme.machine), theme, depth=5, radius=6)
        board.write(c, letter, 17 + place * 27, 32, 16, "#ffffff", bold=True)


def _draw_own(c, width: float, height: float, theme: Theme) -> None:
    lock(c, 31, 37, 36, theme, piece(*theme.accent), striped=True)


class KindPage(ChoicePage):
    """What closes the crypt (R-PWD-1). With `offer_dice`, real dice can enter a generated password."""

    def __init__(self, offer_dice: bool, problem: str = "") -> None:
        pictures = {WORDS: _draw_words, CODE: _draw_code, OWN: _draw_own}
        super().__init__(text("gui.kind.title"), text("gui.kind.intro"), [
            (kind, text(f"gui.kind.{kind}"), text(f"gui.kind.{kind}-text")) for kind in pictures], pictures)
        self._dice = check(text("gui.kind.dice"))
        self._strength = Gtk.DropDown.new_from_strings([
            text(f"gui.kind.{name}", memory=kdf.memory_needed(name, {**kdf.DEFAULTS[name], **change}) / 2**30) for name, change in STRENGTHS])
        advanced = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        if offer_dice:
            advanced.append(self._dice)
        advanced.append(box(HORIZONTAL, caption(text("gui.kind.strength")), self._strength))
        self.add(expander := Gtk.Expander(label=text("gui.kind.advanced"), child=advanced, expanded=bool(problem)))
        self.problem(problem)
        if problem:  # what happened, and the way out of it, before anything else
            column = self._problem.get_parent()
            column.reorder_child_after(self._problem, column.get_first_child())
            self.body.reorder_child_after(expander, None)

    @property
    def dice(self) -> bool:
        return self._dice.get_active()

    @property
    def strength(self) -> tuple[str, dict]:
        name, change = STRENGTHS[self._strength.get_selected()]
        return name, {**kdf.DEFAULTS[name], **change}


class NewPasswordPage(FormPage):
    """A password chosen by the user, typed twice."""

    def __init__(self, title: str, intro: str) -> None:
        super().__init__(title, intro)
        self._first, self._second = password_entry(), password_entry()
        for name, entry in ((text("gui.password.first"), self._first), (text("gui.password.second"), self._second)):
            entry.connect("activate", lambda _: self._done())
            entry.connect("changed", lambda _: self._warn())
            self.add(box(HORIZONTAL, caption(name, width=170), entry))
        self.next(self._done)

    def _warn(self) -> None:
        self.problem("" if self._first.get_text().isascii() else text("cli.non-ascii"))

    def _done(self) -> None:
        first, second = self._first.get_text(), self._second.get_text()
        if not first:
            self._first.grab_focus()
        elif not second:
            self._second.grab_focus()
        elif first != second:
            self.problem(text("cli.different"))
        else:
            self.finish(first)

    def shown(self) -> None:
        self._first.grab_focus()


class OwnPasswordPage(NewPasswordPage):
    """For the crypt: a minimum length, and the truth about its strength, without green lights (R-PWD-1)."""

    def __init__(self) -> None:
        super().__init__(text("gui.secret.title"), text("gui.own.intro", least=OWN_LENGTH))
        self._count = label("", "strong")
        self.add(self._count, label(text("password.own-warning"), "warning"))
        self._first.connect("changed", lambda _: self._tell())
        self._tell()

    def _tell(self) -> None:
        count = len(self._first.get_text())
        self._count.set_label(text("gui.own.short" if count < OWN_LENGTH else "gui.own.enough", count=count, least=OWN_LENGTH))

    def _done(self) -> None:
        typed = self._first.get_text()
        if 0 < len(typed) < OWN_LENGTH or typed and too_simple(typed):
            self.problem(text("cli.short-password", least=OWN_LENGTH) if len(typed) < OWN_LENGTH else text("cli.simple-password", least=OWN_VARIETY))
            self._first.get_delegate().grab_focus_without_selecting()  # one goes on writing, instead of starting again
        else:
            super()._done()


class ContainerPage(FormPage):
    """7z or zip, and the name of the file inside (R-PACK)."""

    def __init__(self, name: str) -> None:
        super().__init__(text("gui.container.title"), text("gui.container.intro"))
        seven = check(text("gui.container.7z"), active=True)
        self._zip = check(text("gui.container.zip"), group=seven)
        self._name = text_entry(private=False)
        self._name.set_text(name)
        self.add(seven, self._zip, box(HORIZONTAL, caption(text("gui.container.name")), self._name))
        self.next(self._done)

    def _done(self) -> None:
        try:
            name = archive.check_name(self._name.get_text().strip())
        except I8stError as error:
            self.problem(str(error))
            return
        self.finish((detect.ZIP if self._zip.get_active() else detect.SEVEN_ZIP, name))


class RecipePage(FormPage):
    """What the map may say besides the doors (R-RIC-4)."""

    def __init__(self, with_fingerprint: bool) -> None:
        super().__init__(text("gui.recipe.title"), text("gui.recipe.intro"))
        self._fingerprint = check(text("gui.recipe.fingerprint"))
        self._location = text_entry(text("gui.recipe.location-hint"), private=False)
        if with_fingerprint:
            self.add(self._fingerprint)
        self.add(label(text("gui.recipe.location")), self._location)
        self.next(lambda: self.finish((self._fingerprint.get_active(), self._location.get_text().strip() or None)))


# --- opening again ----------------------------------------------------------------------

NEW, COPY, OLD = "new", "copy", "old"  # what one loses if the paper is wrong: nothing, the backup, everything


def _draw_now(c, width: float, height: float, theme: Theme) -> None:
    c.scale(1.25, 1.25)
    explorer(c, 20, 46, theme)


def _draw_later(c, width: float, height: float, theme: Theme) -> None:
    parchment(c, 8, 13, 46, 37, 4)
    board.mark(c, "✕", 31, 32, 20, theme.stop[0])


class BuriedPage(ChoicePage):
    """The program has forgotten everything: the treasure can only be seen by digging, now or another day (R-PROVA-1)."""

    leave, asks = "quit", False

    def __init__(self, saved: list[tuple[str, str]]) -> None:
        super().__init__(text("gui.buried.title"), text("gui.buried.intro"), [
            (key, text(f"gui.buried.{key}"), text(f"gui.buried.{key}-text")) for key in ("now", "later")], {"now": _draw_now, "later": _draw_later})
        self.body.prepend(rows(saved))


class DoorPage(FormPage):
    """The password of a door. If it is wrong nobody can help: the program does not know it (R-REC-2, R-REC-5).

    Finishes with what was typed, or with nothing: stop here, or start again.
    """

    def __init__(self, room: int, layer: str, problem: str, losing: str, kind: str = "") -> None:
        where = STAGES[room]
        super().__init__(text(f"gui.ground.{where}"), text(f"gui.door.{layer}"), text("gui.door.wrong", problem=problem) if problem else "")
        self._entry = password_entry()
        self._entry.connect("activate", lambda _: self._done())
        self.add(self._entry)
        if room == CRYPT and kind:
            self.add(label(text(f"gui.door.kind.{kind}"), "note"))
        if problem:  # first what happened, then what it means
            self._problem.get_parent().append(label(text(f"gui.door.lost.{losing}"), "warning"))
        if losing == OLD or problem:
            self.action(text("gui.door.stop" if losing == OLD else "gui.door.again"), lambda: self.finish(None))
        self.next(self._done, text(f"gui.door.open.{where}"))

    def _done(self) -> None:
        if self._entry.get_text():
            self.finish(self._entry.get_text())

    def shown(self) -> None:
        self._entry.grab_focus()


class FinishPage(FormPage):
    """Outcome of the session; the secrets have already been overwritten (R-GUI-4)."""

    leave, asks = "quit", False

    def __init__(self, outcome: list[tuple[str, str]], notes: list[str]) -> None:
        super().__init__(text("gui.finish.title"), text("gui.finish.intro"))
        if outcome:
            self.add(rows(outcome))
        self.add(*(label(note, "warning") for note in notes))
        self.add(label(text("gui.finish.memory"), "good"))
        self.next(self.finish, text("gui.finish.again"))
