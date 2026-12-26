"""Folders with icons and small pictures, inside the window. The GTK dialog would record the names of recent files."""

import math
import os
import queue
import re
import stat
import threading
import time
import unicodedata
from collections.abc import Callable

import cairo
from gi.repository import Gio, GLib, GObject, Gtk, Pango
from PIL import Image, ImageOps

from ..base.messages import printable, text
from ..layers.png import MAX_PIXELS
from . import board, removable
from .figures import PAPER, PAPER_EDGE
from .themes import Theme
from .widgets import HORIZONTAL, VERTICAL, box, button, caption, clear, label, menu, wrap

REFRESH_SECONDS = 2
PICTURES = (".png", ".jpg", ".jpeg")
SMALL, LARGE = 96, 640  # longest side of a miniature, and of the picture seen from close
PLACES = {"desktop": GLib.UserDirectory.DIRECTORY_DESKTOP, "documents": GLib.UserDirectory.DIRECTORY_DOCUMENTS,
          "downloads": GLib.UserDirectory.DIRECTORY_DOWNLOAD, "pictures": GLib.UserDirectory.DIRECTORY_PICTURES}


def human_size(size: int) -> str:
    for unit in ("B", "KiB", "MiB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GiB"


def place(name: str) -> str | None:
    """One of the usual folders of the user, if there is one."""
    folder = GLib.get_user_special_dir(PLACES[name])
    return folder if folder and os.path.isdir(folder) and folder != os.path.expanduser("~") else None


# --- miniatures ---------------------------------------------------------------------

def _shrink(path: str, side: int) -> cairo.ImageSurface | None:
    """A small copy, in memory only (R-AMB-3). Nothing but the two formats that can be used is ever decoded."""
    try:
        with open(path, "rb") as file, Image.open(file, formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                return None
            image.draft("RGB", (side, side))  # a JPEG can be read already smaller
            image = ImageOps.exif_transpose(image)
            image.thumbnail((side, side))
            image = image.convert("RGBA")
    except Exception:  # whatever is wrong with a stranger's file, it simply has no miniature
        return None
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, *image.size)
    pixels, target, stride = image.tobytes("raw", "BGRa"), surface.get_data(), surface.get_stride()
    for row in range(image.height):
        target[row * stride : row * stride + image.width * 4] = pixels[row * image.width * 4 : (row + 1) * image.width * 4]
    surface.mark_dirty()
    return surface


class Miniatures:
    """Made one at a time by a thread, the last asked first: they are the ones on the screen."""

    def __init__(self) -> None:
        self._asked: queue.LifoQueue = queue.LifoQueue()
        self._made: dict[tuple[str, int], cairo.ImageSurface | None] = {}
        self._working = False

    def ask(self, path: str, side: int, ready: Callable[[cairo.ImageSurface | None], None]) -> None:
        if (path, side) in self._made:
            ready(self._made[path, side])
            return
        self._asked.put((path, side, ready))
        if not self._working:
            self._working = True
            threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        while (wanted := self._asked.get()) is not None:
            path, side, ready = wanted
            GLib.idle_add(self._deliver, path, side, ready, _shrink(path, side), priority=GLib.PRIORITY_DEFAULT)

    def _deliver(self, path: str, side: int, ready: Callable, surface: cairo.ImageSurface | None) -> None:
        if self._working:
            self._made[path, side] = surface
            ready(surface)

    def forget(self) -> None:
        """What has not been made yet is not needed any more."""
        while not self._asked.empty():
            try:
                self._asked.get_nowait()
            except queue.Empty:
                return

    def stop(self) -> None:
        self.forget()
        if self._working:
            self._working = False
            self._asked.put(None)
        self._made.clear()


def paint(c, surface: cairo.ImageSurface, x: float, y: float, width: float, height: float) -> None:
    """As large as it can be in a space, without being enlarged."""
    scale = min(width / surface.get_width(), height / surface.get_height(), 1)
    c.save()
    c.translate(x + (width - surface.get_width() * scale) / 2, y + (height - surface.get_height() * scale) / 2)
    c.scale(scale, scale)
    c.set_source_surface(surface, 0, 0)
    c.paint()
    c.restore()


# --- icons --------------------------------------------------------------------------

def _draw_folder(c, x: float, y: float, theme: Theme) -> None:
    face, side = theme.accent
    board.panel(c, x + 6, y + 5, 24, 14, side, 4)
    board.panel(c, x + 6, y + 10, 56, 38, side, 5)
    board.panel(c, x + 6, y + 15, 56, 33, face, 5)


def _draw_sheet(c, x: float, y: float, name: str) -> None:
    board.polygon(c, PAPER, (x + 14, y + 2), (x + 43, y + 2), (x + 54, y + 13), (x + 54, y + 50), (x + 14, y + 50))
    board.polygon(c, PAPER_EDGE, (x + 43, y + 2), (x + 54, y + 13), (x + 43, y + 13))
    board.line(c, (x + 14, y + 2), (x + 43, y + 2), (x + 54, y + 13), (x + 54, y + 50), (x + 14, y + 50), (x + 14, y + 2))
    board.stroke(c, PAPER_EDGE, 1.4)
    kind = os.path.splitext(name)[1][1:5]
    if kind.isascii():
        board.write(c, kind.lower(), x + 34, y + 33, 12.5, "#3d2c1c", bold=True)


class Item(GObject.Object):
    """A file or a folder. The miniature arrives later, if there is one."""

    def __init__(self, folder: str, name: str, is_folder: bool, size: int = 0, changed: float = 0) -> None:
        super().__init__()
        self.path, self.name, self.is_folder, self.size, self.changed = os.path.join(folder, name), name, is_folder, size, changed

    @property
    def is_picture(self) -> bool:
        return not self.is_folder and self.name.lower().endswith(PICTURES)

    @property
    def description(self) -> str:
        """What the name alone does not say: how large it is, and when it was last changed."""
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.changed))
        return " · ".join([printable(self.name), *([] if self.is_folder else [human_size(self.size)]), when])


# --- in which order ------------------------------------------------------------------

def by_name(item: Item) -> list[tuple[int, int, str]]:
    """Capitals and accents do not count, and foto2 comes before foto10."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", item.name.casefold()) if not unicodedata.combining(c))
    return [(0, int(part), "") if part.isdecimal() else (1, 0, part) for part in re.split(r"(\d+)", plain) if part]


# A folder has neither a kind nor a size: there the order is by name.
MEASURES = {
    "name": by_name,
    "changed": lambda item: item.changed,
    "kind": lambda item: "" if item.is_folder else os.path.splitext(item.name)[1].casefold(),
    "size": lambda item: 0 if item.is_folder else item.size,
}
ORDERS = [("name", False), ("name", True), ("changed", True), ("changed", False), ("kind", False), ("kind", True), ("size", True), ("size", False)]


def in_order(items: list[Item], measure: str, reverse: bool) -> list[Item]:
    """Folders always come first; what is equal follows the name, from A to Z."""
    items = sorted(items, key=by_name)
    items.sort(key=MEASURES[measure], reverse=reverse)
    return sorted(items, key=lambda item: not item.is_folder)


class Tile(Gtk.Box):
    """Used again and again for the items that come into sight."""

    WIDE, HIGH = 104, 58

    def __init__(self, touched: Callable[[Item], None]) -> None:
        super().__init__(orientation=VERTICAL, spacing=3, css_classes=["tile"])
        self.item: Item | None = None
        self._surface: cairo.ImageSurface | None = None
        self._area = Gtk.DrawingArea(width_request=self.WIDE, height_request=self.HIGH)
        self._area.set_draw_func(self._draw)
        self._name = Gtk.Label(ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=12)
        self.append(self._area)
        self.append(self._name)
        touch = Gtk.GestureClick()
        touch.connect("released", lambda *_: self.item and touched(self.item))
        self.add_controller(touch)

    def show_item(self, item: Item, miniatures: Miniatures) -> None:
        self.item, self._surface = item, None
        self._name.set_label(printable(item.name))
        self.set_tooltip_text(item.description)
        if item.is_picture:
            miniatures.ask(item.path, SMALL, lambda surface: self._received(item, surface))
        self._area.queue_draw()

    def _received(self, item: Item, surface: cairo.ImageSurface | None) -> None:
        if self.item is item:
            self._surface = surface
            self._area.queue_draw()

    def _draw(self, _: Gtk.DrawingArea, c, width: int, height: int) -> None:
        root = self.get_root()
        if not self.item or not root:
            return
        x, y = (width - 68) / 2, (height - 52) / 2
        if self.item.is_folder:
            _draw_folder(c, x, y, root.theme)
        elif self._surface:
            paint(c, self._surface, 2, 1, width - 4, height - 2)
        else:
            _draw_sheet(c, x, y, self.item.name)


# --- the folders ----------------------------------------------------------------------

class Browser(Gtk.Box):
    """The usual places on top (USB sticks first), then the way to the folder, then what it holds.

    A click opens a folder and chooses a file; `confirmed` is for a double click on a file, or Enter.
    """

    order = ORDERS[0]  # the same for every folder, until the program is closed
    DOUBLE, NEAR = 0.6, 6  # seconds and pixels: the second click of who is used to two must not touch what has just appeared

    def __init__(self, picked: Callable[[str], None], moved: Callable[[str], None] = lambda _: None, suffixes: tuple[str, ...] = (),
                 confirmed: Callable[[], None] = lambda: None, miniatures: Miniatures | None = None) -> None:
        super().__init__(orientation=VERTICAL, spacing=8)
        self._picked, self._moved, self._suffixes, self._confirmed = picked, moved, suffixes, confirmed
        self._miniatures = miniatures or Miniatures()
        self._has_disks = removable.available()
        self._sticks: list[removable.Stick] | None = None
        self._opened_at, self._timer = 0.0, 0
        self._clicked, self._opened_by = (0.0, 0.0), (-99.0, -99.0)
        self.folder = os.path.expanduser("~")
        self._places = wrap(spacing=7)
        self._way = box(HORIZONTAL, spacing=2)
        self._eject = button(text("gui.files.eject"), self._eject_stick, "small")
        self._sorting = menu("", [(order_name(order), lambda order=order: self._sort(order)) for order in ORDERS], "small")
        self._sorting.set_label(order_name(self.order))
        self._sorting.set_tooltip_text(text("gui.files.order.title"))
        self._items = Gio.ListStore(item_type=Item)
        self._chosen = Gtk.SingleSelection(model=self._items, autoselect=False, can_unselect=True)
        self._chosen.connect("notify::selected-item", lambda *_: self._highlighted())
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", lambda _, cell: cell.set_child(Tile(self._touched)))
        factory.connect("bind", lambda _, cell: cell.get_child().show_item(cell.get_item(), self._miniatures))
        self._grid = Gtk.GridView(model=self._chosen, factory=factory, max_columns=12, css_classes=["gallery"])
        self._grid.connect("activate", lambda _, position: self._activated(self._items.get_item(position)))
        first = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        first.connect("pressed", self._pressed)
        self._grid.add_controller(first)
        self.message = label("", "note")
        self.message.set_visible(False)
        scroll = Gtk.ScrolledWindow(child=self._grid, hexpand=True, vexpand=True, height_request=176, css_classes=["card", "folder"],
                                    hscrollbar_policy=Gtk.PolicyType.NEVER)
        self._way.set_hexpand(True)
        self.append(self._places)
        self.append(box(HORIZONTAL, self._way, self._eject, self._sorting))
        self.append(scroll)
        self.append(self.message)

    def start(self) -> None:
        self._refresh_places()
        self.go(self.folder)
        self._timer = self._timer or GLib.timeout_add_seconds(REFRESH_SECONDS, self._refresh_places)

    def stop(self) -> None:
        self._miniatures.stop()
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _say(self, value: str) -> None:
        self.message.set_label(value)
        self.message.set_visible(bool(value))

    # --- places ---------------------------------------------------------------

    def _refresh_places(self) -> bool:
        try:
            sticks = removable.sticks() if self._has_disks else []
        except GLib.Error:
            sticks = []
        if sticks != self._sticks:
            self._sticks = sticks
            clear(self._places)
            for stick in sticks:
                self._places.append(button(printable(stick.label), lambda stick=stick: self._open_stick(stick), "small", "stick"))
            if not sticks:
                self._places.append(caption(text("gui.files.no-sticks"), "note"))
            home = os.path.expanduser("~")
            for name, folder in (("home", home), *((name, place(name)) for name in PLACES), ("root", "/")):
                if folder:
                    self._places.append(button(text(f"gui.files.{name}"), lambda folder=folder: self.go(folder), "small"))
            self._show_way()
        return True

    def _open_stick(self, stick: removable.Stick) -> None:
        try:
            self.go(removable.mount(stick))
        except OSError as error:
            self._say(text("gui.files.mount-failed", reason=str(error)))

    def _stick_here(self) -> removable.Stick | None:
        inside = lambda point: os.path.commonpath([self.folder, point]) == point
        return next((stick for stick in self._sticks or [] if stick.mount_point and inside(stick.mount_point)), None)

    def _eject_stick(self) -> None:
        """Frees the port for another stick: backup and recipe may need the same one."""
        if stick := self._stick_here():
            self.go(os.path.expanduser("~"))
            try:
                removable.unmount(stick)
                said = text("gui.files.ejected", name=stick.label)
            except OSError as error:
                said = text("gui.files.mount-failed", reason=str(error))
            self._refresh_places()
            self._say(said)

    def _show_way(self) -> None:
        """Each folder on the way here can be touched; only the last ones, if there are many."""
        clear(self._way)
        home, stick = os.path.expanduser("~"), self._stick_here()
        start, name = next(((point, name) for point, name in ((stick and stick.mount_point, stick and stick.label), (home, text("gui.files.home")))
                            if point and os.path.commonpath([self.folder, point]) == point), ("/", text("gui.files.root")))
        steps = [(start, name)]
        for part in filter(None, os.path.relpath(self.folder, start).split("/")):
            if part != ".":
                steps.append((os.path.join(steps[-1][0], part), part))
        if len(steps) > 4:
            steps[1:-2] = [(steps[-3][0], "…")]
        for number, (folder, name) in enumerate(steps):
            if number:
                self._way.append(caption("▸", "note"))
            step = button(printable(name), lambda folder=folder: self.go(folder), "step")
            step.get_child().set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            step.get_child().set_max_width_chars(22)
            self._way.append(step)
        self._eject.set_visible(bool(stick))

    # --- content ----------------------------------------------------------------

    def go(self, folder: str) -> None:
        try:
            with os.scandir(folder) as found:
                visible = [entry for entry in found if not entry.name.startswith(".")]
            items = [Item(os.path.abspath(folder), e.name, e.is_dir(), e.stat().st_size, e.stat().st_mtime) for e in visible if e.is_dir() or e.is_file()]
        except OSError as error:
            self._say(text("gui.files.unreadable", reason=error.strerror))
            return
        if self._suffixes:
            items = [item for item in items if item.is_folder or item.name.lower().endswith(self._suffixes)]
        self.folder = os.path.abspath(folder)
        self._miniatures.forget()
        self._items.splice(0, self._items.get_n_items(), in_order(items, *self.order))
        self._say("" if items else text("gui.files.empty-pictures" if self._suffixes else "gui.files.empty"))
        self._show_way()
        self._moved(self.folder)

    def _sort(self, order: tuple[str, bool]) -> None:
        """What had been chosen is still chosen, wherever it has gone."""
        type(self).order = order
        self._sorting.set_label(order_name(order))
        chosen = self._chosen.get_selected_item()
        self._items.splice(0, self._items.get_n_items(), in_order(list(self._items), *order))
        if chosen:
            self._choose(chosen.path)

    def _choose(self, path: str) -> bool:
        for position in range(self._items.get_n_items()):
            if self._items.get_item(position).path == path:
                self._chosen.set_selected(position)
                self._grid.scroll_to(position, Gtk.ListScrollFlags.NONE, None)
                return True
        return False

    def find(self, path: str) -> None:
        """Go where a file is, and choose it."""
        self.go(os.path.dirname(path))
        if not self._choose(path):
            self._picked(path)  # hidden, or not of the kind that is listed: whoever checks it will tell

    def _pressed(self, gesture: Gtk.GestureClick, _: int, x: float, y: float) -> None:
        self._clicked = x, y
        if time.monotonic() - self._opened_at < self.DOUBLE and math.dist(self._clicked, self._opened_by) < self.NEAR:
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)

    def _touched(self, item: Item) -> None:
        if item.is_folder:
            self._opened_at, self._opened_by = time.monotonic(), self._clicked
            self.go(item.path)

    def _activated(self, item: Item) -> None:
        """Enter, or a double click on a file: a folder has already been opened by the first one."""
        if item.is_folder:
            self.go(item.path)
        else:
            self._confirmed()

    def _highlighted(self) -> None:
        """A file is chosen as soon as it is highlighted: the two can never disagree."""
        item = self._chosen.get_selected_item()
        if item and not item.is_folder:
            self._picked(item.path)


def order_name(order: tuple[str, bool]) -> str:
    return text(f"gui.files.order.{order[0]}-{'down' if order[1] else 'up'}")


def is_plain_file(path: str) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except OSError:
        return False
