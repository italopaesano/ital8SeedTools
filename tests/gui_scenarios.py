"""Paths of the interface, followed by the robot. Each one runs in its own process:

    python gui_scenarios.py NAME [FOLDER FOR SCREENSHOTS]
"""

import gc
import json
import os
import re
import sys
import time
from pathlib import Path

from robot import Robot, descendants, edges, on_screen, perform
from samples import FAST, WORDS_12, noise, picture

from ital8_seed_tools import archive, chain, envcheck, envelope, kdf, opening, recipe, seedfile, sources, wrap
from ital8_seed_tools.archive import Entry
from ital8_seed_tools.cli import gen
from ital8_seed_tools.errors import I8stError
from ital8_seed_tools.generation import Generation
from ital8_seed_tools.gui import app, crossroads, dice, files, flows, games, ground, hideout, home, intro, page, protection, sea, themes, treasure, window, words

from gi.repository import Gtk

HOME = Path(os.environ["HOME"])
QUICK = {"memory_kib": 8192, "lanes": 1}
protection.STRENGTHS.insert(0, ("argon2id", QUICK))  # the real cost is measured elsewhere
CARDS = {"cripta": (182, 430), "parete": (480, 430), "botola": (780, 430)}  # on the page where the hideout is planned


# --- pieces of a path -----------------------------------------------------------

def begin(r: Robot, choice: str) -> None:
    r.wait("Cosa vuoi fare?")
    r.click(choice)
    time.sleep(0.2)
    if r.exists("Continua lo stesso"):  # when the test machine deserves it
        r.click("Continua lo stesso")


def number(r: Robot, before: str) -> int:
    """The number that follows a text."""
    return int(re.search(re.escape(before) + r"\s*(\d+)", r.texts())[1])


def leave_the_harbour(r: Robot) -> None:
    """The explanation is skipped; the computer and its chip draw by themselves."""
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    r.click("Salta")
    r.wait("La mappa delle chiavi")
    r.wait_text("Vai alla tastiera")


def straight_to_the_chest(r: Robot) -> None:
    leave_the_harbour(r)
    r.click("Vai subito al forziere")
    r.wait("Il bivio")


def play_keys(r: Robot) -> None:
    r.click("Vai alla tastiera")
    r.wait("Batti i tasti a caso")
    r.type("gattoverde slfjwoeiqpz")
    before = number(r, "stima:")
    assert 30 < before <= 50
    r.press("Return", "Tab", "BackSpace", "space")  # keys like the others: none of them leaves the page
    assert r.title() == "Batti i tasti a caso" and number(r, "stima:") > before
    r.shot("tasti")
    r.click("Avanti")
    r.wait("La mappa delle chiavi")


def play_dice(r: Robot, real: int, virtual: int = 0, already: int = 0) -> None:
    r.wait("Lancia i dadi")
    r.press(*(str(index % 6 + 1) for index in range(real - 1)))
    r.die(4)
    r.wait_text(f"\n{already + real}\nlanci veri")
    if virtual:
        r.click("Dadi virtuali")
        for _ in range(virtual):
            r.throw()
        assert f"\n{virtual}\nvirtuali su 99" in r.texts()
        r.shot("dadi-virtuali")
        r.click("Dadi veri")
    r.shot("dadi")
    r.click("Avanti")


def check_words(r: Robot, shown: list[str], choice: str, wrong: tuple[int, ...] = ()) -> None:
    """Answer the check, with mistakes in the given places (counted among the words asked)."""
    r.click("Controlla")
    r.click(choice)
    r.wait("Controllo della trascrizione")
    asked = [int(found) for found in re.findall(r"^(?:Parola )?(\d+)\.?$", r.texts(), re.MULTILINE)]
    for place, position in enumerate(asked):
        r.type("zzz" if place in wrong else shown[position - 1])
        if place + 1 < len(asked):
            r.press("Return")
    r.shot("controllo")
    r.press("Return")
    r.wait("Le tue parole")


def touch(r: Robot, *rooms: str) -> list[int]:
    """The cards of the plan; returns the rooms that are there afterwards."""
    for room in rooms:
        r.click_at(*r.on_board(*CARDS[room]))
    time.sleep(0.5)
    return on_screen(lambda: journey_rooms(r))


def plan(r: Robot, *rooms: str) -> None:
    r.wait("Progetta il nascondiglio")
    assert len(touch(r, *rooms)) == 1 + len(rooms)
    r.shot("progetto")
    r.click("Si scende")
    r.wait("Il nascondiglio")


def new_password(r: Robot, title: str, value: str) -> None:
    r.wait(title)
    r.type(value)
    r.press("Return")
    r.type(value)
    r.shot("password")
    r.press("Return")


def note_secret(r: Robot, kind: str = "8 parole") -> str:
    """The crypt closed with something made by the program; returns it as it would be on paper."""
    r.click("Scendi alla cripta")
    r.wait("Con cosa chiudi la cripta?")
    r.click(kind)
    return read_secret(r)


def read_secret(r: Robot) -> str:
    r.wait("La password della cripta")
    assert not r.is_active("Chiudi la cripta") and not r.exists("Controlla")  # not before it has been seen
    r.click("Scopri")
    value = " ".join(r.words()) or " ".join(re.findall(r"^[0-9a-z]{6}$", r.texts(), re.MULTILINE))
    r.shot("password-interna")
    assert len(value.split()) in (8, 3)
    r.click("Chiudi la cripta")
    return value


def paint_the_wall(r: Robot, bare: bool = False) -> None:
    r.click("Vai alla parete")
    r.wait("Scegli l'immagine")
    r.click("piccola.png")
    assert "troppo piccola" in r.texts() and not r.is_active("Avanti")
    r.shot("immagine")
    r.click("copertura.png")
    r.click("Avanti")
    r.wait("Password della parete")
    assert ("Senza la cripta" in r.texts()) == bare
    new_password(r, "Password della parete", "nascosta")
    r.wait("Il nascondiglio")


def close_the_hatch(r: Robot, bare: bool = False) -> None:
    r.click("Vai alla botola")
    r.wait("Che botola?")
    r.shot("botola")
    r.click("Avanti")
    r.wait("Password della botola")
    assert ("Senza la cripta" in r.texts(), "Può essere semplice" in r.texts()) == (bare, not bare)
    new_password(r, "Password della botola", "debole")
    r.wait("Il nascondiglio")


def confirm_if_asked(r: Robot, *expected: str) -> None:
    """Warnings about the destination, when the test machine deserves them."""
    while r.title() not in expected:
        if r.title() == "Sei sicuro?":
            r.shot("avviso")
            r.click("Salva qui lo stesso")
        time.sleep(0.05)


def save_files(r: Robot, name: str) -> None:
    """The file on a stick, the map on another one; then the program has forgotten everything."""
    r.click("Esci con il file")
    r.wait("Dove salvo il file?")
    r.click("chiavetta1")
    assert r.fields() == [name]
    r.shot("salva")
    r.click("Salva")
    confirm_if_asked(r, "Il nascondiglio")
    r.click("Interrompi")
    assert "I file già salvati restano." in r.texts()
    r.click("Resta qui")
    assert not r.exists("Torna al bivio")  # there is a file: no way back
    r.shot("fuori")
    r.click("Disegna la mappa")
    r.wait("Cosa può dire la mappa?")
    if r.exists("Scrivi anche"):
        r.click("Scrivi anche il fingerprint")
    r.shot("ricetta")
    r.click("Avanti")
    r.wait("La tua mappa del tesoro")
    r.shot("mappa")
    r.click("Salva la mappa")
    r.wait("Dove salvo la mappa?")
    r.click("chiavetta2")
    on_screen(lambda: r._page()._name.set_text("ricetta.pdf"))
    r.click("Salva")
    confirm_if_asked(r, "Dove salvo la mappa?")
    r.wait_text("un nome che non finisca in .pdf")
    on_screen(lambda: r._page()._name.set_text("ricetta.md"))
    r.click("Salva")
    confirm_if_asked(r, "Il tesoro è nascosto")
    r.shot("nascosto")
    assert (HOME / "chiavetta2/ricetta.pdf").read_bytes().startswith(b"%PDF")
    nothing_is_known(r)


def nothing_is_known(r: Robot) -> None:
    """After writing the files no secret is left in the program, not even in the pages already seen (R-PROVA-1, R-AMB-5)."""
    def holds(item) -> bool:
        if isinstance(item, (chain.Builder, chain.Inner, chain.Hiding, chain.Container, Entry)):
            return True
        if isinstance(item, Generation):
            return any(item._accumulator.state) or any(item._before_dice)
        if isinstance(item, games.Match):
            return bool(item.real or item.virtual)
        if isinstance(item, (words.WordsPage, words.CheckPage, words.EnterWordsPage)):
            return bool(item._words)
        private = isinstance(item, (Gtk.Entry, Gtk.PasswordEntry)) and item.get_delegate().get_input_hints() & Gtk.InputHints.PRIVATE
        return bool(private and item.get_text())

    def left():
        gc.collect()
        return sorted({type(item).__name__ for item in gc.get_objects() if holds(item)})

    end = time.monotonic() + 5
    while (found := on_screen(left)) and time.monotonic() < end:
        time.sleep(0.2)
    assert not found, found


def open_door(r: Robot, button: str, title: str, value: str, wrong: str = "") -> None:
    r.wait("Il ritorno")
    r.click(button)
    r.wait(title)
    if wrong:
        r.type(wrong)
        r.press("Return")
        r.wait_text("La porta non si apre")
        r.shot("porta-chiusa")
    r.type(value)
    r.shot("porta")
    r.press("Return")


def take_the_treasure(r: Robot) -> list[str]:
    r.wait("Il ritorno")
    r.wait_text("Apri il forziere")
    r.shot("aperta")
    r.click("Apri il forziere")
    r.wait("Il tesoro ritrovato")
    assert not r.is_active("Ho finito") and "Il ritorno è riuscito" in r.texts()
    r.click("Scopri")
    found = r.words()
    r.shot("ritrovato")
    r.click("Ho finito")
    r.wait("Fatto")
    return found


def journey(r: Robot):
    return on_screen(lambda: r.main._progress.journey)


def pretend_a_chip() -> None:
    """The computer of the tests has no hardware generator to read."""
    sources.detect = lambda: sources.TPM
    sources._READERS[sources.TPM] = sources.kernel_bytes


# --- generation -----------------------------------------------------------------

def by_hand(r: Robot) -> None:
    """Both journeys, there and back, at the real speed: every game, check, door; the files open with the library."""
    pretend_a_chip()
    r.shot("inizio")
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    assert "ti aiuta a nasconderla" in r.texts() and "256 bit" in r.texts()
    time.sleep(1)
    r.shot("scopo")
    r.click("Avanti")
    r.wait("Due viaggi, due mappe")
    r.shot("due-mappe")
    r.click("Si parte")
    r.wait("La mappa delle chiavi")
    time.sleep(2)
    r.shot("computer")
    r.wait_text("Vai alla tastiera")
    time.sleep(1.5)
    assert r.texts().count("pescato: 256 bit") == 2 and "Hanno pescato in due" in r.texts()
    r.shot("mare")
    play_keys(r)
    r.click("Vai ai dadi")
    play_dice(r, 100, virtual=2)
    r.wait("La mappa delle chiavi")
    time.sleep(0.8)
    assert "100 lanci: bastano" in r.texts()
    r.shot("mare-fatto")
    r.click("Vai al forziere")
    r.wait("Il bivio")
    assert "Bastano i tuoi dadi." in r.texts() and "Dadi veri: 100, bastano" in r.texts() and "Tastiera: tu · Dadi: tu" in r.texts()
    r.shot("bivio")
    r.click("12 parole")
    assert "in 12 parole" in r.texts() and r.exists("Torna ai dadi")
    r.click("24 parole")

    r.click_at(*r.on_board(300, 166))  # the sign on the left
    r.wait("Le tue parole")
    assert r.words() == [] and not r.exists("Controlla") and not r.is_active("Ho finito")
    r.shot("coperte")
    r.click("Scopri")
    shown = r.words()
    r.shot("scoperte")
    assert len(shown) == 24
    r.click("SeedQR")
    assert r.words() == [] and "Non fotografare" in r.texts()
    r.shot("seedqr")
    r.click("Copri")
    check_words(r, shown, "Tre parole a caso", wrong=(1,))
    assert re.search(r"La parola \d+ non coincide", r.texts())
    check_words(r, shown, "Tutte le parole", wrong=(0, 11))
    assert "Le parole 1, 12 non coincidono" in r.texts()
    check_words(r, shown, "Tutte le parole")
    r.wait_text("La trascrizione è giusta.")
    r.shot("trascrizione")
    r.click("Torna al bivio")
    r.wait("Il bivio")
    assert "hai già guardate" in r.texts() and not r.exists("Torna ai dadi") and not r.exists("12 parole")  # R-F3-3
    r.shot("bivio-dopo")

    session = on_screen(lambda: next(value for value in _locals(r) if isinstance(value, Generation)))
    r.click_at(*r.on_board(620, 205))  # the sign on the right
    plan(r, "parete", "botola")
    r.shot("terra")
    r.click("Scendi alla cripta")
    r.wait("Con cosa chiudi la cripta?")
    r.shot("con-cosa")
    r.click("8 parole")
    r.wait("La password della cripta")
    r.click("Scopri")
    inner = " ".join(r.words())
    r.click("Controlla")
    r.wait("Controlla il foglio")
    r.type("abandon ability")
    r.press("Return")
    r.wait_text("Non coincide.")
    r.shot("foglio-sbagliato")
    r.click("Controlla")
    r.wait("Controlla il foglio")
    r.type(inner.upper())
    r.press("Return")
    r.wait_text("È giusta: il foglio aprirà la cripta.")
    r.click("Chiudi la cripta")
    r.wait("Il nascondiglio")
    r.shot("cripta-chiusa")
    paint_the_wall(r)
    close_the_hatch(r)
    r.shot("botola-chiusa")
    save_files(r, "backup.7z")
    assert not any(session._accumulator.state)  # nothing is left: from here on only files and paper (R-PROVA-1)

    known = recipe.parse((HOME / "chiavetta2/ricetta.md").read_bytes())
    assert [item["type"] for item in known.layers] == ["7z-outer", "png-lsb-perm", "envelope", "7z-inner", "seed-json"]
    assert known.layers[0]["file"] == "backup.7z" and known.layers[2]["password"] == "words"
    passwords = {"7z": "debole", "png": "nascosta", "envelope": inner}
    opened = opening.whole((HOME / "chiavetta1/backup.7z").read_bytes(), lambda kind, _: passwords[kind], known)
    assert opened.seed.words == shown and opened.seed.fingerprint == known.fingerprint

    r.click("Torno a prenderlo adesso")
    r.wait("Il ritorno")
    r.shot("ritorno")
    open_door(r, "Vai alla botola", "La botola", "debole", wrong="sbagliata")
    open_door(r, "Vai alla parete", "La parete", "nascosta")
    r.wait("Il ritorno")
    r.shot("parete-aperta")
    open_door(r, "Vai alla cripta", "La cripta", inner)
    assert take_the_treasure(r) == shown
    assert known.fingerprint in r.texts() and "chiavetta1/backup.7z" in r.texts()
    r.shot("fine")


def skipped(r: Robot) -> None:
    """Straight to the chest, then a second thought about the dice; a code, and the way back another day, in the dark."""
    straight_to_the_chest(r)
    assert "Tastiera: no · Dadi: no" in r.texts() and "Dadi veri: 0 su 100" in r.texts() and "in 24 parole" in r.texts()
    assert "Ti fidi del generatore del computer." in r.texts() and journey(r).lanes()[1].absent
    r.click("Torna ai dadi")
    play_dice(r, 3)
    r.wait("Il bivio")
    assert "Tastiera: no · Dadi: tu" in r.texts() and "Dadi veri: 3 su 100" in r.texts()
    r.click("Torna ai dadi")  # once more: the rolls are still there
    play_dice(r, 97, already=3)
    r.wait("Il bivio")
    assert "Bastano i tuoi dadi." in r.texts()
    r.click("La nascondo")  # without ever showing the words
    r.wait("Progetta il nascondiglio")
    r.press("2", "3", "1", "2", "3", "1")  # the numbers of the cards do the same as the mouse
    plan(r)
    code = note_secret(r, "Un codice")
    r.wait("Il nascondiglio")
    save_files(r, "backup.i8st")
    opened = wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), code)
    seed = seedfile.parse(opened.content).words
    r.click("Torno un altro giorno")
    r.wait("Fatto")
    assert "Il ritorno non è ancora stato provato" in " ".join(r.texts().splitlines())
    r.shot("un-altro-giorno")
    r.click("Un'altra operazione")

    begin(r, "Recupera")
    r.wait("Scegli il backup")
    r.click("chiavetta1")
    r.click("backup.i8st")
    r.click("Avanti")
    r.wait("Hai la mappa del tesoro?")
    r.click("No, vado a tentoni")
    r.wait("Il ritorno")
    assert journey(r).visible == 1 and "ancora da scoprire" in r.texts() and "La cripta" not in r.texts()  # not before one gets there
    r.shot("al-buio")
    open_door(r, "Avanti, a tentoni", "La cripta", code.upper().replace("0", "O").replace("1", "l"))
    assert take_the_treasure(r) == seed


def passing_by(r: Robot) -> None:
    """A key released on the page of the keys was not pressed there: it does not count as playing."""
    leave_the_harbour(r)
    r.press("Tab", "Tab", "Tab")
    on_screen(lambda: r.main._shown.default.grab_focus())
    sea.SeaMap.SECONDS = 0.1
    r.hold("Return", 0.6)  # pressed on the map, released on the page of the keys
    r.wait("Batti i tasti a caso")
    r.click("Avanti")
    r.wait("La mappa delle chiavi")
    assert journey(r).played[sea.KEYS] == "skipped"
    r.click("Vai ai dadi")
    r.wait("Lancia i dadi")
    r.click("Avanti")
    r.wait("La mappa delle chiavi")
    r.click("Vai al forziere")
    r.wait("Il bivio")
    assert "Tastiera: no · Dadi: no" in r.texts()
    r.shot("saltati")


def played_by_the_computer(r: Robot) -> None:
    """« Fallo tu » closes badly; « Perché? » stops whatever moves; a password of the user closes the crypt."""
    pretend_a_chip()
    sea.SeaMap.REST = 8
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    r.click("Salta")
    r.wait("La mappa delle chiavi")
    r.wait_text("Ora tocca al suo chip")
    r.click("Perché?")  # the boat stops, and starts again later from where it was
    r.wait_text("mai più debole")
    sea.SeaMap.REST = 0
    time.sleep(8.5)
    assert sea.CHIP not in journey(r).played
    r.click("Avanti")
    r.click("Avanti")
    r.wait("Prova tu: rompi i lucchetti")
    for place in range(4):
        r.click_at(*r.on_board(520 + 108 * place, 196))
        assert ("solo adesso si apre" in r.texts()) == (place == 3)
    r.shot("lucchetti")
    r.click("Torna al gioco")
    r.wait("La mappa delle chiavi")
    r.wait_text("Vai alla tastiera")
    r.click("Vai alla tastiera")
    r.wait("Batti i tasti a caso")
    games.COMPUTER_SECONDS = 6
    r.click("Fallo tu")
    r.click("Perché?")  # the computer stops playing too
    time.sleep(7)
    r.click("Torna al gioco")
    r.wait("Batti i tasti a caso")
    games.COMPUTER_SECONDS = 1.5
    r.click("Fallo tu")
    r.shot("da-solo-tasti")
    r.wait("La mappa delle chiavi")
    assert "chiuso male: dal computer" in r.texts() and journey(r).lanes()[2].badly
    r.click("Vai ai dadi")
    r.wait("Lancia i dadi")
    r.click("Fallo tu")
    r.shot("da-solo-dadi")
    r.wait("La mappa delle chiavi")
    assert "chiuso male: virtuali" in r.texts()
    time.sleep(1.2)
    r.shot("chiusi-male")
    r.click("Vai al forziere")
    r.wait("Il bivio")
    assert "Tastiera: il computer · Dadi: il computer" in r.texts() and "Ti fidi di due generatori." in r.texts()
    r.click("La nascondo")
    plan(r, "botola")
    r.click("Scendi alla cripta")
    r.wait("Con cosa chiudi la cripta?")
    r.click("Una password mia")
    r.wait("La password della cripta")
    r.type("troppo corta")
    r.press("Return")
    r.wait_text("servono almeno 14 caratteri")
    r.shot("troppo-corta")
    r.type(", ma adesso va bene")  # what was already typed is still there
    r.press("Return")
    r.type("troppo corta, ma adesso va bene")
    assert "nessun programma può misurare" in " ".join(r.texts().splitlines()) and "31 caratteri: la lunghezza c'è" in r.texts()
    r.shot("password-mia")
    r.press("Return")
    r.wait("Il nascondiglio")
    close_the_hatch(r)
    save_files(r, "backup.7z")
    r.click("Torno a prenderlo adesso")
    open_door(r, "Vai alla botola", "La botola", "debole")
    open_door(r, "Vai alla cripta", "La cripta", "troppo corta, ma adesso va bene")
    assert len(take_the_treasure(r)) == 24


def warnings_on_passwords(r: Robot) -> None:
    """Accents can be missing on another keyboard; two different copies are refused (R-PACK-3)."""
    on_screen(lambda: r.main._show(protection.NewPasswordPage("Password della botola", "")))
    on_screen(lambda: r._page()._first.set_text("perché"))
    assert "accenti o simboli" in r.texts()
    on_screen(lambda: r._page()._first.set_text("perche"))
    assert "accenti o simboli" not in r.texts()
    r.press("Tab")
    r.type("perchi")
    r.press("Return")
    assert "Le due digitazioni non coincidono." in r.texts()


def printed_page(r: Robot) -> None:
    """What the page to print says, and that it stays inside its margins, for every map the program can draw (R-RIC-6)."""
    written = []

    def write(c, value, x, y, *arguments, original=treasure.board.write, **options):
        width = original(c, value, x, y, *arguments, **options)
        align = options.get("align", arguments[4] if len(arguments) > 4 else 0.5)
        written.append((value, x - width * align, x + width * (1 - align), y))
        return width

    def lines(value):
        written.clear()
        treasure.board.write = write
        try:
            return treasure.page_to_print(value)
        finally:
            treasure.board.write = write.__kwdefaults__["original"]

    doors = {"7z-outer": recipe.layer("7z-outer", b"a", "backup.7z"), "png": recipe.stego_layer(b"b", "immagine.png")}
    for chosen in ((), ("png",), ("7z-outer",), ("7z-outer", "png")):
        for kind, said in (("words", "8 parole"), ("code", "18 caratteri"), ("own", "scelta da te")):
            crypt = recipe.layer("envelope", b"c", "busta.i8st", kdf="argon2id", params=kdf.DEFAULTS["argon2id"], password=kind)
            layers = [*(doors[name] for name in chosen), crypt, recipe.layer("7z-inner", b"d"), recipe.layer("seed-json" if kind != "own" else "file")]
            value = recipe.Recipe(layers, fingerprint="73c5da0a" if kind == "words" else None, location="nella scatola dei bottoni" if kind == "code" else None)
            data = on_screen(lambda: lines(value))
            text = " ".join(line for line, *_ in written)
            assert data.startswith(b"%PDF") and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") <= 1
            assert said in text and "2 GiB" in text and all(item["sha256"] in text for item in layers[:-1])
            assert ("73c5da0a" in text) == ("Fingerprint" in text) == (kind == "words") and ("bottoni" in text) == ("Luogo" in text) == (kind == "code")
            assert ("Apri la botola" in text, "Guarda dietro la parete" in text) == ("7z-outer" in chosen, "png" in chosen)
            outside = [line for line, left, right, y in written if not (40 <= left <= right <= 555 or line.isdigit()) or y > 825]
            assert not outside, outside


def without_encryption(r: Robot) -> None:
    """The crypt can be taken away, never by distraction; the way there and the way back work all the same (D64)."""
    straight_to_the_chest(r)
    r.click("La nascondo")
    r.wait("Progetta il nascondiglio")
    assert touch(r, "cripta") == [] and "scegli almeno un passaggio" in r.texts() and not r.is_active("Si scende")
    r.shot("niente")
    assert touch(r, "parete") == [ground.WALL] and "niente protegge davvero" in r.texts() and "è l'unica che protegge" in r.texts()
    r.shot("senza-cripta")
    r.click("Si scende")
    r.wait("Vuoi davvero fare a meno della cripta?")
    r.shot("sicuro")
    r.press("Return")  # who does not read gets the crypt back
    r.wait("Progetta il nascondiglio")
    assert on_screen(lambda: journey_rooms(r)) == [ground.CRYPT, ground.WALL] and "niente protegge" not in r.texts()
    assert touch(r, "cripta", "botola") == [ground.WALL, ground.HATCH]
    r.click("Si scende")
    r.wait("Vuoi davvero fare a meno della cripta?")
    r.click("Vado avanti senza")
    r.wait("Il nascondiglio")
    assert "Il forziere resta in fondo, senza porta" in r.texts() and "non cifrato: si legge subito" in r.texts()
    assert journey(r).visible == 4 and not r.exists("Scendi alla cripta")
    r.shot("si-scende")
    paint_the_wall(r, bare=True)
    r.shot("parete")
    close_the_hatch(r, bare=True)
    save_files(r, "backup.7z")

    known = recipe.parse((HOME / "chiavetta2/ricetta.md").read_bytes())
    assert [item["type"] for item in known.layers] == ["7z-outer", "png-lsb-perm", "open-zip", "seed-json"]
    opened = opening.whole((HOME / "chiavetta1/backup.7z").read_bytes(), lambda kind, _: {"7z": "debole", "png": "nascosta"}[kind], known)
    seed = opened.seed.words
    r.click("Torno a prenderlo adesso")
    r.wait("Il ritorno")
    assert "Il forziere" in r.texts() and "La cripta" not in r.texts()
    open_door(r, "Vai alla botola", "La botola", "debole")
    open_door(r, "Vai alla parete", "La parete", "nascosta")
    assert take_the_treasure(r) == seed
    assert "non è cifrato" in r.texts() and known.fingerprint in r.texts()
    r.shot("fine")
    r.click("Un'altra operazione")

    begin(r, "Recupera")  # the same in the dark: nothing tells that there is no crypt, until one gets there
    r.wait("Scegli il backup")
    r.click("chiavetta1")
    r.click("backup.7z")
    r.click("Avanti")
    r.wait("Hai la mappa del tesoro?")
    r.click("No, vado a tentoni")
    open_door(r, "Avanti, a tentoni", "La botola", "debole")
    r.wait("È un'immagine")
    r.click("Sì, prova")
    r.wait("Il ritorno")
    assert "ancora da scoprire" in r.texts() and "Il forziere" not in r.texts()
    open_door(r, "Avanti, a tentoni", "La parete", "nascosta")
    r.wait("Il ritorno")
    r.shot("al-buio")
    assert "La cripta non c'è" in r.texts() and "Il forziere" in r.texts()
    assert take_the_treasure(r) == seed


def second_thoughts(r: Robot) -> None:
    """From the plan, and from half way, one can go back to the crossroads: nothing has been written (R-GUI-11)."""
    straight_to_the_chest(r)
    r.click("12 parole")
    r.click("La nascondo")
    r.wait("Progetta il nascondiglio")
    r.click_at(*r.on_board(520, 276))  # the room itself, on the map
    time.sleep(0.5)
    assert on_screen(lambda: journey_rooms(r)) == [ground.CRYPT, ground.WALL]
    r.click("Torna al bivio")
    r.wait("Il bivio")
    assert "in 12 parole" in r.texts() and r.exists("Torna ai dadi")  # nobody has seen them: they can still change
    r.click("La nascondo")
    plan(r, "botola")
    note_secret(r)
    r.wait("Il nascondiglio")
    r.shot("a-meta")
    r.click("Torna al bivio")
    r.wait("Il bivio")
    assert not r.exists("Torna ai dadi") and r.exists("12 parole")  # the password came from the same draw
    r.click("Finisco qui")
    r.wait("Le tue parole")
    r.click("Scopri")
    assert len(r.words()) == 12
    r.click("Ho finito")
    r.wait("Fatto")
    assert "sono solo sul tuo foglio" in r.texts() and list(HOME.rglob("backup*")) == []


def journey_rooms(r: Robot) -> list[int]:
    return list(r.main._progress.journey.site.rooms)


def wrong_paper(r: Robot) -> None:
    """If the paper is wrong the program cannot help: it has forgotten. One starts again, with nothing lost."""
    straight_to_the_chest(r)
    r.click("La nascondo")
    plan(r, "parete")
    note_secret(r)
    r.wait("Il nascondiglio")
    paint_the_wall(r)
    save_files(r, "immagine.png")
    r.click("Torno a prenderlo adesso")
    r.wait("Il ritorno")
    r.click("Vai alla parete")
    time.sleep(0.05)
    r.wait("La parete")
    assert not r.exists("Ricomincia da capo") and not r.exists("Fermati qui")
    r.type("nascosto")
    r.press("Return")
    r.wait_text("La porta non si apre: password sbagliata")
    assert "non hai perso niente" in " ".join(r.texts().splitlines())
    r.shot("foglio-sbagliato")
    r.click("Ricomincia da capo")
    r.wait("Cosa vuoi fare?")
    assert journey(r) is None


# --- protection and recovery ----------------------------------------------------

def protect_words(r: Robot) -> None:
    """An existing seed, typed with completion, with dice added to the password."""
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.shot("cosa")
    r.click("Una seed")
    r.wait("Scrivi le parole della seed")
    r.type("xyz")
    r.press("Return")
    assert "Nessuna parola" in r.texts()
    r.press("BackSpace", "BackSpace", "BackSpace")
    for word in WORDS_12[:-1] + ["zoo"]:
        r.type(word[:4])
        r.press("Return")
    assert "il controllo non torna" in r.texts() and not r.is_active("Avanti")
    r.click("Togli l'ultima")
    r.type("abou")
    r.shot("completamento")
    r.click("about")
    r.shot("parole-digitate")
    r.click("Avanti")
    r.wait("Progetta il nascondiglio")
    assert not r.exists("Torna al bivio")  # there was no crossroads
    plan(r)
    r.click("Scendi alla cripta")
    r.wait("Con cosa chiudi la cripta?")
    r.click("Opzioni avanzate")
    r.click("Aggiungi dei dadi veri")
    r.shot("avanzate")
    r.click("8 parole")
    r.wait("Lancia i dadi")
    assert "35 bastano da soli per la password" in r.texts() and not r.exists("Fallo tu") and not r.exists("Dadi virtuali")
    r.press(*(str(index % 6 + 1) for index in range(35)))
    r.wait_text("\n35\nlanci su 35")
    r.shot("dadi-password")
    r.click("Avanti")
    first = read_secret(r)
    r.wait("Il nascondiglio")
    save_files(r, "backup.i8st")
    opened = wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), first)
    assert seedfile.parse(opened.content).words == WORDS_12
    r.click("Torno a prenderlo adesso")
    open_door(r, "Vai alla cripta", "La cripta", first.upper(), wrong="abandon ability")
    assert take_the_treasure(r) == WORDS_12


def protect_and_recover_file(r: Robot) -> None:
    """Any file: the first path writes it, the second one recovers it without a map."""
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r)
    inner = note_secret(r)
    r.wait("Il nascondiglio")
    save_files(r, "backup.i8st")
    r.click("Torno un altro giorno")
    r.wait("Fatto")
    r.click("Un'altra operazione")
    begin(r, "Recupera")
    r.wait("Scegli il backup")
    r.click("chiavetta1")
    r.click("backup.i8st")
    r.shot("scegli-backup")
    r.click("Avanti")
    r.wait("Hai la mappa del tesoro?")
    r.click("No, vado a tentoni")
    r.wait("Il ritorno")
    r.click("Avanti, a tentoni")
    r.wait("La cripta")
    r.type("password sbagliata")
    r.press("Return")
    r.wait_text("password sbagliata o archivio corrotto")
    assert r.exists("Fermati qui") and "un'altra copia del foglio" in " ".join(r.texts().splitlines())
    r.shot("password-errata")
    r.type(inner)
    r.press("Return")
    r.wait("Il ritorno")
    r.click("Apri il forziere")
    r.wait("Dove salvo il file recuperato?")
    assert r.fields() == ["appunti.zip"]
    r.shot("salva-file")
    r.click("Salva")  # the original is in this folder: it must not be overwritten
    while "esiste già" not in r.texts():
        if r.title() == "Sei sicuro?":
            r.click("Salva qui lo stesso")
    r.click("chiavetta2")
    r.click("Salva")
    confirm_if_asked(r, "Fatto")
    assert (HOME / "chiavetta2/appunti.zip").read_bytes() == (HOME / "appunti.zip").read_bytes()


def write_backup(*containers: chain.Container, hiding: bool = True) -> None:
    """A backup made with the library, and its recipe."""
    built = chain.Builder(Entry("seed.json", seedfile.build(WORDS_12)))
    built.add_inner(chain.Inner("zoo zone", params=FAST, kind="own"))
    if hiding:
        built.add_hiding(chain.Hiding((HOME / "copertura.png").read_bytes(), "nascosta"))
    for container in containers:
        built.add_container(container)
    (HOME / "backup.zip").write_bytes(built.data)
    (HOME / "ricetta.md").write_bytes(recipe.Recipe(built.layers).to_markdown())


def choose_backup(r: Robot, with_map: bool) -> None:
    begin(r, "Recupera")
    r.wait("Scegli il backup")
    r.click("backup.zip")
    r.click("Avanti")
    r.wait("Hai la mappa del tesoro?")
    if with_map:
        r.click("copertura.png")
        assert "danneggiata o non ne contiene" in r.texts()
        r.click("ricetta.md")
        r.shot("con-mappa")
        r.click("Avanti")
    else:
        r.click("No, vado a tentoni")


def recover_seed(r: Robot) -> None:
    """Whole chain, once with the map and once in the dark."""
    write_backup(chain.Container("zip", "gatto.png", "debole"))
    for with_map in (True, False):
        choose_backup(r, with_map)
        r.wait("Il ritorno")
        assert journey(r).visible == (4 if with_map else 1)
        go = lambda where: f"Vai alla {where}" if with_map else "Avanti, a tentoni"
        open_door(r, go("botola"), "La botola", "debole")
        if not with_map:
            r.wait("È un'immagine")
            r.shot("immagine")
            r.click("Sì, prova")
        open_door(r, go("parete"), "La parete", "nascosta")
        r.wait("Il ritorno")
        r.shot("a-tentoni" if not with_map else "con-la-mappa")
        open_door(r, go("cripta"), "La cripta", "Zoo  ZONE")
        assert take_the_treasure(r) == WORDS_12 and "73c5da0a" in r.texts()
        r.shot("fine")
        r.click("Un'altra operazione")


def unusual_chain(r: Robot) -> None:
    """A chain that only the commands can make has no map, and opens all the same; one can also stop half way."""
    write_backup(chain.Container("7z", "dentro.7z", "prima"), chain.Container("zip", "fuori.7z", "seconda"), hiding=False)
    for with_map in (True, False):
        choose_backup(r, with_map)
        if not with_map:
            open_door(r, "Avanti, a tentoni", "La botola", "seconda")
        else:
            r.wait("La botola")
            assert journey(r) is None
            r.type("seconda")
            r.press("Return")
        r.wait_gone("È un archivio zip")
        r.wait_text("È un archivio 7z")
        r.type("prima")
        r.press("Return")
        r.wait("La cripta")
        assert journey(r) is None
        r.shot("senza-mappa")
        if with_map:
            r.type("zoo zone")
            r.press("Return")
            r.wait("Il tesoro ritrovato")
            r.click("Scopri")
            assert r.words() == WORDS_12
            r.click("Ho finito")
            r.wait("Fatto")
            r.click("Un'altra operazione")
        else:
            r.click("Fermati qui")
            r.wait("Dove salvo il file recuperato?")
            assert r.fields() == ["dentro.7z"]


def damaged_seed(r: Robot) -> None:
    """Words that fail the checksum are shown all the same, with a warning (Format §6)."""
    content = json.dumps(json.loads(seedfile.build(WORDS_12)) | {"words": ["abandon"] * 12}).encode()
    payload = archive.write_7z(Entry("seed.json", content), kdf.derive("argon2id", FAST, "pw", bytes(16)).hex())
    (HOME / "backup.zip").write_bytes(envelope.build(payload, "argon2id", FAST, bytes(16), "2026-12-19T00:00:00Z", {}))
    choose_backup(r, with_map=False)
    open_door(r, "Avanti, a tentoni", "La cripta", "pw")
    r.wait("Il ritorno")
    r.click("Apri il forziere")
    r.wait("Il tesoro ritrovato")
    assert "il controllo BIP39 non torna" in r.texts()
    r.click("Scopri")
    r.shot("avviso")
    assert r.words() == ["abandon"] * 12 and not r.exists("SeedQR") and not r.exists("Controlla")


def too_little_memory(r: Robot) -> None:
    """The session survives: the crypt can be closed again, with a lighter password."""
    available = iter([1000 * 2**20])

    def ensure(needed: int, check=kdf._ensure_memory) -> None:
        if needed > next(available, 2**40):
            raise I8stError("memory", needed=needed // 2**20, available=1000)
        check(needed)

    kdf._ensure_memory = ensure
    protection.STRENGTHS[0] = ("argon2id", {})  # 2 GiB, refused once before allocating
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r)
    inner = note_secret(r)
    r.wait_text("Memoria insufficiente: servono 2048 MiB")
    top, bottom = on_screen(lambda: [r._centre(w)[1] for w in (r._page()._problem, r._page()._strength)])
    assert top < bottom < 500  # both can be seen without scrolling
    r.shot("memoria")
    protection.STRENGTHS[0] = ("argon2id", QUICK)
    r.click("8 parole")  # the same password: it may already be on paper
    r.wait("Il nascondiglio")
    save_files(r, "backup.i8st")
    assert wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), inner).name == "appunti.zip"


# --- window ---------------------------------------------------------------------

def leaving(r: Robot) -> None:
    """« Interrompi » and the X ask the same question; leaving erases everything (R-GUI-2)."""
    leave_the_harbour(r)
    r.click("Vai alla tastiera")
    r.wait("Batti i tasti a caso")
    r.type("qualcosa")
    bits = number(r, "stima:")
    r.click("Interrompi")
    assert "Interrompere?" in r.texts() and "Nessun file è stato scritto" in r.texts()
    r.type("ancora")  # not a game while the question is open
    r.shot("domanda")
    r.click("Resta qui")
    assert number(r, "stima:") == bits and r.exists("Avanti")
    r.type("altri tasti")
    assert number(r, "stima:") > bits
    r.click_close()
    r.wait_text("Interrompere?")
    r.click("Resta qui")
    r.click("Avanti")
    r.wait("La mappa delle chiavi")
    sea.SeaMap.SECONDS = games.COMPUTER_SECONDS = 6  # time for the robot, even on a busy machine
    r.click("Vai ai dadi")
    r.click("Interrompi")  # the boat stops too
    time.sleep(7)
    assert r.title() == "La mappa delle chiavi"
    r.click("Resta qui")
    sea.SeaMap.SECONDS = 0.25
    r.click("Vai ai dadi")
    r.wait("Lancia i dadi")
    r.click("Fallo tu")
    r.click("Interrompi")  # and the computer stops playing
    time.sleep(7)
    assert r.title() == "Lancia i dadi"
    session = on_screen(lambda: next(value for value in _locals(r) if isinstance(value, Generation)))
    r.click("Esci e cancella")
    wait_until_closed()
    assert not any(session._accumulator.state) and [p for p in HOME.rglob("backup*")] == []


def _locals(r: Robot):
    """The variables of the path that is running, down to the innermost generator."""
    path = r.main._runner._path
    while path is not None:
        yield from path.gi_frame.f_locals.values()
        path = path.gi_yieldfrom


def on_screen_or_closed(work):
    try:
        return on_screen(work, 1)
    except TimeoutError:  # the loop of the interface has ended
        return False


def wait_until_closed() -> None:
    end = time.monotonic() + 20
    while on_screen_or_closed(lambda: bool(Gtk.Window.list_toplevels())):
        assert time.monotonic() < end, "the window is still open"
        time.sleep(0.1)


def leaving_while_working(r: Robot) -> None:
    """The program closes at once even while a password is being stretched."""
    slow = kdf.derive
    kdf.derive = lambda *a: (time.sleep(60), slow(*a))[1]
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r)
    note_secret(r)
    r.wait("Chiudo la cripta e verifico che si riapra…")
    r.shot("lavoro")
    r.click("Interrompi")
    r.click("Esci e cancella")


def secrets_cannot_be_copied(r: Robot) -> None:
    """No copy, cut or paste in the fields that hold secrets, and no other way out of the window (R-GUI-3)."""
    assert os.environ["GTK_A11Y"] == "none"  # with it, another program could read the words while they are typed
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Una seed")
    r.wait("Scrivi le parole della seed")
    r.type("aban")
    r.press("ctrl+a", "ctrl+c", "End", "ctrl+v")
    r.press("shift+Insert")
    time.sleep(1)  # a paste takes a moment to arrive
    assert r.fields() == ["aban"], r.fields()


def words_cover_by_themselves(r: Robot) -> None:
    words.SHOW_SECONDS = 2
    straight_to_the_chest(r)
    r.click("Finisco qui")
    r.wait("Le tue parole")
    r.click("Scopri")
    assert len(r.words()) == 24 and "Si copre da solo tra" in r.texts()
    time.sleep(2.6)
    assert r.words() == [] and "Coperto." in r.texts() and r.exists("Scopri")


def environment_changes(r: Robot) -> None:
    """One question, at the first action; the line at the bottom follows the cable (R-AMB-2)."""
    good = [envcheck.Check(name, True) for name in ("network", "swap", "disks", "hwrng", "tpm")]
    window.envcheck.run = lambda: [envcheck.Check("network", False, "eth9"), *good[1:]]
    r.wait_text("Ambiente non adatto a una seed vera: rete attiva")
    r.click("Recupera")
    r.wait_text("Questo computer non è adatto a una seed vera.")
    r.shot("domanda")
    r.click("Torna indietro")
    r.wait_gone("Questo computer")
    r.click("Recupera")
    r.click("Continua lo stesso")
    r.wait("Scegli il backup")
    window.envcheck.run = lambda: good
    r.wait_text("Ambiente: tutti i controlli superati.")
    r.shot("cavo-tolto")


def _contrast(first: str, second: str) -> float:
    """As defined by WCAG 2: at least 4.5 for a small text."""
    def luminance(colour: str) -> float:
        red, green, blue = (value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4 for value in themes.rgb(colour))
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable_colours(r: Robot) -> None:
    """Small texts can be read in every theme, against everything they are written on (R-GUI-7)."""
    for name, theme in themes.THEMES.items():
        emphasis = theme.accent[0 if theme.dark else 1]
        pairs = [(theme.muted if theme.dark else theme.text, theme.table[1]), (theme.accent[0] if theme.dark else theme.stop[1], theme.table[1]),
                 (theme.ink, theme.accent[0]), ("#ffffff", theme.stop[0]), (emphasis, theme.board),
                 *((colour, background) for colour in (theme.text, theme.muted, theme.good) for background in (theme.board, theme.hollow))]
        weak = [(colour, background, round(_contrast(colour, background), 1)) for colour, background in pairs if _contrast(colour, background) < 4.5]
        assert not weak, f"{name}: {weak}"


def every_page_in_every_theme(r: Robot) -> None:
    """Each page drawn in each theme and in two sizes, with every button inside the window."""
    session = Generation()
    session.add_keys(b"x", bytes(17))
    session.add_dice([(6, 1)] * 20)
    seed = ["abstract"] * 24
    details = {"kdf": "argon2id", "params": kdf.DEFAULTS["argon2id"], "password": "words"}
    drawn = recipe.Recipe([recipe.layer("7z-outer", b"a", "backup.7z"), recipe.stego_layer(b"b", "immagine.png"), recipe.layer("envelope", b"c", **details),
                           recipe.layer("7z-inner", b"d"), recipe.layer("seed-json")], fingerprint="73c5da0a")

    def at_sea(place, chip=True, player="user", current=None):
        trip = sea.Trip(chip)
        trip.estimate.bits, trip.real, trip.place = 150, [(v % 6 + 1, 1) for v in range(63)], place
        for stop in range(1, place + 1):
            trip.finish(stop, "computer" if stop < sea.KEYS else player)
            trip._closed_at[stop] -= 9
        trip.current = current
        return trip

    def digging(done, *rooms):
        dig = hideout.Dig(ground.Site(rooms))
        dig.place = done
        for stop in range(1, done + 1):
            dig.finish(stop)
        return dig

    def coming_back(done, known, rooms):
        back = hideout.Back(rooms, "own")
        back.known, back.place = known, done
        for stop in range(1, done + 1):
            back.finish(stop)
        return back

    def explanation(card):
        result = intro.Intro(again=True)
        result._card = card
        result._turn(0)
        return result

    def uncovered(result, *acts):
        result.uncover()
        for act in acts:
            getattr(result, act)()
        return result

    def with_journey(make, build):
        def show():
            r.main._progress.journey = travelled = make()
            result = build(travelled)
            return result
        return show

    whole = [ground.HATCH, ground.WALL, ground.CRYPT]
    keys, rolls = lambda: at_sea(2, current=sea.KEYS), lambda: at_sea(3, current=sea.DICE)

    def typed(trip):
        result = games.KeysPage(trip)
        for _ in range(70):
            result._drop("W", 1)
        return result

    def virtual_dice(trip):
        trip.real, trip.virtual = [], [(v % 6 + 1, 1) for v in range(99)]
        result = dice.DicePage(trip)
        result._choose(1)
        return result

    note = words.Note("Una frase abbastanza lunga da riempire la striscia in alto, o quasi.", "E un dettaglio.")
    pages = {
        "inizio": home.HomePage,
        "scopo": lambda: explanation(0),
        "due-mappe": lambda: explanation(1),
        "lucchetti": lambda: explanation(2),
        "mare": with_journey(lambda: at_sea(4), lambda trip: sea.SeaMap(trip, sea.CHEST)),
        "mare-senza-chip": with_journey(lambda: at_sea(3, chip=False, player="computer"), lambda trip: sea.SeaMap(trip, sea.DICE)),
        "tasti": with_journey(keys, typed),
        "dadi": with_journey(rolls, dice.DicePage),
        "dadi-virtuali": with_journey(rolls, virtual_dice),
        "dadi-password": lambda: dice.DicePage(games.Match(), enough=35),
        "bivio": with_journey(lambda: at_sea(5, current=5), lambda trip: crossroads.Crossroads(session, trip, 24)),
        "parole": lambda: uncovered(words.SeedPage("Le tue parole", seed, note, can_go_back=True)),
        "seedqr": lambda: uncovered(words.SeedPage("Le tue parole", seed, note, can_go_back=True), "_turn_qr"),
        "password": lambda: uncovered(words.SecretPage("words", " ".join(seed[:8]))),
        "codice": lambda: uncovered(words.SecretPage("code", "mwmwmwmwmwmwmwmwmw")),
        "controllo-3": lambda: words.CheckPage(["zoo"] * 24, 3),
        "controllo-24": lambda: words.CheckPage(["zoo"] * 24, 24),
        "ridigita": words.RetypePage,
        "scrivi": words.EnterWordsPage,
        "lunghezza": lambda: flows.length_page(session),
        "progetto": with_journey(lambda: digging(0, ground.CRYPT, ground.HATCH), lambda dig: hideout.Design(dig, True)),
        "progetto-senza-cripta": with_journey(lambda: digging(0, ground.WALL, ground.HATCH), lambda dig: hideout.Design(dig, True)),
        "progetto-vuoto": with_journey(lambda: digging(0), lambda dig: hideout.Design(dig, True)),
        "senza-cripta": flows.without_crypt,
        "scavo": with_journey(lambda: digging(2, *reversed(whole)), lambda dig: hideout.GroundMap(dig, ground.HATCH, True)),
        "scavo-senza-cripta": with_journey(lambda: digging(1, ground.WALL, ground.HATCH), lambda dig: hideout.GroundMap(dig, ground.HATCH, True)),
        "solo-cripta": with_journey(lambda: digging(1, ground.CRYPT), lambda dig: hideout.GroundMap(dig, ground.FILE, True)),
        "con-cosa": lambda: protection.KindPage(True, "memoria insufficiente: servono 2048 MiB liberi, ce ne sono 1000"),
        "password-mia": protection.OwnPasswordPage,
        "contenitore": lambda: protection.ContainerPage("contenuto.i8st"),
        "ricetta": lambda: protection.RecipePage(True),
        "mappa": lambda: treasure.TreasurePage(drawn),
        "nascosto": protection.BuriedPage,
        "ritorno": with_journey(lambda: coming_back(2, True, whole), lambda back: hideout.ReturnMap(back, 3)),
        "ritorno-senza-cripta": with_journey(lambda: coming_back(2, True, whole[:2]), lambda back: hideout.ReturnMap(back, 3)),
        "al-buio": with_journey(lambda: coming_back(2, False, whole), lambda back: hideout.ReturnMap(back, 3)),
        "porta": lambda: protection.DoorPage(ground.CRYPT, "envelope", "password sbagliata o archivio corrotto", protection.NEW, "words"),
        "apri": lambda: files.OpenPage("Hai la mappa del tesoro?", "Dice quali porte ci sono.", skip="No, vado a tentoni"),
        "salva": lambda: files.SavePage("Dove salvo il file?", "Scegli una chiavetta.", "backup.7z"),
        "conferma": lambda: page.ConfirmPage("Sei sicuro?", ["Questa cartella è in memoria."], "Salva qui lo stesso", "Scegli un altro posto"),
        "attesa": lambda: page.BusyPage("Chiudo la cripta…"),
        "fine": lambda: protection.FinishPage([("File", "/run/media/persona/CHIAVETTA/" + "a" * 40)], ["Un avviso."]),
    }

    def outside() -> list[str]:
        """Buttons that do not fit, and drawn texts that leave the board."""
        width, height, found = r.main.get_width(), r.main.get_height(), []
        for widget in descendants(r.main):
            if isinstance(widget, (Gtk.Button, Gtk.MenuButton)) and widget.get_mapped() and not _scrolls(widget):
                left, top = r._centre(widget, 0, 0)
                right, bottom = r._centre(widget, widget.get_width(), widget.get_height())
                if min(left, top) < -2 or right > width + 2 or bottom > height + 2:
                    name = next((w.get_label() for w in descendants(widget) if isinstance(w, Gtk.Label)), "without text")
                    found.append(f"button « {name} » at {left, top, right, bottom} in {width, height}")
        if hasattr(r._page(), "area"):
            turned = {"FINISCO QUI", "le parole le salvo io", "LA NASCONDO", "con una mappa del tesoro"}  # their coordinates lean with the signs
            found += [f"text « {value} » {left:.0f}-{right:.0f}" for value, left, right in edges if len(value) > 2 and value not in turned and not 36 <= left <= right <= 924]
        return found

    for size in ((1010, 700), (820, 600)):
        on_screen(lambda: r.main.set_default_size(*size))
        for theme in themes.THEMES:
            on_screen(lambda: r.main._dress(theme))
            for name, make in pages.items():
                on_screen(lambda: r.main._show(make()))
                time.sleep(0.25)
                real = on_screen(lambda: (r.main.get_width(), r.main.get_height()))
                assert real[0] <= size[0] and real[1] <= size[1], f"{theme}, {name}: the window grew from {size} to {real}"
                found = on_screen(outside)
                assert not found, f"{size}, {theme}, {name}: {found}"
                if theme == "scacchi-chiaro" or name in ("scopo", "mare", "bivio", "progetto", "ritorno", "al-buio", "parole", "mappa"):
                    r.shot(f"{size[0]}-{theme}-{name}")
    on_screen(session.wipe)


def _scrolls(widget) -> bool:
    return widget.get_ancestor(Gtk.ScrolledWindow) is not None


def theme_menu(r: Robot) -> None:
    """The theme chosen in the settings, then another one from the menu."""
    assert on_screen(lambda: r.main.theme.name) == "Scacchi"
    r.shot("scacchi")
    r.click("Tema")
    r.shot("menu")
    shown = [line for line in r.texts().splitlines() if line.startswith(("Scacchi", "Tavolo"))]
    assert shown == ["Scacchi chiaro", "Tavolo chiaro", "Scacchi", "Tavolo"]
    r.click("Tavolo chiaro")
    assert on_screen(lambda: r.main.theme.name) == "Tavolo chiaro"
    r.shot("tavolo-chiaro")


# --- i8st-gen -------------------------------------------------------------------

def generation_command(r: Robot) -> None:
    """The first journey alone, as `i8st-gen --parole 12` runs it."""
    if r.exists("Continua lo stesso"):
        r.click("Continua lo stesso")
    r.click("Salta")
    r.wait("La mappa delle chiavi")
    r.wait_text("Vai alla tastiera")
    play_keys(r)
    r.click("Vai ai dadi")
    play_dice(r, 50)
    r.wait("La mappa delle chiavi")
    r.click("Vai al forziere")
    wait_until_closed()  # the program ends by itself


def generation_command_asks(r: Robot) -> None:
    """Without the option, the length is chosen at the end."""
    if r.exists("Continua lo stesso"):
        r.click("Continua lo stesso")
    r.click("Salta")
    r.wait("La mappa delle chiavi")
    r.wait_text("Vai alla tastiera")
    r.click("Vai subito al forziere")
    r.wait("Quante parole?")
    r.shot("lunghezza")
    r.click("24 parole")
    wait_until_closed()


COMMANDS = {generation_command: ["--parole", "12"], generation_command_asks: []}
SCENARIOS = [by_hand, skipped, passing_by, played_by_the_computer, warnings_on_passwords, printed_page, without_encryption, second_thoughts, wrong_paper, protect_words, protect_and_recover_file,
             recover_seed, unusual_chain, damaged_seed, too_little_memory, leaving, leaving_while_working, secrets_cannot_be_copied,
             words_cover_by_themselves, environment_changes, readable_colours, every_page_in_every_theme, theme_menu, *COMMANDS]


def prepare(in_a_hurry: bool) -> None:
    for folder in ("chiavetta1", "chiavetta2"):
        (HOME / folder).mkdir()
    (HOME / "copertura.png").write_bytes(picture(760, 700))
    (HOME / "piccola.png").write_bytes(picture(20, 20))
    (HOME / "appunti.zip").write_bytes(b"PK\x03\x04" + noise(400))
    (HOME / "chiavetta2" / os.fsdecode(b"nome \xff strano\n\x1b[31m")).write_bytes(b"")  # not UTF-8, and hostile
    if in_a_hurry:
        sea.SeaMap.SECONDS = hideout.GroundMap.SECONDS = hideout.ReturnMap.SECONDS = 0.25


def run_command(scenario, shots: Path | None) -> None:
    """The real command, with its output connected to a pipe as in `i8st-gen | i8st-wrap`."""
    app.show = lambda path: perform(scenario, shots, path)
    options = COMMANDS[scenario]
    sys.argv = ["i8st-gen", *options]
    console, (reading, writing) = os.dup(1), os.pipe()
    os.dup2(writing, 1)
    code = gen.main()
    os.dup2(console, 1)
    os.close(writing)
    assert code == 0 and len(seedfile.parse(os.read(reading, 65536)).words) == (12 if options else 24)


if __name__ == "__main__":
    chosen = next(s for s in SCENARIOS if s.__name__ == sys.argv[1])
    folder = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    prepare(in_a_hurry=chosen is not by_hand)
    if chosen is theme_menu:
        settings = HOME / ".config/ital8-seed-tools/settings.toml"
        settings.parent.mkdir(parents=True)
        settings.write_text('[gui]\ntheme = "scacchi"\n')
    if chosen in COMMANDS:
        run_command(chosen, folder)
    else:
        perform(chosen, folder)
    print("passed", chosen.__name__)
