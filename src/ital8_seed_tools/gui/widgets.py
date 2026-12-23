"""Small building blocks shared by all the pages."""

from collections.abc import Callable

from gi.repository import Gdk, Gtk, Pango

VERTICAL, HORIZONTAL = Gtk.Orientation.VERTICAL, Gtk.Orientation.HORIZONTAL
LINE_LENGTH = 92  # characters: longer lines are hard to read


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


def piece(value: str, action: Callable[[], None], kind: str = "quiet", note: str = "") -> Gtk.Button:
    """A thick button for the bar, like a piece of the game; `kind` is main, quiet or stop."""
    names = box(VERTICAL, Gtk.Label(label=value), spacing=0)
    if note:
        names.append(Gtk.Label(label=note, css_classes=["small"]))
    result = Gtk.Button(child=names, css_classes=["piece", kind], valign=Gtk.Align.CENTER)
    result.connect("clicked", lambda _: action())
    return result


def rename(target: Gtk.Button, value: str) -> None:
    """Changes the first line of a button made by `piece`."""
    target.get_child().get_first_child().set_label(value)


def switch(names: list[str], current: int, act: Callable[[int], None]) -> Gtk.Box:
    """Two or three alternatives side by side, one of them always pressed."""
    result, first = Gtk.Box(css_classes=["switch"], valign=Gtk.Align.CENTER, halign=Gtk.Align.START), None
    for index, name in enumerate(names):
        item = Gtk.ToggleButton(label=name, active=index == current, group=first)
        first = first or item
        item.connect("toggled", lambda widget, index=index: act(index) if widget.get_active() else None)
        result.append(item)
    return result


def menu(name: str, items: list[tuple[str, Callable[[], None]]], *classes: str) -> Gtk.MenuButton:
    popover = Gtk.Popover()

    def choose(act: Callable[[], None]) -> None:
        popover.popdown()
        act()

    popover.set_child(box(VERTICAL, *(button(label, lambda act=act: choose(act)) for label, act in items), spacing=2))
    return Gtk.MenuButton(label=name, popover=popover, valign=Gtk.Align.CENTER, css_classes=list(classes))


class Clamp(Gtk.Widget):
    """Centres its only child and never makes it wider than `limit`."""

    def __init__(self, child: Gtk.Widget, limit: int) -> None:
        super().__init__()
        self._child, self._limit = child, limit
        child.set_parent(self)

    def do_get_request_mode(self) -> Gtk.SizeRequestMode:
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation: Gtk.Orientation, other: int) -> tuple[int, int, int, int]:
        if orientation == VERTICAL and other > self._limit:
            other = self._limit
        return self._child.measure(orientation, other)

    def do_size_allocate(self, width: int, height: int, _: int) -> None:
        place = Gdk.Rectangle()
        place.width, place.height = min(width, self._limit), height
        place.x = (width - place.width) // 2
        self._child.size_allocate(place, -1)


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
        first.set_max_width_chars(44)
        second.set_max_width_chars(48)
        second.set_wrap_mode(Pango.WrapMode.WORD_CHAR)  # paths have no spaces
        result.append(box(HORIZONTAL, first, second, spacing=28))
    return result


def sentence(value: str) -> str:
    return value[:1].upper() + value[1:]
