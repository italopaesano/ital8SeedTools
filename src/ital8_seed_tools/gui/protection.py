"""Pages that choose the layers, collect their passwords and test them (§9, §7.5)."""

from dataclasses import dataclass

from gi.repository import Gtk

from .. import archive, detect, kdf
from ..assurance import Assurance
from ..errors import I8stError
from ..messages import text
from .page import Page
from .widgets import HORIZONTAL, box, button, caption, check, label, password_entry, rows, sentence, text_entry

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


class OptionsPage(Page):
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


class NewPasswordPage(Page):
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


class ContainerPage(Page):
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


class RecoveryTestPage(Page):
    """All the passwords again, from the written copy, before any file exists (R-PROVA-1)."""

    allows_recall = False

    def __init__(self, layers: list[str], problem: str = "") -> None:
        super().__init__(text("gui.test.title"), text("gui.test.intro"), problem)
        self._entries: dict[str, Gtk.PasswordEntry] = {}
        for layer in layers:
            entry = self._entries[layer] = password_entry()
            entry.connect("activate", lambda _: self._done())
            self.add(box(HORIZONTAL, caption(text(f"gui.test.{layer}"), width=230), entry))
        if detect.ENVELOPE in layers:
            self.action(text("gui.test.show-again"), lambda: self.finish(SHOW_AGAIN))
        self.next(self._done, text("gui.test.run"))

    def _done(self) -> None:
        empty = [entry for entry in self._entries.values() if not entry.get_text()]
        if empty:
            empty[0].grab_focus()
        else:
            self.finish({layer: entry.get_text() for layer, entry in self._entries.items()})

    def shown(self) -> None:
        next(iter(self._entries.values())).grab_focus()


class LayerPasswordPage(Page):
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


class RecipePage(Page):
    """What the recipe may say besides the chain (R-RIC-4)."""

    def __init__(self, with_fingerprint: bool) -> None:
        super().__init__(text("gui.recipe.title"), text("gui.recipe.intro"))
        self._fingerprint = check(text("gui.recipe.fingerprint"))
        self._location = text_entry(text("gui.recipe.location-hint"), private=False)
        if with_fingerprint:
            self.add(self._fingerprint)
        self.add(label(text("gui.recipe.location")), self._location)
        self.next(lambda: self.finish((self._fingerprint.get_active(), self._location.get_text().strip() or None)))


class CreditsPage(Page):
    """Credit of each source and level reached, before showing anything (R-CON-1, R-CON-2)."""

    def __init__(self, result: Assurance, sources: list[str], next_label: str) -> None:
        super().__init__(text("gui.credits.title"), text("gui.credits.intro", target=result.target))
        lines = [(text("source.kernel-first"), text("gui.credits.bits", bits=result.kernel))]
        for source in dict.fromkeys(sources):
            bits = 0 if source == "kernel" else result.hardware
            lines.append((sentence(text(f"source.{source}")), text("gui.credits.bits", bits=bits)))
        lines.append((text("gui.credits.dice"), text("gui.credits.bits", bits=int(result.dice))))
        lines.append((text("gui.credits.human"), text("gui.credits.bits", bits=0)))
        self.add(rows(lines), label(text(f"gui.credits.{result.level}"), "level"))
        proceed = self.next(self.finish, next_label)
        if result.missing and result.level != "complete":
            missing = ", ".join(text(f"missing.{item}") for item in result.missing)
            self.add(label(text("gui.credits.missing", missing=missing), "warning"))
            accept = check(text("gui.accept"))
            accept.connect("toggled", lambda widget: proceed.set_sensitive(widget.get_active()))
            proceed.set_sensitive(False)
            self.add(accept)


class FinishPage(Page):
    """Outcome of the session; the secrets have already been overwritten (R-GUI-4)."""

    allows_recall = False
    can_cancel = False

    def __init__(self, outcome: list[tuple[str, str]], notes: list[str]) -> None:
        super().__init__(text("gui.finish.title"), text("gui.finish.intro"))
        if outcome:
            self.add(rows(outcome))
        self.add(*(label(note, "warning") for note in notes))
        self.add(label(text("gui.finish.power-off"), "good"))
        for key in ("quit", "again"):
            self.actions.append(button(text(f"gui.finish.{key}"), lambda key=key: self.finish(key)))
        self.next(lambda: self.finish("power-off"), text("gui.finish.power-off-now"))
