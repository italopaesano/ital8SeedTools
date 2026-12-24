"""I viaggi del bozzetto: a che punto siamo, le mappe su cui ci si muove, la striscia in alto."""

import math
import time
from dataclasses import dataclass, replace

from ital8_seed_tools.gui import board, games, widgets  # prepara GTK

from gi.repository import GLib, Gtk

from ital8_seed_tools import assurance, sources
from ital8_seed_tools.generation import COMPUTER, SKIPPED, USER
from ital8_seed_tools.gui.table import BoardPage
from ital8_seed_tools.gui.themes import piece, rgb

import chart
import underground as below
from underground import CRYPT, FILE, HATCH, MAP, WALL

PORT, MACHINE, CHIP, KEYS, DICE, CHEST = range(6)
GOAL = 24
SHEET = 40, 97, 880, 274
BAND = 40, 378, 880, 137


# --- a che punto siamo ----------------------------------------------------------------

@dataclass(frozen=True)
class Stop:
    name: str = ""
    note: str = ""
    mark: str = ""


class Journey:
    """Un viaggio a tappe; `stops[0]` è la partenza. Lo leggono la mappa e la striscia in alto."""

    title = ""

    def __init__(self, stops: list[Stop]) -> None:
        self.stops, self.place, self.current = stops, 0, None
        self.played: dict[int, str] = {}  # tappa -> chi l'ha fatta
        self.changed = lambda: None

    @property
    def now(self) -> int:
        return self.place if self.current is None else self.current

    def finish(self, stop: int, player: str = USER) -> None:
        self.played[stop] = player

    def mark(self, stop: int) -> str:
        if stop in self.played:
            return "–" if self.played[stop] == SKIPPED else "✓"
        return self.stops[stop].mark

    def visible(self) -> int:
        """Quante tappe mostrare in alto."""
        return len(self.stops) - 1


def numbered(stops: list[Stop]) -> list[Stop]:
    return [stop if stop.mark else replace(stop, mark=str(number)) for number, stop in enumerate(stops, 1)]


class Trip(games.Match, Journey):
    """La mappa delle chiavi: quattro fonti, quattro corsie con il loro lucchetto."""

    title = "La mappa delle chiavi"
    pretend: bool | None = None  # solo nel bozzetto: far finta che il chip ci sia, o che manchi

    def __init__(self) -> None:
        games.Match.__init__(self)
        Journey.__init__(self, [Stop()] + numbered([
            Stop("Il computer", "pesca sempre"), Stop("Il chip", "pesca da solo, se c'è"), Stop("La tastiera", "se vuoi"),
            Stop("I dadi", "se vuoi"), Stop("Il forziere", "le tue parole", "★")]))
        self.chip = sources.detect() != "kernel" if self.pretend is None else self.pretend
        self.seen = False  # le parole sono state guardate: da lì in poi non cambiano più
        self._closed_at: dict[int, float] = {}
        self._orders = {}
        for stop in (MACHINE, CHIP, KEYS):  # le caselle del computer si accendono a caso, come le luci della prima pagina
            order = list(range(board.SQUARES))
            sources.shuffle(order)
            self._orders[stop] = tuple(order)

    def finish(self, stop: int, player: str = USER) -> None:
        """La tappa è conclusa: il lucchetto scatta, bene o male, oppure resta aperto."""
        super().finish(stop, player)
        self._closed_at[stop] = time.monotonic()

    def lanes(self) -> list[chart.Lane]:
        now, start = time.monotonic(), tuple(range(board.SQUARES))
        since = lambda stop: now - self._closed_at[stop] if stop in self._closed_at else 0
        shut = lambda stop, wait=0.45: games.settle((since(stop) - wait) / 0.35)
        poured = lambda stop: 24.01 * min(1, since(stop) / 0.95)
        drawn = lambda stop, ready: "pescato: 256 bit" if stop in self.played else ready
        rows = [chart.Lane("Computer", drawn(MACHINE, "pesca per primo"), poured(MACHINE), "solid", True, shut(MACHINE, 1), order=self._orders[MACHINE])]
        if self.chip:
            rows.append(chart.Lane("Chip", drawn(CHIP, "pesca da solo"), poured(CHIP), "solid", True, shut(CHIP, 1), order=self._orders[CHIP]))
        else:
            rows.append(chart.Lane("Chip", "qui non si può leggere", 0, "solid", True, absent=True))

        keys, bits = self.played.get(KEYS), self.estimate.bits
        if keys == COMPUTER:
            rows.append(chart.Lane("Tastiera", "chiuso male: dal computer", poured(KEYS), "pale", True, badly=True, order=self._orders[KEYS]))
        else:
            said = "saltata: resta aperto" if keys == SKIPPED else f"stima: {round(bits)} bit" if bits or self.current == KEYS else "se vuoi"
            rows.append(chart.Lane("Tastiera", said, bits / board.SQUARE_BITS, "striped", False, shut(KEYS) if keys == USER else 0, active=self.current == KEYS))

        dice, real, enough = self.played.get(DICE), len(self.real), assurance.ENOUGH_ROLLS[GOAL]
        if (self.virtual or dice == COMPUTER) and not real:
            alone = dice == COMPUTER and not self.virtual
            rows.append(chart.Lane("Dadi", "chiuso male: virtuali", poured(DICE) if alone else len(self.virtual) / 4, "pale", True,
                                   badly=bool(dice), active=self.current == DICE, order=self._orders[MACHINE] if alone else start))
        else:
            said = ("saltati: resta aperto" if dice == SKIPPED else "se vuoi" if self.current != DICE and not real else
                    f"{real} lanci su {enough}" if real < enough else f"{real} lanci: bastano")
            rows.append(chart.Lane("Dadi", said, real * math.log2(6) / board.SQUARE_BITS, "solid", False, shut(DICE) if real and dice else 0, active=self.current == DICE))
        return rows

    def draw(self, c, theme) -> None:
        chart.lanes(c, *BAND, self.lanes(), theme)


KEY = {"words": "8 parole", "code": "un codice", "own": "la tua password"}
BOXES = {HATCH: ("La botola", "un archivio", "scoraggia i curiosi"), WALL: ("La parete", "un'immagine", "nasconde"),
         CRYPT: ("La cripta", "una password", "protegge davvero")}


class Dig(Journey):
    """Il nascondiglio: si parte dal fondo e si risale, chiudendo una porta alla volta."""

    title = "Il nascondiglio"
    WHAT = {CRYPT: Stop("La cripta", "cifratura"), WALL: Stop("La parete", "un'immagine"), HATCH: Stop("La botola", "un archivio"),
            FILE: Stop("Il file", "il backup"), MAP: Stop("La mappa", "la ricetta", "✕")}

    def __init__(self, site: below.Site, count: int = GOAL) -> None:
        super().__init__([])
        self.kind, self.fingerprint, self.count = "words", "", count
        self.plan(site)

    def plan(self, site: below.Site) -> None:
        """La mappa si costruisce dai passaggi scelti."""
        self.site = site
        self.stops = [Stop("Il forziere")] + numbered([self.WHAT[stage] for stage in site.order])
        self.changed()

    @property
    def closed(self) -> set[int]:
        return {room for room in self.site.rooms if self.site.index(room) in self.played}

    def draw(self, c, theme) -> None:
        boxes = [(name, f"{KEY[self.kind] if room == CRYPT and room in self.closed else what}: {role}", "closed" if room in self.closed else "todo")
                 for room, (name, what, role) in BOXES.items() if room in self.site.rooms]
        draw_boxes(c, theme, boxes, "Cosa incontra chi scava, da fuori verso dentro. " + (
            "Solo la cripta protegge davvero: il resto nasconde." if len(boxes) > 1 else "Una porta sola, ma è quella che protegge davvero."))


class Back(Journey):
    """Il ritorno: le stesse porte al contrario. Senza la mappa si scoprono una alla volta."""

    title = "Il ritorno"

    def __init__(self, site: below.Site, kind: str, known: bool = True) -> None:
        self.site, self.kind, self.known = site, kind, known
        self.rooms = list(reversed(site.rooms))
        super().__init__([Stop()] + numbered([*(Dig.WHAT[room] for room in self.rooms), Stop("Il tesoro", "", "★")]))

    @property
    def opened(self) -> set[int]:
        return {room for number, room in enumerate(self.rooms, 1) if number in self.played}

    @property
    def found(self) -> int:
        """Quante porte si conoscono: con la mappa tutte, senza solo quelle già raggiunte."""
        return len(self.stops) - 1 if self.known else max(self.now, *self.played, 0)

    def visible(self) -> int:
        return min(self.found + 1, len(self.stops) - 1)

    def mark(self, stop: int) -> str:
        return super().mark(stop) if stop <= self.found else "?"

    def draw(self, c, theme) -> None:
        boxes = []
        for number, room in enumerate(self.rooms, 1):
            name, what, role = BOXES[room]
            if number <= self.found:
                opened = room in self.opened
                boxes.append((name, "aperta" if opened else f"{KEY[self.kind] if room == CRYPT else what}: {role}", "open" if opened else "closed"))
        if not self.known and len(boxes) < len(self.rooms):
            boxes.append(("?", "ancora da scoprire", "todo"))
        draw_boxes(c, theme, boxes, "Da fuori verso dentro, una porta alla volta. Le password sono solo sul tuo foglio.")


def draw_boxes(c, theme, boxes: list[tuple[str, str, str]], said: str) -> None:
    """Scatole una dentro l'altra, dalla più esterna. L'ultima, la cripta, è la sola con un lucchetto vero."""
    x, y, w, h = BAND
    board.panel(c, x, y, w, h, theme.hollow, 14)
    board.write(c, said, x + 18, y + 16, 13, theme.muted, align=0)
    step, middle = {1: 0, 2: 330, 3: 226}[len(boxes)], y + 31 + (h - 41) / 2
    for i, (name, words, state) in enumerate(boxes):
        left, top, wide, high = x + 14 + i * step, y + 31 + i * 6, w - 28 - i * (step + 10), h - 41 - i * 12
        board.rounded(c, left, top, wide, high, 10)
        if state == "closed":
            c.set_source_rgb(*chart.mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.16 + 0.10 * i))
            c.fill_preserve()
        elif state == "open":
            c.set_source_rgb(*chart.mix(rgb(theme.hollow), rgb(theme.board), 0.75))
            c.fill_preserve()
        colour = {"closed": theme.accent[0], "open": theme.good, "todo": theme.muted}[state]
        c.set_source_rgba(*rgb(colour), 0.55 if state == "todo" else 1)
        c.set_line_width(1.8)
        c.set_dash([5, 5] if state == "todo" else [])
        c.stroke()
        c.set_dash([])
        board.write(c, name, left + 18, middle - 11, 15.5, theme.text, bold=True, align=0)
        board.write(c, words, left + 18, middle + 11, 12.5, theme.good if state == "open" else theme.muted, align=0, bold=state == "open")
    if boxes[-1][0] != "?":
        shut = boxes[-1][2] == "closed"
        chart.lock(c, x + w - 66, middle + 3, 28, theme, piece(*theme.accent), closed=float(shut), level=float(shut))


# --- la mappa per mare ------------------------------------------------------------------------

BUMPS = {
    MACHINE: (1.0, 0.86, 1.12, 0.95, 1.08, 0.84, 1.05, 0.93, 1.10),
    CHIP: (0.92, 1.10, 0.90, 1.08, 0.96, 1.12, 0.88, 1.04),
    KEYS: (0.96, 1.12, 0.88, 1.06, 0.97, 1.10, 0.90, 1.02),
    DICE: (1.08, 0.90, 1.02, 1.13, 0.87, 1.00, 1.09, 0.91, 0.98),
    CHEST: (1.02, 0.92, 1.10, 0.88, 1.06, 1.00, 0.90, 1.12, 0.95, 1.04),
}
ISLANDS = {MACHINE: (186, 172, 38), CHIP: (318, 316, 36), KEYS: (478, 170, 38), DICE: (628, 314, 38), CHEST: (802, 186, 50)}
LABELS = {MACHINE: (244, 152, 0), CHIP: (374, 316, 0), KEYS: (536, 150, 0), DICE: (686, 318, 0), CHEST: (806, 262, 0.5)}
WITH_CHIP = chart.Route([(84, 322), (196, 240), (322, 256), (474, 238), (620, 254), (742, 236)])
WITHOUT_CHIP = chart.Route([(84, 322), (196, 240), (334, 206), (474, 238), (620, 254), (742, 236)])
CHIP_STAMP = (322, 258)


def draw_sea(c, theme, trip, here: float, target: int, names: bool = True, sailing: bool = False, drawn_at: float = 0, start: float = 0, end: float = 0) -> None:
    now, ink, route = time.monotonic(), chart.inks(theme), WITH_CHIP if trip.chip else WITHOUT_CHIP
    chart.sheet(c, *SHEET, theme, (866, 336))
    chart.compass(c, 866, 336, 24, theme)
    chart.waves(c, theme)
    for stop, (x, y, radius) in ISLANDS.items():
        chart.island(c, x, y, radius, BUMPS[stop], theme, awake=float(stop == target), there=stop != CHIP or trip.chip)
    c.set_line_cap(1)
    c.set_line_width(2.4)
    c.set_dash([1, 8.5])
    route.trace(c, here, 5)
    c.set_source_rgba(*ink.coast, 0.95)
    c.stroke()
    c.set_dash([])
    if here > 0:
        route.trace(c, 0, here)
        c.set_line_width(3)
        c.set_source_rgb(*rgb(theme.accent[0]))
        c.stroke()
    flash = max(0.0, 1 - (now - drawn_at) / 1.8) if drawn_at else 0
    chart.lighthouse(c, 186, 188, 42, theme, flash if trip.place == MACHINE else 0.3 * (MACHINE in trip.played))
    chart.microchip(c, 318, 314, 30, theme, flash if trip.place == CHIP else 0.5 * (CHIP in trip.played), there=trip.chip)
    for i, letter in enumerate("AB"):
        board.tile(c, 451 + i * 28, 156 + i * 6, 24, 24, theme.ivory, theme, depth=4, radius=5)
        board.write(c, letter, 463 + i * 28, 168 + i * 6, 14, theme.ink, bold=True)
    board.die(c, 617, 318, 26, 5, theme.ivory, theme.ink, theme, angle=-0.14)
    board.die(c, 645, 306, 21, 2, theme.ivory, theme.ink, theme, angle=0.12)
    chart.chest(c, 802, 210, 68, theme)
    for stop in range(1, 6):
        at = CHIP_STAMP if stop == CHIP else route.stops[stop]
        there = stop != CHIP or trip.chip
        draw_stamp(c, theme, trip, stop, at, target, there)
        if names:
            left, top, align = LABELS[stop]
            note = trip.stops[stop].note if there else "qui non si può leggere"
            if stop in trip.played and there:
                note = "ha pescato" if stop in (MACHINE, CHIP) else {USER: "fatto da te", COMPUTER: "fatto dal computer", SKIPPED: "saltato"}[trip.played[stop]]
            board.write(c, trip.stops[stop].name, left, top, 16, theme.text if there else theme.muted, theme.title_font, theme.title_bold, align)
            board.write(c, note, left, top + 18, 12.5, theme.muted, align=align)
    x, y = route.at(here)
    # In porto la barca si ferma sopra il timbro, senza coprirlo; in viaggio scende sulla rotta.
    docked = max(0.0, 1 - 6 * min(here - start, end - here)) if sailing else 1
    chart.boat(c, x, y - 9 - 19 * docked * (here >= 0.5), 17, theme, roll=0.07 * math.sin(now * 7) if sailing else 0)


def draw_stamp(c, theme, journey, stop, at, target, there=True) -> None:
    """Il timbro della tappa: chi l'ha fatta si vede dal colore."""
    (x, y), who = at, journey.played.get(stop)
    done = who is not None
    face = rgb(theme.machine[0] if who == COMPUTER else theme.accent[0]) if done and who != SKIPPED else rgb(theme.board)
    c.new_path()
    c.arc(x, y, 13.5, 0, 2 * math.pi)
    board.fill(c, rgb(theme.accent[0]) if stop == target else chart.inks(theme).coast, 1 if there else 0.5)
    c.new_path()
    c.arc(x, y, 11.3, 0, 2 * math.pi)
    board.fill(c, face)
    chart.mark(c, journey.mark(stop), x, y, 14, theme.muted if who == SKIPPED or not there else theme.ink if done else theme.text)


class MapPage(BoardPage):
    """Una pagina tra una tappa e l'altra: dove siamo, cosa abbiamo fatto, dove si va adesso."""

    allows_recall, explains = False, True
    step = "map"
    SPEED = 1.15  # secondi per tappa

    def __init__(self, journey: Journey, target: int, hint: str) -> None:
        super().__init__(journey.title, hint)
        self.match = self.journey = journey
        self._target = target
        self._from = self._to = float(journey.place)
        self._left_at, self._lasts, self._timer, self._arrived = 0.0, 1.0, 0, True
        self._ending: object = None
        journey.current = None

    def travel(self, target: int, ending: object = "go", pause: int = 0) -> None:
        if not self._arrived:
            return
        self._arrived = False
        self._from, self._to, self._ending = float(self.journey.place), float(target), ending
        self._left_at = time.monotonic() + pause / 1000
        self._lasts = self.SPEED * (1 + 0.4 * (target - self.journey.place - 1))
        self.actions.set_sensitive(False)
        self.animate(self._lasts + pause / 1000 + 0.3)
        self._timer = GLib.timeout_add(int(self._lasts * 1000) + pause, self._land)

    def _land(self) -> bool:
        self._timer, self._arrived = 0, True
        self.journey.place = int(self._to)
        self.actions.set_sensitive(True)
        self.landed(self._ending)
        self.journey.changed()
        return False

    def landed(self, ending) -> None:
        self.finish(ending)

    @property
    def here(self) -> float:
        if self._arrived:
            return float(self.journey.place)
        t = max(0.0, min(1.0, (time.monotonic() - self._left_at) / self._lasts))
        return self._from + (self._to - self._from) * (t * t * (3 - 2 * t))

    @property
    def moving(self) -> bool:
        return not self._arrived and time.monotonic() > self._left_at

    def pause(self) -> None:
        """Se qualcosa copre la mappa si torna da dove si era partiti: niente va avanti da solo."""
        if self._timer:
            self.closed()
            self._arrived = True
            self.actions.set_sensitive(True)

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0


class SeaMap(MapPage):
    HINTS = {MACHINE: "Il primo sorteggio lo fa sempre il computer.", DICE: "Prossima tappa: i dadi, l'unica fonte fuori dal computer.",
             CHEST: "Le tappe sono finite: il forziere ti aspetta."}
    TO = {KEYS: "Vai alla tastiera", DICE: "Vai ai dadi", CHEST: "Vai al forziere"}

    def __init__(self, trip: Trip, target: int) -> None:
        super().__init__(trip, target, self.HINTS[target])
        self._drawn_at = 0.0
        self._skip = self.action("Vai subito al forziere", lambda: self.travel(CHEST, "skip"))
        self._skip.set_visible(target in (KEYS, DICE))
        self.next(lambda: self.travel(self._target), self.TO.get(target, "Avanti"))

    def shown(self) -> None:
        super().shown()
        if self.journey.place == PORT:
            self.default.set_sensitive(False)
            self.travel(MACHINE, "draw", pause=350)

    def landed(self, ending) -> None:
        """Le prime tappe sono automatiche: il computer e il chip pescano davanti ai tuoi occhi."""
        if ending != "draw":
            self.finish(ending)
            return
        trip, self._drawn_at = self.journey, time.monotonic()
        trip.finish(trip.place, COMPUTER)
        self.animate(2)
        if trip.place == MACHINE and trip.chip:
            self.hint = "Il computer ha pescato: 256 bit. Ora tocca al suo chip, che è un generatore diverso."
            self._target = CHIP
            self.travel(CHIP, "draw", pause=1700)
            return
        self.hint = ("Hanno pescato in due, il computer e il chip. Ora tocca a te, se vuoi." if trip.chip else
                     "Il computer ha pescato. Il chip qui non si può leggere: la barca lo salta, e il suo lucchetto resta aperto.")
        if not trip.chip:
            trip.played[CHIP] = SKIPPED
        self._target = KEYS
        widgets.rename(self.default, self.TO[KEYS])
        self.default.set_sensitive(True)
        self._skip.set_visible(True)

    def clicked(self, x, y, milliseconds) -> None:
        """Si può anche toccare l'isola in cui andare."""
        left, top, radius = ISLANDS.get(self._target, (0, 0, 0))
        if self.default.get_sensitive() and math.dist((x, y), (left, top)) < radius * 1.4:
            self.travel(self._target)

    def draw(self, c, theme) -> None:
        draw_sea(c, theme, self.journey, self.here, self._target, sailing=self.moving, drawn_at=self._drawn_at, start=self._from, end=self._to)
        self.journey.draw(c, theme)


# --- la mappa sotto terra ------------------------------------------------------------------------

def beside(site: below.Site, room: int) -> tuple[float, float]:
    """Il nome di una stanza sta a destra del pozzo da cui si risale."""
    return site.shafts[room] + 26, below.PLACES[room][1] - 22


def above(room: int) -> tuple[float, float]:
    x, y = below.PLACES[room]
    return x, y - {CRYPT: 56, WALL: 52, HATCH: 44}[room]


def place_name(c, theme, name: str, note: str, x: float, y: float, align: float = 0, dark: bool = False) -> None:
    colour = "#f3ead7" if dark else theme.text
    board.write(c, name, x, y, 15, colour, theme.title_font, theme.title_bold, align)
    board.write(c, note, x, y + 17, 12.5, colour, align=align, alpha=0.8)


def draw_ground(c, theme, dig: Dig, here: float, target: int = 0, names: bool = True, walking: bool = False, planning: bool = False) -> None:
    """Il viaggio per nascondere. Mentre si progetta (`planning`) si vedono anche le stanze che si possono aggiungere."""
    site, buried = dig.site, CRYPT in dig.closed
    chart.sheet(c, *SHEET, theme, (40, 98))
    below.section(c, *SHEET, theme)
    below.tunnels(c, theme, site, shaft_open=not buried)
    below.rooms(c, theme, site, dig.closed)
    if planning:
        below.ghosts(c, theme, site)
    x, y, way = below.along(site.legs, here)
    below.explorer(c, x, y, theme, walking=time.monotonic() if walking else 0, ladder=way == "ladder" and here % 1 > 0.02, loaded=not buried, left=way == "left")
    if not names:
        return
    for stop, stage in enumerate(site.order, 1):
        surface = stage in (FILE, MAP)
        px, py = site.stops[stage]
        at = (px, py + 21) if surface else above(stage)
        draw_stamp(c, theme, dig, stop, at, target)
        note = dig.stops[stop].note if stop not in dig.played else {CRYPT: "chiusa a chiave", WALL: "dipinta", HATCH: "chiusa"}.get(stage, "salvato")
        place_name(c, theme, dig.stops[stop].name, note, *((px + 20, py + 17) if surface else beside(site, stage)))
    if here <= 0.3 and not planning:
        place_name(c, theme, "Il forziere", "", 104, 172, 0.5)


class GroundMap(MapPage):
    """Tra una porta e l'altra. Finché non c'è un file si può ancora tornare al bivio."""

    HINTS = {CRYPT: "Il tesoro va nascosto. Si comincia dal fondo: la cripta, l'unica che protegge davvero.",
             WALL: "Il pozzo si è richiuso. Risalendo si dipinge la parete: un'immagine che nasconde il passaggio.",
             HATCH: "Quasi in superficie si mette la botola: un archivio dall'aria qualunque.",
             FILE: "Il nascondiglio è finito. Fuori ti resta in mano una cosa sola: un file.",
             MAP: "Sei proprio sopra il tesoro: resta da disegnare la mappa per ritrovarlo."}
    TO = {CRYPT: "Scendi alla cripta", WALL: "Vai alla parete", HATCH: "Vai alla botola", FILE: "Esci con il file", MAP: "Disegna la mappa"}
    SPEED = 1.7

    def __init__(self, dig: Dig, stage: int) -> None:
        target = dig.site.index(stage)
        super().__init__(dig, target, self.HINTS[stage])
        if stage != MAP:
            self.action("Torna al bivio", lambda: self.finish("fork"))
        self.next(lambda: self.travel(target), self.TO[stage])

    def draw(self, c, theme) -> None:
        draw_ground(c, theme, self.journey, self.here, self._target, walking=self.moving)
        self.journey.draw(c, theme)


class ReturnMap(MapPage):
    """La strada al contrario: davanti a ogni porta ci si ferma, e per aprirla serve il foglio."""

    TO = {HATCH: "Vai alla botola", WALL: "Vai alla parete", CRYPT: "Vai alla cripta"}
    SPEED = 1.9

    def __init__(self, back: Back, target: int) -> None:
        last = target == len(back.stops) - 1
        if last:
            hint, button = "L'ultima porta è aperta: il forziere è davanti a te.", "Apri il forziere"
        elif not back.known:
            hint, button = ("Senza la mappa si va a tentoni: il programma guarda il file e trova la prossima porta." if target == 1 else
                            "Una porta è aperta. Dietro c'è altro, ma non sai ancora cosa."), "Avanti, a tentoni"
        else:
            hint, button = "Si rifà la strada al contrario. La mappa dice dove andare, il foglio apre le porte." if target == 1 else \
                           "La porta si è aperta: la password sul foglio è giusta. Avanti.", self.TO[back.rooms[target - 1]]
        super().__init__(back, target, hint)
        self._last = last
        self.next(lambda: self.travel(target), button)

    def draw(self, c, theme) -> None:
        back, here = self.journey, self.here
        site, opened = back.site, back.opened
        chart.sheet(c, *SHEET, theme, (40, 98))
        below.section(c, *SHEET, theme)
        below.tunnels(c, theme, site, shaft_open=False)
        lid = games.settle((here - len(back.rooms) - 0.35) / 0.5) if self._last else 0
        below.rooms(c, theme, site, set(site.rooms) - opened, opened, chest_open=lid, with_map=back.known)
        x, y, way = below.along(site.back, here)
        if not back.known:
            trail = [below.along(site.back, here * k / 40)[:2] for k in range(41)]  # le gallerie già percorse restano illuminate
            below.darkness(c, theme, 53, 160, 854, 198, [*((px, py - 17, 46) for px, py in trail if py > 200), (x + 6, y - 15, 88)])
        for number, room in enumerate(back.rooms, 1):
            if number <= back.found:
                place_name(c, theme, back.stops[number].name, "aperta" if room in opened else back.stops[number].note, *self._label(site, room), dark=not back.known)
                draw_stamp(c, theme, back, number, self._stamp(site, room), self._target)
        below.explorer(c, x, y, theme, walking=time.monotonic() if self.moving else 0, ladder=way == "ladder" and here % 1 > 0.02, left=way == "left" and here > 0)
        back.draw(c, theme)

    @staticmethod
    def _stamp(site, room):
        return (site.exit + 38, 176) if room == HATCH else above(room)

    @staticmethod
    def _label(site, room):
        return (site.exit + 58, 169) if room == HATCH else beside(site, room)


# --- striscia in alto ----------------------------------------------------------------------------

class Strip(Gtk.DrawingArea):
    """La mappa in piccolo, sempre in alto: solo la tappa in corso ha il nome."""

    def __init__(self, journey: Journey) -> None:
        super().__init__(width_request=346, height_request=38, valign=Gtk.Align.CENTER)
        self.journey, self.theme = journey, None
        self.set_draw_func(self._draw)

    def _draw(self, _, c, width, height) -> None:
        theme, journey, y = self.theme, self.journey, height / 2
        now, count = journey.now, journey.visible()
        label = journey.stops[now].name.split(" ", 1)[-1].capitalize() if 0 < now <= count else ""
        c.select_font_face("Rubik", 0, 1)
        c.set_font_size(14)
        extra = c.text_extents(label).x_advance + 14 if label else 0
        gap = min(62.0, (width - 30 - extra) / max(1, count - 1))
        x, places = (width - gap * (count - 1) - extra) / 2, []
        for stop in range(1, count + 1):
            places.append(x)
            x += gap + (extra if stop == now else 0)
        for stop, (start, end) in enumerate(zip(places, places[1:]), 1):
            c.new_path()
            c.move_to(start + 14 + (extra if stop == now else 0), y)
            c.line_to(end - 14, y)
            c.set_line_width(2)
            c.set_line_cap(1)
            c.set_dash([] if stop < now else [1, 5])
            c.set_source_rgba(*rgb(theme.accent[0] if stop < now else theme.muted), 1 if stop < now else 0.8)
            c.stroke()
        c.set_dash([])
        for stop, x in enumerate(places, 1):
            who, current = journey.played.get(stop), stop == now
            good = who is not None and who != SKIPPED
            face = rgb(theme.accent[0]) if current else rgb(theme.good) if good else chart.mix(rgb(theme.table[0]), rgb(theme.muted), 0.25)
            c.new_path()
            c.arc(x, y, 11.5, 0, 2 * math.pi)
            board.fill(c, face)
            ink = theme.ink if current else (theme.table[1] if theme.dark else "#ffffff") if good else theme.text
            chart.mark(c, journey.stops[stop].mark if current else journey.mark(stop), x, y, 13, ink)
            if current:
                board.write(c, label, x + 19, y, 14, theme.text, bold=True, align=0)
