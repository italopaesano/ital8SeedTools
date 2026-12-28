"""Drives the interface with real keys and clicks, on a virtual X screen.

The robot runs in a thread next to the program, looks widgets up by their text
and sends events with xdotool, so that they follow the same road as a person's.
"""

import inspect
import subprocess
import threading
import time
from pathlib import Path

from ital8_seed_tools.gui import board, table, window
from ital8_seed_tools.gui.app import show  # sets up GTK before anything else

from gi.repository import GLib, Graphene, Gtk

# What the last frame of the board says, and where each text starts and ends: games and words are
# drawn, not made of labels.
drawn: list[str] = []
edges: list[tuple[str, float, float]] = []
cramped: list[str] = []  # written so small that they are hard to read
places: list[tuple[str, float, float, float, float]] = []  # as they come out, leaning or not: left, top, right, bottom


def _read_what_is_drawn() -> None:
    write, draw = board.write, table.BoardPage._draw
    frame: list[tuple[str, float, float]] = []
    boxes: list[tuple[str, float, float, float, float]] = []

    def reading_write(c, value, x, y, *arguments, **options):
        width = write(c, value, x, y, *arguments, **options)
        given = inspect.signature(write).bind(c, value, x, y, *arguments, **options)
        given.apply_defaults()
        left = x - width * given.arguments["align"]
        frame.append((value, left, left + width))
        if (room := given.arguments["room"]) and board.width(c, value, *(given.arguments[name] for name in ("size", "font", "bold"))) > 1.25 * room:
            cramped.append(value)
        half = given.arguments["size"] * 0.36
        across, down = zip(*(c.user_to_device(*corner) for corner in ((left, y - half), (left + width, y - half), (left, y + half), (left + width, y + half))))
        if given.arguments["alpha"] > 0.3:
            boxes.append((value, min(across), min(down), max(across), max(down)))
        return width

    def reading_draw(self, *arguments):
        frame.clear()
        boxes.clear()
        draw(self, *arguments)
        places[:] = boxes
        edges[:] = frame
        drawn[:] = [value for value, _, _ in frame]

    board.write, table.BoardPage._draw = reading_write, reading_draw


_read_what_is_drawn()


def on_screen(work, patience=30):
    """Run in the thread of the interface and wait for the result."""
    done, result = threading.Event(), []

    def run():
        try:
            result.append((work(), None))
        except Exception as error:
            result.append((None, error))
        done.set()

    GLib.idle_add(run, priority=GLib.PRIORITY_DEFAULT)  # before the drawings, like the clicks of a person
    if not done.wait(patience):
        raise TimeoutError("the interface does not answer")
    value, error = result[0]
    if error:
        raise error
    return value


def descendants(widget):
    yield widget
    child = widget.get_first_child()
    while child:
        yield from descendants(child)
        child = child.get_next_sibling()


def tool(*arguments):
    subprocess.run(["xdotool", *map(str, arguments)], check=True, capture_output=True)


class Robot:
    def __init__(self, main: window.Window, shots: Path | None) -> None:
        self.main, self._shots, self._number = main, shots, 0

    # --- looking -----------------------------------------------------------

    def title(self) -> str:
        return on_screen(lambda: self._page().title)

    def _page(self):
        return self.main._holder.get_first_child()

    def texts(self) -> str:
        """Everything readable on the screen, drawn or not."""
        def read():
            labels = [w.get_label() for w in descendants(self.main) if isinstance(w, Gtk.Label) and w.get_mapped()]
            return "\n".join([*labels, *(drawn if isinstance(self._page(), table.BoardPage) else [])])
        return on_screen(read)

    def wait(self, title: str, timeout: float = 90) -> None:
        end = time.monotonic() + timeout
        while self.title() != title:
            if time.monotonic() > end:
                self.shot("failed")
                raise TimeoutError(f"expected « {title} », found « {self.title()} »:\n{self.texts()}")
            time.sleep(0.05)
        time.sleep(0.15)  # let the page be drawn

    def wait_gone(self, value: str, timeout: float = 10) -> None:
        end = time.monotonic() + timeout
        while value in self.texts():
            if time.monotonic() > end:
                raise TimeoutError(f"« {value} » is still in « {self.title()} »")
            time.sleep(0.05)

    def wait_text(self, value: str, timeout: float = 90) -> None:
        end = time.monotonic() + timeout
        while value not in self.texts():
            if time.monotonic() > end:
                raise TimeoutError(f"« {value} » never appeared in « {self.title()} »:\n{self.texts()}")
            time.sleep(0.05)
        time.sleep(0.15)

    def shot(self, name: str) -> None:
        if self._shots:
            self._number += 1
            subprocess.run(["import", "-window", "root", self._shots / f"{self._number:02}-{name}.png"], check=True)

    def _find(self, value: str, kind=None):
        """Buttons, checks and rows are known by how their text starts; a full stop at the end stands for the whole of it."""
        whole, value = value.endswith("."), value.removesuffix(".")

        def matches(widget):
            if not widget.get_mapped():
                return False
            if isinstance(widget, (Gtk.Button, Gtk.CheckButton, Gtk.ListBoxRow)):
                names = [w.get_label().replace("\n", " ") for w in descendants(widget) if isinstance(w, Gtk.Label)]
                return value in names if whole else any(name.startswith(value) for name in names)
            if isinstance(widget, Gtk.Label) and widget.get_ancestor(Gtk.GridView):  # a file or a folder
                return widget.get_label() == value if whole else widget.get_label().startswith(value)
            hiding = widget.get_ancestor(Gtk.Expander) if isinstance(widget, Gtk.Label) else None
            return bool(hiding) and widget.get_label() == hiding.get_label() == value

        # While a question waits for its answer, only what is in it can be pressed.
        asked = self.main._question
        found = [w for w in descendants(asked or self.main) if (isinstance(w, kind) if kind else matches(w)) and w.get_mapped()]
        if not found:
            raise LookupError(f"nothing called « {value} » in « {self._page().title} »")
        return found

    def _centre(self, widget, x=None, y=None):
        point = Graphene.Point().init(widget.get_width() / 2 if x is None else x, widget.get_height() / 2 if y is None else y)
        ok, result = widget.compute_point(self.main, point)
        assert ok
        return round(result.x), round(result.y)

    # --- acting ------------------------------------------------------------

    def click(self, value: str, wait_until_active: float = 5) -> None:
        end = time.monotonic() + 10
        while not self.exists(value) and time.monotonic() < end:
            time.sleep(0.05)  # on a busy computer a menu takes a while to open
        end = time.monotonic() + wait_until_active
        while not on_screen(lambda: self._find(value)[0].get_sensitive()):
            if time.monotonic() > end:
                raise TimeoutError(f"« {value} » is not active in « {self.title()} »")
            time.sleep(0.05)
        self._scroll_to(value)
        if on_screen(lambda: bool(self._find(value)[0].get_ancestor(Gtk.GridView))):
            time.sleep(0.7)  # in the same place, at once, it would be the second half of a double click
        self.click_at(*self._settled(value))

    def _settled(self, value: str) -> tuple[int, int]:
        """The position of a widget once it stops moving: a new one is first created, then placed."""
        previous = None
        for _ in range(100):
            place = on_screen(lambda: (self._centre(w := self._find(value)[0]), w.get_width() > 1))
            if place[1] and place == previous:
                return place[0]
            previous = place
            time.sleep(0.04)
        raise TimeoutError(f"« {value} » keeps moving")

    def _scroll_to(self, value: str) -> None:
        """The lists, and the ordinary pages, can be taller than their space."""
        def scroll():
            widget = view = self._find(value)[0]
            while view := view.get_parent():
                if isinstance(view, Gtk.ScrolledWindow):
                    _, top = self._centre(view, y=0)
                    _, y = self._centre(widget)
                    if not top + 20 < y < top + view.get_height() - 20:
                        adjustment = view.get_vadjustment()
                        adjustment.set_value(adjustment.get_value() + y - top - view.get_height() / 2)

        on_screen(scroll)

    def click_close(self) -> None:
        """The X of the window."""
        def place():
            return self._centre(next(w for w in descendants(self.main) if isinstance(w, Gtk.Button) and w.has_css_class("close")))
        self.click_at(*on_screen(place))

    def point_at(self, x: int, y: int) -> None:
        tool("mousemove", x, y)
        time.sleep(0.03)

    def click_at(self, x: int, y: int) -> None:
        self.point_at(x, y)
        tool("click", 1)
        time.sleep(0.08)

    def is_active(self, value: str) -> bool:
        return on_screen(lambda: self._find(value)[0].get_sensitive())

    def exists(self, value: str) -> bool:
        def look():
            try:
                return bool(self._find(value))
            except LookupError:
                return False
        return on_screen(look)

    def type(self, value: str) -> None:
        tool("type", "--delay", 12, value)
        time.sleep(0.1)

    def press(self, *keys: str) -> None:
        tool("key", "--delay", 40, *keys)
        time.sleep(0.1)

    def hold(self, key: str, seconds: float) -> None:
        """Keep a key down: a button is activated a quarter of a second after the key."""
        tool("keydown", key)
        time.sleep(seconds)
        tool("keyup", key)

    def fields(self) -> list[str]:
        return on_screen(lambda: [w.get_text() for w in descendants(self._page()) if isinstance(w, Gtk.Text)])

    def on_board(self, x: float, y: float) -> tuple[int, int]:
        """From the coordinates of the drawing to those of the screen."""
        def place():
            page = self._page()
            return self._centre(page.area, page._origin[0] + x * page._scale, page._origin[1] + y * page._scale)
        return on_screen(place)

    def cell(self, index: int) -> None:
        """Click a tile of the grid."""
        page = self._page()
        self.click_at(*self.on_board(page.X + index % 5 * page.STEP + 22, page.Y + index // 5 * page.STEP + 22))

    def die(self, value: int) -> None:
        """Click the button of a real die."""
        page = self._page()
        self.click_at(*self.on_board(page.X + (value - 1) * page.STEP, 158))

    def throw(self) -> None:
        """Click the virtual die, and wait until it stops."""
        self.click_at(*self.on_board(134, 162))
        time.sleep(0.6)

    def words(self) -> list[str]:
        """The numbered words drawn on the board, in order."""
        lines = on_screen(lambda: list(drawn))
        return [word for number, word in zip(lines, lines[1:]) if number.isdigit() and word.isalpha()]


def perform(scenario, shots: Path | None = None, single_path=None):
    """Open the program, let the scenario act on it, close it. Errors of the scenario are raised."""
    outcome: list[BaseException] = []
    opened = threading.Event()
    windows = []
    original = window.Window.present

    def present(self):
        original(self)
        windows.append(self)
        opened.set()

    def act():
        opened.wait(20)
        time.sleep(0.5)
        try:
            scenario(Robot(windows[0], shots))
        except BaseException as error:
            outcome.append(error)
        finally:
            GLib.idle_add(windows[0]._leave)

    window.Window.present = present
    thread = threading.Thread(target=act, daemon=True)
    thread.start()
    try:
        main = show(single_path)
    finally:
        window.Window.present = original
    thread.join(30)
    if outcome:
        raise outcome[0]
    return main
