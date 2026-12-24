"""Bozzetto della 0.0.3: due viaggi, uno per mare e uno sotto terra.

Gira sul motore vero del programma, ma non protegge nulla: serve a vedere e provare.
"""

import math
import secrets
import time

from ital8_seed_tools.gui import app, board, flows, games, home, page, protection, widgets, window, words  # prepara GTK

from gi.repository import GLib, Gtk

from ital8_seed_tools import assurance, fingerprint, sources
from ital8_seed_tools.generation import COMPUTER, SKIPPED, USER, Generation, new_grid
from ital8_seed_tools.gui.dice import DicePage
from ital8_seed_tools.gui.flow import Background
from ital8_seed_tools.gui.table import BoardPage
from ital8_seed_tools.gui.themes import THEMES, piece, rgb

import chart
import underground as below
from underground import CRYPT, HATCH, MAP, START, TRIAL, WALL

PORT, MACHINE, CHIP, KEYS, DICE, CHEST = range(6)
GOAL = 24
CODE_LETTERS = "0123456789abcdefghjkmnpqrstvwxyz"  # senza i, l, o, u: sulla carta si confondono
LOOKS = ("scacchi-chiaro", "tavolo-chiaro", "scacchi", "tavolo")  # il primo è quello di partenza
SHEET = 40, 97, 880, 274
BAND = 40, 378, 880, 137
simulated_chip: bool | None = None  # solo nel bozzetto: far finta che il chip ci sia, o che manchi


# --- a che punto siamo ----------------------------------------------------------------

class Journey:
    """Un viaggio a tappe: dove siamo e chi ha fatto cosa. Lo leggono la mappa e la striscia in alto."""

    title, names, notes, marks = "", [], [], []

    def __init__(self) -> None:
        self.place, self.current = 0, None
        self.played: dict[int, str] = {}
        self.changed = lambda: None

    def mark(self, stop: int) -> str:
        if stop in self.played:
            return "–" if self.played[stop] == SKIPPED else "✓"
        return self.marks[stop]


class Trip(games.Match, Journey):
    """La mappa delle chiavi: quattro fonti, quattro corsie con il loro lucchetto."""

    title = "La mappa delle chiavi"
    names = ["", "Il computer", "Il chip", "La tastiera", "I dadi", "Il forziere"]
    notes = ["", "pesca sempre", "pesca da solo, se c'è", "se vuoi", "se vuoi", "le tue 24 parole"]
    marks = ["", "1", "2", "3", "4", "★"]

    def __init__(self) -> None:
        games.Match.__init__(self)
        Journey.__init__(self)
        self.chip = sources.detect() != "kernel" if simulated_chip is None else simulated_chip
        self.closed_at: dict[int, float] = {}

    def finish(self, stop: int, player: str) -> None:
        """La tappa è conclusa: il lucchetto scatta, bene o male, oppure resta aperto."""
        self.played[stop] = player
        self.closed_at[stop] = time.monotonic()

    def lanes(self) -> list[chart.Lane]:
        now = time.monotonic()
        since = lambda stop: now - self.closed_at.get(stop, now)
        shut = lambda stop: games.settle((since(stop) - 0.45) / 0.35) if stop in self.closed_at else 0
        poured = lambda stop: 24.01 * min(1, since(stop) / 0.6) if stop in self.closed_at else 0
        rows = [chart.Lane("Computer", "pescato: 256 bit" if MACHINE in self.played else "pesca per primo", poured(MACHINE), "solid", True, shut(MACHINE))]
        if self.chip:
            rows.append(chart.Lane("Chip", "pescato: 256 bit" if CHIP in self.played else "pesca da solo", poured(CHIP), "solid", True, shut(CHIP)))
        else:
            rows.append(chart.Lane("Chip", "qui non si può leggere", 0, "solid", True, absent=True))

        keys, bits = self.played.get(KEYS), self.estimate.bits
        if keys == COMPUTER:
            rows.append(chart.Lane("Tastiera", "chiuso male: dal computer", poured(KEYS), "pale", True, badly=True))
        else:
            said = "saltata: resta aperto" if keys == SKIPPED else f"stima: {round(bits)} bit" if bits or self.current == KEYS else "se vuoi"
            rows.append(chart.Lane("Tastiera", said, bits / board.SQUARE_BITS, "striped", False, shut(KEYS) if keys == USER else 0, active=self.current == KEYS))

        dice, real, enough = self.played.get(DICE), len(self.real), assurance.ENOUGH_ROLLS[GOAL]
        fake = self.virtual or dice == COMPUTER
        if fake and not real:
            pale = poured(DICE) if dice == COMPUTER and not self.virtual else len(self.virtual) / 4
            rows.append(chart.Lane("Dadi", "chiuso male: virtuali", pale, "pale", True, badly=bool(dice), active=self.current == DICE))
        else:
            said = ("saltati: resta aperto" if dice == SKIPPED else "se vuoi" if self.current != DICE and not real else
                    f"{real} lanci su {enough}" if real < enough else f"{real} lanci: bastano")
            rows.append(chart.Lane("Dadi", said, real * math.log2(6) / board.SQUARE_BITS, "solid", False, shut(DICE) if real and dice else 0, active=self.current == DICE))
        return rows

    def draw(self, c, theme) -> None:
        chart.lanes(c, *BAND, self.lanes(), theme)


class Dig(Journey):
    """Il nascondiglio: si parte dal fondo e si risale, chiudendo una porta alla volta."""

    title = "Il nascondiglio"
    names = ["Il forziere", "La cripta", "La parete", "La botola", "La prova", "La mappa"]
    notes = ["", "cifratura", "un'immagine, se vuoi", "un archivio, se vuoi", "se vuoi", "la ricetta"]
    marks = ["", "1", "2", "3", "4", "✕"]
    KEY = {"words": "8 parole", "code": "un codice", "own": "la tua password"}

    def __init__(self) -> None:
        super().__init__()
        self.kind, self.fingerprint = "words", ""

    def finish(self, stop: int, player: str) -> None:
        self.played[stop] = player

    def draw(self, c, theme) -> None:
        """Scatole una dentro l'altra, come le trova chi scava. Solo l'ultima ha un lucchetto vero."""
        x, y, w, h = BAND
        board.panel(c, x, y, w, h, theme.hollow, 14)
        board.write(c, "Cosa incontra chi scava, da fuori verso dentro. Solo la cripta protegge davvero: le altre due nascondono.", x + 18, y + 16, 13, theme.muted, align=0)
        for i, (stop, name, what, role) in enumerate((
                (HATCH, "La botola", "un archivio 7z", "scoraggia i curiosi"),
                (WALL, "La parete", "un'immagine", "nasconde"),
                (CRYPT, "La cripta", self.KEY[self.kind] if CRYPT in self.played else "una password", "protegge davvero"))):
            left, top, wide, high = x + 14 + i * 226, y + 31 + i * 6, w - 28 - i * 236, h - 41 - i * 12
            state = self.played.get(stop)
            board.rounded(c, left, top, wide, high, 10)
            if state == USER:
                c.set_source_rgb(*chart.mix(rgb(theme.hollow), rgb(theme.accent[0]), 0.16 + 0.10 * i))
                c.fill_preserve()
            c.set_source_rgba(*rgb(theme.accent[0] if state == USER else theme.muted), 1 if state == USER else 0.55)
            c.set_line_width(1.8)
            c.set_dash([] if state == USER else [5, 5])
            c.stroke()
            c.set_dash([])
            middle = y + 31 + (h - 41) / 2
            board.write(c, name, left + 18, middle - 11, 15.5, theme.text if state != SKIPPED else theme.muted, bold=True, align=0)
            board.write(c, "saltata" if state == SKIPPED else f"{what}: {role}", left + 18, middle + 11, 12.5, theme.muted, align=0)
        chart.lock(c, x + w - 66, y + 31 + (h - 41) / 2 + 3, 28, theme, piece(*theme.accent), closed=1 if CRYPT in self.played else 0, level=1 if CRYPT in self.played else 0)


# --- le due pagine all'inizio --------------------------------------------------------------

POSTER = [
    ("Questo programma crea la tua chiave segreta", "text"),
    ("e ti aiuta a nasconderla.", "text"),
    ("Ogni numero pescato a caso la rafforza", "accent"),
    ("o la lascia com'era.", "text"),
    ("Mai più debole.", "stop"),
]
ENTROPY = "L'imprevedibilità si chiama entropia: da una tappa all'altra cresce o resta uguale, non diminuisce mai."
WHY_KEYS = [
    ("1", "Il computer", "pesca per primo, già con la massima forza possibile"),
    ("2", "Il chip", "un secondo generatore, se c'è: mai fidarsi di uno solo"),
    ("3", "La tastiera", "qualcosa di tuo, che nessuno può prevedere"),
    ("4", "I dadi", "l'unica fonte fuori dal computer, e quindi la più preziosa"),
    ("★", "Il forziere", "le tue 24 parole: valgono finché tiene anche un solo lucchetto"),
]
WHY_TREASURE = [
    ("1", "La cripta", "in fondo: una password cifra le parole, e protegge davvero"),
    ("2", "La parete", "un'immagine qualunque, che nasconde il passaggio"),
    ("3", "La botola", "un archivio qualunque, che scoraggia i curiosi"),
    ("4", "La prova", "sapresti tornare giù? Meglio scoprirlo adesso"),
    ("✕", "La mappa del tesoro", "dice dove scavare, ma non contiene le password"),
]


class Intro(BoardPage):
    """Lo scopo a tutto schermo, poi le due mappe. Da « Perché? » c'è anche la prova dei lucchetti."""

    allows_recall, asks = False, False
    LOCKS = (("Computer", "machine", False), ("Chip", "machine", False), ("Tastiera", "user", True), ("Dadi", "user", False))

    def __init__(self, again: bool = False) -> None:
        super().__init__("")
        self.leave = None if again else "quit"
        self._again, self._card, self._since = again, 0, time.monotonic()
        self._broken: set[int] = set()
        self._hit = self._since_open = 0.0
        self._back = self.action("Indietro", lambda: self._turn(-1))
        self._skip = self.action("Torna al gioco" if again else "Salta", lambda: self.finish("skip"))
        self.next(lambda: self._turn(1))
        self._turn(0)

    def _turn(self, step: int) -> None:
        last = 2 if self._again else 1
        if self._card + step > last:
            self.finish("end")
            return
        self._card, self._since = self._card + step, time.monotonic()
        self.title = ("", "Due viaggi, due mappe", "Prova tu: rompi i lucchetti")[self._card]
        self._back.set_visible(self._card > 0)
        self._skip.set_visible(self._again and self._card < last or not self._again and self._card == 0)
        widgets.rename(self.default, "Avanti" if self._card < last else "Torna al gioco" if self._again else "Si parte")
        self.animate(2.6)

    def draw(self, c, theme) -> None:
        (self._poster, self._two_maps, self._locks)[self._card](c, theme)

    def _poster(self, c, theme) -> None:
        """Ogni riga riempie la larghezza: le più corte diventano enormi."""
        elapsed = time.monotonic() - self._since
        tints = {"text": theme.text, "muted": theme.muted, "accent": theme.accent[0 if theme.dark else 1],
                 "stop": chart.mix(rgb(theme.stop[0]), rgb(theme.text), 0.28 if theme.dark else 0)}
        font, bold = theme.title_font, theme.title_bold
        measured = [(value, tint, 864 * 100 / board.write(c, value, 0, -400, 100, theme.text, font, bold, 0, alpha=0)) for value, tint in POSTER]
        heights = [size * 0.74 for _, _, size in measured]
        gap = 24
        shrink = min(1, (424 - gap * (len(POSTER) - 1)) / sum(heights))
        y = 34 + max(0, (424 - gap * (len(POSTER) - 1) - sum(heights) * shrink) / 2)
        for i, ((value, tint, size), height) in enumerate(zip(measured, heights)):
            come = 1 if self._again else games.settle((elapsed - 0.10 - i * 0.26) / 0.4)
            shown = max(0.0, min(1.0, come))
            board.write(c, value, 480, y + height * shrink / 2 + (1 - shown) * 16, size * shrink, tints[tint], font, bold, 0.5, alpha=shown)
            y += height * shrink + gap
        fade = 1 if self._again else max(0.0, min(1.0, (elapsed - 1.9) / 0.5))
        if fade:
            c.push_group()
            board.write(c, ENTROPY, 480, 488, 15.5, theme.muted)
            c.pop_group_to_source()
            c.paint_with_alpha(fade)

    def _two_maps(self, c, theme) -> None:
        for left, name, rows in ((44, "Prima per mare: la chiave", WHY_KEYS), (490, "Poi sotto terra: il nascondiglio", WHY_TREASURE)):
            board.write(c, name, left + 6, 86, 18, theme.text, theme.title_font, theme.title_bold, 0)
            c.save()
            c.translate(left, 104)
            c.scale(426 / 880, 426 / 880)
            c.translate(-SHEET[0], -SHEET[1])
            if left < 100:
                trip = Trip()
                trip.chip, trip.played = True, {MACHINE: COMPUTER, CHIP: COMPUTER, KEYS: USER}
                draw_sea(c, theme, trip, 3.45, DICE, names=False, sailing=True)
            else:
                dig = Dig()
                dig.played = {}
                draw_ground(c, theme, dig, 0.62, CRYPT, names=False, walking=True)
            c.restore()
            for i, (mark, title, why) in enumerate(rows):
                y = 268 + i * 41
                c.new_path()
                c.arc(left + 17, y, 11.5, 0, 2 * math.pi)
                board.fill(c, theme.accent[0])
                chart.mark(c, mark, left + 17, y, 13, theme.ink)
                board.write(c, title, left + 38, y - 8, 14.5, theme.text, bold=True, align=0)
                board.write(c, why, left + 38, y + 10, 12.5, theme.muted, align=0)
        board.write(c, "Per mare ogni tappa può solo aggiungere forza. Sotto terra si parte dal fondo e si risale, chiudendo una porta alla volta.",
                    480, 496, 14, theme.text, bold=True)

    def _locks(self, c, theme) -> None:
        """Finché resta un lucchetto il forziere è chiuso: la regola di tutto il primo viaggio."""
        board.panel(c, 40, 86, 880, 290, theme.hollow)
        now, broken = time.monotonic(), len(self._broken)
        opened = games.settle((now - self._since_open) / 0.5) if broken == 4 else 0
        shake = math.sin(now * 50) * 5 * max(0.0, 1 - (now - self._hit) / 0.35) if 0 < broken < 4 else 0
        chart.chest(c, 262, 340, 270, theme, opened=opened, shake=shake)
        for i, (name, owner, striped) in enumerate(self.LOCKS):
            x, ruined = 520 + i * 108, i in self._broken
            colour = piece(*(theme.machine if owner == "machine" else theme.accent))
            chart.lock(c, x, 196, 66, theme, colour, closed=0 if ruined else 1, striped=striped, level=0 if ruined else 1, broken=ruined)
            board.write(c, name, x, 250, 14.5, theme.muted if ruined else theme.text, bold=True)
        left = [self.LOCKS[i][0] for i in range(4) if i not in self._broken]
        said = ("Tocca un lucchetto per romperlo." if not broken else "Rotti tutti: solo adesso si apre." if broken == 4 else
                "Resta solo la tastiera: chiuso, ma nessuno sa dire quanto." if left == ["Tastiera"] else
                f"{broken} {'rotto' if broken == 1 else 'rotti'}, e il forziere è ancora chiuso.")
        board.write(c, said, 682, 304, 16, theme.accent[0 if theme.dark else 1] if broken else theme.muted, bold=True)
        y = board.paragraph(c, "Un ladro deve aprirli tutti: uno debole non indebolisce gli altri.", 48, 412, 864, 21, theme.text, bold=True)
        board.paragraph(c, "Per questo una tappa in più non può mai fare danni, nemmeno se quella fonte fosse difettosa.", 48, y + 2, 864, 16, theme.muted)

    def clicked(self, x, y, milliseconds) -> None:
        if self._card == 0:
            self._since -= 5  # chi ha fretta vede subito tutto
            self.animate()
        if self._card == 2 and 140 < y < 262 and 466 < x < 898:
            self._broken ^= {int((x - 466) // 108)}
            self._hit = time.monotonic()
            if len(self._broken) == 4:
                self._since_open = self._hit
            self.animate(0.8)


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
    flash = max(0.0, 1 - (now - drawn_at) / 1.5) if drawn_at else 0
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
            note = trip.notes[stop] if there else "qui non si può leggere"
            if stop in trip.played and there:
                note = "ha pescato" if stop in (MACHINE, CHIP) else {USER: "fatto da te", COMPUTER: "fatto dal computer", SKIPPED: "saltato"}[trip.played[stop]]
            board.write(c, trip.names[stop], left, top, 16, theme.text if there else theme.muted, theme.title_font, theme.title_bold, align)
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

    def travel(self, target: int, ending: object, pause: int = 0) -> None:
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
        self._skip = self.action("Dammi subito le parole", lambda: self.travel(CHEST, "skip"))
        self._skip.set_visible(target in (KEYS, DICE))
        self.next(lambda: self.travel(self._target, "go"), self.TO.get(target, "Avanti"))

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
        self.animate(1.8)
        if trip.place == MACHINE and trip.chip:
            self.hint = "Il computer ha pescato: 256 bit. Ora tocca al suo chip, che è un generatore diverso."
            self._target = CHIP
            self.travel(CHIP, "draw", pause=1300)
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
            self.travel(self._target, "go")

    def draw(self, c, theme) -> None:
        moving = not self._arrived and time.monotonic() > self._left_at
        draw_sea(c, theme, self.journey, self.here, self._target, sailing=moving, drawn_at=self._drawn_at, start=self._from, end=self._to)
        self.journey.draw(c, theme)


# --- la mappa sotto terra ------------------------------------------------------------------------

GROUND_LABELS = {START: (102, 172, 0.5), CRYPT: (446, 330, 0), WALL: (640, 280, 0), HATCH: (790, 222, 0), TRIAL: (610, 168, 0), MAP: (418, 168, 0)}


def draw_ground(c, theme, dig, here: float, target: int, names: bool = True, walking: bool = False) -> None:
    chart.sheet(c, *SHEET, theme, (40, 98))
    below.section(c, *SHEET, theme)
    open_shaft = CRYPT not in dig.played
    below.tunnels(c, theme, open_shaft)
    below.rooms(c, theme, dig.played, target)
    x, y, way = below.WALK.at(here)
    loaded = CRYPT not in dig.played
    below.explorer(c, x, y, theme, walking=time.monotonic() if walking else 0, ladder=way == "ladder" and 0.02 < here % 1, loaded=loaded, left=way == "left")
    for stop in range(1, 6):
        px, py = below.STOPS[stop]
        above = stop in (TRIAL, MAP)
        if names:
            draw_stamp(c, theme, dig, stop, (px, py + (21 if above else -56 if stop == CRYPT else -52 if stop == WALL else -44)), target)
    if names:
        for stop, (left, top, align) in GROUND_LABELS.items():
            who = dig.played.get(stop)
            note = dig.notes[stop] if who is None else "saltata" if who == SKIPPED else {CRYPT: "chiusa a chiave", WALL: "dipinta", HATCH: "chiusa", TRIAL: "riuscita"}.get(stop, "")
            if stop == START and here > 0.3:
                continue
            board.write(c, dig.names[stop], left, top, 15, theme.text, theme.title_font, theme.title_bold, align)
            if stop != START:
                board.write(c, note, left, top + 17, 12.5, theme.text, align=align, alpha=0.8)


class GroundMap(MapPage):
    HINTS = {CRYPT: "Ora il tesoro va nascosto. Si comincia dal fondo: la cripta, l'unica che protegge davvero.",
             WALL: "Il pozzo si è richiuso. Risalendo puoi dipingere una parete: un'immagine che nasconde il passaggio.",
             HATCH: "Quasi in superficie puoi mettere una botola: un archivio dall'aria qualunque.",
             TRIAL: "Sei fuori. Prima di andare via: sapresti tornare giù?",
             MAP: "Sei proprio sopra il tesoro: resta da disegnare la mappa per ritrovarlo."}
    TO = {CRYPT: "Scendi alla cripta", WALL: "Vai alla parete", HATCH: "Vai alla botola", TRIAL: "Fai la prova", MAP: "Disegna la mappa"}
    SPEED = 1.7

    def __init__(self, dig: Dig, target: int) -> None:
        super().__init__(dig, target, self.HINTS[target])
        if target in (WALL, HATCH, TRIAL):
            self.action("Salta", lambda: self.travel(target, "skip"))
        self.next(lambda: self.travel(target, "go"), self.TO[target])

    def draw(self, c, theme) -> None:
        moving = not self._arrived and time.monotonic() > self._left_at
        draw_ground(c, theme, self.journey, self.here, self._target, walking=moving)
        self.journey.draw(c, theme)


# --- striscia in alto ----------------------------------------------------------------------------

class Strip(Gtk.DrawingArea):
    """La mappa in piccolo, sempre in alto: solo la tappa in corso ha il nome."""

    def __init__(self, journey: Journey) -> None:
        super().__init__(width_request=346, height_request=38, valign=Gtk.Align.CENTER)
        self.journey, self.theme = journey, None
        self.set_draw_func(self._draw)

    def _draw(self, _, c, width, height) -> None:
        theme, journey, y = self.theme, self.journey, height / 2
        now = journey.current if journey.current is not None else journey.place
        label = journey.names[now].split(" ", 1)[1].capitalize() if now else ""
        c.select_font_face("Rubik", 0, 1)
        c.set_font_size(14)
        extra = c.text_extents(label).x_advance + 14 if label else 0
        gap = (width - 30 - extra) / 4
        x, places = 15.0, []
        for stop in range(1, 6):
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
            chart.mark(c, journey.marks[stop] if current else journey.mark(stop), x, y, 13, ink)
            if current:
                board.write(c, label, x + 19, y, 14, theme.text, bold=True, align=0)


# --- forziere, cripta e mappa del tesoro --------------------------------------------------------------

class Treasure(words.SeedPage):
    """Le parole: 24 già scelte, 12 a richiesta. Resta sobria come oggi."""

    def __init__(self, session, trip, count, outcome=None) -> None:
        self._trip = trip
        super().__init__(session, count, outcome)
        self.note = self._own_note(count)
        widgets.rename(self.default, "Nascondi il tesoro")

    def _own_note(self, count) -> words.Note:
        note, played = words.trust_note(self._session, count), self._trip.played
        said = {USER: "tu", COMPUTER: "il computer", SKIPPED: "no"}
        return words.Note(note.statement, note.detail, note.tone, (f"Tastiera: {said[played[KEYS]]} · Dadi: {said[played[DICE]]}", note.aside[1]))

    def _choose(self, count) -> None:
        super()._choose(count)
        self.note = self._own_note(count)


def draw_words_choice(c, width, height, theme) -> None:
    for i in range(3):
        board.tile(c, 6 + i * 6, 12 + i * 13, 42, 11, theme.ivory, theme, depth=3, radius=4, shadow=False)


def draw_code_choice(c, width, height, theme) -> None:
    for i, letter in enumerate("7k"):
        board.tile(c, 5 + i * 27, 19, 24, 27, piece(*theme.machine), theme, depth=5, radius=6)
        board.write(c, letter, 17 + i * 27, 32, 16, "#ffffff", bold=True)


def draw_own_choice(c, width, height, theme) -> None:
    chart.lock(c, 31, 37, 36, theme, piece(*theme.accent), striped=True)


class Dice(DicePage):
    """La pagina di oggi, con il consiglio di lanciarne più d'uno: per 24 parole ne servono 100."""

    def _choose(self, kind: int) -> None:
        super()._choose(kind)
        if self._real:
            self.hint = "Meglio se da casinò. Lanciane anche cinque alla volta, poi premi le facce uscite, una dopo l'altra."


class CodePage(words.WordsPage):
    """Un codice al posto delle parole: tre gruppi da sei, facili da copiare."""

    def __init__(self, code: str) -> None:
        note = words.Note("Trascrivi questo codice su carta, separato dal backup.", "Lo ha creato il programma. Maiuscole e minuscole non contano.")
        super().__init__("La password del backup", lambda: [code], 1, note, "Ho trascritto")

    def draw(self, c, theme) -> None:
        count, shown, self.count, self._shown = self.count, self._shown, 0, None
        super().draw(c, theme)
        self.count, self._shown = count, shown
        for i in range(3):
            x = 60 + i * 284
            board.panel(c, x, 226, 272, 92, theme.hollow, 16)
            if shown:
                board.write(c, shown[0][i * 7 : i * 7 + 6], x + 136, 272, 42, theme.text, bold=True)
            else:
                board.panel(c, x + 46, 267, 180, 10, theme.edge, 5)
        board.write(c, "Non contiene mai le lettere i, l, o, u: se ne vedi una, è 1 oppure 0.", 480, 372, 15, theme.muted)
        value = words.WordsPage.status(self)[0] if shown else "Coperto. Puoi scoprirlo tutte le volte che vuoi: assicurati che nessuno veda lo schermo."
        board.panel(c, 46, 500, 700, 18, theme.board, 4)
        board.write(c, value, 48, 509, 13.5, theme.muted, align=0)


class OwnPasswordPage(protection.NewPasswordPage):
    """La password dell'utente: un minimo di lunghezza e la verità, senza semafori verdi."""

    LEAST = 14

    def __init__(self) -> None:
        super().__init__("La password del backup", "Almeno 14 caratteri. Una frase che solo tu useresti va meglio di una parola complicata.")
        self._count = widgets.label("", "strong")
        self.add(self._count, widgets.label(
            "Quanto è forte lo sai solo tu: nessun programma può misurare quanto è prevedibile una password inventata. "
            "Contro un ladro comune una frase tua regge a lungo; contro chi ha grandi mezzi può cadere in minuti. Nel dubbio, usa le 8 parole.", "warning"))
        self._first.connect("changed", lambda _: self._tell())
        self._tell()

    def _tell(self) -> None:
        size = len(self._first.get_text())
        self._count.set_label(f"{size} caratteri, ne servono almeno {self.LEAST}" if size < self.LEAST else f"{size} caratteri: la lunghezza c'è")

    def _done(self) -> None:
        if 0 < len(self._first.get_text()) < self.LEAST:
            self.problem(f"troppo corta: servono almeno {self.LEAST} caratteri.")
        else:
            super()._done()


class TreasureMap(BoardPage):
    """La ricetta del backup, disegnata: dove scavare, cosa serve per ogni porta, e nessuna password."""

    allows_recall, asks, leave = False, False, "quit"
    INK, RED = "#3d2c1c", "#a5432f"
    OPEN = {HATCH: ("Apri la botola", "È un archivio 7z. Serve la password del contenitore."),
            WALL: ("Guarda dietro la parete", "È un'immagine PNG con dentro dei dati. Serve la sua password."),
            CRYPT: ("Entra nella cripta", "")}
    NEEDS = {"words": "Cifratura Argon2id, 2 GiB. Servono le 8 parole.", "code": "Cifratura Argon2id, 2 GiB. Serve il codice di 18 caratteri.",
             "own": "Cifratura Argon2id, 2 GiB. Serve la password che hai scelto tu."}

    def __init__(self, dig: Dig, count: int) -> None:
        super().__init__("La tua mappa del tesoro", "È la ricetta del backup, disegnata. Salvala su un'altra chiavetta, o stampala.")
        self._dig, self._count = dig, count
        self.next(self.finish, "Ricomincia")

    def draw(self, c, theme) -> None:
        below.parchment(c, 56, 104, 848, 352, 8)
        ink, red = rgb(self.INK), rgb(self.RED)
        doors = [stop for stop in (HATCH, WALL, CRYPT) if self._dig.played.get(stop) == USER]
        # Lo spaccato, a penna: solo le porte che ci sono davvero.
        c.set_source_rgba(*ink, 0.85)
        c.set_line_width(2)
        c.new_path()
        for px in range(92, 356, 8):
            c.line_to(px, 168 + 3 * math.sin(px / 19))
        c.stroke()
        for px in (112, 136, 300, 322, 340):
            for lean in (-4, 0, 4):
                c.move_to(px, 168 + 3 * math.sin(px / 19))
                c.line_to(px + lean, 158 + abs(lean) / 2)
            c.stroke()
        x, depth, gap = 222, 168, 220 / (len(doors) + 0.35)
        c.set_dash([7, 6])
        c.set_line_width(2.6)
        c.set_source_rgb(*red)
        c.new_path()
        c.move_to(x, 140)
        for px, py in [(x + (22 if i % 2 else -22), depth + gap * (i + 0.5)) for i in range(len(doors))] + [(x, 404)]:
            c.line_to(px, py)
        c.stroke()
        c.set_dash([])
        for i, stop in enumerate(doors):
            px, py = x + (22 if i % 2 else -22), depth + gap * (i + 0.5)
            c.set_source_rgba(*ink, 0.35)
            c.set_line_width(1.2)
            c.new_path()
            for qx in range(92, 356, 8):
                c.line_to(qx, py + gap * 0.5 + 3 * math.sin(qx / 23 + i * 2))
            if i < len(doors) - 1:
                c.stroke()
            c.new_path()
            c.arc(px, py, 14, 0, 2 * math.pi)
            board.fill(c, "#ecdcb8")
            c.arc(px, py, 14, 0, 2 * math.pi)
            c.set_source_rgb(*ink)
            c.set_line_width(2)
            c.stroke()
            board.write(c, str(i + 1), px, py, 15, self.INK, theme.title_font, theme.title_bold)
        chart.mark(c, "✕", x, 410, 34, self.RED)
        # Le istruzioni, nell'ordine in cui si aprono.
        steps = [(str(i + 1), *self.OPEN[stop]) for i, stop in enumerate(doors)] + [("✕", "Il tesoro", f"{self._count} parole BIP39. Fingerprint {self._dig.fingerprint}.")]
        pitch = min(72, 300 / len(steps))
        y = 280 - pitch * (len(steps) - 1) / 2
        for mark, name, need in steps:
            c.new_path()
            c.arc(420, y, 15, 0, 2 * math.pi)
            board.fill(c, self.RED if mark == "✕" else self.INK)
            chart.mark(c, mark, 420, y, 15, "#ecdcb8")
            board.write(c, name, 450, y - 11, 17, self.INK, theme.title_font, theme.title_bold, 0)
            board.write(c, need or self.NEEDS[self._dig.kind], 450, y + 12, 13.5, self.INK, align=0, alpha=0.8)
            y += pitch
        board.write(c, "Qui non c'è nessuna password. E una mappa non si lascia mai accanto al tesoro.", 480, 484, 15.5, theme.text, bold=True)


# --- il percorso, leggibile dall'alto in basso ------------------------------------------------------------

def path(progress):
    problem = ""
    while (yield home.HomePage(problem)) != "generate":
        problem = "nel bozzetto si prova solo « Genera una nuova seed »."
    yield Intro()
    session = Generation()
    progress.trip = trip = Trip()
    choice = yield SeaMap(trip, MACHINE)
    if choice == "go":
        trip.current = KEYS
        typed = yield games.KeysPage(trip)
        yield Background(lambda: session.add_keys(*typed), "Leggo il generatore…")
        trip.finish(KEYS, session.played["keys"])
        choice = yield SeaMap(trip, DICE)
    else:
        session.add_keys()
        trip.finish(KEYS, SKIPPED)
    session.add_grid(new_grid())  # le caselle non ci saranno più: qui si saltano
    if choice == "go":
        yield from throw(session, trip)
        yield SeaMap(trip, CHEST)
    else:
        session.add_dice()
        trip.finish(DICE, SKIPPED)
    trip.current = CHEST
    count = yield from treasure(session, trip)
    progress.trip = dig = Dig()
    dig.fingerprint = fingerprint.of_words(session.words(count))
    yield from hide(session, dig)
    yield TreasureMap(dig, count)
    return "again"


def throw(session, trip):
    trip.current = DICE
    dice = yield Dice(trip)
    yield Background(lambda: session.add_dice(*dice), "Leggo il generatore…")
    by = [session.played["dice"], session.played["virtual-dice"]]
    trip.finish(DICE, USER if USER in by else COMPUTER if COMPUTER in by else SKIPPED)


def treasure(session, trip):
    count, outcome = GOAL, None
    while True:
        shown = Treasure(session, trip, count, outcome)
        answer = yield shown
        count, outcome = shown.count, None
        if answer is None:
            return count
        if answer == "dice":
            session.back_to_dice()
            yield from throw(session, trip)
            trip.current = CHEST
        else:
            wrong = yield words.CheckPage(session.words(count), answer)
            outcome = flows.check_outcome(wrong) if wrong is not None else None


def hide(session, dig):
    """Dal fondo verso l'alto: cripta, parete, botola, prova, mappa."""
    yield GroundMap(dig, CRYPT)
    dig.current = CRYPT
    dig.kind = yield page.ChoicePage("Con cosa chiudi la cripta?", "Serve per riaprirla, anche tra anni. Senza, il tesoro è perso.", [
        ("words", "8 parole (consigliata)", "Le crea il programma. Nessuno può provarle tutte, nemmeno con grandi mezzi."),
        ("code", "Un codice di 18 caratteri", "Lo crea il programma. Forte come le 8 parole, più corto da scrivere."),
        ("own", "Una password mia", "Almeno 14 caratteri. La ricordi meglio, ma nessuno può dirti quanto è forte."),
    ], {"words": draw_words_choice, "code": draw_code_choice, "own": draw_own_choice})
    if dig.kind == "words":
        yield flows.inner_password_page(session.password_words())
    elif dig.kind == "code":
        letters = "".join(secrets.choice(CODE_LETTERS) for _ in range(18))
        yield CodePage("-".join(letters[i : i + 6] for i in (0, 6, 12)))
    else:
        yield OwnPasswordPage()
    dig.finish(CRYPT, USER)
    for stop, title, said, does in (
            (WALL, "La parete dipinta", "Il backup sparisce dentro un'immagine PNG: chi la guarda vede solo quella. Qui, nel programma vero, scegli l'immagine e la sua password.", "Dipingi la parete"),
            (HATCH, "La botola", "Un archivio 7z dall'aria qualunque, con un nome che non attira l'attenzione. Qui, nel programma vero, scegli il nome e una password semplice.", "Chiudi la botola"),
            (TRIAL, "La prova", "Digiti di nuovo le password leggendole dal foglio, e il programma prova a tornare giù fino al tesoro. Se qualcosa è scritto male, lo scopri adesso.", "Prova riuscita")):
        if (yield GroundMap(dig, stop)) == "skip":
            dig.finish(stop, SKIPPED)
            continue
        dig.current = stop
        doing = page.FormPage(title, said)
        doing.allows_recall = False
        doing.next(doing.finish, does)
        yield doing
        dig.finish(stop, USER)
    yield GroundMap(dig, MAP)
    dig.current = MAP


class Sketch(window.Window):
    """La finestra vera, con la mappa in piccolo al posto dei quattro passi."""

    def _build(self) -> None:
        super()._build()
        self._strip = Strip(Trip())
        header = self.get_titlebar()
        header.set_title_widget(self._strip)
        header.pack_end(widgets.menu("Prova", [("Chip: fai finta che ci sia", lambda: self._simulate(True)), ("Chip: fai finta che manchi", lambda: self._simulate(False))]))
        self._environment_accepted = True

    def _simulate(self, there: bool) -> None:
        """Solo per provare: si ricomincia dal principio."""
        global simulated_chip
        simulated_chip = there
        self._runner.cancel()
        self._start(path)

    def _place(self, shown) -> None:
        step, shown.step = shown.step, None
        super()._place(shown)
        shown.step = step
        journey = getattr(self._progress, "trip", None)
        self._strip.set_visible(journey is not None)
        self._strip.journey, self._strip.theme = journey or self._strip.journey, self.theme
        self._strip.journey.changed = self._strip.queue_draw
        self._strip.queue_draw()

    def _dress(self, name) -> None:
        if not hasattr(self, "_strip_dressed"):
            self._strip_dressed, name = True, LOOKS[0]
        super()._dress(name)
        self._strip.theme = self.theme
        self._strip.queue_draw()

    def _explain(self) -> None:
        self._cover(Intro(again=True))

    def _update_environment(self) -> bool:
        self._checks = []
        self._environment.set_label("Bozzetto della 0.0.3: non protegge nulla, non usarlo per una seed vera.")
        return True

    def _ended(self, problem, result) -> None:
        if result == "again":
            self._start(path)
        else:
            super()._ended(problem, result)


window.THEMES = {name: THEMES[name] for name in LOOKS}

if __name__ == "__main__":
    app.Window = Sketch
    app.show(path)
