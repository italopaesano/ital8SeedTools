"""The hideout: choosing its rooms, closing them from the bottom up, and coming back for the treasure (§9)."""

import time

from ..base.messages import text
from ..seed.records import PRESSED
from ..seed.extract import WORD_COUNTS
from ..seed.password import WORDS
from . import board
from .board import mix
from .crossroads import way_back
from .figures import lock
from .games import settle
from .ground import CRYPT, HATCH, MAP, STAGES, WALL, Site, draw_ground, draw_return, room_at
from .journey import BAND, Journey, MapPage, Stop, numbered
from .table import BoardPage
from .themes import Theme, piece, rgb

SHUT, OPEN, TO_DO, BARE = "shut", "open", "to do", "bare"  # state of a box
Box = tuple[str, str, str]  # name, what it is, state


def _stop(stage: int) -> Stop:
    name = STAGES[stage]
    return Stop(text(f"gui.ground.{name}"), text(f"gui.ground.note.{name}"), "✕" if stage == MAP else "")


def _box(room: int, state: str, kind: str = "") -> Box:
    """`kind` is the password of the crypt, when it is known."""
    name = STAGES[room]
    what = text(f"gui.boxes.kind.{kind}") if room == CRYPT and kind else text(f"gui.boxes.{name}")
    said = text("gui.ground.open") if state == OPEN else text("gui.boxes.both", what=what, role=text(f"gui.boxes.{name}-role"))
    return text(f"gui.ground.{name}"), said, state


def _bare_box() -> Box:
    """The chest without the crypt: whoever gets there reads everything."""
    return text("gui.ground.chest"), text("gui.boxes.chest"), BARE


def draw_boxes(c, theme: Theme, boxes: list[Box], said: str) -> None:
    """One inside the other, as whoever digs finds them. Only the crypt has a real lock."""
    x, y, w, h = BAND
    board.panel(c, x, y, w, h, theme.hollow, 14)
    board.write(c, said, x + 18, y + 16, 13, theme.muted, align=0, room=w - 36)
    step, middle = {1: 0, 2: 330, 3: 226}[len(boxes)], y + 31 + (h - 41) / 2
    for number, (name, what, state) in enumerate(boxes):
        box_inside = number < len(boxes) - 1
        left, top = x + 14 + number * step, y + 31 + number * 6
        room = step - 24 if box_inside else x + w - 84 - (left + 18)  # up to the next box, or to the lock
        board.rounded(c, left, top, w - 28 - number * (step + 10), h - 41 - number * 12, 10)
        if state != TO_DO:
            board.ink(c, mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.16 + 0.10 * number) if state == SHUT else mix(rgb(theme.hollow), rgb(theme.board), 0.75))
            c.fill_preserve()
        dash = {TO_DO: (0.55, (5, 5)), BARE: (1, (5, 5))}.get(state, ())
        board.stroke(c, {SHUT: theme.accent[0], OPEN: theme.good, TO_DO: theme.muted, BARE: theme.stop[0]}[state], 1.8, *dash)
        board.write(c, name, left + 18, middle - 11, 15.5, theme.text, bold=True, align=0)
        board.write(c, what, left + 18, middle + 11, 12.5, theme.good if state == OPEN else theme.muted, bold=state == OPEN, align=0, room=room)
    if boxes[-1][0] != "?":
        shut = boxes[-1][2] == SHUT
        lock(c, x + w - 66, middle + 3, 28, theme, piece(*theme.accent), closed=shut, full=shut)


class Dig(Journey):
    """From the bottom up: each room is closed before going on to the next."""

    def __init__(self, site: Site | None = None, count: int = max(WORD_COUNTS)) -> None:
        super().__init__([])
        self.title = text("gui.ground.title")
        self.kind, self.count = WORDS, count
        self.plan(site or Site())

    def plan(self, site: Site) -> None:
        """The map is built from the chosen rooms, whatever they are (R-GUI-12)."""
        self.site = site
        self.stops = [Stop()] + numbered([_stop(stage) for stage in site.order])
        self.changed()

    @property
    def closed(self) -> set[int]:
        return {room for room in self.site.rooms if self.site.index(room) in self.played}

    def draw(self, c, theme: Theme) -> None:
        closed = self.closed
        boxes = [_box(room, SHUT if room in closed else TO_DO, self.kind if room in closed else "") for room in reversed(self.site.rooms)]
        if self.site.bare:
            boxes.append(_bare_box())
        draw_boxes(c, theme, boxes, text("gui.boxes.said-bare" if self.site.bare else "gui.boxes.said" if len(boxes) > 1 else "gui.boxes.said-one"))


class Back(Journey):
    """The same doors the other way round. Without the map they are found one at a time (R-REC-1)."""

    def __init__(self, rooms: list[int] | None = None, kind: str = "") -> None:
        super().__init__([])
        self.title = text("gui.return.title")
        self.known, self.kind = rooms is not None, kind
        self.complete = self.known  # whether there is nothing left to discover
        self._arrange(rooms or [])

    @staticmethod
    def can_draw(rooms: list[int]) -> bool:
        """Only the order this program uses: archive, image, encryption, each at most once."""
        return bool(rooms) and rooms == sorted(set(rooms), reverse=True)

    @property
    def bare(self) -> bool:
        """There was no crypt: the last door leads straight to the chest."""
        return self.complete and CRYPT not in self.rooms

    def _arrange(self, rooms: list[int]) -> None:
        self.rooms = rooms
        self.site = Site(rooms)
        self.stops = [Stop()] + numbered([*map(_stop, rooms), Stop(text("gui.return.treasure"), "", "★")])
        self.changed()

    def discover(self, room: int) -> None:
        self._arrange([*self.rooms, room])

    @property
    def found(self) -> int:
        """How many doors one knows about: all of them with the map, only those already reached without."""
        return len(self.rooms) if self.known else min(len(self.rooms), max(self.now, *self.played, 0))

    @property
    def visible(self) -> int:
        return self.found + 1

    @property
    def opened(self) -> set[int]:
        return {room for number, room in enumerate(self.rooms, 1) if number in self.played}

    def mark(self, stop: int) -> str:
        return super().mark(stop) if self.complete or stop <= self.found else "?"

    def draw(self, c, theme: Theme) -> None:
        opened = self.opened
        boxes = [_box(room, OPEN if room in opened else SHUT, self.kind) for room in self.rooms[: self.found]]
        if self.bare:
            boxes.append(_bare_box())
        elif CRYPT not in self.rooms[: self.found]:
            boxes.append(("?", text("gui.boxes.unknown"), TO_DO))
        draw_boxes(c, theme, boxes, text("gui.boxes.said-back"))


class Design(BoardPage):
    """Which rooms the hideout has: the map is built while one chooses (R-GUI-12)."""

    explains = True
    TOP, WIDE, HIGH, PITCH = 382, 284, 92, 298  # of the cards

    def __init__(self, dig: Dig, can_go_back: bool) -> None:
        super().__init__(text("gui.design.title"), text("gui.design.hint"))
        self._dig, self._before, self._since, self._hot = dig, dig.site, 0.0, None
        if can_go_back:
            way_back(self, False)
        self.next(lambda: self.finish(True), text("gui.design.go"))
        self._allow()

    def _allow(self) -> None:
        """Without any door there would be nothing to hide behind; and an image needs to be kept as it is (R-STEGO-8)."""
        self.default.set_sensitive(bool(self._dig.site.rooms))
        self.hint = text("gui.design.image-alone" if self._dig.site.image_alone else "gui.design.hint")

    def _room_at(self, x: float, y: float) -> int | None:
        """A room can be touched on the map or on its card."""
        for number, room in enumerate((CRYPT, WALL, HATCH)):
            if 0 < x - BAND[0] - number * self.PITCH < self.WIDE and 0 < y - self.TOP < self.HIGH:
                return room
        return room_at(x, y)

    def moved(self, x: float, y: float) -> None:
        if (hot := self._room_at(x, y)) != self._hot:
            self._hot = hot
            self.area.set_cursor_from_name("pointer" if hot else None)
            self.area.queue_draw()

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        self._touch(self._room_at(x, y))

    def key(self, kind: int, value: int, code: int, milliseconds: int) -> bool:
        """The numbers of the cards do the same as the mouse."""
        room = {ord("1"): CRYPT, ord("2"): WALL, ord("3"): HATCH}.get(value)
        if kind == PRESSED and room:
            self._touch(room)
        return bool(room)

    def _touch(self, room: int | None) -> None:
        if room:
            self._before, self._since = self._dig.site, time.monotonic()
            self._dig.plan(Site({*self._dig.site.rooms} ^ {room}))
            self._allow()
            self.animate()

    def draw(self, c, theme: Theme) -> None:
        dig, come = self._dig, min(1.0, (time.monotonic() - self._since) / 0.4)
        if come < 1:  # the new tunnels appear over the old ones
            site, dig.site = dig.site, self._before
            draw_ground(c, theme, dig, 0, names=False, planning=True)
            dig.site = site
            c.push_group()
        draw_ground(c, theme, dig, 0, planning=True)
        if come < 1:
            c.pop_group_to_source()
            c.paint_with_alpha(come)
        for number, room in enumerate((CRYPT, WALL, HATCH)):
            self._card(c, theme, number, room, room in dig.site.rooms)
        doors = len(dig.site.rooms)
        if dig.site.bare:  # the advice stays in sight as long as it is not followed
            said = text("gui.design.bare" if doors else "gui.design.nothing")
            wide = board.width(c, said, 15, bold=True) + 34
            board.panel(c, 480 - wide / 2, 486, wide, 28, theme.stop[0], 9)
            board.write(c, said, 480, 500, 15, "#ffffff", bold=True)
        else:
            board.write(c, text(f"gui.design.passwords.{doors}"), 480, 500, 15, theme.text, bold=True, room=864)

    def _card(self, c, theme: Theme, number: int, room: int, chosen: bool) -> None:
        left, top, name = BAND[0] + number * self.PITCH, self.TOP, STAGES[room]
        missing = not chosen and (room == CRYPT or room == HATCH and self._dig.site.image_alone)  # the program recommends it
        board.panel(c, left, top, self.WIDE, self.HIGH, theme.hollow, 12)
        board.rounded(c, left + 1, top + 1, self.WIDE - 2, self.HIGH - 2, 11)
        board.stroke(c, theme.accent[0] if chosen else theme.stop[0] if missing else theme.muted, 2,
                     1 if chosen or missing or room == self._hot else 0.45, () if chosen else (5, 5))
        board.circle(c, left + 30, top + 29, 12.5)
        if chosen:
            board.fill(c, theme.accent[0])
            board.mark(c, "✓", left + 30, top + 29, 15, theme.ink)
        else:
            board.stroke(c, theme.stop[0] if missing else theme.muted, 1.8)
        board.write(c, text(f"gui.ground.{name}"), left + 54, top + 29, 17, theme.text, bold=True, align=0, room=self.WIDE - 90)
        board.write(c, str(number + 1), left + self.WIDE - 20, top + 29, 13, theme.muted)
        board.write(c, text(f"gui.design.{name}"), left + 18, top + 58, 13.5, theme.text, align=0, room=self.WIDE - 32)
        role = text(f"gui.design.missing.{name}" if missing else f"gui.design.{name}-role")
        board.write(c, role, left + 18, top + 76, 13, theme.text if missing else theme.muted, bold=missing, align=0, room=self.WIDE - 32)


class GroundMap(MapPage):
    """From one door to the next. Until a file has been written, one can still change road."""

    SECONDS = 1.7

    def __init__(self, dig: Dig, stage: int, crossroads: bool) -> None:
        name = STAGES[stage]
        left = dig.site.bare and stage == dig.site.order[0]  # the chest is put down on the way there
        super().__init__(dig, dig.site.index(stage), text(f"gui.ground.first.{name}" if left else f"gui.ground.hint.{name}"))
        if stage != MAP and crossroads:
            way_back(self, "back")
        elif stage != MAP:  # what is being hidden existed already
            self.action(text("gui.design.back"), lambda: self.finish("back"))
        self.next(lambda: self.travel(self._target), text(f"gui.ground.go.{name}"))

    def draw(self, c, theme: Theme) -> None:
        draw_ground(c, theme, self.journey, self.here, self._target, walking=self.moving)
        self.journey.draw(c, theme)


class ReturnMap(MapPage):
    """One stops in front of every door: only the sheet of paper opens them."""

    SECONDS = 1.9

    def __init__(self, back: Back, target: int) -> None:
        self._last = target > len(back.rooms)
        where = "treasure" if self._last else STAGES[back.rooms[target - 1]] if back.known else "dark"
        super().__init__(back, target, text(
            "gui.return.last-bare" if self._last and back.bare else "gui.return.last" if self._last else "gui.return.first" if back.known and target == 1 else "gui.return.right" if back.known else
            "gui.return.dark" if target == 1 else "gui.return.dark-more"))
        self.next(lambda: self.travel(target), text(f"gui.return.go.{where}"))

    def draw(self, c, theme: Theme) -> None:
        back, here = self.journey, self.here
        near = 0.8 if back.bare else 0.35  # the lid moves when one is in front of the chest
        lid = settle((here - len(back.rooms) - near) / min(0.5, 1 - near)) if self._last else 0
        draw_return(c, theme, back, here, self._target, self.moving, lid)
        back.draw(c, theme)
