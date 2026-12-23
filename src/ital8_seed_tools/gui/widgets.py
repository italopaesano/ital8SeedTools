"""Small building blocks shared by all the pages."""

from collections.abc import Callable

from gi.repository import Gtk, Pango

VERTICAL, HORIZONTAL = Gtk.Orientation.VERTICAL, Gtk.Orientation.HORIZONTAL


LINE_LENGTH = 72  # characters: keeps every page at the same width


def label(value: str, *classes: str) -> Gtk.Label:
    """Never selectable: what is shown cannot be copied (R-GUI-3)."""
    return Gtk.Label(label=value, wrap=True, xalign=0, max_width_chars=LINE_LENGTH, css_classes=list(classes))


def caption(value: str, *classes: str, width: int = -1) -> Gtk.Label:
    """A short text on one line, next to something else."""
    return Gtk.Label(label=value, xalign=0, width_request=width, css_classes=list(classes))


def button(value: str, action: Callable[[], None], *classes: str) -> Gtk.Button:
    result = Gtk.Button(label=value, css_classes=list(classes))
    result.connect("clicked", lambda _: action())
    return result


def box(orientation: Gtk.Orientation, *children: Gtk.Widget, spacing: int = 12, classes: tuple = ()) -> Gtk.Box:
    result = Gtk.Box(orientation=orientation, spacing=spacing, css_classes=list(classes))
    for child in children:
        result.append(child)
    return result


def check(value: str, active: bool = False, group: Gtk.CheckButton | None = None) -> Gtk.CheckButton:
    """A check button whose text wraps; with a group it becomes a radio button."""
    result = Gtk.CheckButton(active=active, group=group)
    result.set_child(label(value))
    return result


def _isolate(entry: Gtk.Editable) -> None:
    """No copy, cut or paste, from the keyboard, the menu or the mouse (R-GUI-3)."""
    inner = entry.get_delegate()
    for signal in ("copy-clipboard", "cut-clipboard", "paste-clipboard"):
        inner.connect(signal, lambda widget, name=signal: widget.stop_emission_by_name(name))
    # Selecting text would publish it as the primary selection.
    inner.connect("notify::selection-bound", lambda w, _: w.get_primary_clipboard().set_content(None))
    inner.set_input_hints(Gtk.InputHints.PRIVATE | Gtk.InputHints.NO_SPELLCHECK | Gtk.InputHints.NO_EMOJI)


def text_entry(placeholder: str = "", private: bool = True) -> Gtk.Entry:
    result = Gtk.Entry(placeholder_text=placeholder, hexpand=True)
    if private:
        _isolate(result)
    return result


def password_entry(placeholder: str = "") -> Gtk.PasswordEntry:
    """Hidden text, with an icon that shows it while typing eight words."""
    result = Gtk.PasswordEntry(placeholder_text=placeholder, show_peek_icon=True, hexpand=True)
    _isolate(result)
    return result


def clear(container: Gtk.Widget) -> None:
    while child := container.get_first_child():
        container.remove(child)


def rows(pairs: list[tuple[str, str]]) -> Gtk.Box:
    """Name on the left, value on the right."""
    result = Gtk.Box(orientation=VERTICAL, spacing=10, css_classes=["card"])
    for name, value in pairs:
        first, second = label(name), label(value)
        first.set_hexpand(True)
        first.set_max_width_chars(48)
        second.set_max_width_chars(44)
        second.set_wrap_mode(Pango.WrapMode.WORD_CHAR)  # paths have no spaces
        result.append(box(HORIZONTAL, first, second, spacing=28))
    return result


def sentence(value: str) -> str:
    return value[:1].upper() + value[1:]
