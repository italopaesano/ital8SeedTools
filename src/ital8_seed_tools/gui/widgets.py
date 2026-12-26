"""Small building blocks shared by all the pages."""

from collections.abc import Callable

from gi.repository import Gdk, Gtk, Pango

VERTICAL, HORIZONTAL = Gtk.Orientation.VERTICAL, Gtk.Orientation.HORIZONTAL
LINE_LENGTH = 92  # characters: longer lines are hard to read


def label(value: str, *classes: str) -> Gtk.Label:
    """Never selectable: what is shown cannot be copied (R-GUI-3). A name without spaces is divided too, or it would widen the window."""
    return Gtk.Label(label=value, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, xalign=0, max_width_chars=LINE_LENGTH, css_classes=list(classes))


def caption(value: str, *classes: str, width: int = -1, shrinks: bool = False) -> Gtk.Label:
    """A short text on one line, next to something else; `shrinks` cuts its end when there is no room."""
    ellipsize = Pango.EllipsizeMode.END if shrinks else Pango.EllipsizeMode.NONE
    return Gtk.Label(label=value, xalign=0, width_request=width, ellipsize=ellipsize, css_classes=list(classes))


def button(value: str, action: Callable[[], None], *classes: str) -> Gtk.Button:
    result = Gtk.Button(label=value, css_classes=list(classes))
    result.connect("clicked", lambda _: action())
    return result


def bar_button(value: str, action: Callable[[], None], kind: str = "quiet", note: str = "", picture: Gtk.Widget | None = None) -> Gtk.Button:
    """A thick button, like a piece of the game; `kind` is main, quiet or stop."""
    names = box(VERTICAL, Gtk.Label(label=value), spacing=0)
    if note:
        names.append(Gtk.Label(label=note, css_classes=["small"], ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=34))  # it can be the name of a file
    result = Gtk.Button(child=box(HORIZONTAL, picture, names, spacing=9) if picture else names, css_classes=["piece", kind], valign=Gtk.Align.CENTER)
    result.connect("clicked", lambda _: action())
    return result


def rename(target: Gtk.Button, value: str, note: str = "") -> None:
    """Changes the first line of a button of the bar; and the second one, if it has it."""
    target.get_child().get_first_child().set_label(value)
    if note:
        target.get_child().get_last_child().set_label(note)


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


class _Narrow(Gtk.LayoutManager):
    """Centres the only child, no wider than `limit` pixels and than `ratio` times its height (0 is no limit)."""

    def __init__(self, limit: int, ratio: float) -> None:
        super().__init__()
        self._limit, self._ratio = limit, ratio

    def do_get_request_mode(self, _: Gtk.Widget) -> Gtk.SizeRequestMode:
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, widget: Gtk.Widget, orientation: Gtk.Orientation, other: int) -> tuple[int, int, int, int]:
        if orientation == VERTICAL and self._limit:
            other = min(other, self._limit)
        return widget.get_first_child().measure(orientation, other)

    def do_allocate(self, widget: Gtk.Widget, width: int, height: int, _: int) -> None:
        place = Gdk.Rectangle()
        limits = [self._limit or width, round(height * self._ratio) or width]
        place.width, place.height = min(width, *limits), height
        place.x = (width - place.width) // 2
        widget.get_first_child().size_allocate(place, -1)


def narrow(child: Gtk.Widget, limit: int = 0, ratio: float = 0) -> Gtk.Box:
    """On a wide window, lines and fields do not stretch from side to side."""
    result = box(HORIZONTAL, child)
    result.set_layout_manager(_Narrow(limit, ratio))
    return result


class _Wrap(Gtk.LayoutManager):
    """One child after the other, like the words of a paragraph."""

    def __init__(self, spacing: int) -> None:
        super().__init__()
        self._spacing = spacing

    def _lay(self, widget: Gtk.Widget, width: int) -> tuple[list[tuple[Gtk.Widget, int, int, int, int]], int]:
        placed, x, y, tall, child = [], 0, 0, 0, widget.get_first_child()
        while child:
            wide, high = child.measure(HORIZONTAL, -1)[1], child.measure(VERTICAL, -1)[1]
            if x and x + wide > width:
                x, y, tall = 0, y + tall + self._spacing, 0
            placed.append((child, x, y, wide, high))
            x, tall, child = x + wide + self._spacing, max(tall, high), child.get_next_sibling()
        return placed, y + tall

    def do_get_request_mode(self, _: Gtk.Widget) -> Gtk.SizeRequestMode:
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, widget: Gtk.Widget, orientation: Gtk.Orientation, other: int) -> tuple[int, int, int, int]:
        in_a_row, lowest = self._lay(widget, 1 << 20)
        if orientation == VERTICAL:
            height = self._lay(widget, other)[1] if other > 0 else lowest
            return height, height, -1, -1
        widest = max((x + wide for _, x, _, wide, _ in in_a_row), default=0)
        narrowest = max((wide for _, _, _, wide, _ in in_a_row), default=0)
        if other >= 0:  # the narrowest that is not taller than that: a row starts with one child and ends with another
            rows = {x + wide - start for _, start, _, _, _ in in_a_row for _, x, _, wide, _ in in_a_row}
            narrowest = min((row for row in rows if row >= narrowest and self._lay(widget, row)[1] <= max(other, lowest)), default=widest)
        return narrowest, widest, -1, -1

    def do_allocate(self, widget: Gtk.Widget, width: int, height: int, _: int) -> None:
        for child, x, y, wide, high in self._lay(widget, width)[0]:
            spot = Gdk.Rectangle()
            spot.x, spot.y, spot.width, spot.height = x, y, min(wide, width), high
            child.size_allocate(spot, -1)


def wrap(spacing: int = 8) -> Gtk.Box:
    result = Gtk.Box()
    result.set_layout_manager(_Wrap(spacing))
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
    # A page that has been left is not freed at once: what was typed there goes away with it (R-AMB-5).
    entry.connect("unmap", lambda widget: widget.set_text(""))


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


def rows(pairs: list[tuple[str, str]]) -> Gtk.Grid:
    """Name on the left, value on the right."""
    result = Gtk.Grid(row_spacing=10, column_spacing=28, css_classes=["card"])
    for index, (name, value) in enumerate(pairs):
        second = label(value, "strong")
        second.set_hexpand(True)
        second.set_wrap_mode(Pango.WrapMode.WORD_CHAR)  # paths have no spaces
        result.attach(caption(name, "note"), 0, index, 1, 1)
        result.attach(second, 1, index, 1, 1)
    return result


def sentence(value: str) -> str:
    return value[:1].upper() + value[1:]
