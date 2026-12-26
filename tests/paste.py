"""Another program, that pastes: prints what the clipboard gives it. Started by the scenarios of the interface."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

Gtk.init()
loop, found = GLib.MainLoop(), []


def read(clipboard, result) -> None:
    try:
        found.append(clipboard.read_text_finish(result) or "")
    except GLib.Error:  # there is no text
        found.append("")
    loop.quit()


Gtk.Window().get_clipboard().read_text_async(None, read)
GLib.timeout_add_seconds(10, loop.quit)
loop.run()
sys.stdout.write(found[0] if found else "nobody answered")
