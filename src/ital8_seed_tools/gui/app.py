"""Entry points of the interface: the whole program, and the phases alone for `i8st-gen`."""

import sys
from collections.abc import Callable

from gi.repository import Gio, Gtk

from ..base import buildinfo
from ..base.messages import speak, text
from ..base.secret_buffer import forbid_memory_dumps
from ..cli.common import version_line
from ..system import settings
from . import removable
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
    removable.unmount_own()  # who leaves half way can pull out the stick all the same
    return windows[0]


def main() -> int:
    speak(settings.load()[0].language)  # what is wrong with the settings, if anything, is said by the window
    if "--version" in sys.argv[1:]:
        print(version_line(buildinfo.NAME))
        return 0
    forbid_memory_dumps()
    if not Gtk.init_check():
        print(text("error.no-display"), file=sys.stderr)
        return 1
    show()
    return 0
