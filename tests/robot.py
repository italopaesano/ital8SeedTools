"""Drives the interface with real keys and clicks, on a virtual X screen.

The robot runs in a thread next to the program, looks widgets up by their text
and sends events with xdotool, so that they follow the same road as a person's.
"""

import subprocess
import threading
import time
from pathlib import Path

from ital8_seed_tools.gui import window  # sets up GTK before anything else
from ital8_seed_tools.gui.app import show

from gi.repository import GLib, Graphene, Gtk


def on_screen(work):
    """Run in the thread of the interface and wait for the result."""
    done, result = threading.Event(), []

    def run():
        try:
            result.append((work(), None))
        except Exception as error:
            result.append((None, error))
        done.set()

    GLib.idle_add(run)
    if not done.wait(30):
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
        """Everything readable on the screen."""
        return on_screen(lambda: "\n".join(
            w.get_label() for w in descendants(self.main) if isinstance(w, Gtk.Label) and w.get_mapped()))

    def wait(self, title: str, timeout: float = 90) -> None:
        end = time.monotonic() + timeout
        while self.title() != title:
            if time.monotonic() > end:
                self.shot("failed")
                raise TimeoutError(f"expected « {title} », found « {self.title()} »:\n{self.texts()}")
            time.sleep(0.05)
        time.sleep(0.15)  # let the page be drawn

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
        def matches(widget):
            if not widget.get_mapped():
                return False
            if isinstance(widget, (Gtk.Button, Gtk.CheckButton, Gtk.ListBoxRow)):
                return any(isinstance(w, Gtk.Label) and w.get_label().startswith(value) for w in descendants(widget))
            return False

        found = [w for w in descendants(self.main) if (isinstance(w, kind) if kind else matches(w)) and w.get_mapped()]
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
        end = time.monotonic() + wait_until_active
        while not on_screen(lambda: self._find(value)[0].get_sensitive()):
            if time.monotonic() > end:
                raise TimeoutError(f"« {value} » is not active in « {self.title()} »")
            time.sleep(0.05)
        self._scroll_to(value)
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
        """The pages can be taller than the screen."""
        def visible():
            x, y = self._centre(self._find(value)[0])
            return 60 < y < self.main.get_height() - 60 or self._find(value)[0].get_parent() is None

        def scroll():
            adjustment = self.main._scroll.get_vadjustment()
            _, y = self._centre(self._find(value)[0])
            adjustment.set_value(adjustment.get_value() + y - self.main.get_height() / 2)

        if value not in ("Annulla", "Rivedi le parole", "Premi ancora") and not on_screen(visible):
            on_screen(scroll)
            time.sleep(0.2)

    def click_at(self, x: int, y: int) -> None:
        tool("mousemove", x, y)
        time.sleep(0.03)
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

    def fields(self) -> list[str]:
        return on_screen(lambda: [w.get_text() for w in descendants(self._page()) if isinstance(w, Gtk.Text)])

    def cell(self, index: int) -> None:
        """Click the centre of a cell of the coloured grid."""
        def place():
            area = self._find("", Gtk.DrawingArea)[0]
            side = area.get_width() / 5
            return self._centre(area, (index % 5 + 0.5) * side, (index // 5 + 0.5) * side)
        self.click_at(*on_screen(place))

    def words(self) -> list[str]:
        """The numbered words on the screen, in order."""
        lines = (line.strip().split(". ") for line in self.texts().splitlines())
        found = {int(parts[0]): parts[1] for parts in lines if len(parts) == 2 and parts[0].isdigit() and parts[1].isalpha()}
        return [found[number] for number in sorted(found)]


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
            GLib.idle_add(windows[0].close)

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
