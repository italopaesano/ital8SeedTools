"""Bozzetto della 0.0.3: per mare si fa la chiave, al bivio si sceglie, sotto terra la si nasconde e si torna a prenderla.

Gira sul motore vero del programma, ma non protegge nulla: serve a vedere e provare.
"""

import secrets
from dataclasses import dataclass

from ital8_seed_tools.gui import app, flows, games, home, protection, widgets, window, words  # prepara GTK

from ital8_seed_tools import fingerprint, password
from ital8_seed_tools.generation import COMPUTER, SKIPPED, USER, Generation, new_grid
from ital8_seed_tools.gui.flow import Background
from ital8_seed_tools.gui.themes import THEMES

import underground as below
from journeys import CHEST, DICE, GOAL, KEYS, MACHINE, Back, Dig, GroundMap, ReturnMap, SeaMap, Strip, Trip
from pages import (Buried, Code, Crossroads, Design, Dice, Door, EightWords, HaveMap, Intro, OwnPassword, Retype, Treasure,
                   TreasureMap, kind_page, stand_in)
from underground import CRYPT, FILE, MAP

CODE_LETTERS = "0123456789abcdefghjkmnpqrstvwxyz"  # senza i, l, o, u: sulla carta si confondono
LOOKS = ("scacchi-chiaro", "tavolo-chiaro", "scacchi", "tavolo")  # il primo è quello di partenza


@dataclass
class Hidden:
    """Nel programma vero sta nel file, sulla mappa e sul foglio. Qui resta in memoria, solo per provare il ritorno."""

    site: below.Site
    kind: str
    secret: str
    seed: list[str]


# Finché non si nasconde qualcosa, « Recupera » mostra un esempio pubblico (è un vettore di prova del BIP39).
last_hidden = Hidden(below.Site(), "words", "legal winner thank year wave sausage worth useful", "legal winner thank year wave sausage worth useful legal winner thank yellow".split())


# --- il percorso, leggibile dall'alto in basso ------------------------------------------------------------

def path(progress):
    problem = ""
    while (start := (yield home.HomePage(problem))) == "protect":
        problem = "nel bozzetto si provano « Genera una nuova seed » e « Recupera un backup »."
    if start == "recover":
        known = (yield HaveMap()) == "map"
        yield from come_back(progress, last_hidden, known=known)
        return "again"
    yield Intro()
    session, progress.trip = Generation(), Trip()
    yield from sail(session, progress.trip)
    hidden = yield from crossroads(progress, session, progress.trip)
    session.wipe()
    if hidden and (yield Buried()) == "now":
        yield from come_back(progress, hidden, fresh=True)
    return "again"


def sail(session, trip):
    """Il primo viaggio: il computer, il chip, la tastiera, i dadi."""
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


def throw(session, trip):
    trip.current = DICE
    dice = yield Dice(trip)
    yield Background(lambda: session.add_dice(*dice), "Leggo il generatore…")
    by = [session.played["dice"], session.played["virtual-dice"]]
    trip.finish(DICE, USER if USER in by else COMPUTER if COMPUTER in by else SKIPPED)


def crossroads(progress, session, trip):
    """Il bivio non è definitivo: finché non c'è un file, ci si può sempre tornare."""
    count = GOAL
    while True:
        progress.trip, trip.current = trip, CHEST
        fork = Crossroads(session, trip, count)
        road = yield fork
        count = fork.count
        if road == "dice":
            session.back_to_dice()
            yield from throw(session, trip)
        elif road == "stay":
            answer, seen = yield from read(session.words(count), found=False)
            trip.seen |= seen
            if answer != "fork":
                yield protection.FinishPage([], ["Le parole adesso sono solo sul tuo foglio."])
                return None
        elif hidden := (yield from hide(progress, session, count)):
            return hidden


def hide(progress, session, count):
    """Il secondo viaggio, dal fondo verso l'alto. Niente, se si torna al bivio."""
    global last_hidden
    progress.trip = dig = Dig(below.Site(False, False), count)
    if not (yield Design(dig)):
        return None
    for stage in dig.site.order:
        if (yield GroundMap(dig, stage)) == "fork":
            return None
        dig.current = dig.site.index(stage)
        if stage == CRYPT:
            secret = yield from close_crypt(dig, session)
        elif stage == MAP:
            dig.fingerprint = fingerprint.of_words(session.words(count))
            yield TreasureMap(dig)
        else:
            yield stand_in(stage)
            progress.saved |= stage == FILE
        dig.finish(dig.site.index(stage))
    last_hidden = Hidden(dig.site, dig.kind, secret, session.words(count))
    return last_hidden


def close_crypt(dig, session):
    """La password che protegge davvero. Si può controllare il foglio adesso: dopo, nessuno la sa più."""
    dig.kind = yield kind_page()
    if dig.kind == "own":
        return (yield OwnPassword())
    if dig.kind == "words":
        page, shown = EightWords, session.password_words()
    else:
        letters = "".join(secrets.choice(CODE_LETTERS) for _ in range(18))
        page, shown = Code, ["-".join(letters[i : i + 6] for i in (0, 6, 12))]
    secret, seen, outcome = " ".join(shown), False, None
    while (yield page(shown, seen=seen, outcome=outcome)) == "check":
        seen, typed = True, (yield Retype())
        outcome = None if typed is None else words.Note("È giusta: il foglio aprirà la cripta.", "Adesso puoi chiuderla.", "good") if same(typed, secret, dig.kind) else \
                  words.Note("Non coincide.", "Scopri di nuovo la password e ricontrolla il foglio, lettera per lettera.", "stop")
    return secret


def same(typed, secret, kind):
    if kind == "code":
        plain = lambda value: "".join(value.lower().split()).replace("-", "").translate(str.maketrans("ilo", "110"))
        return plain(typed) == plain(secret)
    return password.normalize(typed) == secret if kind == "words" else typed == secret


def come_back(progress, hidden, known=True, fresh=False):
    """Il ritorno: è il recupero di un backup, e insieme la prova che il nascondiglio funziona."""
    progress.trip = back = Back(hidden.site, hidden.kind, known)
    for number, room in enumerate(back.rooms, 1):
        yield ReturnMap(back, number)
        back.current, wrong = number, False
        while typed := (yield Door(room, hidden.kind, wrong, fresh)):
            if same(typed, hidden.secret, hidden.kind) if room == CRYPT else typed == "prova":
                break
            wrong = True
        if typed is None:  # rinuncia: le password non le sa più nessuno
            return
        back.finish(number)
    yield ReturnMap(back, len(back.rooms) + 1)
    back.current = len(back.rooms) + 1
    yield from read(hidden.seed, found=True)
    yield protection.FinishPage([], ["Il file e la mappa sono rimasti dove li hai messi: il tesoro è ancora nascosto."])


def read(seed, found):
    """Le parole, con il controllo facoltativo di quelle trascritte."""
    seen, outcome = False, None
    while True:
        shown = Treasure(seed, found, seen, outcome)
        answer = yield shown
        seen, outcome = shown.seen, None
        if not isinstance(answer, int):
            return answer, seen
        wrong = yield words.CheckPage(seed, answer)
        outcome = None
        if wrong is not None:
            said, tone = flows.check_outcome(wrong)
            outcome = words.Note(said, "Scoprile di nuovo e correggi il foglio." if wrong else "Le parole sul foglio sono quelle.", tone)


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
        Trip.pretend = there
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
