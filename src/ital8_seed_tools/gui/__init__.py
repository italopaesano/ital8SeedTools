"""GTK4 interface: calls the library directly, not the commands (§3)."""

import os

import gi

# GTK reads these when it is loaded, so they are set before any other import.
os.environ.update({
    # Folders that cannot exist: no library can save caches, histories or preferences (R-AMB-3).
    "XDG_CACHE_HOME": "/dev/null",
    # The package puts here the fonts of the themes, read-only; without them the program uses others.
    "XDG_DATA_HOME": os.environ.get("I8ST_FONTS", "/dev/null"),
    "XDG_STATE_HOME": "/dev/null",
    "GSK_RENDERER": "cairo",  # no graphics card needed
    "GSK_DEBUG": "full-redraw",  # partial redraws leave pixels of the previous page behind
    "MESA_SHADER_CACHE_DISABLE": "true",
    "GSETTINGS_BACKEND": "memory",  # GTK must not save preferences
    "GTK_IM_MODULE": "gtk-im-context-simple",  # keys never reach an input method service
    "GDK_DEBUG": "no-portals",  # nor does anything else reach other programs of the session,
    "GTK_A11Y": "none",  # not even through the screen readers' channel, that any of them can read (D61)
})
# The package also gives the catalogue of those fonts, that otherwise could not be found or written.
if "I8ST_FONTS_CONF" in os.environ:
    os.environ.setdefault("FONTCONFIG_FILE", os.environ["I8ST_FONTS_CONF"])
for library, version in (("Gdk", "4.0"), ("Gtk", "4.0"), ("Pango", "1.0"), ("PangoCairo", "1.0")):
    gi.require_version(library, version)
