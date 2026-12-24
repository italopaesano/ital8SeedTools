"""Le pagine del bozzetto che non sono mappe: spiegazione, bivio, progetto, password, ricetta, porte."""

import math
import time

from ital8_seed_tools.gui import board, games, page, protection, widgets, words  # prepara GTK

from gi.repository import GLib

from ital8_seed_tools import extract, fingerprint, sources
from ital8_seed_tools.generation import COMPUTER, SKIPPED, USER
from ital8_seed_tools.gui.dice import DicePage
from ital8_seed_tools.gui.table import BoardPage
from ital8_seed_tools.gui.themes import piece, rgb

import chart
import underground as below
import west
from journeys import BAND, CHIP, DICE, KEYS, MACHINE, SHEET, Dig, Trip, draw_ground, draw_sea
from underground import CRYPT, FILE, HATCH, WALL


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
    ("2", "La parete, se vuoi", "un'immagine qualunque, che nasconde il passaggio"),
    ("3", "La botola, se vuoi", "un archivio qualunque, che scoraggia i curiosi"),
    ("✕", "La mappa del tesoro", "dice dove scavare, ma non contiene le password"),
    ("★", "Il ritorno", "si scende a riprendere il tesoro: così sai che funziona"),
]


class Intro(BoardPage):
    """Lo scopo a tutto schermo, poi le due mappe. Da « Perché? » c'è anche la prova dei lucchetti."""

    allows_recall, asks = False, False
    LOCKS = (("Computer", "machine", False), ("Chip", "machine", False), ("Tastiera", "user", True), ("Dadi", "user", False))
    BOX, COLUMNS, ROWS = (40, 23, 880, 73), 44, 3
    GLOW = 1.8  # secondi prima che una luce si spenga

    def __init__(self, again: bool = False) -> None:
        super().__init__("")
        self.leave = None if again else "quit"
        self._again, self._card, self._since = again, 0, time.monotonic()
        self._broken: set[int] = set()
        self._hit = self._since_open = 0.0
        self._lights: list[tuple[int, int, float]] = []
        self._timer = GLib.timeout_add(330, self._light)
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

    def _light(self) -> bool:
        """Ogni volta una luce qualunque: nessuno sa quale sarà la prossima."""
        if self._card == 0:
            self._lights = [*self._lights[-6:], (sources.below(self.COLUMNS), sources.below(self.ROWS), time.monotonic())]
            self.animate(self.GLOW)
        return True

    def closed(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def draw(self, c, theme) -> None:
        (self._poster, self._two_maps, self._locks)[self._card](c, theme)

    def _box_of_lights(self, c, theme) -> None:
        x, y, w, h = self.BOX
        board.panel(c, x, y, w, h, theme.hollow, 14)
        spot = lambda column, row: (x + 35.8 + column * 18.8, y + 17 + row * 19.3)
        coast, now = chart.inks(theme).coast, time.monotonic()
        for column in range(self.COLUMNS):
            for row in range(self.ROWS):
                c.new_path()
                c.arc(*spot(column, row), 2.4, 0, 2 * math.pi)
                board.fill(c, coast, 0.32)
        for column, row, born in self._lights:
            glow = min(1.0, (now - born) / 0.09) * max(0.0, 1 - (now - born) / self.GLOW)
            for radius, alpha in ((15, 0.14), (9.5, 0.24), (5.4, 1)):
                c.new_path()
                c.arc(*spot(column, row), radius, 0, 2 * math.pi)
                board.fill(c, theme.accent[0], alpha * glow)

    def _poster(self, c, theme) -> None:
        """Ogni riga riempie la larghezza: le più corte diventano enormi."""
        self._box_of_lights(c, theme)
        elapsed = time.monotonic() - self._since
        tints = {"text": theme.text, "accent": theme.accent[0 if theme.dark else 1],
                 "stop": chart.mix(rgb(theme.stop[0]), rgb(theme.text), 0.28 if theme.dark else 0)}
        font, bold = theme.title_font, theme.title_bold
        measured = [(value, tint, 864 * 100 / board.write(c, value, 0, -400, 100, theme.text, font, bold, 0, alpha=0)) for value, tint in POSTER]
        heights = [size * 0.74 for _, _, size in measured]
        gap, room = 19, 340
        shrink = min(1, (room - gap * (len(POSTER) - 1)) / sum(heights))
        y = 115 + max(0, (room - gap * (len(POSTER) - 1) - sum(heights) * shrink) / 2)
        for i, ((value, tint, size), height) in enumerate(zip(measured, heights)):
            come = 1 if self._again else games.settle((elapsed - 0.10 - i * 0.26) / 0.4)
            shown = max(0.0, min(1.0, come))
            board.write(c, value, 480, y + height * shrink / 2 + (1 - shown) * 16, size * shrink, tints[tint], font, bold, 0.5, alpha=shown)
            y += height * shrink + gap
        fade = 1 if self._again else max(0.0, min(1.0, (elapsed - 1.9) / 0.5))
        if fade:
            c.push_group()
            board.write(c, ENTROPY, 480, 503, 15.5, theme.muted)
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
                draw_ground(c, theme, Dig(below.Site()), 0.62, names=False, walking=True)
            c.restore()
            for i, (mark, title, why) in enumerate(rows):
                y = 268 + i * 41
                c.new_path()
                c.arc(left + 17, y, 11.5, 0, 2 * math.pi)
                board.fill(c, theme.accent[0])
                chart.mark(c, mark, left + 17, y, 13, theme.ink)
                board.write(c, title, left + 38, y - 8, 14.5, theme.text, bold=True, align=0)
                board.write(c, why, left + 38, y + 10, 12.5, theme.muted, align=0)
        board.write(c, "In mezzo c'è un bivio: puoi fermarti al forziere e salvare le parole da te, oppure scendere a nasconderle.",
                    480, 496, 14.5, theme.text, bold=True)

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


# --- il bivio -----------------------------------------------------------------------------------

class Crossroads(BoardPage):
    """In mezzo ai due viaggi: fermarsi qui, o nascondere il tesoro. Non è mai una scelta definitiva."""

    allows_recall, explains = False, True
    SIGNS = {"stay": ("FINISCO QUI", "le parole le salvo io"), "hide": ("LA NASCONDO", "con una mappa del tesoro")}

    def __init__(self, session, trip: Trip, count: int) -> None:
        super().__init__("Il bivio")
        self.match, self.count = trip, count
        self._session, self._hot = session, None
        lengths = list(extract.WORD_COUNTS)
        if not session.settled:
            self.action("Torna ai dadi", lambda: self.finish("dice"))
        if not trip.seen:
            self.actions.append(widgets.switch([f"{n} parole" for n in lengths], lengths.index(count), lambda i: self._choose(lengths[i])))
        self.action("Finisco qui", lambda: self.finish("stay"))
        self.next(lambda: self.finish("hide"), "La nascondo")
        self._choose(count)

    def _choose(self, count: int) -> None:
        self.count = count
        self.hint = (f"Le tue {count} parole le hai già guardate, quindi non cambiano più. Da che parte vai?" if self.match.seen else
                     f"Il forziere è pieno: la tua chiave è pronta, in {count} parole. Da che parte vai?")
        note, played = words.trust_note(self._session, count), self.match.played
        who = {USER: "tu", COMPUTER: "il computer", SKIPPED: "no"}
        self._note = words.Note(note.statement, note.detail, note.tone, (f"Tastiera: {who[played[KEYS]]} · Dadi: {who[played[DICE]]}", note.aside[1]))
        self.area.queue_draw()

    def _sign_at(self, x: float, y: float) -> str | None:
        for key, (tip, back, middle, lean) in west.SIGNS.items():
            if min(tip, back) < x < max(tip, back) and abs(y - middle - lean * (x - 480)) < 30:
                return key
        return None

    def moved(self, x: float, y: float) -> None:
        hot = self._sign_at(x, y)
        if hot != self._hot:
            self._hot = hot
            self.area.set_cursor_from_name("pointer" if hot else None)
            self.area.queue_draw()

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        if sign := self._sign_at(x, y):
            self.finish(sign)

    def draw(self, c, theme) -> None:
        west.scene(c, theme)
        west.signpost(c, theme, self.SIGNS, self._hot)
        west.cowboy(c, 424, 415, 150, theme)
        chart.chest(c, 540, 416, 66, theme)
        board.panel(c, 40, 438, 880, 56, theme.hollow, 12)
        board.panel(c, 40, 438, 6, 56, self._note.colour(theme), 3)
        board.write(c, self._note.statement, 62, 456, 16, theme.text, bold=True, align=0)
        board.write(c, self._note.detail, 62, 478, 13.5, theme.muted, align=0)
        for line, y in zip(self._note.aside, (456, 478)):
            board.write(c, line, 904, y, 13, theme.muted, align=1)
        board.write(c, "Nessuna delle due è definitiva: dopo puoi sempre tornare a questo bivio.", 480, 509, 13.5, theme.muted)


# --- progettare il nascondiglio ---------------------------------------------------------------------

class Design(BoardPage):
    """Si scelgono i passaggi, e la mappa si costruisce mentre si sceglie."""

    allows_recall, explains = False, True
    CARDS = ((CRYPT, "La cripta", "Cifra le parole con una password.", "Protegge davvero: c'è sempre."),
             (WALL, "La parete", "Mette tutto dentro un'immagine.", "Nasconde: chi la guarda vede quella."),
             (HATCH, "La botola", "Chiude tutto in un archivio.", "Scoraggia i curiosi."))
    TOP, WIDTH_OF_CARD, HEIGHT_OF_CARD, PITCH = 382, 284, 92, 298

    def __init__(self, dig: Dig) -> None:
        super().__init__("Progetta il nascondiglio", "Scegli da quali passaggi deve passare chi scava: la mappa si costruisce mentre scegli.")
        self.match = self._dig = dig
        self._before, self._since, self._hot = dig.site, 0.0, None
        self.action("Torna al bivio", lambda: self.finish(False))
        self.next(lambda: self.finish(True), "Si scende")

    def _room_at(self, x: float, y: float) -> int | None:
        """Si può toccare la stanza sulla mappa, oppure la sua scheda."""
        for room, (px, py) in below.PLACES.items():
            if ((x - px) / 54) ** 2 + ((y - py + 18) / 36) ** 2 < 1:
                return room
        for i, (room, *_) in enumerate(self.CARDS):
            if 0 < x - BAND[0] - i * self.PITCH < self.WIDTH_OF_CARD and 0 < y - self.TOP < self.HEIGHT_OF_CARD:
                return room
        return None

    def moved(self, x: float, y: float) -> None:
        hot = self._room_at(x, y)
        if hot != self._hot:
            self._hot = hot
            self.area.set_cursor_from_name("pointer" if hot in (WALL, HATCH) else None)
            self.area.queue_draw()

    def clicked(self, x: float, y: float, milliseconds: int) -> None:
        room = self._room_at(x, y)
        if room == CRYPT:
            self.hint = "La cripta non si può togliere: senza, chi trova il file legge subito le tue parole."
        elif room:
            chosen = set(self._dig.site.rooms) ^ {room}
            self._before, self._since = self._dig.site, time.monotonic()
            self._dig.plan(below.Site(WALL in chosen, HATCH in chosen))
        self.animate(0.5)

    def draw(self, c, theme) -> None:
        come = min(1.0, (time.monotonic() - self._since) / 0.4)
        if come < 1:
            now, self._dig.site = self._dig.site, self._before
            draw_ground(c, theme, self._dig, 0, names=False, planning=True)
            self._dig.site = now
            c.push_group()
        draw_ground(c, theme, self._dig, 0, planning=True)
        if come < 1:
            c.pop_group_to_source()
            c.paint_with_alpha(come)
        for i, (room, name, does, role) in enumerate(self.CARDS):
            left, chosen = BAND[0] + i * self.PITCH, room in self._dig.site.rooms
            board.panel(c, left, self.TOP, self.WIDTH_OF_CARD, self.HEIGHT_OF_CARD, theme.hollow, 12)
            board.rounded(c, left + 1, self.TOP + 1, self.WIDTH_OF_CARD - 2, self.HEIGHT_OF_CARD - 2, 11)
            c.set_source_rgba(*rgb(theme.accent[0] if chosen else theme.muted), 1 if chosen or room == self._hot else 0.45)
            c.set_line_width(2)
            c.set_dash([] if chosen else [5, 5])
            c.stroke()
            c.set_dash([])
            c.new_path()
            c.arc(left + 30, self.TOP + 29, 12.5, 0, 2 * math.pi)
            if chosen:
                board.fill(c, theme.accent[0])
                chart.mark(c, "✓", left + 30, self.TOP + 29, 15, theme.ink)
            else:
                c.set_source_rgb(*rgb(theme.muted))
                c.set_line_width(1.8)
                c.stroke()
            board.write(c, name, left + 54, self.TOP + 29, 17, theme.text, bold=True, align=0)
            board.write(c, does, left + 18, self.TOP + 58, 13.5, theme.text, align=0)
            board.write(c, role, left + 18, self.TOP + 76, 13, theme.muted, align=0)
        doors = len(self._dig.site.rooms)
        board.write(c, "Una password da scrivere sul foglio. Senza quella, il tesoro è perso." if doors == 1 else
                    f"{('Due', 'Tre')[doors - 2]} password da scrivere sul foglio: una per porta. Se ne manca una, il tesoro è perso.", 480, 500, 15, theme.text, bold=True)


# --- la password della cripta ----------------------------------------------------------------------------

def draw_words_choice(c, width, height, theme) -> None:
    for i in range(3):
        board.tile(c, 6 + i * 6, 12 + i * 13, 42, 11, theme.ivory, theme, depth=3, radius=4, shadow=False)


def draw_code_choice(c, width, height, theme) -> None:
    for i, letter in enumerate("7k"):
        board.tile(c, 5 + i * 27, 19, 24, 27, piece(*theme.machine), theme, depth=5, radius=6)
        board.write(c, letter, 17 + i * 27, 32, 16, "#ffffff", bold=True)


def draw_own_choice(c, width, height, theme) -> None:
    chart.lock(c, 31, 37, 36, theme, piece(*theme.accent), striped=True)


def kind_page() -> page.ChoicePage:
    return page.ChoicePage("Con cosa chiudi la cripta?", "Serve per riaprirla, anche tra anni. Senza, il tesoro è perso.", [
        ("words", "8 parole (consigliata)", "Le crea il programma. Nessuno può provarle tutte, nemmeno con grandi mezzi."),
        ("code", "Un codice di 18 caratteri", "Lo crea il programma. Forte come le 8 parole, più corto da scrivere."),
        ("own", "Una password mia", "Almeno 14 caratteri. La ricordi meglio, ma nessuno può dirti quanto è forte."),
    ], {"words": draw_words_choice, "code": draw_code_choice, "own": draw_own_choice})


class Covered(words.WordsPage):
    """Una pagina che copre ciò che mostra, con in più un controllo facoltativo di quello che si è scritto.

    L'esito del controllo prende il posto della nota in alto: è la cosa più importante della pagina.
    """

    def __init__(self, title: str, shown: list[str], count: int, note: words.Note, button: str, seen: bool, outcome: words.Note | None, with_qr: bool = False) -> None:
        self.seen, self._usual, self._check = seen, note, None
        super().__init__(title, lambda: shown, count, outcome or note, button, with_qr)

    def offer_check(self, control) -> None:
        self._check = control
        self.actions.insert_child_after(control, self._cover)
        self.default.set_sensitive(self.seen)
        self._arrange()

    def _arrange(self) -> None:
        super()._arrange()
        self._check.set_visible(self.seen)

    def uncover(self) -> None:
        self.seen, self.note = True, self._usual
        super().uncover()


class EightWords(Covered):
    NOTE = words.Note("Scrivi sul foglio queste 8 parole: al ritorno apriranno la cripta.", "Poi il programma le dimentica. Nel dubbio, premi « Controlla » prima di chiudere.")

    def __init__(self, shown: list[str], count: int = 8, seen: bool = False, outcome=None) -> None:
        super().__init__("La password della cripta", shown, count, self.NOTE, "Chiudi la cripta", seen, outcome)
        self.offer_check(widgets.bar_button("Controlla", lambda: self.finish("check")))


class Code(EightWords):
    """Un codice al posto delle parole: tre gruppi da sei, facili da copiare."""

    NOTE = words.Note("Scrivi sul foglio questo codice: al ritorno aprirà la cripta.", "Poi il programma lo dimentica. Maiuscole e minuscole non contano.")

    def __init__(self, shown: list[str], seen: bool = False, outcome=None) -> None:
        super().__init__(shown, 1, seen, outcome)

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
        if shown:
            board.panel(c, 46, 500, 700, 18, theme.board, 4)
            board.write(c, self.status()[0], 48, 509, 13.5, theme.muted, align=0)


class Retype(page.FormPage):
    """Si ridigita leggendo dal foglio, mentre il programma la sa ancora: dopo non potrà più aiutare."""

    allows_recall = False

    def __init__(self) -> None:
        super().__init__("Controlla il foglio", "Ridigita la password leggendola dal foglio, non a memoria. Adesso un errore si corregge; dopo no.")
        self._entry = widgets.password_entry()
        self._entry.connect("activate", lambda _: self._done())
        self.add(self._entry)
        self.action("Torna indietro", lambda: self.finish(None))
        self.next(self._done, "Verifica")

    def _done(self) -> None:
        if self._entry.get_text():
            self.finish(self._entry.get_text())

    def shown(self) -> None:
        self._entry.grab_focus()


class OwnPassword(protection.NewPasswordPage):
    """La password dell'utente: un minimo di lunghezza e la verità, senza semafori verdi."""

    LEAST = 14

    def __init__(self) -> None:
        super().__init__("La password della cripta", "Almeno 14 caratteri. Una frase che solo tu useresti va meglio di una parola complicata.")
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


class Dice(DicePage):
    """La pagina di oggi, con il consiglio di lanciarne più d'uno: per 24 parole ne servono 100."""

    def _choose(self, kind: int) -> None:
        super()._choose(kind)
        if self._real:
            self.hint = "Meglio se da casinò. Lanciane anche cinque alla volta, poi premi le facce uscite, una dopo l'altra."


# --- quello che nel programma vero esiste già --------------------------------------------------------------

STAND_INS = {
    WALL: ("La parete dipinta", "Il tesoro sparisce dentro un'immagine PNG: chi la guarda vede solo quella.",
           "Qui, nel programma vero, scegli l'immagine e la sua password. Nel bozzetto la password è « prova ».", "Dipingi la parete"),
    HATCH: ("La botola", "Un archivio 7z dall'aria qualunque, con un nome che non attira l'attenzione.",
            "Qui, nel programma vero, scegli il nome e una password semplice. Nel bozzetto la password è « prova ».", "Chiudi la botola"),
    FILE: ("Il file del nascondiglio", "Tutto quello che hai costruito sta in un solo file: è lui il nascondiglio.",
           "Qui, nel programma vero, scegli la chiavetta e il nome. Il programma lo scrive, lo rilegge e lo confronta.", "Salvato"),
}


def stand_in(stage: int) -> page.FormPage:
    title, intro, said, button = STAND_INS[stage]
    result = page.FormPage(title, intro)
    result.allows_recall = False
    result.add(widgets.label(said, "note"))
    result.next(result.finish, button)
    return result


# --- la mappa del tesoro --------------------------------------------------------------------------------------

class TreasureMap(BoardPage):
    """La ricetta del backup, disegnata: dove scavare, cosa serve per ogni porta, e nessuna password."""

    allows_recall = False
    INK, RED = "#3d2c1c", "#a5432f"
    OPEN = {HATCH: ("Apri la botola", "È un archivio 7z. Serve la sua password."),
            WALL: ("Guarda dietro la parete", "È un'immagine PNG con dei dati dentro. Serve la sua password."),
            CRYPT: ("Entra nella cripta", "")}
    NEEDS = {"words": "Cifratura Argon2id, 2 GiB. Servono le 8 parole.", "code": "Cifratura Argon2id, 2 GiB. Serve il codice di 18 caratteri.",
             "own": "Cifratura Argon2id, 2 GiB. Serve la password che hai scelto tu."}

    def __init__(self, dig: Dig) -> None:
        super().__init__("La tua mappa del tesoro", "È la ricetta del backup, disegnata. Salvala su un'altra chiavetta, o stampala.")
        self._dig = dig
        self.next(self.finish, "Salva la mappa")

    def draw(self, c, theme) -> None:
        below.parchment(c, 56, 104, 848, 352, 8)
        ink, red = rgb(self.INK), rgb(self.RED)
        doors = list(reversed(self._dig.site.rooms))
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
        for i in range(len(doors)):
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
        steps = [(str(i + 1), *self.OPEN[room]) for i, room in enumerate(doors)] + [("✕", "Il tesoro", f"{self._dig.count} parole BIP39. Fingerprint {self._dig.fingerprint}.")]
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


# --- il ritorno ----------------------------------------------------------------------------------------------------

def draw_go_now(c, width, height, theme) -> None:
    c.save()
    c.scale(1.25, 1.25)
    below.explorer(c, 20, 46, theme)
    c.restore()


def draw_map(c, width, height, theme) -> None:
    below.parchment(c, 8, 13, 46, 37, 4)
    chart.mark(c, "✕", 31, 32, 20, theme.stop[0])


def draw_dark(c, width, height, theme) -> None:
    board.panel(c, 8, 10, 46, 42, below.cavity(theme), 8)
    board.write(c, "?", 31, 32, 26, "#ffe08a", bold=True)


class Buried(page.ChoicePage):
    """Il programma non sa più niente: il tesoro si rivede solo scavando. Subito, o un altro giorno."""

    allows_recall, asks = False, False
    leave = "quit"

    def __init__(self) -> None:
        super().__init__("Il tesoro è nascosto", "Il file e la mappa sono salvati. Il programma ha dimenticato le parole e le password: non può più mostrarle a nessuno, nemmeno a te.", [
            ("now", "Torno a prenderlo adesso (consigliato)", "Rifai la strada al contrario, con il foglio in mano. È il modo di vedere le parole, e di sapere che il nascondiglio funziona."),
            ("later", "Torno un altro giorno", "Bastano il file, la mappa e il foglio. Ma finché non hai provato il ritorno, non mettere niente su questa chiave."),
        ], {"now": draw_go_now, "later": draw_map})


class HaveMap(page.ChoicePage):
    allows_recall, asks = False, False
    leave = "quit"

    def __init__(self) -> None:
        super().__init__("Hai la mappa del tesoro?", "Nel programma vero prima scegli il file. Nel bozzetto si torna all'ultimo tesoro che hai nascosto.", [
            ("map", "Sì, ho la mappa", "Dice quali porte ci sono e in che ordine si aprono."),
            ("dark", "No, ho solo il file", "Si va a tentoni: il programma scopre una porta alla volta. Funziona lo stesso, se hai le password."),
        ], {"map": draw_map, "dark": draw_dark})


class Door(page.FormPage):
    """Una porta del ritorno. Se la password è sbagliata il programma non può aiutare: non la conosce più."""

    allows_recall = False
    DOORS = {HATCH: ("La botola", "È un archivio, chiuso. Scrivi la password della botola, leggendola dal foglio.", "Apri la botola"),
             WALL: ("La parete dipinta", "Dietro questa immagine c'è un passaggio. Scrivi la password della parete, leggendola dal foglio.", "Sposta il quadro"),
             CRYPT: ("La cripta", "L'ultima porta, quella vera. Scrivi {key}, leggendo dal foglio.", "Apri la cripta")}
    KEY = {"words": "le 8 parole", "code": "il codice di 18 caratteri", "own": "la password che hai scelto tu"}
    LOST = {True: "Se è il foglio a essere sbagliato, questa password non la sa più nessuno: il programma l'ha già dimenticata. "
                  "Ma non hai perso niente: su questa chiave non c'è ancora un centesimo. Ricominci da capo e ne fai una nuova.",
            False: "Se è il foglio a essere sbagliato, questa password non la sa più nessuno, nemmeno il programma. "
                   "Prova le lettere che si confondono, o cerca un'altra copia del foglio."}

    def __init__(self, room: int, kind: str, wrong: bool, fresh: bool) -> None:
        title, said, opens = self.DOORS[room]
        super().__init__(title, said.format(key=self.KEY[kind]), "la porta non si apre. Rileggi il foglio lettera per lettera, e riprova." if wrong else "")
        self._entry = widgets.password_entry()
        self._entry.connect("activate", lambda _: self._done())
        self.add(self._entry)
        if wrong:
            self._problem.get_parent().append(widgets.label(self.LOST[fresh], "warning"))  # prima l'esito, poi cosa vuol dire
            self.action("Ricomincia da capo" if fresh else "Lascia stare", lambda: self.finish(None))
        self.add(widgets.label("Solo nel bozzetto: lascia vuoto per fare finta che sia giusta. Se scrivi qualcosa, la confronta davvero.", "note"))
        self.next(self._done, opens)

    def _done(self) -> None:
        self.finish(self._entry.get_text())

    def shown(self) -> None:
        self._entry.grab_focus()


# --- le parole --------------------------------------------------------------------------------------------------------

class Treasure(Covered):
    """Le parole: qui niente si muove e niente gioca, è la pagina che conta."""

    leave = "quit"
    MINE = words.Note("Scrivile su carta: quando esci, il programma le dimentica.", "Da qui in poi salvarle è compito tuo. Niente foto e niente file sul computer.")
    FOUND = words.Note("Il viaggio di ritorno è riuscito: file, mappa e foglio funzionano.", "Adesso puoi usare queste parole. Quando esci, il programma le dimentica di nuovo.", "good")

    def __init__(self, seed: list[str], found: bool, seen: bool = False, outcome=None) -> None:
        super().__init__("Il tesoro ritrovato" if found else "Le tue parole", seed, len(seed), self.FOUND if found else self.MINE, "Ho finito", seen, outcome, with_qr=True)
        self._fingerprint = fingerprint.of_words(seed)
        if not found:
            self.actions.prepend(widgets.bar_button("Torna al bivio", lambda: self.finish("fork")))
        self.offer_check(widgets.menu("Controlla", [
            ("Tre parole a caso", lambda: self.finish(words.CHECKED_WORDS)), ("Tutte le parole", lambda: self.finish(self.count))], "piece"))

    def draw(self, c, theme) -> None:
        super().draw(c, theme)
        if self._shown:
            board.write(c, f"Fingerprint: {self._fingerprint}", 912, 509, 13.5, theme.muted, align=1)
