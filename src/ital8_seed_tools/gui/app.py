"""Entry points of the interface: the whole program, and the phases alone for `i8st-gen`."""

import sys

from gi.repository import Gio, Gtk

from .. import buildinfo
from ..messages import text
from ..secret_buffer import forbid_memory_dumps
from .flow import Path
from .window import Window, load_style


def show(single_path: Path | None = None) -> Window:
    """Open the window and wait until it is closed."""
    windows: list[Window] = []

    def activate(application: Gtk.Application) -> None:
        load_style()
        window = Window(application, single_path)
        windows.append(window)
        window.fullscreen()
        window.present()

    # Not unique: no connection to a program that is already running.
    application = Gtk.Application(application_id="it.ital8.SeedTools", flags=Gio.ApplicationFlags.NON_UNIQUE)
    application.connect("activate", activate)
    application.run([])
    return windows[0]


def main() -> int:
    if "--version" in sys.argv[1:]:
        version = text("cli.version", version=buildinfo.VERSION, commit=buildinfo.COMMIT, format=buildinfo.FORMAT_VERSION)
        print(f"{buildinfo.NAME} {version}")
        return 0
    forbid_memory_dumps()
    if not Gtk.init_check():
        print(text("error.no-display"), file=sys.stderr)
        return 1
    show()
    return 0
