"""Between the two journeys: the words are ready, and there are two roads (R-GUI-11)."""

import cairo
from gi.repository import Gtk

from ..base.messages import text
from ..seed import assurance, extract
from ..seed.generation import SKIPPED, Generation
from . import board
from .board import disc, mix, polygon
from .figures import BLACK, WHITE, WOOD, cactus, chest, cowboy
from .ground import soils
from .page import Page
from .sea import DICE, KEYS, Trip
from .table import BoardPage
from .themes import Theme, rgb
from .widgets import switch

SCENE = 40, 97, 880, 330
HORIZON = 268
# Each sign: its tip, the other end, the height of its middle, how much it leans.
SIGNS = {"stay": (206, 462, 166, -0.035), "hide": (764, 498, 203, 0.03)}
MESAS = ((0.30, ((96, 232, 150), (742, 226, 190), (300, 246, 90))), (0.52, ((30, 220, 118), (836, 208, 130), (640, 244, 62))))
CACTI = ((176, 330, 1.0), (806, 344, 1.25), (650, 298, 0.55), (300, 292, 0.45))
STONES = ((250, 392, 7), (720, 396, 9), (610, 340, 4), (120, 372, 6), (872, 380, 7), (344, 336, 4))


def _gradient(c, top: float, bottom: float, first, second) -> None:
    x, _, w, _ = SCENE
    shade = cairo.LinearGradient(0, top, 0, bottom)
    shade.add_color_stop_rgb(0, *first)
    shade.add_color_stop_rgb(1, *second)
    c.set_source(shade)
    c.rectangle(x, top, w, bottom - top)
    c.fill()


def _landscape(c, theme: Theme) -> None:
    """A desert at dusk, or at night in the dark themes, and a road that splits."""
    x, y, w, h = SCENE
    hollow, accent, night = rgb(theme.hollow), rgb(theme.accent[0]), theme.dark
    far = lambda share: mix(mix(hollow, accent, 0.30), mix(WOOD[1], BLACK, 0.35) if night else WOOD[1], share)
    c.save()
    board.rounded(c, x, y, w, h, 12)
    c.clip()
    _gradient(c, y, HORIZON, rgb(theme.table[1]) if night else mix(hollow, accent, 0.10), mix(hollow, accent, 0.42 if night else 0.62))
    for k in range(38 if night else 0):
        disc(c, x + 23 * k + 11, y + 12 + (k * 53) % 96, 0.9 + (k % 3) * 0.35, theme.ivory[0], 0.75)
    light = theme.ivory[0] if night else (1, 0.95, 0.8)
    halo = cairo.RadialGradient(480, HORIZON - 12, 20, 480, HORIZON - 12, 190)
    halo.add_color_stop_rgba(0, *light, 0.75)
    halo.add_color_stop_rgba(1, *light, 0)
    c.set_source(halo)
    c.rectangle(x, y, w, h)
    c.fill()
    disc(c, 480, HORIZON - 12, 40, light if night else mix(accent, WHITE, 0.80))
    for share, mesas in MESAS:
        for left, high, wide in mesas:
            polygon(c, far(share), (left - 26, HORIZON + 6), (left - 5, high + 20), (left, high), (left + wide * 0.62, high - 3),
                    (left + wide * 0.66, high + 11), (left + wide, high + 12), (left + wide + 8, high + 26), (left + wide + 30, HORIZON + 6))
    _gradient(c, HORIZON, y + h, mix(soils(theme)[0], accent, 0.12), soils(theme)[2])
    for side in (-1, 1):
        polygon(c, mix(soils(theme)[0], WHITE, 0.10 if night else 0.35), (480 + 118 * side, y + h + 4),
                (480 + side * 60, 372, 480 + side * 150, 326, 480 + side * 436, HORIZON + 17), (480 + side * 436, HORIZON + 11),
                (480 + side * 190, 300, 480 + side * 20, 318, 480 - side * 60, y + h + 4))
    for px, py, size in CACTI:
        cactus(c, px, py, 40 * size, theme)
    for px, py, r in STONES:
        disc(c, px, py, 1.7 * r, far(0.75), 0.55, flat=0.47)
    for px, py, wide in ((482, 344, 20), (424, 415, 46), (540, 416, 42)):  # shadows of the post, of the man and of the chest
        disc(c, px, py, wide, (0.10, 0.06, 0.03), 0.22, flat=0.16)
    c.restore()


def _signpost(c, theme: Theme, hot: str | None) -> None:
    """The sign under the pointer lights up."""
    board.panel(c, 473, 140, 14, 210, mix(WOOD[1], BLACK, 0.10), 3)
    for key, (tip, back, middle, lean) in SIGNS.items():
        side, half = 1 if tip > back else -1, 27
        tip, back = tip - 480, back - 480
        c.save()
        c.translate(480, middle)
        c.rotate(lean)
        for drop, colour in ((4, mix(WOOD[1], BLACK, 0.15)), (0, mix(WOOD[0], (1, 0.92, 0.75), 0.42 if key == hot else 0.12))):
            polygon(c, colour, (back - side * 34, drop - half), (tip - side * 30, drop - half), (tip, drop), (tip - side * 30, drop + half),
                    (back - side * 34, drop + half), (back - side * 26, drop))
        for grain in (-14, 5, 17):
            board.line(c, (back, grain), (tip - side * 36, grain + 2))
        board.stroke(c, WOOD[1], 1, 0.35)
        for nail in (-12, 12):
            disc(c, 0, nail, 2.2, "#3a2a1c", 0.8)
        centre = (tip + back) / 2 - side * 2
        board.write(c, text(f"gui.crossroads.{key}-sign"), centre, -8, 18, "#2a1c12", theme.title_font, theme.title_bold)
        board.write(c, text(f"gui.crossroads.{key}-note"), centre, 12, 12.5, "#2a1c12")
        c.restore()


def _small_sign(_: Gtk.DrawingArea, c, width: int, height: int) -> None:
    """The same post with its two ways, as small as a letter."""
    middle = width / 2
    board.panel(c, middle - 1.8, 0, 3.6, height, mix(WOOD[1], BLACK, 0.10), 1.5)
    for side, top in ((-1, 2), (1, 13)):
        polygon(c, WOOD[0], (middle - side * 8, top), (middle + side * 8, top), (middle + side * 15, top + 4.5), (middle + side * 8, top + 9), (middle - side * 8, top + 9))


def way_back(page: Page, result: object) -> Gtk.Button:
    """Every page that leads back to the crossroads has the same button, with the two roads on it (R-GUI-11)."""
    picture = Gtk.DrawingArea(width_request=32, height_request=26, valign=Gtk.Align.CENTER)
    picture.set_draw_func(_small_sign)
    return page.action(text("gui.crossroads.back"), lambda: page.finish(result), picture=picture)


class Crossroads(BoardPage):
    """Finishes with "stay", "hide" or "dice". None is final: one can come back here until a file is written."""

    explains = True

    def __init__(self, session: Generation, trip: Trip, count: int) -> None:
        super().__init__(text("gui.crossroads.title"))
        self.count = count
        self._session, self._trip, self._hot = session, trip, None
        lengths = list(extract.WORD_COUNTS)
        if not session.settled:
            self.action(text("gui.crossroads.dice"), lambda: self.finish("dice"))
        if not trip.seen:
            self.actions.append(switch([text(f"gui.lanes.{n}") for n in lengths], lengths.index(count), lambda i: self._choose(lengths[i])))
        for key in ("stay", "hide"):
            self.action(text(f"gui.crossroads.{key}"), lambda key=key: self.finish(key), "main" if key == "hide" else "quiet")
        self.default = self.actions.get_last_child()
        self._choose(count)

    def _choose(self, count: int) -> None:
        """Words that have been seen cannot change any more (R-F3-3)."""
        self.count = count
        self.hint = text("gui.crossroads.seen" if self._trip.seen else "gui.crossroads.ready", count=count)
        self.area.queue_draw()

    def _sign_at(self, x: float, y: float) -> str | None:
        for key, (tip, back, middle, lean) in SIGNS.items():
            if min(tip, back) < x < max(tip, back) and abs(y - middle - lean * (x - 480)) < 30:
                return key
        return None

    def moved(self, x: float, y: float) -> None:
        if (hot := self._sign_at(x, y)) != self._hot:
            self._hot = hot
            self.area.set_cursor_from_name("pointer" if hot else None)
            self.area.queue_draw()

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        if sign := self._sign_at(x, y):
            self.finish(sign)

    def draw(self, c, theme: Theme) -> None:
        _landscape(c, theme)
        _signpost(c, theme, self._hot)
        cowboy(c, 424, 415, 150, theme)
        chest(c, 540, 416, 66, theme)
        trust, enough = self._session.trust(self.count), assurance.ENOUGH_ROLLS[self.count]
        on_dice = trust.whom == assurance.DICE
        statement, detail = trust.explain()
        who = text("gui.played", **{name: text(f"gui.played-by.{self._trip.played.get(stop, SKIPPED)}") for name, stop in (("keys", KEYS), ("dice", DICE))})
        rolls = text("gui.rolls-enough" if on_dice else "gui.rolls", done=self._session.real_rolls, enough=enough)
        board.panel(c, 40, 438, 880, 56, theme.hollow, 12)
        board.panel(c, 40, 438, 6, 56, theme.good if on_dice else theme.accent[0], 3)
        board.write(c, statement, 62, 456, 16, theme.text, bold=True, align=0, room=560)
        board.write(c, detail, 62, 478, 13.5, theme.muted, align=0, room=600)
        board.write(c, who, 904, 456, 13, theme.muted, align=1, room=260)
        board.write(c, rolls, 904, 478, 13, theme.muted, align=1, room=230)
        board.write(c, text("gui.crossroads.not-final"), 480, 509, 13.5, theme.muted, room=864)
