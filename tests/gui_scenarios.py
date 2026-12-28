"""Paths of the interface, followed by the robot. Each one runs in its own process:

    python gui_scenarios.py NAME [FOLDER FOR SCREENSHOTS]
"""

import gc
import io
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from pdf import read_pdf
from robot import Robot, cramped, descendants, edges, on_screen, perform, places, tool
from samples import FAST, WORDS_12, noise, photograph, picture

from ital8_seed_tools.base import messages
from ital8_seed_tools.base.errors import I8stError
from ital8_seed_tools.base.messages import text
from ital8_seed_tools.cli import gen
from ital8_seed_tools.gui import (app, clipboard, crossroads, dice, files, flows, gallery, games, ground, hideout, home, intro, page, paper, printing,
                                  protection, sea, themes, treasure, window, words)
from ital8_seed_tools.layers import archive, chain, envelope, kdf, opening, recipe, seedfile, stego, wrap
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.seed import extract, sources
from ital8_seed_tools.seed.generation import Generation
from ital8_seed_tools.system import envcheck

import cairo
from gi.repository import Gdk, Gio, Graphene, Gtk, Pango, PangoCairo
from PIL import Image, ImageChops, ImageFilter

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


def settled(r: Robot, before: str, more_than: int = 0) -> int:
    """The same, once it has passed a value and has stopped growing: on a busy computer the last keys are still on their way."""
    end, last = time.monotonic() + 30, -1
    while time.monotonic() < end:
        now = number(r, before)
        if now == last > more_than:
            return now
        last = now
        time.sleep(0.5)
    raise TimeoutError(f"{before} {last}, and not more than {more_than}")


def first_draws(r: Robot) -> None:
    """The computer draws by itself; its chip, if it can be read, only when told to."""
    r.wait("La mappa delle chiavi")
    r.wait_text("Il computer ha pescato")
    if r.exists("Vai al chip"):
        assert not r.exists("Vai subito al forziere")
        r.click("Vai al chip")
    r.wait_text("Vai alla tastiera")


def leave_the_harbour(r: Robot) -> None:
    """The explanation is skipped, the first two stops are not."""
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    r.click("Salta")
    first_draws(r)


def straight_to_the_chest(r: Robot) -> None:
    leave_the_harbour(r)
    r.click("Vai subito al forziere")
    r.wait("Il bivio")


def play_keys(r: Robot) -> None:
    r.click("Vai alla tastiera")
    r.wait("Batti i tasti a caso")
    r.type("gattoverde slfjwoeiqpz")
    before = settled(r, "stima:", more_than=30)
    assert before <= 50
    r.press("Return", "Tab", "BackSpace", "space")  # keys like the others: none of them leaves the page
    assert settled(r, "stima:", more_than=before) and r.title() == "Batti i tasti a caso"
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
    """The crypt and these rooms: all three are already chosen, so the others are taken away (R-GUI-12)."""
    r.wait("Progetta il nascondiglio")
    assert on_screen(lambda: journey_rooms(r)) == [ground.CRYPT, ground.WALL, ground.HATCH]
    assert len(touch(r, *({"parete", "botola"} - {*rooms}))) == 1 + len(rooms)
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


def save_anyway(r: Robot) -> None:
    """The next page can take a moment, on a busy machine: until then the question is still there, already answered."""
    r.click("Salva qui lo stesso")
    end = time.monotonic() + 30
    while r.title() == "Sei sicuro?" and time.monotonic() < end:
        time.sleep(0.05)


def confirm_if_asked(r: Robot, *expected: str) -> None:
    """Warnings about the destination, when the test machine deserves them."""
    while r.title() not in expected:
        if r.title() == "Sei sicuro?":
            r.shot("avviso")
            save_anyway(r)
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
    r.click("Indietro")
    r.wait("La tua mappa del tesoro")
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
            return any(item._pool._key) or bool(item._pool._line)
        if isinstance(item, clipboard.Loan):
            return bool(item.value)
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
    assert r.exists("Mostra parole") and r.exists("Mostra QR") and not r.exists("Più tempo")  # both ways, from the start
    r.click("Mostra parole")
    found = r.words()
    assert 57 <= on_screen(lambda: r._page()._left) <= 60
    r.shot("ritrovato")
    r.click("Ho finito")
    r.wait("Fatto")
    return found


def journey(r: Robot):
    return on_screen(lambda: r.main._progress.journey)


def pretend_a_chip() -> None:
    """The computer of the tests has no hardware generator to read."""
    sources.detect = lambda *_: sources.TPM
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
    r.wait_text("quando pesca lo decidi tu")
    time.sleep(5)  # nothing moves, and nothing is read, until one says so
    session = on_screen(lambda: next(value for value in _locals(r) if isinstance(value, Generation)))
    assert session.used == [] and journey(r).place == sea.MACHINE and sea.CHIP not in journey(r).played
    assert r.texts().count("\npescato: 256 bit") == 1 and "aspetta il tuo clic" in r.texts()
    r.shot("computer")
    r.click_at(*r.on_board(*sea.ISLANDS[sea.CHIP][:2]))  # the island does the same as the button
    r.wait_text("Hanno pescato in due")
    time.sleep(1.5)
    assert r.texts().count("\npescato: 256 bit") == 2 and session.used == [sources.TPM]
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
    r.click("Mostra parole")
    shown = r.words()
    r.shot("scoperte")
    assert len(shown) == 24 and not r.exists("Torna al bivio")
    r.click("Mostra QR")
    r.click("Con i numeri")
    assert r.words() == [] and "Non fotografare" in r.texts() and r.exists("Mostra parole")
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
    assert session._pool.closed and not session._pool._key and not session._pool._line  # nothing is left: from here on only files and paper (R-PROVA-1)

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
    sources.detect = lambda *_: sources.KERNEL  # whatever the computer of the tests has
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
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    r.click("Salta")
    r.wait("La mappa delle chiavi")
    r.wait_text("quando pesca lo decidi tu")
    sea.SeaMap.SECONDS = 15
    r.click("Vai al chip")
    r.click("Perché?")  # the boat stops, and waits for another click
    r.wait_text("mai più debole")
    sea.SeaMap.SECONDS = 0.25
    time.sleep(16)
    assert sea.CHIP not in journey(r).played
    r.click("Avanti")
    r.click("Avanti")
    r.wait("Prova tu: rompi i lucchetti")
    for place in range(4):
        r.click_at(*r.on_board(520 + 108 * place, 196))
        assert ("solo adesso si apre" in r.texts()) == (place == 3)
    r.shot("lucchetti")
    r.click("Torna al gioco")
    first_draws(r)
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
    r.press(*["BackSpace"] * len("troppo corta"))
    r.type("AbAbAbababababab 1")
    r.press("Return")
    r.wait_text("servono almeno 6 caratteri diversi")
    r.press(*["BackSpace"] * len("AbAbAbababababab 1"))
    r.type("troppo corta")
    r.press("Return")
    r.wait_text("servono almeno 14 caratteri")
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


def same_password(r: Robot) -> None:
    """The same password for two doors: a warning, and one chooses. The program finds out by trying it, without keeping any (R-PWD-6)."""
    mine = "una password tutta mia"
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r, "parete", "botola")
    r.click("Scendi alla cripta")
    r.wait("Con cosa chiudi la cripta?")
    r.click("Una password mia")
    new_password(r, "La password della cripta", mine)
    r.wait("Il nascondiglio")
    r.click("Vai alla parete")
    r.wait("Scegli l'immagine")
    r.click("copertura.png")
    r.click("Avanti")
    new_password(r, "Password della parete", mine)
    r.wait("Questa password apre già un'altra porta")
    assert "È la stessa della cripta" in r.texts() and "non ricorda le password" in r.texts() and "della parete:" not in r.texts()
    r.shot("stessa-password")
    r.press("Return")  # who does not read chooses another one
    r.wait("Password della parete")
    assert mine not in _kept(r)
    new_password(r, "Password della parete", "nascosta")
    r.wait("Il nascondiglio")
    assert "nascosta" not in _kept(r)
    r.click("Vai alla botola")
    r.wait("Che botola?")
    r.click("Avanti")
    new_password(r, "Password della botola", "nascosta")
    r.wait("Questa password apre già un'altra porta")
    assert "È la stessa della parete" in r.texts() and "della cripta." not in r.texts()
    r.click("Uso questa lo stesso")
    r.wait("Il nascondiglio")
    save_files(r, "backup.7z")
    answers = {"7z": "nascosta", "png": "nascosta", "envelope": mine}
    assert opening.whole((HOME / "chiavetta1/backup.7z").read_bytes(), lambda kind, _: answers[kind]).name == "appunti.zip"


def _kept(r: Robot) -> str:
    """Every text that the running path holds, in the variables of all its steps."""
    return repr([value for value in _locals(r) if isinstance(value, (str, dict, list, tuple, chain.Inner, chain.Hiding, chain.Container))])


def image_alone(r: Robot) -> None:
    """An image without an archive around it: the program says how to keep it, in three places (R-STEGO-8)."""
    straight_to_the_chest(r)
    r.click("La nascondo")
    r.wait("Progetta il nascondiglio")
    assert "chat" not in r.texts()
    assert touch(r, "botola") == [ground.CRYPT, ground.WALL]
    assert "Senza la botola tieni l'immagine com'è" in r.texts() and "protegge l'immagine" in r.texts()
    r.shot("senza-botola")
    r.click("Si scende")
    r.wait("Il nascondiglio")
    note_secret(r)
    r.wait("Il nascondiglio")
    paint_the_wall(r)
    save_files(r, "immagine.png")
    sheet, known = read_pdf((HOME / "chiavetta2/ricetta.pdf").read_bytes()), (HOME / "chiavetta2/ricetta.md").read_text()
    assert "mandata in una chat" in known and "va tenuta com'è" in " ".join(page.text for page in sheet)
    r.click("Torno un altro giorno")
    r.wait("Fatto")
    assert "Tieni l'immagine com'è" in " ".join(r.texts().splitlines())
    r.shot("fine")


def the_map_is_saved(r: Robot) -> None:
    """The map really goes where it is said, with every answer one can give; and the last page says where (R-RIC-1)."""
    home = HOME / "chiavetta1"
    old = {"ricetta.md": b"una ricetta di prima", "ricetta.pdf": b"%PDF di prima"}

    def make_until_the_map() -> None:
        begin(r, "Proteggi una seed")
        r.wait("Cosa vuoi proteggere?")
        r.click("Un file")
        r.wait("Scegli il file da proteggere")
        r.click("appunti.zip")
        r.click("Avanti")
        plan(r)
        note_secret(r)
        r.wait("Il nascondiglio")
        r.click("Esci con il file")
        r.wait("Dove salvo il file?")
        r.click("chiavetta1")
        r.click("Salva")
        while r.title() != "Il nascondiglio":
            if r.title() == "Esiste già. Lo sovrascrivo?":
                r.click("Sovrascrivi")
            elif r.title() == "Sei sicuro?":
                r.click("Salva qui lo stesso")
            time.sleep(0.1)
        r.click("Disegna la mappa")
        r.wait("Cosa può dire la mappa?")
        r.click("Avanti")
        r.wait("La tua mappa del tesoro")

    def said(*names: str) -> None:
        """What is on the disk is the map of this backup, and the page names every file."""
        backup = (home / "backup.i8st").read_bytes()
        shown = "".join(r.texts().split())
        for name in names:
            assert "".join(str(home / name).split()) in shown, (name, r.texts())
            data = (home / name).read_bytes()
            if name.endswith(".pdf"):
                assert "backup.i8st" in read_pdf(data)[0].text
            elif name.endswith(".md"):
                recipe.parse(data).check_outermost(backup)

    # The first time there is nothing: it is on the same stick as the file, and one says that it is fine.
    make_until_the_map()
    r.click("Salva la mappa")
    r.wait("Dove salvo la mappa?")
    r.click("chiavetta1")
    r.click("Salva")
    r.wait("Sei sicuro?")
    r.shot("stesso-dispositivo")
    r.click("Salva qui lo stesso")
    r.wait("Il tesoro è nascosto")
    said("backup.i8st", "ricetta.md", "ricetta.pdf")
    r.shot("salvati")
    r.click("Torno un altro giorno")
    r.wait("Fatto")
    said("backup.i8st", "ricetta.md", "ricetta.pdf")
    r.click("Un'altra operazione")

    # An old map with the same name: both are kept, and the page says the new name, or one would look at the old one.
    for name, data in old.items():
        (home / name).write_bytes(data)
    make_until_the_map()
    r.click("Salva la mappa")
    r.wait("Dove salvo la mappa?")
    r.click("chiavetta1")
    r.click("Salva")
    r.wait("Esiste già. Lo sovrascrivo?")
    r.click("Tieni tutti e due")
    confirm_if_asked(r, "Il tesoro è nascosto")
    said("backup.i8st", "ricetta-2.md", "ricetta-2.pdf")
    assert all((home / name).read_bytes() == data for name, data in old.items())
    r.shot("tenuti-tutti-e-due")
    r.click("Torno un altro giorno")
    r.wait("Fatto")
    r.click("Un'altra operazione")

    # Written over; after having gone back, changed the style, and saved the sheet alone. The name is typed without its ending.
    make_until_the_map()
    r.click("Lettera a macchina")
    r.click("Salva solo il PDF")
    r.wait("Dove salvo il PDF?")
    r.click("chiavetta1")
    r.click("Salva")
    confirm_if_asked(r, "La tua mappa del tesoro")
    assert "Salvato:" in r.texts() and (home / "ricetta-lettera-a4.pdf").exists() and (home / "ricetta.md").read_bytes() == old["ricetta.md"]
    r.click("Salva la mappa")
    r.wait("Dove salvo la mappa?")
    r.click("chiavetta1")
    on_screen(lambda: r._page()._name.set_text("ricetta"))
    r.click("Salva")
    r.wait("Esiste già. Lo sovrascrivo?")
    r.click("Sovrascrivi")
    confirm_if_asked(r, "Il tesoro è nascosto")
    said("backup.i8st", "ricetta.md", "ricetta.pdf")
    assert "Caro me di domani" in read_pdf((home / "ricetta.pdf").read_bytes())[0].text and not (home / "ricetta").exists()
    r.click("Torno a prenderlo adesso")  # and the program itself finds them where it has said
    r.wait("Il ritorno")


def in_dialog(r: Robot, *names: str) -> None:
    """A click in the dialog of GTK, that is another window: without a window manager it lies on ours, from the corner.

    It speaks the language of the system, that can be English on a test machine.
    """
    def place():
        found = next(window for window in Gtk.Window.list_toplevels() if window is not r.main and window.get_mapped())
        widget = next(w for w in descendants(found) if isinstance(w, (Gtk.Label, Gtk.Inscription)) and w.get_mapped() and w.get_text() in names)
        ok, point = widget.compute_point(found, Graphene.Point().init(widget.get_width() / 2, widget.get_height() / 2))
        return ok and (round(point.x), round(point.y))

    end = time.monotonic() + 20
    while True:
        try:
            before = on_screen(place)
            time.sleep(0.3)
            if before == on_screen(place):
                break
        except StopIteration:
            assert time.monotonic() < end, f"{names} never appeared"
            time.sleep(0.1)
    r.click_at(*before)


def on_paper(r: Robot) -> None:
    """A recipe saved on another day becomes a sheet: styles, sizes, PDF, printer. Nothing secret, so no question (R-RIC-8, R-RIC-9)."""
    write_backup(chain.Container("7z", "gatto.png", "debole"))
    window.envcheck.run = lambda: [envcheck.Check("network", False, "eth9")]
    on_screen(r.main._update_environment)
    r.wait("Cosa vuoi fare?")
    r.click("Stampa una mappa")
    r.wait("Scegli la ricetta")
    r.click("Torna all'inizio")
    r.wait("Cosa vuoi fare?")
    assert "Errore" not in r.texts()
    r.click("Stampa una mappa")
    r.wait("Scegli la ricetta")
    r.click("appunti.zip")
    assert "danneggiata o non ne contiene" in r.texts() and not r.is_active("Avanti")
    r.click("ricetta.md")
    r.click("Avanti")
    r.wait("La tua mappa del tesoro")
    assert "Qui non c'è una stampante" in r.texts() and not r.exists("Stampa") and r.exists("Salva il PDF")
    r.shot("mappa")
    r.click_at(*on_screen(lambda: r._centre(r._page()._preview)))
    time.sleep(0.3)
    assert not r.exists("Lettera a macchina")
    r.shot("da-vicino")
    r.click_at(*on_screen(lambda: r._centre(r._page()._preview, y=60)))
    time.sleep(0.3)
    for style, sheet, name, size in (("Lettera a macchina", "A5", "ricetta-lettera-a5.pdf", (420, 595)), ("Foglio semplice", "A6", "ricetta-foglio-a6.pdf", (298, 420)),
                                     ("Mappa del tesoro", "Letter", "ricetta-mappa-letter.pdf", (612, 792))):
        r.click(style)
        r.click(sheet + ".")
        r.shot(name)
        r.click("Salva il PDF")
        r.wait("Dove salvo il PDF?")
        if sheet == "A5":  # one can think again
            r.click("Indietro")
            r.wait("La tua mappa del tesoro")
            assert "Salvato" not in r.texts()
            r.click("Salva il PDF")
            r.wait("Dove salvo il PDF?")
        r.click("chiavetta1")
        assert r.fields() == [name]
        r.click("Salva")
        confirm_if_asked(r, "La tua mappa del tesoro")
        r.wait_text("Salvato: ")
        pages = read_pdf((HOME / "chiavetta1" / name).read_bytes())
        assert {(round(page.width), round(page.height)) for page in pages} == {size}

    printing.when_there_is_a_printer = lambda act: act()  # there is only the one that writes a file
    r.click("Torna all'inizio")
    r.wait("Cosa vuoi fare?")
    r.click("Stampa una mappa")
    r.wait("Scegli la ricetta")
    r.click("ricetta.md")
    r.click("Avanti")
    r.wait("La tua mappa del tesoro")
    r.click("Lettera a macchina")
    r.click("A5")
    r.click("Stampa")
    in_dialog(r, "Annulla", "Cancel")
    time.sleep(0.5)
    assert "Mandata" not in r.texts() and "non è riuscita" not in r.texts()
    r.click("Stampa")
    in_dialog(r, "Stampa su file", "Print to File")
    names = on_screen(lambda: [w.get_text() for window in Gtk.Window.list_toplevels() if window is not r.main for w in descendants(window)
                               if isinstance(w, Gtk.Label) and w.get_mapped()])
    assert not {"Anteprima", "Preview", "Pre_view"} & {*names}, names  # it would start another program
    r.shot("stampante")
    in_dialog(r, "Stampa", "Print")
    r.wait_text("Mandata alla stampante.")
    r.shot("stampata")
    pages = read_pdf((HOME / "output.pdf").read_bytes())
    assert [(round(page.width), round(page.height)) for page in pages] == [(420, 595)] * 2 and "Caro me di domani" in pages[0].text
    seen = read_pdf(on_screen(lambda: r._page().paper.pdf("Prova", "2026-01-01T00:00:00Z")))
    for page, expected in zip(pages, seen, strict=True):  # every word where the preview showed it
        assert [word[0] for word in page.words] == [word[0] for word in expected.words]
        assert all(abs(a - b) < 0.5 for one, other in zip(page.words, expected.words) for a, b in zip(one[1:], other[1:]))


def really_printed(r: Robot) -> None:
    """With the printing system of a virtual machine: see nix/tests/printing.nix."""
    write_backup(chain.Container("7z", "gatto.png", "debole"))
    r.wait("Cosa vuoi fare?")
    r.click("Stampa una mappa")
    r.wait("Scegli la ricetta")
    r.click("ricetta.md")
    r.click("Avanti")
    r.wait("La tua mappa del tesoro")
    r.wait_text("possono conservarne una copia")  # the printer has been found
    r.click("Lettera a macchina")
    r.click("A5.")
    r.click("Stampa")
    in_dialog(r, os.environ["I8ST_QUEUE"])
    r.shot("stampante")
    in_dialog(r, "Stampa", "Print")
    r.wait_text("Mandata alla stampante.")
    r.shot("stampata")


def _usual_recipe(**options) -> recipe.Recipe:
    """The three doors."""
    crypt = recipe.layer("envelope", b"c", "busta.i8st", kdf="argon2id", params=kdf.DEFAULTS["argon2id"], password="words")
    layers = [recipe.layer("7z-outer", b"a", "vacanza.7z"), recipe.stego_layer(b"b", "gatto.png"), crypt, recipe.layer("7z-inner", b"d"), recipe.layer("seed-json")]
    return recipe.Recipe(layers, fingerprint="73c5da0a", created="2026-03-08T09:10:11Z", **options)


def _same_shapes(value: recipe.Recipe, style: str, sheet: str) -> None:
    """Every letter of the PDF has the shape that it has on the screen."""
    dots, size = 3, paper.SHEETS[sheet]  # for each point of the sheet

    def draw():
        document = treasure.compose(value, style, size)
        (HOME / "foglio.pdf").write_bytes(document.pdf("Prova", value.created))
        for number in range(len(document)):
            screen = cairo.ImageSurface(cairo.FORMAT_RGB24, math.ceil(size.width * dots), math.ceil(size.height * dots))
            c = cairo.Context(screen)
            c.set_source_rgb(1, 1, 1)
            c.paint()
            c.scale(dots, dots)
            document.draw(c, number)
            screen.write_to_png(str(HOME / f"schermo-{number + 1}.png"))
        return len(document)

    for page_ in range(1, on_screen(draw) + 1):
        subprocess.run(["pdftoppm", "-r", str(72 * dots), "-f", str(page_), "-singlefile", "-png", HOME / "foglio.pdf", HOME / "carta"], check=True)
        carta, screen = Image.open(HOME / "carta.png").convert("L"), Image.open(HOME / f"schermo-{page_}.png").convert("L")
        screen = screen.crop((0, 0, *carta.size))
        # An edge can fall half a dot away, and gives at most 112 (measured); a piece of a letter that is missing gives up to 180.
        differs = ImageChops.difference(carta.filter(ImageFilter.BoxBlur(1)), screen.filter(ImageFilter.BoxBlur(1)))
        wrong = sum(differs.histogram()[125:])
        assert wrong < 5, (messages.spoken(), style, sheet, page_, wrong)


def whole_letters(r: Robot) -> None:
    """The sheets, looked at and not only read: in the PDF every letter has the shape that it has on the screen (R-TEST-14).

    cairo can leave out a part of a letter, with one font and only if some other letters are missing: so these are real sheets.
    """
    for style in treasure.STYLES:
        for sheet in paper.SHEETS:
            _same_shapes(_usual_recipe(location="nella scatola dei bottoni"), style, sheet)


def _written(value: recipe.Recipe, style: str, sheet: str, usual: bool = True) -> tuple[str, int]:
    """What a sheet says, and how many pages it takes; every word is inside the margins, and none covers another."""
    pages = read_pdf(on_screen(lambda: treasure.compose(value, style, paper.SHEETS[sheet]).pdf("Prova", value.created)))
    size, where = paper.SHEETS[sheet], (messages.spoken(), style, sheet)
    for page in pages:
        assert (round(page.width), round(page.height)) == (round(size.width), round(size.height))
        number = rf"\d/{len(pages)}"  # in the margin
        words = [word for word in page.words if not re.fullmatch(number, word[0])]
        outside = [word for word in words if min(word[1], word[2]) < 0.9 * size.margin or word[3] > size.width - 0.9 * size.margin
                   or word[4] > size.height - 0.9 * size.margin]
        assert not outside, (where, outside)
        assert (len(words) < len(page.words)) == (len(pages) > 1), where
        covered = [(one[0], other[0]) for index, one in enumerate(words) for other in words[index + 1:] if _overlap(one, other) > 0.12]
        assert not covered, (where, covered)
    if usual and len(pages) == 2:  # what is technical goes together on the back
        back = text("gui.paper.letter.postscript" if style == "letter" else "gui.paper.by-hand").split()[:3]
        assert [word[0] for word in pages[1].words[:3]] == back, (where, pages[1].text[:40])
        if style == "map":  # and the drawing grows to fill the front
            last = text("gui.paper.warning").split()[-1]
            assert max(word[4] for word in pages[0].words if word[0] == last) > 0.85 * pages[0].height, where
    return " ".join(page.text for page in pages), len(pages)


def letters_of_every_language(r: Robot) -> None:
    """The fonts of the program have every letter: one that is missing would come from another font, or not at all."""
    def missing(face, wanted):
        context = PangoCairo.FontMap.get_default().create_context()
        font = context.load_font(Pango.FontDescription.from_string(face + " 12"))
        assert face.startswith(font.describe().get_family()), (face, font.describe().to_string())  # and not one that takes its place
        coverage = font.get_coverage(Pango.Language.get_default())
        return "".join(sorted(c for c in wanted if coverage.get(ord(c)) != Pango.CoverageLevel.EXACT))

    def leaves(node):
        for value in node.values():
            yield from leaves(value) if isinstance(value, dict) else [value]

    for language in messages.LANGUAGES:
        on_screen(lambda language=language: messages.speak(language))
        letters = {c for value in leaves(messages._load(language)) for c in value if c.isalpha() or c in "«»„“”’…–—·×"}
        serif = text("gui.font.serif")
        for face in ("Rubik", "Rubik Bold", "Rubik Black", serif, f"{serif} Bold", f"{serif} Italic", treasure.TYPEWRITER):
            lost = on_screen(lambda face=face, letters=letters: missing(face, letters))
            assert not lost, (language, face, lost)
        assert set(home.FLAGS) == set(messages.LANGUAGES)


def sheets_in_every_language(r: Robot) -> None:
    """The printed sheets: as many pages as in the first language, every word in its place, every letter whole."""
    for language in messages.LANGUAGES[1:]:
        on_screen(lambda language=language: messages.speak(language))
        value = _usual_recipe(location="Rua do Carmo 5, Köln")
        value.author["commit"] = "0123456789abcdef" * 2 + "01234567"
        for style in treasure.STYLES:
            for sheet, limit in (("a4", 1), ("letter", 1), ("a5", 2), ("a6", 2)):
                found, pages = _written(value, style, sheet)
                assert pages <= limit, (language, style, sheet, pages)
                assert "vacanza.7z" in found and "73c5da0a" in found and "Köln" in found
                assert all(item["sha256"] in found.replace(" ", "") for item in value.layers[:-1]), (language, style, sheet)
                if sheet in ("a4", "a6"):
                    _same_shapes(value, style, sheet)
                r._number += 1
                if r._shots and sheet == "a4":
                    (r._shots / f"{language}-{style}.pdf").write_bytes(on_screen(lambda style=style: treasure.compose(value, style, paper.SHEETS["a4"]).pdf("Prova", value.created)))


def there_and_back_in_every_language(r: Robot) -> None:
    """From the flag to the files, whose names are in that language too; what they contain does not depend on it."""
    for language in messages.LANGUAGES[2:]:
        r.click(home.FLAGS[language][1])
        r.wait(messages._load(language)["gui"]["home"]["title"])
        r.click(text("gui.home.generate"))
        time.sleep(0.2)
        if r.exists(text("gui.env.accept")):
            r.click(text("gui.env.accept"))
        r.click(text("gui.intro.skip"))
        r.wait(text("gui.sea.title"))
        time.sleep(0.5)
        if r.exists(text("gui.sea.chip.go")):
            r.click(text("gui.sea.chip.go"))
        r.wait_text(text("gui.sea.keys.go"))
        r.click(text("gui.sea.skip"))
        r.wait(text("gui.crossroads.title"))
        r.click(text("gui.crossroads.hide"))
        r.wait(text("gui.design.title"))
        assert touch(r, "parete", "botola") == [ground.CRYPT]
        r.click(text("gui.design.go"))
        r.wait(text("gui.ground.title"))
        r.click(text("gui.ground.go.crypt"))
        r.wait(text("gui.kind.title"))
        r.click(text("gui.kind.words"))
        r.wait(text("gui.secret.title"))
        r.click(text("gui.words.uncover"))
        password = " ".join(r.words())
        r.click(text("gui.secret.close"))
        r.wait(text("gui.ground.title"))
        r.click(text("gui.ground.go.file"))
        r.wait(text("gui.save.backup-title"))
        backup, card = text("gui.names.backup") + ".i8st", text("gui.names.recipe") + ".md"
        assert r.fields() == [backup]
        r.click(text("gui.files.save"))
        _anyway(r, text("gui.ground.title"))
        r.click(text("gui.ground.go.map"))
        r.wait(text("gui.recipe.title"))
        r.click(text("gui.next"))
        r.wait(text("gui.treasure.title"))
        r.shot(f"{language}-mappa")
        r.click(text("gui.treasure.save"))
        r.wait(text("gui.save.recipe-title"))
        assert r.fields() == [card]
        r.click(text("gui.files.save"))
        _anyway(r, text("gui.buried.title"))
        known = (HOME / card).read_bytes()
        assert text("recipe.title").encode() in known and text("gui.paper.map-title") in " ".join(page.text for page in read_pdf((HOME / card).with_suffix(".pdf").read_bytes()))
        assert opening.whole((HOME / backup).read_bytes(), lambda *_: password, recipe.parse(known)).seed
        r.click(text("gui.buried.later"))
        r.wait(text("gui.finish.title"))
        r.shot(f"{language}-fine")
        r.click(text("gui.finish.again"))
        r.wait(text("gui.home.title"))
        r.shot(f"{language}-inizio")
        for made in HOME.glob("*.*"):  # two languages can give the same name
            if made.stem in (text("gui.names.backup"), text("gui.names.recipe")):
                made.unlink()


def _anyway(r: Robot, expected: str) -> None:
    while r.title() != expected:
        if r.title() == text("gui.save.warning"):
            r.click(text("gui.save.anyway"))
        time.sleep(0.1)


def printed_page(r: Robot) -> None:
    """What the sheets say, and that every word stays in its place, for every map, style and size (R-TEST-14)."""
    doors = {"7z-outer": recipe.layer("7z-outer", b"a", "backup.7z"), "png": recipe.stego_layer(b"b", "immagine.png")}
    for chosen in ((), ("png",), ("7z-outer",), ("7z-outer", "png")):
        for kind, said in (("words", "8 parole"), ("code", "18 caratteri"), ("own", "scelta da te"), (None, "Non è cifrato")):
            crypt = [recipe.layer("envelope", b"c", "busta.i8st", kdf="argon2id", params=kdf.DEFAULTS["argon2id"], password=kind), recipe.layer("7z-inner", b"d")]
            layers = [*(doors[name] for name in chosen), *(crypt if kind else [recipe.layer("open-zip", b"c", "contenuto.zip")]),
                      recipe.layer("seed-json" if kind != "own" else "file")]
            value = recipe.Recipe(layers, fingerprint="73c5da0a" if kind == "words" else None, location="nella scatola dei bottoni" if kind == "code" else None,
                                  created="2026-03-08T09:10:11Z")
            value.author["commit"] = "0123456789abcdef" * 2 + "01234567"  # as long as in the package
            for style in treasure.STYLES:
                for sheet in paper.SHEETS:
                    found, pages = _written(value, style, sheet)
                    assert said.lower() in found.lower() and ("2 GiB" in found) == bool(kind), (style, sheet)
                    assert all(item["sha256"] in found.replace(" ", "") for item in layers[:-1]), (style, sheet)
                    assert ("73c5da0a" in found) == ("Fingerprint" in found) == (kind == "words") and ("bottoni" in found) == (kind == "code")
                    assert ("Apri la botola" in found, "Guarda dietro la parete" in found, "Entra nella cripta" in found) == ("7z-outer" in chosen, "png" in chosen, bool(kind))
                    assert ("va tenuta com" in found) == (chosen == ("png",)), (style, sheet)
                    assert "Recupera un backup" in found and "accanto al file" in found and layers[0]["file"] in found
                    assert ("Cerca il file" in found, "in un file che si chiama" in found) == (style != "letter", style == "letter")
                    assert ("8 marzo 2026" in found) == (style == "letter") and "2026-03-08T09:10:11Z" in found
                    assert f"py7zr {value.author['libraries']['py7zr']}" in found, (style, sheet)
                    assert pages <= {"a4": 1, "letter": 1, "a5": 2, "a6": 2}[sheet], (style, sheet, pages)

    # Recipes that this program does not write: they come from a file, and can say anything.
    strange = "<b>&amp;\x07 " + "molto lungo " * 400 + "</i> fine"
    odd = [recipe.layer("7z-outer", b"a", "x" * 300 + ".7z"), recipe.layer("zip-outer", b"b", "<i>"), recipe.stego_layer(b"c", "a\nb.png"),
           recipe.layer("7z-outer", b"d"), recipe.layer("zip-outer", b"e"), recipe.stego_layer(b"f", None), recipe.layer("7z-outer", b"g"),
           recipe.layer("envelope", b"h", kdf="rot13", params={"giri": "<u>"}, password="boh"), recipe.layer("envelope", b"i", kdf=["x"], params={})]
    for layers in ([], odd, odd[:1], odd[-1:]):
        value = recipe.Recipe(layers, author={}, location=strange if layers == odd else None, fingerprint="</b>" if layers == odd else None)
        for style in treasure.STYLES:
            for sheet in paper.SHEETS:
                found, _ = _written(value, style, sheet, usual=False)
                assert all(item["sha256"] in found.replace(" ", "") for item in layers), (style, sheet)
                assert found.split().count("lungo") == (400 if layers == odd else 0), (style, sheet)
                assert found.count("Apri la botola") == sum("outer" in item["type"] for item in layers), (style, sheet)
                assert ("x" * 300 in found.replace(" ", "")) == (odd[0] in layers), (style, sheet)  # divided without adding anything


    # A name too long for a line is divided without a hyphen, that could be taken for a part of it: there is only room for its letters.
    pages = read_pdf(on_screen(lambda: treasure.compose(recipe.Recipe(odd), "plain", paper.SHEETS["a6"]).pdf("Prova", "2026-01-01T00:00:00Z")))
    lines = [(right - left) / len(word) for word, left, _, right, _ in pages[0].words if re.fullmatch("x{40,}", word)]
    letter = on_screen(lambda: paper.Writer(paper.SHEETS["a6"], "Rubik", 10.5, "#000000").lay("x" * 40).get_extents()[1].width / 40 / 1024)
    assert len(lines) > 3 and all(abs(width - letter) < 0.02 for width in lines), (lines, letter)


def _overlap(one, other) -> float:
    """How much of the smaller word is under the other one."""
    wide, high = min(one[3], other[3]) - max(one[1], other[1]), min(one[4], other[4]) - max(one[2], other[2])
    areas = [(word[3] - word[1]) * (word[4] - word[2]) for word in (one, other)]
    return wide * high / max(min(areas), 0.01) if min(wide, high) > 0 else 0


def without_encryption(r: Robot) -> None:
    """The crypt can be taken away, never by distraction; the way there and the way back work all the same (D64)."""
    for chosen in ([], [1], [2], [3], [1, 2], [1, 3], [2, 3], [1, 2, 3]):  # one stop for each thing to do, and no jumps
        site = ground.Site(chosen)
        assert len(site.legs) == max(len(site.order), 1) and len(site.back) == len(chosen) + 1, chosen
        for legs in (site.legs, site.back):
            assert all(before[-1] == after[0] for before, after in zip(legs, legs[1:])), chosen
        assert site.back[-1][-1] == (345, 346) and 0 < site.laid <= 1 and site.bare == (1 not in chosen), chosen
        assert on_screen(lambda: hideout.Design(hideout.Dig(site), True).default.get_sensitive()) == bool(chosen), chosen
    straight_to_the_chest(r)
    r.click("La nascondo")
    r.wait("Progetta il nascondiglio")
    assert touch(r, "cripta", "parete", "botola") == [] and "scegli almeno un passaggio" in r.texts() and not r.is_active("Si scende")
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
    assert "Senza la cripta niente protegge davvero." in r.texts()
    assert journey(r).visible == 4 and not r.exists("Scendi alla cripta")
    r.shot("si-scende")
    assert "senza porta" not in r.texts().splitlines()  # not before the chest is there
    paint_the_wall(r, bare=True)
    assert "senza porta" in r.texts().splitlines()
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


def names_already_taken(r: Robot) -> None:
    """A recipe of another day is where one saves: the program asks, and only writes over it if told to (R-PROVA-2)."""
    old = {"ricetta.md": b"vecchia", "ricetta-2.pdf": b"vecchio foglio", "backup.7z": b"il backup"}
    for name, content in old.items():
        (HOME / name).write_bytes(content)
    now = lambda: {name: (HOME / name).read_bytes() for name in old}
    value = recipe.Recipe([recipe.layer("7z-outer", b"a", "backup.7z"), recipe.layer("seed-json")])

    def as_far_as_the_question():
        on_screen(lambda: r.main._start(lambda _: flows.put_on_paper(value, str(HOME / "backup.7z"))))
        r.wait("La tua mappa del tesoro")
        r.click("Salva la mappa")
        r.wait("Dove salvo la mappa?")
        r.click("Salva")
        r.wait("Esiste già. Lo sovrascrivo?")

    as_far_as_the_question()
    assert "« ricetta.md »" in r.texts() and "salvo come ricetta-3.md" in r.texts() and now() == old
    r.shot("domanda")
    r.click("Cambia nome")
    r.wait("Dove salvo la mappa?")
    assert r.fields() == ["ricetta.md"]
    on_screen(lambda: r._page()._name.set_text("backup.7z"))  # never over what has just been saved
    r.click("Salva")
    r.wait_text("Qui c'è il file appena salvato")
    assert on_screen(lambda: r._centre(r._page()._problem)[1] < r._centre(r._page()._browser)[1])  # said where it can be seen
    on_screen(lambda: r._page()._name.set_text("ricetta.md"))
    r.click("Salva")
    r.wait("Esiste già. Lo sovrascrivo?")
    r.press("Return")  # who does not read loses nothing
    confirm_if_asked(r, "Cosa vuoi fare?")
    assert recipe.parse((HOME / "ricetta-3.md").read_bytes()).layers == value.layers and (HOME / "ricetta-3.pdf").exists() and now() == old
    as_far_as_the_question()
    r.click("Sovrascrivi")
    confirm_if_asked(r, "Cosa vuoi fare?")
    assert recipe.parse((HOME / "ricetta.md").read_bytes()).layers == value.layers and (HOME / "ricetta.pdf").read_bytes().startswith(b"%PDF")
    assert now() == {**old, "ricetta.md": (HOME / "ricetta.md").read_bytes()}
    assert not [path for path in HOME.iterdir() if path.name.startswith(".ricetta")]  # nothing is left behind


def choosing_an_image(r: Robot) -> None:
    """Folders with icons, a large preview, a photograph, a file dragged from outside (R-GUI-6, R-STEGO-7)."""
    photo = Image.open(HOME / "copertura.png").convert("RGB")
    holidays = HOME / "Album" / "Mare"
    holidays.mkdir(parents=True)
    exif = Image.Exif()
    exif[274], exif[271] = 6, "Fotocamera"  # held on its side, and who made it
    photo.save(holidays / "foto.jpg", quality=90, exif=exif)
    (holidays / "rotta.png").write_bytes((HOME / "copertura.png").read_bytes()[:3000])
    (holidays / "appunti.txt").write_bytes(b"niente")
    found = []

    def path_of(_):
        builder = chain.Builder(Entry("seed.json", seedfile.build(WORDS_12)))
        builder.add_inner(chain.Inner("zoo zone", params=FAST, kind="own"))
        yield from flows.paint_wall(builder, [], False)
        found.append(builder)

    shown = lambda: on_screen(lambda: r._page()._surface and (r._page()._surface.get_width(), r._page()._surface.get_height()))
    on_screen(lambda: r.main._start(path_of))
    r.wait("Scegli l'immagine")
    r.shot("cartella")
    x, y = on_screen(lambda: r._centre(r._find("Album")[0]))
    time.sleep(0.5)
    r.point_at(x, y)
    tool("click", 1)
    r.point_at(x + 2, y + 1)  # no hand is perfectly still
    time.sleep(0.15)
    tool("click", 1)  # who is used to two clicks opens one folder, not two
    time.sleep(0.6)
    assert "▸\nAlbum" in r.texts() and "Mare" in r.texts() and "▸\nMare" not in r.texts()
    r.click("Mare")
    assert "appunti.txt" not in r.texts() and "Cartella personale\n▸\nAlbum\n▸\nMare" in r.texts() and not r.is_active("Avanti")
    r.click("rotta.png")  # its header is fine: only using it tells
    r.click("Avanti")
    r.wait_text("Immagine danneggiata")
    assert r.title() == "Scegli l'immagine" and "foto.jpg" in r.texts()  # still in the same folder
    r.click("foto.jpg")
    time.sleep(0.8)
    assert "1600 × 1700 · va bene, ne uso una copia più piccola" in r.texts() and shown() == (602, 640)
    r.shot("foto")
    r.click("Album")  # on the way
    time.sleep(0.5)
    assert "Mare" in r.texts() and shown() is None and not r.is_active("Avanti")

    source = on_screen(lambda: _something_to_drag(HOME / "copertura.png"))
    tool("search", "--sync", "--name", "sorgente", "windowmove", 1030, 740)
    time.sleep(0.5)
    x, y = on_screen(lambda: r._centre(r._page()._frame))
    tool("mousemove", 1060, 760)
    tool("mousedown", 1)
    for step in range(1, 13):
        tool("mousemove", round(1060 + (x - 1060) * step / 12), round(760 + (y - 760) * step / 12))
        time.sleep(0.05)
    r.shot("trascino")
    tool("mouseup", 1)
    r.wait_text("1700 × 1600 · va bene")
    time.sleep(0.8)
    assert shown() == (640, 602) and r.is_active("Avanti")
    r.shot("lasciata")
    on_screen(source.destroy)
    r.click("Album")
    r.click("Mare")
    r.click("foto.jpg")
    r.click("Avanti")
    new_password(r, "Password della parete", "nascosta")
    r.wait("Cosa vuoi fare?")
    data = found[0].data
    assert opening.whole(data, lambda kind, _: {"png": "nascosta", "envelope": "zoo zone"}[kind]).seed.words == WORDS_12
    assert b"Fotocamera" not in data and Image.open(io.BytesIO(data)).size == (1205, 1280)
    assert (holidays / "foto.jpg").exists() and not list(HOME.rglob("*.cache")) and len(list(holidays.iterdir())) == 3


def too_much_for_a_wall(r: Robot) -> None:
    """A file that no image can hide: the program says so, and one goes on without the wall (R-STEGO-4)."""
    (HOME / "grande.zip").write_bytes(b"PK\x03\x04" + noise(20_000))
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("grande.zip")
    r.click("Avanti")
    plan(r, "parete")
    note_secret(r)
    r.wait("Il nascondiglio")
    r.click("Vai alla parete")
    r.wait("Qui la parete non si può fare")
    assert "al massimo 18000 byte" in r.texts() and "la cripta protegge lo stesso" in r.texts()
    r.shot("file-grande")
    r.press("Return")
    r.wait("Il nascondiglio")
    r.click("Torna al progetto")
    plan(r)
    note_secret(r)
    r.wait("Il nascondiglio")
    r.shot("senza-parete")
    assert r.exists("Esci con il file") and not r.exists("Vai alla parete")


def no_memory_for_a_wall(r: Robot) -> None:
    """The password of the wall wants a gigabyte: if there is none the session goes on, and what was being hidden is still there."""
    def ensure(needed: int) -> None:
        if needed > 500 * 2**20:
            raise I8stError("memory", needed=needed // 2**20, available=500)

    kdf._ensure_memory = ensure
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r, "parete")
    note_secret(r)
    r.wait("Il nascondiglio")
    r.click("Vai alla parete")
    r.wait("Scegli l'immagine")
    r.click("copertura.png")
    r.click("Avanti")
    new_password(r, "Password della parete", "nascosta")
    r.wait("Qui la parete non si può fare")
    assert "Memoria insufficiente: servono 1024 MiB" in r.texts()
    r.shot("memoria")
    r.press("Return")
    r.wait("Il nascondiglio")
    assert r.exists("Vai alla parete") and r.exists("Torna al progetto")


def an_image_without_colours(r: Robot) -> None:
    """Where the changes would show, the program does not hide anything, and one chooses another image (R-STEGO-1)."""
    Image.new("RGB", (1700, 1600), "orange").save(HOME / "disegno.png")
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    plan(r, "parete")
    note_secret(r)
    r.wait("Il nascondiglio")
    r.click("Vai alla parete")
    r.wait("Scegli l'immagine")
    r.click("disegno.png")
    r.shot("scelto")
    r.click("Avanti")
    r.wait_text("troppe zone uniformi")
    assert r.title() == "Scegli l'immagine"
    r.shot("disegno")
    r.click("copertura.png")
    r.click("Avanti")
    new_password(r, "Password della parete", "nascosta")
    r.wait("Il nascondiglio")
    save_files(r, "immagine.png")
    r.click("Torno un altro giorno")
    r.wait_text("Se puoi cancella l'originale")
    r.shot("fine")


def _something_to_drag(path: Path) -> Gtk.Window:
    """Another window, like the one of a file manager, in the corner of the screen."""
    label = Gtk.Label(label="file")
    drag = Gtk.DragSource(actions=Gdk.DragAction.COPY)
    drag.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_list([Gio.File.new_for_path(str(path))])))
    label.add_controller(drag)
    result = Gtk.Window(child=label, title="sorgente", decorated=False, default_width=60, default_height=40)
    result.present()
    return result


def in_english(r: Robot) -> None:
    """The flag on the first page changes every text, there and back; the choice goes on to paper (R-GUI-13)."""
    assert "Cosa vuoi fare?" in r.texts() and "Tema" in r.texts()
    r.shot("bandiere")
    r.click("English")
    r.wait("What would you like to do?")
    assert "Theme" in r.texts() and not re.search("Cosa|Tema|Ambiente|Esci", r.texts())
    r.shot("inglese")
    r.click("Generate a new seed")
    time.sleep(0.2)
    if r.exists("Continue anyway"):
        r.click("Continue anyway")
    r.wait_text("never weaker")
    r.shot("scopo")
    r.click("Skip")
    r.wait("The map of the keys")
    r.wait_text("The computer has drawn")
    if r.exists("Go to the chip"):
        r.click("Go to the chip")
    r.wait_text("Go to the keyboard")
    r.click("Straight to the chest")
    r.wait("The crossroads")
    r.shot("bivio")
    r.click("I hide it")
    r.wait("Plan the hideout")
    assert touch(r, "parete", "botola") == [ground.CRYPT]
    r.click("Down we go")
    r.wait("The hideout")
    r.click("Go down to the crypt")
    r.wait("What closes the crypt?")
    r.click("8 words")
    r.wait("The password of the crypt")
    r.click("Uncover")
    password = " ".join(r.words())
    r.click("Close the crypt")
    r.wait("The hideout")
    r.click("Get out with the file")
    r.wait("Where do I save the file?")
    r.click("Save")
    while r.title() != "The hideout":
        if r.title() == "Are you sure?":
            r.click("Save here anyway")
        time.sleep(0.1)
    r.click("Draw the map")
    r.wait("What may the map say?")
    r.click("Next")
    r.wait("Your treasure map")
    r.shot("mappa")
    r.click("Save the map")
    r.wait("Where do I save the map?")
    assert r.fields() == ["recipe.md"]
    r.click("Save")
    while r.title() != "The treasure is hidden":
        if r.title() == "Are you sure?":
            r.click("Save here anyway")
        time.sleep(0.1)
    assert "The treasure map" in " ".join(page.text for page in read_pdf((HOME / "recipe.pdf").read_bytes()))
    known = recipe.parse((HOME / "recipe.md").read_bytes())
    assert b"# Backup recipe" in (HOME / "recipe.md").read_bytes()
    assert opening.whole((HOME / "backup.i8st").read_bytes(), lambda *_: password, known).seed
    r.click("I go back another day")
    r.wait("Done")
    r.click("Another operation")
    r.wait("What would you like to do?")
    r.click("Italiano")
    r.wait("Cosa vuoi fare?")
    assert "Tema" in r.texts()


def second_thoughts(r: Robot) -> None:
    """From the plan, and from half way, one can go back to the crossroads: nothing has been written (R-GUI-11)."""
    straight_to_the_chest(r)
    r.click("12 parole")
    r.click("La nascondo")
    r.wait("Progetta il nascondiglio")
    r.click_at(*r.on_board(520, 276))  # the room itself, on the map
    time.sleep(0.5)
    assert on_screen(lambda: journey_rooms(r)) == [ground.CRYPT, ground.HATCH]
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
    r.click("Mostra parole")
    assert len(r.words()) == 12
    r.click("Ho finito")
    r.wait("Fatto")
    assert "sono solo sul tuo foglio" in r.texts() and list(HOME.rglob("backup*")) == []


def no_image_at_hand(r: Robot) -> None:
    """All the doors are chosen from the start: who finds out too late that an image is needed can still go back (R-GUI-12)."""
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    r.wait("Progetta il nascondiglio")
    assert "Tre password" in r.texts() and not r.exists("Torna al bivio")
    r.shot("tre-porte")
    r.click("Si scende")
    r.wait("Il nascondiglio")
    first = note_secret(r)
    r.wait("Il nascondiglio")
    r.click("Vai alla parete")
    r.wait("Scegli l'immagine")
    r.shot("senza-immagine")
    r.click("Indietro")
    r.wait("Il nascondiglio")
    assert journey(r).closed == {ground.CRYPT} and r.exists("Vai alla parete")
    r.shot("di-nuovo-la-mappa")
    r.click("Vai alla parete")  # one can change one's mind once more
    r.wait("Scegli l'immagine")
    r.click("Indietro")
    r.wait("Il nascondiglio")
    r.click("Torna al progetto")
    plan(r)
    assert note_secret(r) == first  # it may already be on paper
    r.wait("Il nascondiglio")
    save_files(r, "backup.i8st")
    assert wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), first).name == "appunti.zip"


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
    for wrong in ("Proteggi una seed", "Recupera"):  # a choice made by mistake costs nothing
        begin(r, wrong)
        r.wait("Cosa vuoi proteggere?" if "seed" in wrong else "Scegli il backup")
        r.click("Torna all'inizio")
        r.wait("Cosa vuoi fare?")
        assert "Errore" not in r.texts()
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
    r.click("Salva")  # the original is in this folder
    r.wait("Esiste già. Lo sovrascrivo?")
    r.click("Cambia nome")
    r.wait("Dove salvo il file recuperato?")
    r.click("chiavetta2")
    r.click("Salva")
    confirm_if_asked(r, "Fatto")
    assert (HOME / "chiavetta2/appunti.zip").read_bytes() == (HOME / "appunti.zip").read_bytes()


def write_backup(*containers: chain.Container, hiding: bool = True) -> None:
    """A backup made with the library, and its recipe."""
    built = chain.Builder(Entry("seed.json", seedfile.build(WORDS_12)))
    built.add_inner(chain.Inner("zoo zone", params=FAST, kind="own"))
    if hiding:
        built.add_hiding(stego.prepare((HOME / "copertura.png").read_bytes(), len(built.data)), "nascosta")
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
    choose_backup(r, with_map=True)  # the last door stays closed: there is no treasure to walk to
    open_door(r, "Vai alla botola", "La botola", "debole")
    open_door(r, "Vai alla parete", "La parete", "nascosta")
    r.wait("Il ritorno")
    r.click("Vai alla cripta")
    r.wait("La cripta")
    r.click("Fermati qui")
    r.wait("Dove salvo il file recuperato?")
    assert r.fields() == ["recuperato"]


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
            r.click("Mostra parole")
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
    assert r.words() == ["abandon"] * 12 and not r.exists("Mostra QR") and not r.exists("Controlla")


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
    bits = settled(r, "stima:")
    r.click("Interrompi")
    assert "Interrompere?" in r.texts() and "Nessun file è stato scritto" in r.texts()
    r.type("ancora")  # not a game while the question is open
    r.shot("domanda")
    r.click("Resta qui")
    assert number(r, "stima:") == bits and r.exists("Avanti")
    r.type("altri tasti")
    settled(r, "stima:", more_than=bits)
    r.click_close()
    r.wait_text("Interrompere?")
    r.click("Resta qui")
    r.click("Avanti")
    r.wait("La mappa delle chiavi")
    sea.SeaMap.SECONDS = games.COMPUTER_SECONDS = 15  # time for the robot, even on a busy machine
    r.click("Vai ai dadi")
    r.click("Interrompi")  # the boat stops too
    time.sleep(16)
    assert r.title() == "La mappa delle chiavi"
    r.click("Resta qui")
    sea.SeaMap.SECONDS = 0.25
    r.click("Vai ai dadi")
    r.wait("Lancia i dadi")
    r.click("Fallo tu")
    r.click("Interrompi")  # and the computer stops playing
    time.sleep(16)
    assert r.title() == "Lancia i dadi"
    session = on_screen(lambda: next(value for value in _locals(r) if isinstance(value, Generation)))
    r.click("Esci e cancella")
    wait_until_closed()
    assert session._pool.closed and not session._pool._key and not session._pool._line and [p for p in HOME.rglob("backup*")] == []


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
    """Each way of looking has its own countdown, shown in numbers; more time only if one asks (R-EST-1)."""
    assert (words.SHOW_SECONDS, words.QR_SECONDS, words.MORE_SECONDS) == (60, 10, 120)
    words.SHOW_SECONDS, words.QR_SECONDS, words.MORE_SECONDS = 3, 4, 9
    straight_to_the_chest(r)
    r.click("Finisco qui")
    r.wait("Le tue parole")
    left = lambda: on_screen(lambda: r._page()._left)
    r.click("Mostra parole")
    first = left()
    assert len(r.words()) == 24 and "Si copre da solo" in r.texts() and first in (2, 3)
    r.wait_text(f"\n{first - 1}")  # the numbers go by
    time.sleep(3)
    assert r.words() == [] and "Coperto." in r.texts() and r.exists("Mostra parole") and not r.exists("Più tempo")
    r.click("Mostra QR")
    r.click("Con le parole")
    assert "Non fotografare" in r.texts() and left() in (3, 4)
    r.click("Più tempo")
    assert left() in (8, 9)
    r.shot("piu-tempo")
    time.sleep(5)
    assert "Non fotografare" in r.texts()  # without asking it would be covered by now
    r.click("Copri")
    assert "Non fotografare" not in r.texts() and "Coperto." in r.texts()
    r.click("Mostra parole")
    assert left() in (2, 3)  # what was asked for the code is over


def on_the_screen(r: Robot) -> str:
    """What a real reader of QR codes finds on the screen."""
    seen = HOME / "schermo.png"
    subprocess.run(["import", "-window", "root", seen], check=True)
    return subprocess.run(["zbarimg", "--quiet", "--raw", seen], check=True, capture_output=True, text=True).stdout.strip()


def two_codes(r: Robot) -> None:
    """One holds the numbers of the words, the other the words: both say the same seed to a real reader (R-EST-1)."""
    straight_to_the_chest(r)
    r.click("Finisco qui")
    r.wait("Le tue parole")
    r.click("Mostra parole")
    seed = r.words()
    r.click("Mostra QR")
    r.click("Con i numeri")
    r.shot("numeri")
    assert "su quattro cifre" in r.texts() and r.words() == []
    digits = on_the_screen(r)
    assert re.fullmatch(r"\d{96}", digits) and [extract.wordlist()[int(digits[place : place + 4])] for place in range(0, 96, 4)] == seed
    r.click("Copri")
    assert "Non fotografare" not in r.texts() and r.exists("Mostra QR")
    r.click("Mostra QR")
    r.click("Con le parole")
    r.shot("parole")
    assert "separate da spazi" in r.texts() and r.words() == []
    assert on_the_screen(r) == " ".join(seed)
    r.click("Mostra parole")
    assert r.words() == seed


def paste() -> str:
    """What another program gets."""
    return subprocess.run([sys.executable, "-W", "ignore", Path(__file__).with_name("paste.py")], check=True, capture_output=True, text=True, timeout=30).stdout


def words_in_the_clipboard(r: Robot) -> None:
    """Copied without being shown, given to whoever pastes, and gone by themselves (R-EST-6)."""
    assert (clipboard.SECONDS, clipboard.HURRY) == (60, 0.5)
    straight_to_the_chest(r)
    r.click("Finisco qui")
    r.wait("Le tue parole")
    seed = on_screen(lambda: " ".join(r._page()._words))
    assert not r.is_active("Ho finito") and paste() == ""

    clipboard.HURRY = 6  # time for the robot to be the program that reads at once, as GNOME does
    r.click("Copia")
    assert paste() == ""
    assert r.words() == [] and "negli appunti, per 60 secondi" in r.texts() and r.is_active("Ho finito") and r.exists("Controlla")
    r.shot("copiate")
    time.sleep(6)
    assert paste() == seed == paste()
    clipboard.HURRY = 0.5
    r.click("Togli")
    assert paste() == "" and "non sono più negli appunti" in r.texts() and r.exists("Copia")

    clipboard.SECONDS = 8
    r.click("Copia")
    time.sleep(1)
    assert paste() == seed
    r.click("Mostra parole")  # the time of the copy is not the one of the words
    r.wait_text("non sono più negli appunti")
    assert paste() == "" and " ".join(r.words()) == seed
    r.click("Copri")

    clipboard.SECONDS = 60
    r.click("Copia")
    r.click("Controlla")
    r.click("Tre parole a caso")
    r.wait("Controllo della trascrizione")
    assert paste() == seed  # it is needed in another window: another page does not take it away
    r.click("Torna alle parole")
    r.wait("Le tue parole")
    assert r.exists("Togli")
    r.click("Ho finito")
    r.wait("Fatto")
    assert paste() == seed
    on_screen(lambda: r.main._close_requested(None))  # the X of the window
    assert paste() == "" and not clipboard.lent()


def folders_in_order(r: Robot) -> None:
    """By name, by date, by kind or by size, in both directions; folders first, and what was chosen stays chosen (R-GUI-6)."""
    place = HOME / "Varie"
    for name, days in (("cartella10", 3), ("Cartella2", 1), ("album", 2)):
        (place / name).mkdir(parents=True)
        os.utime(place / name, (0, 1_800_000_000 - days * 86400))
    for name, size, days in (("foto10.png", 30, 5), ("Foto2.png", 2000, 1), ("èlite.txt", 500, 9), ("diario.txt", 7, 2), ("zeta", 100, 4)):
        (place / name).write_bytes(b"x" * size)
        os.utime(place / name, (0, 1_800_000_000 - days * 86400))
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("Varie")
    names = lambda: on_screen(lambda: [item.name for item in r._page()._browser._items])
    files = ["diario.txt", "èlite.txt", "Foto2.png", "foto10.png", "zeta"]
    folders = ["album", "Cartella2", "cartella10"]
    assert names() == folders + files
    r.click("diario.txt")
    r.wait_text("Scelto: diario.txt")
    shown = "Nome, A–Z"
    for order, expected in (("Nome, Z–A", folders[::-1] + files[::-1]),
                            ("Prima i più recenti", ["Cartella2", "album", "cartella10", "Foto2.png", "diario.txt", "zeta", "foto10.png", "èlite.txt"]),
                            ("Prima i più vecchi", ["cartella10", "album", "Cartella2", "èlite.txt", "foto10.png", "zeta", "diario.txt", "Foto2.png"]),
                            ("Tipo, A–Z", [*folders, "zeta", "Foto2.png", "foto10.png", "diario.txt", "èlite.txt"]),
                            ("Tipo, Z–A", [*folders, "diario.txt", "èlite.txt", "Foto2.png", "foto10.png", "zeta"]),
                            ("Prima i più grandi", [*folders, "Foto2.png", "èlite.txt", "zeta", "foto10.png", "diario.txt"]),
                            ("Prima i più piccoli", [*folders, "diario.txt", "foto10.png", "zeta", "èlite.txt", "Foto2.png"])):
        r.click(shown)
        r.shot("menu")
        r.click(order)
        shown = order
        assert names() == expected, (order, names())
        assert "Scelto: diario.txt" in r.texts() and r.is_active("Avanti")
    r.shot("ordinata")
    r.click("Cartella personale")
    assert r.exists("Prima i più piccoli")  # the same in every folder
    assert on_screen(lambda: gallery.Item("/x", "a.png", False, 1536, 0).description).startswith("a.png · 1.5 KiB · 19")


def a_mouse_that_does_not_move(r: Robot) -> None:
    """A button that appears under the mouse works at the first click: who follows the boat never has to move the hand (R-GUI-9)."""
    pretend_a_chip()
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")
    r.click("Salta")
    r.wait_text("Il computer ha pescato")
    r.click("Vai al chip")  # from here on the mouse stays where it is
    r.wait_text("Vai alla tastiera")
    time.sleep(1)
    tool("click", 1)
    r.wait("Batti i tasti a caso", 8)
    r.type("qualche tasto a caso")
    on_screen(lambda: r._page().done())
    r.wait("La mappa delle chiavi")
    r.wait_text("Vai ai dadi")
    time.sleep(1)
    tool("click", 1)
    r.wait("Lancia i dadi", 8)


def minimised_and_back(r: Robot) -> None:
    """Taken off the screen and put back, at any moment: GTK has nothing to complain about, and the first click still works.

    The complaints are read by whoever runs this, in test_gui.py.
    """
    r.wait("Cosa vuoi fare?")
    for number in range(8):
        r.point_at(*r._settled("Recupera"))  # something lights up: a drawing, and another look under the mouse
        time.sleep(0.05 * number)
        if number % 2:  # and here nothing changes: only the mouse moves
            for step in range(10):
                r.point_at(400 + step, 90)
        ours = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "Ital8SeedTools"], capture_output=True, text=True).stdout.split()[-1]
        tool("windowunmap", "--sync", ours)
        time.sleep(0.1)
        tool("windowmap", "--sync", ours)
        time.sleep(0.2)
        r.point_at(5, 5)
        time.sleep(0.2)
    begin(r, "Genera una nuova seed")
    r.wait_text("mai più debole")


def slow_computer(r: Robot) -> None:
    """Every drawing takes longer than the time between two of them, as on an old computer without a graphics card: results arrive all the same."""
    for kind in (page.BusyPage, sea.SeaMap, hideout.GroundMap):
        name = "_draw" if kind is page.BusyPage else "draw"
        real = getattr(kind, name)
        setattr(kind, name, lambda self, *arguments, real=real: (time.sleep(0.05), real(self, *arguments))[1])
    working, protection.STRENGTHS[0] = kdf.derive, ("argon2id", QUICK)
    kdf.derive = lambda *arguments: (time.sleep(1), working(*arguments))[1]  # long enough for the page that says « wait »
    straight_to_the_chest(r)
    r.click("La nascondo")
    plan(r)
    note_secret(r)
    r.wait("Il nascondiglio", 40)
    assert journey(r).closed == {ground.CRYPT}


def environment_changes(r: Robot) -> None:
    """One question, at the first action; the line at the bottom follows the cable (R-AMB-2)."""
    good = [envcheck.Check(name, True) for name in ("network", "swap", "disks", "chip")]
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


def a_question_nobody_saw(r: Robot) -> None:
    """Whoever goes on clicking the page is told where the answer is wanted, and nothing else happens (R-GUI-14)."""
    red = lambda: on_screen(lambda: "alarm" in r.main._question._card.get_css_classes())
    focus = lambda: on_screen(lambda: next((place for place, widget in (("question", r.main._question), ("page", r.main._below)) if (f := r.main.get_focus()) and f.is_ancestor(widget)), "title"))
    # At their left end: the question covers the middle of some.
    places = {name: on_screen(lambda name=name: r._centre(r._find(name)[0], x=20)) for name in ("Genera", "Proteggi", "Recupera", "Stampa", "Deutsch", "Esci")}
    good = [envcheck.Check(name, True) for name in ("network", "swap", "disks", "chip")]
    window.envcheck.run = lambda: [envcheck.Check("network", False, "eth9"), *good[1:]]
    r.wait_text("Ambiente non adatto a una seed vera: rete attiva")
    r.click("Genera")
    r.wait_text("Questo computer non è adatto a una seed vera.")
    assert not red() and focus() == "question" and "\nrete attiva\n" in r.texts()
    r.shot("domanda")
    for name, place in places.items():
        r.click_at(*place)
        assert red() and r.title() == "Cosa vuoi fare?" and r.exists("Continua lo stesso"), name
        if name == "Proteggi":
            r.shot("clic-altrove")
        time.sleep(1.3)
        assert not red(), name
    r.click_at(*on_screen(lambda: r._centre(next(w for w in descendants(r.main._question) if isinstance(w, Gtk.Label)))))
    assert not red()  # that is on the question itself
    visited = set()
    for _ in range(12):
        r.press("Tab")
        visited.add(focus())
    assert "question" in visited and "page" not in visited, visited  # nor can the keyboard reach what is asleep
    window.envcheck.run = lambda: good
    r.wait_text("\nAmbiente: tutti i controlli superati.\n")  # the reason follows the cable, while the question waits
    r.click("Torna indietro")
    r.wait_gone("Questo computer")
    r.click("Proteggi")
    r.wait("Cosa vuoi proteggere?")
    r.click("Una seed")
    r.wait("Scrivi le parole della seed")
    r.click("Interrompi")
    r.wait_text("Interrompere?")
    r.click_close()  # already asked
    assert red() and r.exists("Resta qui")
    r.shot("gia-chiesto")
    r.click("Resta qui")
    assert on_screen(lambda: not r.main._question and r.main._below.get_can_focus())
    r.type("aban")  # the keyboard is back where it was needed
    r.wait_text("abandon")
    # The longest one, in the smallest window, in every language and theme: all of it can be seen.
    window.envcheck.run = lambda: [envcheck.Check(name, False) for name in ("network", "swap", "disks", sources.DENIED)]
    problems = []
    for language in messages.LANGUAGES:
        on_screen(lambda language=language: (messages.speak(language), r.main._build(), r.main.set_default_size(820, 600), r.main._update_environment()))
        for theme in themes.THEMES if language == "it" else ["scacchi-chiaro"]:
            def ask(theme=theme):
                r.main._dress(theme)
                r.main._environment_accepted = False
                r.main._show(home.HomePage())
                r.main._check_environment(lambda: None, r.main._fill_bar)
            on_screen(ask)
            time.sleep(0.4)
            size, (ok, card) = on_screen(lambda: ((r.main.get_width(), r.main.get_height()), r.main._question._card.compute_bounds(r.main)))
            inside = card.get_x() >= 0 and card.get_y() >= 40 and card.get_x() + card.get_width() <= size[0] and card.get_y() + card.get_height() <= size[1]
            if size[0] > 820 or size[1] > 600 or not inside:
                problems.append((language, theme, size, [round(value) for value in (card.get_x(), card.get_y(), card.get_width(), card.get_height())]))
            r.click_at(8, 300)
            r.shot(f"{language}-{theme}")
            on_screen(lambda: r.main._question._buttons[0].emit("clicked"))
    assert not problems, problems


def chip_without_permission(r: Robot) -> None:
    """The chip is there, but closed to this user: the program says so, and how to open it (R-AMB-2)."""
    sources.detect, sources.chip = lambda *_: sources.KERNEL, lambda *_: sources.DENIED
    window.envcheck.run = lambda: [envcheck.Check(sources.DENIED, False)]
    r.wait_text("Ambiente non adatto a una seed vera: chip presente, ma senza permesso")
    r.click("Genera una nuova seed")
    r.wait_text("sudo setfacl -m u:$USER:rw /dev/tpmrm0")
    r.shot("permesso")
    r.click("Continua lo stesso")
    r.wait_text("mai più debole")
    r.click("Salta")
    r.wait_text("il tuo utente non ha il permesso di leggerlo")
    r.shot("mare")
    assert journey(r).played[sea.CHIP] == "skipped"


def chip_that_fails(r: Robot) -> None:
    """The chip is there, but does not answer when its turn comes: the program says who took its place (R-G-3)."""
    def broken() -> bytes:
        raise OSError

    pretend_a_chip()
    begin(r, "Genera una nuova seed")
    r.click("Salta")
    r.wait_text("quando pesca lo decidi tu")
    sources._READERS[sources.TPM] = broken
    r.click("Vai al chip")
    r.wait_text("Il chip non ha risposto")
    assert journey(r).played[sea.CHIP] == "skipped" and "qui non si può leggere" in r.texts()
    r.shot("mare")
    r.click("Vai subito al forziere")
    r.wait("Il bivio")
    assert "due generatori" not in r.texts()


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
                 (theme.ink, theme.accent[0]), ("#ffffff", theme.stop[0]), (emphasis, theme.board), (theme.text, themes.alarm(theme)[1]),
                 *((theme.accent[0] if theme.dark else theme.stop[1], background) for background in (theme.board, themes.alarm(theme)[1])),
                 *((colour, background) for colour in (theme.text, theme.muted, theme.good) for background in (theme.board, theme.hollow))]
        weak = [(colour, background, round(_contrast(colour, background), 1)) for colour, background in pairs if _contrast(colour, background) < 4.5]
        assert not weak, f"{name}: {weak}"


def every_page_in_every_theme(r: Robot) -> None:
    """Each page drawn in each theme and in two sizes, with every button inside the window."""
    _look_at_every_page(r, ("it", (1010, 700), themes.THEMES), ("it", (820, 600), themes.THEMES))


def every_page_in_every_language(r: Robot) -> None:
    """Each page in the smallest window, in the theme with the widest titles: what fits in one language can be too long in another."""
    _look_at_every_page(r, *((language, (820, 600), ["scacchi-chiaro"]) for language in messages.LANGUAGES[1:]))


def _look_at_every_page(r: Robot, *rounds) -> None:
    session = Generation()
    session.add_chip()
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

    def copied(result):
        """As it is while the words are in the clipboard, without really putting them there."""
        clipboard._loan = clipboard.Loan("")
        result._arrange()
        clipboard._loan = None
        return result

    def uncovered(result, code=""):
        result.uncover(code)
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

    ours = lambda **options: words.SeedPage(text("gui.words.title"), seed, words.Note(text("gui.words.mine-note"), text("gui.words.mine-detail")), can_go_back=True, **options)

    def found_again(problem=None):
        note = words.Note(text("gui.words.found-note"), text("gui.words.found-dark"), "good")
        if problem:
            note = words.Note(text("gui.words.damaged-note", problem=text(problem)), text("gui.words.damaged-detail"), "stop")
        return words.SeedPage(text("gui.words.found"), seed, note, damaged=bool(problem))

    def asking(place, buttons, *paragraphs, **values):
        return page.ConfirmPage(text(place), [text(key, **values) for key in paragraphs], *(text(key) for key in buttons))

    pages = {
        "inizio": home.HomePage,
        "scopo": lambda: explanation(0),
        "due-mappe": lambda: explanation(1),
        "lucchetti": lambda: explanation(2),
        "mare-prima-del-chip": with_journey(lambda: at_sea(1), lambda trip: sea.SeaMap(trip, sea.CHIP)),
        "mare": with_journey(lambda: at_sea(4), lambda trip: sea.SeaMap(trip, sea.CHEST)),
        "mare-senza-chip": with_journey(lambda: at_sea(3, chip=False, player="computer"), lambda trip: sea.SeaMap(trip, sea.DICE)),
        "tasti": with_journey(keys, typed),
        "dadi": with_journey(rolls, dice.DicePage),
        "dadi-virtuali": with_journey(rolls, virtual_dice),
        "dadi-password": lambda: dice.DicePage(games.Match(), enough=35),
        "bivio": with_journey(lambda: at_sea(5, current=5), lambda trip: crossroads.Crossroads(session, trip, 24)),
        "parole-coperte": lambda: ours(seen=True),
        "parole": lambda: uncovered(ours()),
        "parole-ritrovate": lambda: uncovered(found_again()),
        "parole-dubbie": lambda: uncovered(found_again("error.checksum")),
        "seedqr": lambda: uncovered(ours(), "numbers"),
        "parole-copiate": lambda: copied(ours(seen=True)),
        "qr-parole": lambda: uncovered(ours(seen=True), "words"),
        "password": lambda: uncovered(words.SecretPage("words", " ".join(seed[:8]))),
        "codice": lambda: uncovered(words.SecretPage("code", "mwmwmwmwmwmwmwmwmw")),
        "controllo-3": lambda: words.CheckPage(["zoo"] * 24, 3),
        "controllo-24": lambda: words.CheckPage(["zoo"] * 24, 24),
        "ridigita": words.RetypePage,
        "scrivi": words.EnterWordsPage,
        "lunghezza": lambda: flows.length_page(session),
        "progetto": with_journey(lambda: digging(0, ground.CRYPT, ground.HATCH), lambda dig: hideout.Design(dig, True)),
        "progetto-senza-cripta": with_journey(lambda: digging(0, ground.WALL, ground.HATCH), lambda dig: hideout.Design(dig, True)),
        "salvati": lambda: protection.BuriedPage([("File", "/run/media/persona/CHIAVETTA CON NOME LUNGO/cartella/backup-2.7z"), ("Mappa", "/run/media/persona/ALTRA/ricetta-2.md"), ("Da stampare", "/run/media/persona/ALTRA/ricetta-2.pdf")]),
        "progetto-senza-botola": lambda: hideout.Design(hideout.Dig(ground.Site([ground.CRYPT, ground.WALL])), True),
        "progetto-vuoto": with_journey(lambda: digging(0), lambda dig: hideout.Design(dig, True)),
        "senza-cripta": flows.without_crypt,
        "scavo": with_journey(lambda: digging(2, *reversed(whole)), lambda dig: hideout.GroundMap(dig, ground.HATCH, False)),
        "scavo-senza-cripta": with_journey(lambda: digging(1, ground.WALL, ground.HATCH), lambda dig: hideout.GroundMap(dig, ground.HATCH, False)),
        "solo-cripta": with_journey(lambda: digging(1, ground.CRYPT), lambda dig: hideout.GroundMap(dig, ground.FILE, True)),
        "con-cosa": lambda: protection.KindPage(True, text("error.memory", needed=2048, available=1000)),
        "password-mia": protection.OwnPasswordPage,
        "contenitore": lambda: protection.ContainerPage("contenuto.i8st"),
        "ricetta": lambda: protection.RecipePage(True),
        "mappa": lambda: printing.PaperPage(drawn),
        "mappa-lettera": lambda: printing.PaperPage(drawn, style="letter", sheet="a6"),
        "mappa-foglio": lambda: printing.PaperPage(drawn, alone=True, style="plain", sheet="letter", said="Salvato: /run/media/persona/CHIAVETTA/ricetta-foglio-letter.pdf"),
        "ritorno": with_journey(lambda: coming_back(2, True, whole), lambda back: hideout.ReturnMap(back, 3)),
        "ritorno-senza-cripta": with_journey(lambda: coming_back(2, True, whole[:2]), lambda back: hideout.ReturnMap(back, 3)),
        "al-buio": with_journey(lambda: coming_back(2, False, whole), lambda back: hideout.ReturnMap(back, 3)),
        "porta": lambda: protection.DoorPage(ground.CRYPT, "envelope", text("error.password-or-corrupt"), protection.NEW, "words"),
        "apri": lambda: files.OpenPage(text("gui.recover.recipe-title"), text("gui.recover.recipe-intro"), skip=text("gui.recover.no-recipe")),
        "immagine": lambda: files.LookPage(text("gui.cover.title"), text("gui.cover.intro", pixels=f"480{text('gui.thousands')}000"), str, back=text("gui.intro.back")),
        "esiste": lambda: files.TakenPage(["/run/media/persona/CHIAVETTA/ricetta.md", "/run/media/persona/CHIAVETTA/ricetta.pdf"], "ricetta-2.md"),
        "salva": lambda: files.SavePage(text("gui.save.recipe-title"), text("gui.save.recipe-intro"), "backup.7z"),
        "conferma": lambda: asking("gui.save.warning", ("gui.save.anyway", "gui.save.change"), "gui.save.volatile", "gui.save.same-device"),
        "stessa-password": lambda: asking("gui.same-password.title", ("gui.same-password.change", "gui.same-password.keep"), "gui.same-password.envelope", "gui.same-password.how"),
        "nasconde": lambda: asking("gui.open.image-title", ("gui.open.image-yes", "gui.open.image-no"), "gui.open.image-text"),
        "cosa-proteggere": lambda: page.ChoicePage(text("gui.content.title"), "", [(key, text(f"gui.content.{key}"), text(f"gui.content.{key}-text")) for key in ("words", "file")]),
        "attesa": lambda: page.BusyPage(text("gui.encrypting")),
        "fine": lambda: protection.FinishPage([("File", "/run/media/persona/CHIAVETTA/" + "a" * 40)], [text("gui.finish.not-tried"), text("gui.finish.bare"), text("gui.finish.image-alone")]),
    }

    turned: set[str] = set()  # texts whose coordinates lean with the signs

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
            view = widget.get_ancestor(Gtk.ScrolledWindow) if isinstance(widget, Gtk.Label) and widget.get_mapped() else None
            if view and not widget.get_ancestor(Gtk.GridView) and (end := r._centre(widget, widget.get_width(), 0)[0]) > (edge := r._centre(view, view.get_width(), 0)[0]) + 1:
                found.append(f"« {widget.get_label()} » is cut: it ends at {end}, and its frame at {edge}")
        if isinstance(r._page(), home.HomePage):
            view = next(w for w in descendants(r._page()) if isinstance(w, Gtk.ScrolledWindow)).get_vadjustment()
            found += ["not everything is in sight"] * (view.get_upper() > view.get_page_size() + 1)
        if hasattr(r._page(), "area"):
            found += [f"text « {value} » {left:.0f}-{right:.0f}" for value, left, right in edges if len(value) > 2 and value not in turned and not 36 <= left <= right <= 924]
            found += [f"a line starts with « {value} »" for value, _, _ in edges if len(value) > 1 and value[0] in ":;!?»"]
            found += [f"« {value} » is written too small" for value in {*cramped}]
            read = [place for place in places if len(place[0]) > 3 and place[0] not in turned]
            found += [f"« {one[0]} » under « {other[0]} »" for index, one in enumerate(read) for other in read[index + 1:] if _overlap(one, other) > 0.02]
        return found

    problems = []  # all of them, and not only the first: a language that has just been written can have many
    for language, size, looks in rounds:
        on_screen(lambda: (messages.speak(language), r.main._build()))
        turned |= {text(f"gui.crossroads.{key}") for key in ("stay-sign", "stay-note", "hide-sign", "hide-note")}
        on_screen(lambda: r.main.set_default_size(*size))
        for theme in looks:
            on_screen(lambda: r.main._dress(theme))
            for name, make in pages.items():
                cramped.clear()
                on_screen(lambda: r.main._show(make()))
                time.sleep(0.25)
                real = on_screen(lambda: (r.main.get_width(), r.main.get_height()))
                grown = [f"the window grew to {real}"] if real[0] > size[0] or real[1] > size[1] else []
                if found := grown + on_screen(outside):
                    problems.append(f"{language}, {size}, {theme}, {name}: {found}")
                    on_screen(lambda: r.main.set_default_size(*size))  # or the next pages would be in a larger one
                if theme == "scacchi-chiaro" or name in ("scopo", "mare", "bivio", "progetto", "ritorno", "al-buio", "parole", "mappa"):
                    r.shot(f"{language}-{size[0]}-{theme}-{name}")
    on_screen(session.wipe)
    if r._shots:
        (r._shots / "problems.txt").write_text("\n".join(problems))
    assert not problems, "\n".join(problems)


def _scrolls(widget) -> bool:
    return widget.get_ancestor(Gtk.ScrolledWindow) is not None


def theme_menu(r: Robot) -> None:
    """The theme chosen in the settings, then another one from the menu."""
    dark = lambda: on_screen(lambda: Gtk.Settings.get_default().get_property("gtk-interface-color-scheme") == Gtk.InterfaceColorScheme.DARK)
    assert on_screen(lambda: r.main.theme.name) == "Scacchi" and dark()
    r.shot("scacchi")
    r.click("Tema")
    r.shot("menu")
    shown = [line for line in r.texts().splitlines() if line.startswith(("Scacchi", "Tavolo"))]
    assert shown == ["Scacchi chiaro", "Tavolo chiaro", "Scacchi", "Tavolo"]
    r.click("Tavolo chiaro")
    assert on_screen(lambda: r.main.theme.name) == "Tavolo chiaro" and not dark()  # the dialog of the printers follows it
    r.shot("tavolo-chiaro")


# --- i8st-gen -------------------------------------------------------------------

def generation_command(r: Robot) -> None:
    """The first journey alone, as `i8st-gen --parole 12` runs it."""
    if r.exists("Continua lo stesso"):
        r.click("Continua lo stesso")
    r.click("Salta")
    first_draws(r)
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
    first_draws(r)
    r.click("Vai subito al forziere")
    r.wait("Quante parole?")
    r.shot("lunghezza")
    r.click("24 parole")
    wait_until_closed()


COMMANDS = {generation_command: ["--parole", "12"], generation_command_asks: []}
SCENARIOS = [by_hand, skipped, passing_by, played_by_the_computer, warnings_on_passwords, same_password, image_alone, the_map_is_saved, whole_letters, printed_page, without_encryption, on_paper, names_already_taken, choosing_an_image, in_english, second_thoughts, no_image_at_hand, wrong_paper, protect_words, protect_and_recover_file,
             recover_seed, unusual_chain, damaged_seed, too_little_memory, leaving, leaving_while_working, secrets_cannot_be_copied,
             words_cover_by_themselves, two_codes, words_in_the_clipboard, folders_in_order, a_mouse_that_does_not_move, minimised_and_back, slow_computer, too_much_for_a_wall, no_memory_for_a_wall, an_image_without_colours, environment_changes, a_question_nobody_saw, chip_without_permission, chip_that_fails, readable_colours, every_page_in_every_theme, every_page_in_every_language, letters_of_every_language, sheets_in_every_language, there_and_back_in_every_language, theme_menu, really_printed, *COMMANDS]


def prepare(in_a_hurry: bool) -> None:
    for folder in ("chiavetta1", "chiavetta2"):
        (HOME / folder).mkdir()
    (HOME / "copertura.png").write_bytes(photograph())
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
