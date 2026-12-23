"""Pages that choose the layers, collect their passwords and test them (§9, §7.5)."""

from dataclasses import dataclass

from gi.repository import Gtk

from .. import archive, detect, kdf
from ..errors import I8stError
from ..messages import text
from .page import FormPage
from .widgets import HORIZONTAL, box, caption, check, label, password_entry, rows, switch, text_entry

# Recommended first; the others are for machines with little memory (R-WRAP-1).
STRENGTHS = [
    ("argon2id", {}), ("argon2id", {"memory_kib": 1048576}), ("argon2id", {"memory_kib": 524288}),
    ("scrypt", {}), ("scrypt", {"log2_n": 20}),
]


@dataclass
class Options:
    inner: bool
    hide: bool
    container: bool
    dice: bool
    kdf_name: str
    params: dict


class OptionsPage(FormPage):
    """Which layers to apply: each one can be skipped, but not all of them."""

    def __init__(self, offer_dice: bool, hideable: bool, problem: str = "") -> None:
        super().__init__(text("gui.options.title"), text("gui.options.intro"))
        self._hideable = hideable  # the content itself, without the inner layer
        self._inner = check(text("gui.options.inner"), active=True)
        self._hide = check(text("gui.options.hide"))
        self._container = check(text("gui.options.container"))
        self._dice = check(text("gui.options.dice"))
        self.add(self._inner, self._hide, self._container)
        names = [
            text(f"gui.options.{name}", memory=kdf.memory_needed(name, {**kdf.DEFAULTS[name], **change}) / 2**30)
            for name, change in STRENGTHS
        ]
        self._strength = Gtk.DropDown.new_from_strings(names)
        advanced = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        if offer_dice:
            advanced.append(self._dice)
        advanced.append(box(HORIZONTAL, caption(text("gui.options.strength")), self._strength))
        self.add(Gtk.Expander(label=text("gui.options.advanced"), child=advanced, expanded=bool(problem)))
        self._next = self.next(self._done)
        for option in (self._inner, self._hide, self._container):
            option.connect("toggled", lambda _: self._update())
        self._update()
        if problem:
            self.problem(problem)

    def _update(self) -> None:
        inner = self._inner.get_active()
        if not inner and not self._hideable:
            self._hide.set_active(False)
        self._hide.set_sensitive(inner or self._hideable)
        self._next.set_sensitive(inner or self._hide.get_active() or self._container.get_active())
        self.problem("" if inner else text("gui.options.no-inner"))

    def _done(self) -> None:
        name, change = STRENGTHS[self._strength.get_selected()]
        self.finish(Options(
            self._inner.get_active(), self._hide.get_active(), self._container.get_active(),
            self._dice.get_active(), name, {**kdf.DEFAULTS[name], **change},
        ))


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


SHOW_AGAIN = object()
FULL, INNER, SKIP = "full", "inner", "skip"  # how much of the backup to test


class RecoveryTestPage(FormPage):
    """The passwords again, from the written copy: all of them, only the eight words, or none (R-PROVA-1).

    Finishes with the choice and what was typed, by layer.
    """

    allows_recall = False

    def __init__(self, layers: list[str], problem: str = "", chosen: str = FULL) -> None:
        super().__init__(text("gui.test.title"), text("gui.test.intro"), problem)
        self._modes = [FULL, INNER, SKIP] if detect.ENVELOPE in layers and len(layers) > 1 else [FULL, SKIP]
        self.add(switch([text(f"gui.test.{mode}") for mode in self._modes], self._modes.index(chosen), self._choose))
        self._entries: dict[str, Gtk.PasswordEntry] = {}
        self._lines: dict[str, Gtk.Box] = {}
        for layer in layers:
            entry = self._entries[layer] = password_entry()
            entry.connect("activate", lambda _: self._done())
            self._lines[layer] = box(HORIZONTAL, caption(text(f"gui.test.{layer}"), width=230), entry)
            self.add(self._lines[layer])
        self._skipping = label(text("gui.test.skipping"), "note")
        self.add(self._skipping)
        self._again = self.action(text("gui.test.show-again"), lambda: self.finish(SHOW_AGAIN))
        self.next(self._done)
        self._choose(self._modes.index(chosen))

    def _choose(self, index: int) -> None:
        self._mode = self._modes[index]
        for layer, line in self._lines.items():
            line.set_visible(self._mode == FULL or self._mode == INNER and layer == detect.ENVELOPE)
        self._skipping.set_visible(self._mode == SKIP)
        self._again.set_visible(self._mode != SKIP and detect.ENVELOPE in self._lines)
        self.shown()

    def _asked(self) -> dict[str, Gtk.PasswordEntry]:
        return {layer: entry for layer, entry in self._entries.items() if self._lines[layer].get_visible()}

    def _done(self) -> None:
        asked = self._asked()
        empty = [entry for entry in asked.values() if not entry.get_text()]
        if empty:
            empty[0].grab_focus()
        else:
            self.finish((self._mode, {layer: entry.get_text() for layer, entry in asked.items()}))

    def shown(self) -> None:
        for entry in list(self._asked().values())[:1]:
            entry.grab_focus()


class LayerPasswordPage(FormPage):
    """Password of a layer found while recovering; "stop here" delivers what is left (R-REC-5)."""

    def __init__(self, kind: str, problem: str = "") -> None:
        super().__init__(text(f"gui.open.{kind}.title"), text(f"gui.open.{kind}.intro"), problem)
        self._entry = password_entry()
        self._entry.connect("activate", lambda _: self._done())
        self.add(self._entry)
        self.action(text("gui.open.stop"), lambda: self.finish(None))
        self.next(self._done, text("gui.open.open"))

    def _done(self) -> None:
        if self._entry.get_text():
            self.finish(self._entry.get_text())

    def shown(self) -> None:
        self._entry.grab_focus()


class RecipePage(FormPage):
    """What the recipe may say besides the chain (R-RIC-4)."""

    def __init__(self, with_fingerprint: bool) -> None:
        super().__init__(text("gui.recipe.title"), text("gui.recipe.intro"))
        self._fingerprint = check(text("gui.recipe.fingerprint"))
        self._location = text_entry(text("gui.recipe.location-hint"), private=False)
        if with_fingerprint:
            self.add(self._fingerprint)
        self.add(label(text("gui.recipe.location")), self._location)
        self.next(lambda: self.finish((self._fingerprint.get_active(), self._location.get_text().strip() or None)))


class FinishPage(FormPage):
    """Outcome of the session; the secrets have already been overwritten (R-GUI-4)."""

    allows_recall = False
    leave, asks = "quit", False

    def __init__(self, outcome: list[tuple[str, str]], notes: list[str]) -> None:
        super().__init__(text("gui.finish.title"), text("gui.finish.intro"))
        if outcome:
            self.add(rows(outcome))
        self.add(*(label(note, "warning") for note in notes))
        self.add(label(text("gui.finish.memory"), "good"))
        self.next(self.finish, text("gui.finish.again"))
