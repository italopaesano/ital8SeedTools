"""Entry points of the interface: the whole program, and the phases alone for `i8st-gen`."""

import sys
from collections.abc import Callable

from gi.repository import Gio, Gtk

from ..base import buildinfo
from ..base.messages import text
from ..base.secret_buffer import forbid_memory_dumps
from ..cli.common import version_line
from .flow import Path, Progress
from .window import Window


def show(single_path: Callable[[Progress], Path] | None = None) -> Window:
    """Open the window and wait until it is closed."""
    windows: list[Window] = []

    def activate(application: Gtk.Application) -> None:
        window = Window(application, single_path)
        windows.append(window)
        window.present()

    # Not unique: no connection to a program that is already running.
    application = Gtk.Application(application_id="it.ital8.SeedTools", flags=Gio.ApplicationFlags.NON_UNIQUE)
    application.connect("activate", activate)
    application.run([])
    return windows[0]


def main() -> int:
    if "--version" in sys.argv[1:]:
        print(version_line(buildinfo.NAME))
        return 0
    forbid_memory_dumps()
    if not Gtk.init_check():
        print(text("error.no-display"), file=sys.stderr)
        return 1
    show()
    return 0
