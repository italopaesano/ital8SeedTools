"""The three human phases: phrase, coloured grid, dice (§6.2)."""

import math
import time

from gi.repository import Gdk, Gtk

from .. import assurance, generation, sources
from ..accumulator import PRESSED, RELEASED, grid_click, key_event, pointer_motion
from ..messages import text
from .page import Page
from .widgets import HORIZONTAL, VERTICAL, box, button, label, text_entry

COLOURS = [(0.75, 0.22, 0.17), (0.12, 0.47, 0.71), (0.23, 0.49, 0.20), (0.48, 0.24, 0.60), (0.76, 0.45, 0.05)]
SIDE = 5


class PhrasePage(Page):
    """F1: at least three words, with the time of every key (R-F1-1)."""

    def __init__(self) -> None:
        super().__init__(text("gui.phrase.title"), text("gui.phrase.intro"))
        self._events = bytearray()
        self._entry = text_entry(text("gui.phrase.placeholder"))
        self._entry.connect("changed", lambda _: self._update())
        self._entry.connect("activate", lambda _: self._done())
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", lambda c, _, code, __: self._record(c, PRESSED, code))
        keys.connect("key-released", lambda c, _, code, __: self._record(c, RELEASED, code))
        self._entry.add_controller(keys)
        self._counter = label("", "counter")
        self.add(self._entry, self._counter)
        self._next = self.next(self._done)
        self._update()

    def _record(self, controller: Gtk.EventControllerKey, kind: int, code: int) -> bool:
        moment = time.monotonic_ns()
        self._events += key_event(kind, code, moment, controller.get_current_event_time())
        return False  # the key goes on to the text field

    def _count(self) -> int:
        return len(self._entry.get_text().split())

    def _update(self) -> None:
        self._counter.set_label(text("gui.phrase.counter", count=self._count(), needed=generation.MIN_WORDS))
        self._next.set_sensitive(self._count() >= generation.MIN_WORDS)

    def _done(self) -> None:
        if self._count() >= generation.MIN_WORDS:
            self.finish((self._entry.get_text(), self._events))

    def shown(self) -> None:
        self._entry.grab_focus()


class GridPage(Page):
    """F2: clicks and movements over a shuffled 5 x 5 grid (R-F2-1, R-F2-2)."""

    def __init__(self, cells: list[tuple[int, int]]) -> None:
        super().__init__(text("gui.grid.title"), text("gui.grid.intro"))
        self._cells = cells
        self._clicks, self._motions = bytearray(), bytearray()
        self._last: int | None = None
        self._area = Gtk.DrawingArea(width_request=440, height_request=440, halign=Gtk.Align.CENTER)
        self._area.set_draw_func(self._draw)
        clicks = Gtk.GestureClick()
        clicks.connect("pressed", self._clicked)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._moved)
        self._area.add_controller(clicks)
        self._area.add_controller(motion)
        self._counter = label("", "counter")
        self._counter.set_halign(Gtk.Align.CENTER)
        self.add(self._area, self._counter)
        self._next = self.next(lambda: self.finish((self._cells, self._clicks, self._motions)))
        self._update()

    def _update(self) -> None:
        done = len(self._clicks) // generation.CLICK_SIZE
        self._counter.set_label(text("gui.grid.counter", done=done, needed=generation.MIN_CLICKS))
        self._next.set_sensitive(done >= generation.MIN_CLICKS)

    def _clicked(self, gesture: Gtk.GestureClick, _: int, x: float, y: float) -> None:
        moment = time.monotonic_ns()
        width, height = self._area.get_width(), self._area.get_height()
        if not (0 <= x < width and 0 <= y < height):
            return
        cell = int(y / height * SIDE) * SIDE + int(x / width * SIDE)
        self._clicks += grid_click(cell, x, y, moment, gesture.get_current_event_time())
        self._last = cell
        self._area.queue_draw()
        self._update()

    def _moved(self, _: Gtk.EventControllerMotion, x: float, y: float) -> None:
        if len(self._motions) < generation.GRID_LIMIT:
            self._motions += pointer_motion(x, y, time.monotonic_ns())

    def _draw(self, _: Gtk.DrawingArea, context, width: int, height: int) -> None:
        gap, w, h = 6, width / SIDE, height / SIDE
        context.select_font_face("sans-serif", 0, 1)
        context.set_font_size(min(w, h) * 0.38)
        for index, (number, colour) in enumerate(self._cells):
            x, y = index % SIDE * w, index // SIDE * h
            context.set_source_rgb(*COLOURS[colour])
            context.rectangle(x + gap / 2, y + gap / 2, w - gap, h - gap)
            context.fill()
            if index == self._last:
                context.set_source_rgb(0.11, 0.15, 0.2)
                context.set_line_width(5)
                context.rectangle(x + gap, y + gap, w - 2 * gap, h - 2 * gap)
                context.stroke()
            shape = context.text_extents(str(number))
            context.set_source_rgb(1, 1, 1)
            context.move_to(x + (w - shape.width) / 2 - shape.x_bearing, y + (h - shape.height) / 2 - shape.y_bearing)
            context.show_text(str(number))


class DiceModePage(Page):
    """F3: the three modes, each with its credit in sight (R-F3-1)."""

    def __init__(self, word_count: int) -> None:
        super().__init__(text("gui.dice.title"), text("gui.dice.intro"))
        for mode in (generation.FULL_DICE, generation.QUICK_DICE, generation.VIRTUAL_DIE):
            count = generation.rolls_needed(word_count, mode)
            credit = 0 if mode == generation.VIRTUAL_DIE else math.floor(count * assurance.BITS_PER_ROLL)
            explanation = text(f"gui.dice.{mode}.text", count=count, credit=credit, target=assurance.TARGETS[word_count])
            content = box(VERTICAL, label(text(f"gui.dice.{mode}.name", count=count), "choice-name"),
                          label(explanation, "choice-text"), spacing=4)
            choice = Gtk.Button(child=content, css_classes=["choice"])
            choice.connect("clicked", lambda _, value=mode: self.finish(value))
            self.add(choice)


class DicePage(Page):
    """Physical rolls typed with six buttons or the keys 1-6, or a virtual die (R-F3-2)."""

    def __init__(self, mode: str, count: int) -> None:
        virtual = mode == generation.VIRTUAL_DIE
        super().__init__(text("gui.rolls.title"), text("gui.rolls.virtual" if virtual else "gui.rolls.physical"))
        self._count, self._rolls = count, []
        self._counter = label("", "counter")
        self._shown = label(" ", "level")
        if virtual:
            self.add(button(text("gui.rolls.roll"), lambda: self._add(sources.virtual_die()), "primary"))
        else:
            dice = [button(str(value), lambda value=value: self._add(value), "die") for value in range(1, 7)]
            self.add(box(HORIZONTAL, *dice))
            keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
            keys.connect("key-pressed", self._key)
            self.add_controller(keys)
        self.add(self._counter, self._shown)
        self._virtual = virtual
        self._update()

    def _key(self, _: Gtk.EventControllerKey, value: int, *__: object) -> bool:
        character = chr(Gdk.keyval_to_unicode(value) or 0)
        if character in "123456":
            self._add(int(character))
            return True
        return False

    def _add(self, value: int) -> None:
        self._rolls.append((value, time.monotonic_ns()))
        self._update()
        if len(self._rolls) == self._count:
            self.finish(self._rolls)

    def _update(self) -> None:
        self._counter.set_label(text("gui.rolls.counter", done=len(self._rolls), count=self._count))
        if self._rolls and not self._virtual:
            self._shown.set_label(text("gui.rolls.last", value=self._rolls[-1][0]))

