"""Chooses files inside the window. The GTK dialog would record the names of recent files."""

import os
from collections.abc import Callable

from gi.repository import GLib, Gtk, Pango

from .. import archive, outfile
from ..errors import I8stError, UsageError
from ..messages import printable, text
from . import removable
from .page import FormPage
from .widgets import HORIZONTAL, VERTICAL, box, button, caption, clear, label, text_entry

REFRESH_SECONDS = 2


def human_size(size: int) -> str:
    for unit in ("B", "KiB", "MiB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GiB"


def _row(name: str, detail: str, folder: bool, *extra: Gtk.Widget) -> Gtk.ListBoxRow:
    first = Gtk.Label(label=printable(name), xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.MIDDLE,
                      css_classes=["strong"] if folder else [])
    return Gtk.ListBoxRow(child=box(HORIZONTAL, first, caption(detail, "note"), *extra))


class Browser(Gtk.Box):
    """Places on the left (USB sticks first), content of the current folder on the right."""

    def __init__(self, picked: Callable[[str], None], folder_changed: Callable[[str], None], suffixes: tuple[str, ...] = ()) -> None:
        super().__init__(spacing=14)
        self._picked, self._folder_changed, self._suffixes = picked, folder_changed, suffixes
        self._has_disks = removable.available()
        self._sticks: list[removable.Stick] | None = None
        self.folder = os.path.expanduser("~")
        self._places = Gtk.ListBox(css_classes=["list", "card"], width_request=220, activate_on_single_click=True,
                                   selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        self._places.connect("row-activated", lambda _, row: self._open_place(row.get_index()))
        self._entries = Gtk.ListBox(css_classes=["list"], activate_on_single_click=True)
        self._entries.connect("row-activated", lambda _, row: self._activated(row.get_index()))
        self._entries.connect("row-selected", lambda _, row: row and self._highlighted(row.get_index()))
        self._names: list[tuple[str, bool]] = []
        self._path = caption("", "note")
        self._path.set_ellipsize(Pango.EllipsizeMode.START)
        self._path.set_max_width_chars(40)
        self.message = label("", "note")
        scroll = Gtk.ScrolledWindow(child=self._entries, hexpand=True, vexpand=True, height_request=190, css_classes=["card"])
        self.append(self._places)
        self.append(box(VERTICAL, self._path, scroll, self.message, spacing=8))
        self._timer = 0

    def start(self) -> None:
        self._refresh_places()
        self.go(self.folder)
        self._timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._refresh_places)

    def stop(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _refresh_places(self) -> bool:
        try:
            sticks = removable.sticks() if self._has_disks else []
        except GLib.Error:
            sticks = []
        if sticks != self._sticks:
            self._sticks = sticks
            clear(self._places)
            for stick in sticks:
                eject = [button(text("gui.files.eject"), lambda stick=stick: self._eject(stick), "small")]
                self._places.append(_row(stick.label, human_size(stick.size), True, *(eject if stick.mount_point else [])))
            if not sticks:
                self._places.append(_row(text("gui.files.no-sticks"), "", False))
            self._places.append(_row(text("gui.files.home"), "", True))
            self._places.append(_row(text("gui.files.root"), "", True))
        return True

    def _open_place(self, index: int) -> None:
        self.message.set_label("")
        places = max(len(self._sticks), 1)
        if index < len(self._sticks):
            try:
                self.go(removable.mount(self._sticks[index]))
            except OSError as error:
                self.message.set_label(text("gui.files.mount-failed", reason=str(error)))
        elif index == places:
            self.go(os.path.expanduser("~"))
        elif index == places + 1:
            self.go("/")

    def _eject(self, stick: removable.Stick) -> None:
        """Frees the port for another stick: backup and recipe may need the same one."""
        try:
            if os.path.commonpath([self.folder, stick.mount_point]) == stick.mount_point:
                self.go(os.path.expanduser("~"))
            removable.unmount(stick)
            self.message.set_label(text("gui.files.ejected", name=stick.label))
        except OSError as error:
            self.message.set_label(text("gui.files.mount-failed", reason=str(error)))
        self._refresh_places()

    def go(self, folder: str) -> None:
        try:
            with os.scandir(folder) as found:
                visible = [entry for entry in found if not entry.name.startswith(".")]
            folders = sorted((e.name for e in visible if e.is_dir()), key=str.lower)
            files = sorted(((e.name, e.stat().st_size) for e in visible if e.is_file()), key=lambda f: f[0].lower())
        except OSError as error:
            self.message.set_label(text("gui.files.unreadable", reason=error.strerror))
            return
        if self._suffixes:
            files = [file for file in files if file[0].lower().endswith(self._suffixes)]
        self.folder = os.path.abspath(folder)
        self._path.set_label(printable(self.folder))
        clear(self._entries)
        self._names = [("..", True)] if self.folder != "/" else []
        self._names += [(name, True) for name in folders] + [(name, False) for name, _ in files]
        if self.folder != "/":
            self._entries.append(_row(text("gui.files.up"), "", True))
        for name in folders:
            self._entries.append(_row(name, text("gui.files.folder"), True))
        for name, size in files:
            self._entries.append(_row(name, human_size(size), False))
        self._folder_changed(self.folder)

    def _activated(self, index: int) -> None:
        name, folder = self._names[index]
        if folder:
            self.go(os.path.join(self.folder, name))

    def _highlighted(self, index: int) -> None:
        """A file is chosen as soon as it is highlighted: the two can never disagree."""
        name, folder = self._names[index]
        if not folder:
            self._picked(os.path.join(self.folder, name))


class OpenPage(FormPage):
    """Chooses an existing file; `verify` returns what the path needs, or refuses the file."""

    def __init__(self, title: str, intro: str, verify: Callable[[str], object] = lambda path: path,
                 suffixes: tuple[str, ...] = (), skip: str | None = None, problem: str = "") -> None:
        super().__init__(title, intro, problem)
        self._verify, self._selected = verify, None
        self._browser = Browser(self._select, lambda _: self._select(None), suffixes)
        self._choice = label(text("gui.files.none"), "strong")
        self.add(self._browser, self._choice)
        if skip:
            self.action(skip, lambda: self.finish(None))
        self._next = self.next(lambda: self.finish(self._selected))
        self._next.set_sensitive(False)

    def _select(self, path: str | None) -> None:
        self._selected = None
        self.problem("")
        self._choice.set_label(text("gui.files.chosen", name=os.path.basename(path)) if path else text("gui.files.none"))
        if path:
            try:
                self._selected = self._verify(path)
            except I8stError as error:
                self.problem(str(error))
            except OSError as error:
                self.problem(text("gui.files.unreadable", reason=error.strerror))
        self._next.set_sensitive(self._selected is not None)

    def shown(self) -> None:
        self._browser.start()

    def closed(self) -> None:
        self._browser.stop()
        self._selected = None  # it can be the content of a file to protect (R-AMB-5)


class SavePage(FormPage):
    """Chooses a folder and a name for a new file. No file is ever overwritten: if the name is taken, a free one is proposed.

    `written` lists all the files that go with a name, or refuses it.
    """

    def __init__(self, title: str, intro: str, name: str, problem: str = "", folder: str | None = None, can_go_back: bool = False,
                 written: Callable[[str], list[str]] = outfile.alone) -> None:
        super().__init__(title, intro, problem)
        self.problem_first()
        self._wanted = self._proposed = name
        self._written = written
        self._browser = Browser(lambda path: self._name.set_text(printable(os.path.basename(path))), self._propose)
        if folder:
            self._browser.folder = folder
        self._name = text_entry(private=False)
        self._name.set_text(name)
        self._name.connect("activate", lambda _: self._done())
        self._taken = label("", "note")
        self._taken.set_visible(False)
        self.add(self._browser, box(HORIZONTAL, caption(text("gui.files.name")), self._name), self._taken)
        if can_go_back:
            self.action(text("gui.intro.back"), self.finish)
        self.next(self._done, text("gui.files.save"))

    def _propose(self, folder: str) -> None:
        """In every folder a name that is free there, unless the user has written another one."""
        if self._name.get_text() != self._proposed:
            return
        try:
            self._proposed = outfile.free_name(folder, self._wanted, self._written)
        except I8stError:  # not a name for this file: `_done` says why
            return
        self._name.set_text(self._proposed)
        self._taken.set_label(text("gui.files.taken", name=self._wanted, free=self._proposed))
        self._taken.set_visible(self._proposed != self._wanted)

    def _done(self) -> None:
        try:
            name = archive.check_name(self._name.get_text().strip())
            path = os.path.join(self._browser.folder, name)
            for other in self._written(path):
                if os.path.lexists(other):
                    raise UsageError("file-exists", path=other)
        except I8stError as error:
            self.problem(str(error))
            return
        self.finish(path)

    def shown(self) -> None:
        self._browser.start()

    def closed(self) -> None:
        self._browser.stop()
