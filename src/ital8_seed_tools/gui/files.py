"""Pages that choose a file, or a place for a new one, inside the window."""

import os
from collections.abc import Callable

import cairo
from gi.repository import Gdk, Gtk

from ..base.errors import I8stError
from ..base.messages import printable, text
from ..layers import archive
from . import board
from .gallery import LARGE, PICTURES, Browser, Miniatures, is_plain_file, paint, place
from .page import FormPage
from .widgets import HORIZONTAL, VERTICAL, box, caption, label, text_entry

KEEP, OVERWRITE = "keep", "overwrite"


class OpenPage(FormPage):
    """Chooses an existing file; `verify` returns what the path needs, or refuses the file. A file can also be dropped on it."""

    suffixes: tuple[str, ...] = ()

    def __init__(self, title: str, intro: str, verify: Callable[[str], object] = lambda path: path, skip: str | None = None, problem: str = "",
                 folder: str | None = None) -> None:
        super().__init__(title, intro, problem)
        self.problem_first()
        self._verify, self._selected = verify, None
        self._miniatures = Miniatures()
        self._browser = Browser(self._select, lambda _: self._select(None), self.suffixes, self._go_on, self._miniatures)
        if folder:
            self._browser.folder = folder
        self._choice = label(text("gui.files.none"), "strong")
        self.arrange()
        if skip:
            self.action(skip, lambda: self.finish(None))
        self._next = self.next(self._go_on)
        self._next.set_sensitive(False)
        self._first_problem = problem
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("enter", lambda *_: self.waiting(True) or Gdk.DragAction.COPY)
        drop.connect("leave", lambda *_: self.waiting(False))
        drop.connect("drop", lambda _, files, *__: self._dropped(files.get_files()))
        self.add_controller(drop)

    def arrange(self) -> None:
        self.add(self._browser, self._choice)

    def waiting(self, something: bool) -> None:
        """Whether a file is being dragged over the page."""
        (self.add_css_class if something else self.remove_css_class)("dropping")

    def _dropped(self, files: list) -> bool:
        self.waiting(False)
        path = files[0].get_path() if files else None
        if self.finished or not path or not is_plain_file(path):
            self.problem(text("gui.files.not-dropped"))
            return False
        self._browser.find(os.path.abspath(path))
        return True

    def _go_on(self) -> None:
        if self._selected is not None:
            self.finish(self._selected)

    def _select(self, path: str | None) -> None:
        self._selected = None
        self.problem("" if path else self._first_problem)
        if path:
            self._first_problem = ""
            try:
                self._selected = self._verify(path)
            except I8stError as error:
                self.problem(str(error))
            except OSError as error:
                self.problem(text("gui.files.unreadable", reason=error.strerror))
        self.tell(path)
        self._next.set_sensitive(self._selected is not None)

    def tell(self, path: str | None) -> None:
        self._choice.set_label(text("gui.files.chosen", name=os.path.basename(path)) if path else text("gui.files.none"))

    def shown(self) -> None:
        self._browser.start()

    def closed(self) -> None:
        self._browser.stop()
        self._selected = None  # it can be the content of a file to protect (R-AMB-5)


class LookPage(OpenPage):
    """Chooses an image, seen large on the left before it is used. Finishes with its path; `verify` returns what to say of it."""

    suffixes = PICTURES

    def __init__(self, title: str, intro: str, verify: Callable[[str], str], problem: str = "", folder: str | None = None, back: str | None = None) -> None:
        self._path: str | None = None
        self._surface: cairo.ImageSurface | None = None
        super().__init__(title, intro, verify, back, problem, folder=folder or place("pictures"))

    def arrange(self) -> None:
        self._frame = Gtk.DrawingArea(width_request=244, height_request=176, vexpand=True)
        self._frame.set_draw_func(self._draw)
        self._choice.set_max_width_chars(28)
        left = box(VERTICAL, self._frame, self._choice, spacing=8)
        self.add(box(HORIZONTAL, left, self._browser, spacing=18))

    def waiting(self, something: bool) -> None:
        super().waiting(something)
        self._frame.queue_draw()

    def tell(self, path: str | None) -> None:
        self._path, self._surface = path, None
        name = printable(os.path.basename(path)) if path else ""
        if len(name) > 48:  # the preview must not take the room of the folder
            name = f"{name[:26]}…{name[-20:]}"
        self._choice.set_label(f"{name}\n{self._selected}" if self._selected else name or text("gui.files.none"))
        if path:
            self._miniatures.ask(path, LARGE, lambda surface: self._received(path, surface))
        self._frame.queue_draw()

    def _received(self, path: str, surface: cairo.ImageSurface | None) -> None:
        if path == self._path:
            self._surface = surface
            self._frame.queue_draw()

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        theme, over = self.theme, self.has_css_class("dropping")
        board.panel(c, 0, 0, width, height, theme.hollow, 14)
        if self._surface and not over:
            paint(c, self._surface, 8, 8, width - 16, height - 16)
            return
        board.rounded(c, 6, 6, width - 12, height - 12, 10)
        board.stroke(c, theme.accent[0] if over else theme.muted, 2.5 if over else 1.6, dash=(7, 6))
        if not self._path or over:
            board.write(c, text("gui.files.drop"), width / 2, height / 2 - 10, 16, theme.text, bold=True, room=width - 36)
            board.write(c, text("gui.files.drop-or"), width / 2, height / 2 + 13, 13, theme.muted, room=width - 36)

    def _go_on(self) -> None:
        if self._selected is not None:
            self.finish(self._path)

    def closed(self) -> None:
        super().closed()
        self._surface = None


class SavePage(FormPage):
    """Chooses a folder and a name for a new file."""

    def __init__(self, title: str, intro: str, name: str, problem: str = "", folder: str | None = None, can_go_back: bool = False) -> None:
        super().__init__(title, intro, problem)
        self.problem_first()
        self._browser = Browser(lambda path: self._name.set_text(printable(os.path.basename(path))), confirmed=lambda: self._done())
        if folder:
            self._browser.folder = folder
        self._name = text_entry(private=False)
        self._name.set_text(name)
        self._name.connect("activate", lambda _: self._done())
        self.add(self._browser, box(HORIZONTAL, caption(text("gui.files.name")), self._name))
        if can_go_back:
            self.action(text("gui.intro.back"), self.finish)
        self.next(self._done, text("gui.files.save"))

    def _done(self) -> None:
        try:
            name = archive.check_name(self._name.get_text().strip())
        except I8stError as error:
            self.problem(str(error))
            return
        self.finish(os.path.join(self._browser.folder, name))

    def shown(self) -> None:
        self._browser.start()

    def closed(self) -> None:
        self._browser.stop()


class TakenPage(FormPage):
    """There is already a file with that name: keep both, write over it, or go back. Never by distraction (R-PROVA-2)."""

    def __init__(self, taken: list[str], free: str) -> None:
        names = ", ".join(printable(os.path.basename(path)) for path in taken)
        super().__init__(text("gui.taken.title"))
        self.add(label(text("gui.taken.one" if len(taken) == 1 else "gui.taken.many", names=names, folder=os.path.dirname(taken[0])), "warning"),
                 label(text("gui.taken.lost"), "warning"))
        self.action(text("gui.taken.back"), self.finish)
        self.action(text("gui.taken.overwrite"), lambda: self.finish(OVERWRITE))
        self.default = self.action(text("gui.taken.keep"), lambda: self.finish(KEEP), "main", text("gui.taken.keep-note", name=free))

