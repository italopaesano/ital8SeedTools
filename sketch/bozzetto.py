"""Bozzetto della 0.0.3: tutorial, rotta a tappe, lucchetti, scelta della password.

Gira sul motore vero del programma, ma non protegge nulla: serve a vedere e provare.
"""

import math
import secrets
import time

from ital8_seed_tools.gui import app, board, flows, games, home, page, protection, widgets, window, words  # prepara GTK

from gi.repository import GLib, Gtk

from ital8_seed_tools import assurance, extract, password, sources
from ital8_seed_tools.generation import COMPUTER, SKIPPED, USER, Generation, new_grid
from ital8_seed_tools.gui.dice import DicePage
from ital8_seed_tools.gui.flow import Background
from ital8_seed_tools.gui.table import BoardPage
from ital8_seed_tools.gui.themes import piece, rgb

import chart

PORT, MACHINE, KEYS, DICE, CHEST, HIDEOUT = range(6)
NAMES = ["Il porto", "Il computer", "La tastiera", "I dadi", "Il forziere", "Il nascondiglio"]
TO = ["", "", "Vai alla tastiera", "Vai ai dadi", "Vai al forziere", "Vai al nascondiglio"]
NOTES = ["", "pesca sempre", "se vuoi", "se vuoi", "le tue 24 parole", "backup, se vuoi"]
GOAL = 24
CODE_LETTERS = "0123456789abcdefghjkmnpqrstvwxyz"  # senza i, l, o, u: sulla carta si confondono


class Trip(games.Match):
    """Lo stato del viaggio: dove siamo e quanto è pieno ogni lucchetto. Prende il posto delle due corsie."""

    def __init__(self) -> None:
        super().__init__()
        self.place = PORT
        self.current: int | None = None
        self.played: dict[int, str] = {}
        self.chip = sources.detect() != "kernel"
        self.closed_at: dict[str, float] = {}
        self.changed = lambda: None  # la striscia in alto si aggiorna da qui

    def close(self, *names: str) -> None:
        """Il lucchetto scatta: succede quando la tappa è finita."""
        for name in names:
            self.closed_at.setdefault(name, time.monotonic())

    def locks(self):
        """Nome, riga sotto, livello, a strisce, manca, di chi è."""
        real, bits = len(self.real), self.estimate.bits
        enough = assurance.ENOUGH_ROLLS[GOAL]
        machine_drew = "computer" in self.closed_at
        yield "computer", "Computer", "pescato: 256 bit" if machine_drew else "pesca da solo", int(machine_drew), False, False, "machine"
        if self.chip:
            yield "chip", "Chip del PC", "pescato: 256 bit" if "chip" in self.closed_at else "pesca da solo", int("chip" in self.closed_at), False, False, "machine"
        else:
            yield "chip", "Chip del PC", "qui non si può leggere", 0, False, True, "machine"
        keys = self.played.get(KEYS)
        begun = self.current == KEYS or bits or keys
        # Quello che gioca il computer viene dal suo stesso generatore: non è un lucchetto in più.
        said = {COMPUTER: "fatta dal computer", SKIPPED: "saltata"}.get(keys) or (f"stima: {round(bits)} bit" if begun else "se vuoi")
        yield "tastiera", "Tastiera", said, 0 if keys == COMPUTER else min(1, bits / 128), True, keys in (SKIPPED, COMPUTER), "user"
        dice = self.played.get(DICE)
        only_virtual = {COMPUTER: "lanciati dal computer", USER: "solo virtuali: non contano", SKIPPED: "saltati"}
        said = (only_virtual[dice] if dice and not real else "se vuoi" if self.current != DICE and not real else
                f"{real} lanci veri su {enough}" if real < enough else f"{real} lanci: bastano da soli")
        yield "dadi", "Dadi", said, min(1, real / enough), False, bool(dice) and not real, "user"

    def draw(self, c, theme) -> None:
        self.band(c, theme, 40, 392, 880, 116)

    def band(self, c, theme, x, y, w, h) -> None:
        board.panel(c, x, y, w, h, theme.hollow, 14)
        board.write(c, "I lucchetti del forziere: per aprirlo, un ladro deve aprirli tutti.", x + 18, y + 19, 13, theme.muted, align=0)
        now, slot = time.monotonic(), (w - 16) / 4
        active = {KEYS: "tastiera", DICE: "dadi"}.get(self.current)
        for i, (key, name, said, level, striped, absent, owner) in enumerate(self.locks()):
            left = x + 8 + i * slot
            if key == active:
                board.rounded(c, left + 3, y + 34, slot - 6, h - 42, 11)
                c.set_source_rgba(*rgb(theme.accent[0]), 0.75)
                c.set_line_width(1.6)
                c.stroke()
            shut = games.settle((now - self.closed_at[key]) / 0.35) if key in self.closed_at else 0
            colour = piece(*(theme.machine if owner == "machine" else theme.accent))
            chart.lock(c, left + 34, y + 76, 34, theme, colour, closed=shut, level=level, striped=striped, absent=absent)
            board.write(c, name, left + 62, y + 65, 15.5, theme.muted if absent else theme.text, bold=True, align=0)
            board.write(c, said, left + 62, y + 87, 13, theme.muted, align=0)
            if key == "dadi" and 0 < level < 1:  # a metà strada bastano per 12 parole
                board.panel(c, left + 62, y + 98, slot - 84, 5, theme.edge, 2.5)
                board.panel(c, left + 62, y + 98, max(5, (slot - 84) * level), 5, theme.accent[0], 2.5)
                board.panel(c, left + 62 + (slot - 84) / 2 - 1, y + 95, 2, 11, theme.good, 1)


# --- tutorial -----------------------------------------------------------------------

CARDS = [
    ("La tua seed è un numero che nessuno deve poter indovinare.",
     "Le possibilità sono più degli atomi della nostra galassia. Vale solo se il numero è pescato davvero a caso."),
    ("Il computer lo pesca bene. Ma se è difettoso, nessuno se ne accorge.",
     "È già successo: nel 2023 si è scoperto un programma che pescava tra sole 4 miliardi di chiavi. Sembravano normali, ma si potevano provare tutte."),
    ("Ogni tappa mette un lucchetto in più al forziere. Nessuna può toglierne.",
     "Un ladro deve aprirli tutti, quindi un lucchetto debole non rovina gli altri: la sicurezza resta uguale o cresce, mai il contrario."),
    ("I tuoi lucchetti sono due: la tastiera e i dadi.",
     "Sono facoltativi. I dadi veri valgono di più, perché sono l'unica cosa fuori dal computer: 100 lanci bastano da soli per 24 parole."),
]


class Tutorial(BoardPage):
    """Quattro schermate, una frase ciascuna. Si salta dalla prima, e si rilegge da « Perché? »."""

    allows_recall, asks = False, False
    LOCKS = (("Computer", "machine", False), ("Chip", "machine", False), ("Tastiera", "user", True), ("Dadi", "user", False))

    def __init__(self, again: bool = False) -> None:
        super().__init__("Perché tutte queste tappe")
        self.leave = None if again else "quit"
        self._again, self._card, self._since = again, 0, time.monotonic()
        self._broken, self._guessed = set(), None
        self._grain, self._grains = (21, 6), []
        self._digits = [[sources.below(16) for _ in range(28)] for _ in range(2)]
        self._changed = [[0.0] * 28 for _ in range(2)]
        self._back = self.action("Indietro", lambda: self._turn(-1))
        self._skip = self.action("Torna al gioco" if again else "Salta", lambda: self.finish("skip"))
        self.next(lambda: self._turn(1))
        self._timer = GLib.timeout_add(90, self._alive)
        self._turn(0)

    def _turn(self, step: int) -> None:
        if self._card + step == len(CARDS):
            self.finish("end")
            return
        self._card, self._since = self._card + step, time.monotonic()
        last = self._card == len(CARDS) - 1
        self._back.set_visible(self._card > 0)
        self._skip.set_visible(self._again or not last)
        widgets.rename(self.default, ("Torna al gioco" if self._again else "Si parte") if last else "Avanti")
        self.animate()

    def _alive(self) -> bool:
        """Piccoli movimenti, solo nelle prime due schermate."""
        now = time.monotonic()
        if self._card == 0 and now - self._since > 1.3 * (len(self._grains) + 1):
            self._grains = [*self._grains, (*self._grain, now)][-40:]
            self._grain = sources.below(44), sources.below(12)
            self.animate(0.9)
        if self._card == 1:
            side, cell = sources.below(2), sources.below(28)
            self._digits[side][cell], self._changed[side][cell] = sources.below(16), now
            self.animate(0.2)
        return True

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def draw(self, c, theme) -> None:
        board.panel(c, 40, 78, 880, 268, theme.hollow)
        (self._grain_card, self._twins_card, self._chest_card, self._yours_card)[self._card](c, theme)
        main, more = CARDS[self._card]
        y = board.paragraph(c, main, 48, 380, 864, 22, theme.text, bold=True) + 2
        board.paragraph(c, more, 48, y, 864, 16, theme.muted)
        for i in range(len(CARDS)):
            c.new_path()
            c.arc(480 + (i - 1.5) * 20, 508, 5 if i == self._card else 3.5, 0, 2 * math.pi)
            board.fill(c, theme.accent[0] if i == self._card else theme.edge)

    def _grain_card(self, c, theme) -> None:
        """Un granello tra tanti: ogni volta un altro."""
        now, coast = time.monotonic(), chart.inks(theme).coast
        spot = lambda column, row: (76 + column * 18.8, 100 + row * 20.5)
        for column in range(44):
            for row in range(12):
                c.new_path()
                c.arc(*spot(column, row), 2.5, 0, 2 * math.pi)
                board.fill(c, coast, 0.35)
        for column, row, left in self._grains[-3:]:
            fade = max(0.0, 1 - (now - left) / 0.9)
            c.new_path()
            c.arc(*spot(column, row), 2.5 + 3 * fade, 0, 2 * math.pi)
            board.fill(c, theme.accent[0], fade)
        x, y = spot(*self._grain)
        for radius, alpha in ((22, 0.10), (14, 0.18), (7.5, 1)):
            c.new_path()
            c.arc(x, y, radius, 0, 2 * math.pi)
            board.fill(c, theme.accent[0], alpha)

    def _twins_card(self, c, theme) -> None:
        """Due computer, uno difettoso: a guardarli sono identici."""
        now = time.monotonic()
        for side, name in enumerate(("Computer A", "Computer B")):
            left = 84 + side * 430
            board.panel(c, left - 14, 118, 390, 176, theme.board, 16)
            if self._guessed == side:
                board.rounded(c, left - 14, 118, 390, 176, 16)
                c.set_source_rgb(*rgb(theme.accent[0]))
                c.set_line_width(2)
                c.stroke()
            board.write(c, name, left, 137, 14.5, theme.muted, bold=True, align=0)
            for cell, digit in enumerate(self._digits[side]):
                x, y = left + cell % 7 * 52, 154 + cell // 7 * 33
                fresh = max(0.0, 1 - (now - self._changed[side][cell]) / 0.35)
                board.tile(c, x, y - 4 * fresh, 46, 26, theme.ivory, theme, depth=4, radius=6, shadow=False)
                board.write(c, f"{digit:X}", x + 23, y + 12.5 - 4 * fresh, 16, theme.ink, bold=True)
        said = "Uno dei due è difettoso. Quale? Prova a toccarne uno." if self._guessed is None else \
               "Non si può dire guardando i numeri: è proprio questo il problema."
        board.write(c, said, 480, 319, 16, theme.text if self._guessed is None else theme.accent[0], bold=True)

    def _chest_card(self, c, theme) -> None:
        """Il cuore di tutto: si possono rompere i lucchetti, ma finché ne resta uno il forziere è chiuso."""
        now, broken = time.monotonic(), len(self._broken)
        opened = games.settle((now - self._since_open) / 0.5) if broken == 4 else 0
        shake = math.sin(now * 50) * 5 * max(0.0, 1 - (now - getattr(self, "_hit", 0)) / 0.35) if 0 < broken < 4 else 0
        chart.chest(c, 262, 316, 260, theme, opened=opened, shake=shake)
        for i, (name, owner, striped) in enumerate(self.LOCKS):
            came = 1 if self._again else games.settle((now - self._since - 0.35 - i * 0.45) / 0.35)
            if came <= 0:
                continue
            x = 520 + i * 108
            colour = piece(*(theme.machine if owner == "machine" else theme.accent))
            ruined = i in self._broken
            chart.lock(c, x, 184 - (1 - came) * 40, 66, theme, colour, closed=0 if ruined else came, striped=striped, level=0 if ruined else 1, broken=ruined)
            board.write(c, name, x, 236, 14.5, theme.muted if ruined else theme.text, bold=True)
        left = [self.LOCKS[i][0] for i in range(4) if i not in self._broken]
        said = ("Tocca un lucchetto per romperlo." if not broken else
                "Rotti tutti: solo adesso si apre." if broken == 4 else
                "Resta solo la tastiera: chiuso, ma nessuno sa dire quanto." if left == ["Tastiera"] else
                f"{broken} {'rotto' if broken == 1 else 'rotti'}, e il forziere è ancora chiuso.")
        board.write(c, said, 682, 284, 16, theme.accent[0] if broken else theme.muted, bold=True)
        if now - self._since < 2.6:
            self.animate(0.2)

    def _yours_card(self, c, theme) -> None:
        for x, striped, name, said in ((262, True, "Tastiera", "nessuno sa misurarla, ma non toglie niente"), (698, False, "Dadi veri", "si contano: ogni lancio vale 2,58 bit")):
            if striped:
                for i, letter in enumerate("GATTO"):
                    board.tile(c, x - 138 + i * 40, 138 + (i % 2) * 7, 34, 34, theme.ivory, theme, depth=5, radius=7)
                    board.write(c, letter, x - 121 + i * 40, 155 + (i % 2) * 7, 18, theme.ink, bold=True)
            else:
                for i, value in enumerate((5, 2, 6)):
                    board.die(c, x - 116 + i * 58, 158, 46, value, theme.ivory, theme.ink, theme, angle=(-0.12, 0.08, -0.05)[i])
            chart.lock(c, x + 104, 166, 56, theme, piece(*theme.accent), striped=striped)
            board.write(c, name, x, 236, 21, theme.text, theme.title_font, theme.title_bold)
            board.write(c, said, x, 270, 15, theme.muted)

    def clicked(self, x, y, milliseconds) -> None:
        now = time.monotonic()
        if self._card == 1 and 118 < y < 294:
            self._guessed = 0 if x < 480 else 1
            self.animate()
        if self._card == 2 and 130 < y < 250 and 466 < x < 898:
            self._broken ^= {int((x - 466) // 108)}
            self._hit = now
            if len(self._broken) == 4:
                self._since_open = now
            self.animate(0.8)


# --- la mappa ------------------------------------------------------------------------

BUMPS = {
    MACHINE: (1.0, 0.86, 1.12, 0.95, 1.08, 0.84, 1.05, 0.93, 1.10),
    KEYS: (0.94, 1.12, 0.88, 1.06, 0.97, 1.14, 0.86, 1.02),
    DICE: (1.08, 0.90, 1.02, 1.13, 0.87, 1.00, 1.09, 0.91, 0.98),
    CHEST: (1.02, 0.92, 1.10, 0.88, 1.06, 1.00, 0.90, 1.12, 0.95, 1.04),
    HIDEOUT: (0.90, 1.10, 0.96, 1.12, 0.86, 1.04, 0.94, 1.08),
}
ISLANDS = {MACHINE: (214, 172, 42), KEYS: (384, 312, 42), DICE: (540, 172, 44), CHEST: (676, 312, 52), HIDEOUT: (838, 208, 38)}
LABELS = {MACHINE: (278, 152, 0), KEYS: (448, 316, 0), DICE: (604, 150, 0), CHEST: (752, 316, 0), HIDEOUT: (838, 136, 0.5)}
ROUTE = chart.Route([(92, 326), (226, 244), (374, 242), (548, 252), (668, 238), (796, 262)])


class Map(BoardPage):
    """Una pagina tra una tappa e l'altra: dove siamo, cosa abbiamo fatto, dove si va adesso."""

    allows_recall = False
    explains = True
    SPEED = 1.15  # secondi per tappa

    def __init__(self, trip: Trip, target: int) -> None:
        super().__init__("La rotta", {MACHINE: "Il primo sorteggio lo fa sempre il computer. Poi tocca a te, se vuoi.",
                                      KEYS: "Il computer ha pescato la tua chiave. Ora aggiungi qualcosa di tuo.",
                                      DICE: "Prossima tappa: i dadi. È l'unica fuori dal computer.",
                                      CHEST: "Tutte le tappe sono alle spalle: il forziere ti aspetta.",
                                      HIDEOUT: "Se vuoi, nascondi una copia cifrata delle parole."}[target])
        self.match = self.trip = trip
        self.step = "map"
        self._target, self._from, self._to, self._left_at = target, float(trip.place), float(trip.place), 0.0
        self._ending: object = None
        self._arrived = True
        self._timer = 0
        if target < CHEST and target != MACHINE:
            self.action("Dammi subito le parole", lambda: self._sail(CHEST, "skip"))
        self.next(lambda: self._sail(self._target, "go"), TO[target] or "Avanti")
        trip.current = None

    def shown(self) -> None:
        super().shown()
        if self._target == MACHINE and self.trip.place == PORT:
            self.default.set_sensitive(False)
            self._sail(MACHINE, "drawn", pause=350)

    def _sail(self, target: int, ending: str, pause: int = 0) -> None:
        if not self._arrived:
            return
        self._arrived = False
        self._from, self._to, self._ending = float(self.trip.place), float(target), ending
        self._left_at = time.monotonic() + pause / 1000
        self._lasts = self.SPEED * (1 + 0.35 * (target - self.trip.place - 1))
        self.actions.set_sensitive(False)
        self.animate(self._lasts + pause / 1000 + 0.3)
        self._timer = GLib.timeout_add(int(self._lasts * 1000) + pause, self._land)

    def _land(self) -> bool:
        self._timer, self._arrived = 0, True
        self.trip.place = int(self._to)
        self.trip.changed()
        self.actions.set_sensitive(True)
        if self._ending == "drawn":  # la prima tappa è automatica: il computer pesca davanti ai tuoi occhi
            self.trip.close("computer", *(["chip"] if self.trip.chip else []))
            self._drawn_at = time.monotonic()
            self._target = KEYS
            self.hint = "Il computer ha pescato la tua chiave, con la massima forza: 256 bit. Ora tocca a te, se vuoi."
            widgets.rename(self.default, TO[KEYS])
            self.default.set_sensitive(True)
            skip = widgets.bar_button("Dammi subito le parole", lambda: self._sail(CHEST, "skip"))
            self.actions.prepend(skip)
            self.animate(1.6)
        else:
            self.finish(self._ending)
        return False

    def clicked(self, x, y, milliseconds) -> None:
        """Si può anche toccare l'isola in cui andare."""
        for stop, (left, top, radius) in ISLANDS.items():
            if math.dist((x, y), (left, top)) < radius * 1.4 and self._arrived and self.trip.place:
                if stop == self._target:
                    self._sail(stop, "go")
                elif stop == CHEST and self.trip.place < DICE:
                    self._sail(CHEST, "skip")

    def pause(self) -> None:
        """Se qualcosa copre la carta, la barca torna da dove era partita: niente va avanti da solo."""
        if self._timer:
            self.closed()
            self._arrived = True
            self.actions.set_sensitive(True)

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    @property
    def position(self) -> float:
        if self._arrived:
            return float(self.trip.place)
        t = max(0.0, min(1.0, (time.monotonic() - self._left_at) / self._lasts))
        return self._from + (self._to - self._from) * (t * t * (3 - 2 * t))

    def draw(self, c, theme) -> None:
        now, here, ink = time.monotonic(), self.position, chart.inks(theme)
        chart.sheet(c, 40, 98, 880, 284, theme, (262, 330))
        chart.compass(c, 262, 330, 27, theme)
        chart.waves(c, theme)
        for stop, (x, y, radius) in ISLANDS.items():
            chart.island(c, x, y, radius, BUMPS[stop], theme, awake=float(stop == self._target))
        # Rotta: tratteggio fin dove manca, linea piena dietro la barca.
        c.set_line_cap(1)
        c.set_line_width(2.4)
        c.set_dash([1, 8.5])
        ROUTE.trace(c, here, 4)
        c.set_source_rgba(*ink.coast, 0.95)
        c.stroke()
        c.set_dash([1, 13])
        ROUTE.trace(c, max(here, 4), 5) if here < 5 else None
        c.set_source_rgba(*ink.coast, 0.7)
        c.stroke()
        c.set_dash([])
        if here > 0:
            ROUTE.trace(c, 0, here)
            c.set_line_width(3)
            c.set_source_rgb(*rgb(theme.accent[0]))
            c.stroke()
        self._draw_places(c, theme, now)
        for stop in range(1, 6):
            self._draw_stop(c, theme, stop, here)
        x, y = ROUTE.at(here)
        ahead = ROUTE.at(min(here + 0.05, 5))
        moving = not self._arrived and here > self._from
        # In porto la barca si ferma sopra il timbro, senza coprirlo; in viaggio scende sulla rotta.
        docked = max(0.0, 1 - 6 * min(here - self._from, self._to - here)) if moving else 1
        chart.boat(c, x, y - 9 - 19 * docked * (here >= 0.5), 17, theme, left=ahead[0] < x, roll=0.07 * math.sin(now * 7) if moving else 0)
        self.trip.band(c, theme, 40, 392, 880, 116)

    def _draw_places(self, c, theme, now) -> None:
        drawn = getattr(self, "_drawn_at", 0)
        light = max(0.0, 1 - (now - drawn) / 1.5) if drawn else (0.0 if self.trip.place == PORT else 0.35)
        at = lambda stop: ISLANDS[stop][:2]
        x, y = at(MACHINE)
        chart.lighthouse(c, x, y + 18, 46, theme, light)
        x, y = at(KEYS)
        for i, letter in enumerate("AB"):
            board.tile(c, x - 27 + i * 29, y - 14 + i * 6, 25, 25, theme.ivory, theme, depth=4, radius=5)
            board.write(c, letter, x - 14.5 + i * 29, y - 1.5 + i * 6, 14, theme.ink, bold=True)
        x, y = at(DICE)
        board.die(c, x - 12, y + 4, 27, 5, theme.ivory, theme.ink, theme, angle=-0.14)
        board.die(c, x + 17, y - 8, 22, 2, theme.ivory, theme.ink, theme, angle=0.12)
        x, y = at(CHEST)
        chart.chest(c, x, y + 24, 68, theme, opened=1 if self._target == HIDEOUT else 0)
        x, y = at(HIDEOUT)
        chart.cave(c, x, y + 16, 46, theme)

    def _draw_stop(self, c, theme, stop: int, here: float) -> None:
        """Il timbro della tappa sulla rotta, e il suo nome accanto all'isola."""
        x, y = ROUTE.stops[stop]
        opened = stop == CHEST and self._target == HIDEOUT
        who = self.trip.played.get(stop, USER if opened else COMPUTER if stop == MACHINE else None)
        done = here >= stop and (stop in self.trip.played or stop == MACHINE and "computer" in self.trip.closed_at or opened)
        face = rgb(theme.machine[0] if who == COMPUTER else theme.accent[0]) if done and who != SKIPPED else rgb(theme.board)
        waiting = stop == self._target
        for radius, colour in ((13.5, rgb(theme.accent[0]) if waiting else chart.inks(theme).coast), (11.3, face)):
            c.new_path()
            c.arc(x, y, radius, 0, 2 * math.pi)
            board.fill(c, colour)
        kind = ("–" if who == SKIPPED else "✓") if done else "★" if stop == CHEST else str(stop if stop < CHEST else 4)
        chart.mark(c, kind, x, y, 14, theme.muted if done and who == SKIPPED else theme.ink if done else theme.text)
        left, top, align = LABELS[stop]
        board.write(c, NAMES[stop], left, top, 16.5, theme.text, theme.title_font, theme.title_bold, align)
        note = NOTES[stop] if not done or stop == CHEST else {USER: "fatto da te", COMPUTER: "fatto dal computer", SKIPPED: "saltato"}[who]
        note = "aperto" if opened else "ha pescato" if done and stop == MACHINE else note
        board.write(c, note, left, top + 18, 12.5, theme.muted, align=align)


class Strip(Gtk.DrawingArea):
    """La stessa rotta in piccolo, sempre in alto: solo la tappa in corso ha il nome."""

    def __init__(self, trip) -> None:
        super().__init__(width_request=352, height_request=38, valign=Gtk.Align.CENTER)
        self.trip, self.theme = trip, None
        self.set_draw_func(self._draw)

    def _draw(self, _, c, width, height) -> None:
        theme, trip, y = self.theme, self.trip, height / 2
        now = trip.current if trip.current is not None else trip.place
        label = NAMES[now].split(" ", 1)[1].capitalize() if now else ""
        c.select_font_face("Rubik", 0, 1)
        c.set_font_size(14)
        extra = c.text_extents(label).x_advance + 14 if label else 0
        gap = (width - 30 - extra) / 4
        x = 15.0
        places = []
        for stop in range(1, 6):
            places.append(x)
            x += gap + (extra if stop == now else 0)
        for stop, (start, end) in enumerate(zip(places, places[1:]), 1):
            begin = start + 14 + (extra if stop == now else 0)
            c.move_to(begin, y)
            c.line_to(end - 14, y)
            done = stop < now
            c.set_line_width(2)
            c.set_line_cap(1)
            c.set_dash([] if done else [1, 5])
            c.set_source_rgba(*rgb(theme.accent[0] if done else theme.muted), 1 if done else 0.8)
            c.stroke()
        c.set_dash([])
        for stop, x in enumerate(places, 1):
            who = trip.played.get(stop)
            done = stop < now or stop == MACHINE and "computer" in trip.closed_at and now > MACHINE
            current = stop == now
            face = rgb(theme.accent[0]) if current else rgb(theme.good) if done and who != SKIPPED else chart.mix(rgb(theme.table[0]), rgb(theme.muted), 0.25)
            c.new_path()
            c.arc(x, y, 11.5, 0, 2 * math.pi)
            board.fill(c, face)
            kind = ("–" if who == SKIPPED else "✓") if done and not current else "★" if stop == CHEST else str(stop if stop < CHEST else 4)
            chart.mark(c, kind, x, y, 13, theme.ink if current else theme.table[1] if theme.dark and done and who != SKIPPED else "#ffffff" if done and who != SKIPPED else theme.text)
            if current:
                board.write(c, label, x + 19, y, 14, theme.text, bold=True, align=0)


# --- forziere e nascondiglio ------------------------------------------------------------

class Treasure(words.SeedPage):
    """Le parole: 24 già scelte, 12 a richiesta. Resta sobria come oggi."""

    def __init__(self, session, trip, count, outcome=None) -> None:
        self._trip = trip
        super().__init__(session, count, outcome)
        self.note = self._own_note(count)
        widgets.rename(self.default, "Nascondi una copia")

    def _own_note(self, count) -> words.Note:
        note, played = words.trust_note(self._session, count), self._trip.played
        said = {USER: "tu", COMPUTER: "il computer", SKIPPED: "saltati"}
        who = f"Tastiera: {said[played[KEYS]].replace('saltati', 'saltata')} · Dadi: {said[played[DICE]]}"
        return words.Note(note.statement, note.detail, note.tone, (who, note.aside[1]))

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


# --- il percorso, leggibile dall'alto in basso --------------------------------------------

def path(progress):
    problem = ""
    while (yield home.HomePage(problem)) != "generate":
        problem = "nel bozzetto si prova solo « Genera una nuova seed »."
    yield Tutorial()
    trip, session = Trip(), Generation()
    progress.trip = trip
    choice = yield Map(trip, MACHINE)
    keys = ((), ())
    if choice == "go":
        trip.current = KEYS
        typed = yield games.KeysPage(trip)
        yield Background(lambda: session.add_keys(*typed), "Leggo il generatore…")
        trip.played[KEYS] = session.played["keys"]
        if trip.played[KEYS] == USER:
            trip.close("tastiera")
        choice = yield Map(trip, DICE)
    else:
        session.add_keys()
        trip.played[KEYS] = SKIPPED
    session.add_grid(new_grid())  # le caselle non ci saranno più: qui si saltano
    if choice == "go":
        trip.current = DICE
        yield from throw(session, trip)
        yield Map(trip, CHEST)
    else:
        session.add_dice()
        trip.played[DICE] = SKIPPED
    trip.current = CHEST
    yield from treasure(session, trip)
    yield Map(trip, HIDEOUT)
    trip.current = HIDEOUT
    yield from hideout(session)
    end = page.FormPage("Qui finisce il bozzetto", "Da questo punto in poi il programma resta com'è oggi: immagine, contenitore, prova di recupero e salvataggio.")
    end.leave, end.asks, end.allows_recall = "quit", False, False
    end.next(end.finish, "Ricomincia")
    yield end
    return "again"


def throw(session, trip):
    dice = yield Dice(trip)
    yield Background(lambda: session.add_dice(*dice), "Leggo il generatore…")
    by = [session.played["dice"], session.played["virtual-dice"]]
    trip.played[DICE] = USER if USER in by else COMPUTER if COMPUTER in by else SKIPPED
    if trip.real:
        trip.close("dadi")


def treasure(session, trip):
    count, outcome = GOAL, None
    while True:
        shown = Treasure(session, trip, count, outcome)
        answer = yield shown
        count, outcome = shown.count, None
        if answer is None:
            return
        if answer == "dice":
            session.back_to_dice()
            trip.current = DICE
            yield from throw(session, trip)
            trip.current = CHEST
        else:
            wrong = yield words.CheckPage(session.words(count), answer)
            outcome = flows.check_outcome(wrong) if wrong is not None else None


def hideout(session):
    kind = yield page.ChoicePage("Con cosa chiudi il backup?", "Serve per riaprirlo, anche tra anni. Senza, il backup è perso.", [
        ("words", "8 parole (consigliata)", "Le crea il programma. Nessuno può provarle tutte, nemmeno con grandi mezzi."),
        ("code", "Un codice di 18 caratteri", "Lo crea il programma. Forte come le 8 parole, più corto da scrivere."),
        ("own", "Una password mia", "Almeno 14 caratteri. La ricordi meglio, ma nessuno può dirti quanto è forte."),
    ], {"words": draw_words_choice, "code": draw_code_choice, "own": draw_own_choice})
    if kind == "words":
        yield flows.inner_password_page(session.password_words())
    elif kind == "code":
        letters = "".join(secrets.choice(CODE_LETTERS) for _ in range(18))
        yield CodePage("-".join(letters[i : i + 6] for i in (0, 6, 12)))
    else:
        yield OwnPasswordPage()


class Sketch(window.Window):
    """La finestra vera, con la rotta in alto al posto dei quattro passi."""

    def _build(self) -> None:
        super()._build()
        self._strip = Strip(Trip())
        self.get_titlebar().set_title_widget(self._strip)
        self._environment_accepted = True

    def _place(self, shown) -> None:
        step, shown.step = shown.step, None
        super()._place(shown)
        shown.step = step
        trip = getattr(self._progress, "trip", None)
        self._strip.set_visible(trip is not None)
        self._strip.trip, self._strip.theme = trip or self._strip.trip, self.theme
        self._strip.trip.changed = self._strip.queue_draw
        self._strip.queue_draw()
        self._why.set_visible(shown.explains)

    def _dress(self, name) -> None:
        super()._dress(name)
        self._strip.theme = self.theme
        self._strip.queue_draw()

    def _explain(self) -> None:
        self._cover(Tutorial(again=True))

    def _update_environment(self) -> bool:
        self._checks = []
        self._environment.set_label("Bozzetto della 0.0.3: non protegge nulla, non usarlo per una seed vera.")
        return True

    def _ended(self, problem, result) -> None:
        if result == "again":
            self._start(path)
        else:
            super()._ended(problem, result)


if __name__ == "__main__":
    app.Window = Sketch
    app.show(path)
