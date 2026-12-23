"""Paths of the interface, followed by the robot. Each one runs in its own process:

    python gui_scenarios.py NAME [FOLDER FOR SCREENSHOTS]
"""

import json
import os
import re
import sys
import time
from pathlib import Path

from robot import Robot, descendants, edges, on_screen, perform
from samples import FAST, WORDS_12, noise, picture

from ital8_seed_tools import archive, chain, envcheck, envelope, kdf, recipe, seedfile, wrap
from ital8_seed_tools.archive import Entry
from ital8_seed_tools.cli import gen
from ital8_seed_tools.errors import I8stError
from ital8_seed_tools.generation import Generation, new_grid
from ital8_seed_tools.gui import app, dice, files, flows, games, home, page, protection, themes, window, words

from gi.repository import Gtk

HOME = Path(os.environ["HOME"])
QUICK = {"memory_kib": 8192, "lanes": 1}
protection.STRENGTHS.insert(0, ("argon2id", QUICK))  # the real cost is measured elsewhere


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


def play_keys(r: Robot) -> None:
    r.wait("Batti i tasti a caso")
    r.type("gattoverde slfjwoeiqpz")
    before = number(r, "stima:")
    assert 30 < before <= 50
    r.press("Return", "Tab", "BackSpace", "space")  # keys like the others: none of them leaves the page
    assert r.title() == "Batti i tasti a caso" and number(r, "stima:") > before
    r.shot("tasti")
    r.click("Avanti")


def play_grid(r: Robot) -> None:
    r.wait("Tocca le caselle")
    r.cell(0)
    lines = r.texts().splitlines()
    assert lines[lines.index("movimenti") - 1] == "0"  # the pointer was only passing by (R-F2-2)
    for index in range(1, 9):
        r.cell(index * 7 % 25)
    lines = r.texts().splitlines()
    assert lines[lines.index("clic") - 1] == "9" and int(lines[lines.index("movimenti") - 1]) > 0
    r.shot("caselle")
    r.click("Avanti")


def play_dice(r: Robot, real: int, virtual: int = 0, already: int = 0) -> None:
    r.wait("Lancia i dadi")
    r.press(*(str(index % 6 + 1) for index in range(real - 1)))
    r.die(4)
    r.wait_text(f"\n{already + real}\nlanci veri")
    if virtual:
        r.click("Dadi virtuali")
        r.press("3")  # only real dice are typed
        for _ in range(virtual):
            r.throw()
        r.wait_text(f"\n{virtual}\nvirtuali su 99")
    r.shot("dadi")
    r.click("Avanti")


def check_words(r: Robot, shown: list[str], choice: str, wrong: tuple[int, ...] = ()) -> None:
    """Answer the check, with mistakes in the given places (counted among the words asked)."""
    r.click("Controlla")
    r.click(choice)
    r.wait("Controllo della trascrizione")
    asked = [int(n) for n in re.findall(r"^Parola (\d+)$", r.texts(), re.MULTILINE)] or range(1, len(shown) + 1)
    for place, position in enumerate(asked):
        r.type("zzz" if place in wrong else shown[position - 1])
        if place + 1 < len(asked):
            r.press("Return")
    r.shot("controllo")
    r.press("Return")
    r.wait("Le tue parole")


def choose_layers(r: Robot, *extra: str) -> None:
    r.wait("Scegli le protezioni")
    for name in extra:
        r.click(name)
    r.shot("strati")
    r.click("Avanti")


def new_password(r: Robot, title: str, value: str) -> None:
    r.wait(title)
    r.type(value)
    r.press("Return")
    r.type(value)
    r.shot("password")
    r.press("Return")


def note_password(r: Robot) -> str:
    r.wait("La password del backup")
    r.click("Scopri")
    value = " ".join(r.words())
    r.shot("password-interna")
    assert len(value.split()) == 8
    r.click("Ho trascritto")
    return value


def hide_and_pack(r: Robot) -> None:
    r.wait("Scegli l'immagine")
    r.click("piccola.png")
    assert "troppo piccola" in r.texts() and not r.is_active("Avanti")
    r.shot("immagine")
    r.click("copertura.png")
    r.click("Avanti")
    new_password(r, "Password dell'immagine", "nascosta")
    r.wait("Contenitore esterno")
    r.shot("contenitore")
    r.click("Avanti")
    new_password(r, "Password del contenitore", "debole")


def recovery_test(r: Robot, *passwords: str) -> None:
    r.wait("Prova di recupero")
    for value in passwords:
        r.type(value)
        r.press("Tab")
    r.shot("prova")
    r.click("Avanti")


def confirm_if_asked(r: Robot, expected: str) -> None:
    """Warnings about the destination, when the test machine deserves them."""
    while r.title() != expected:
        if r.title() == "Sei sicuro?":
            r.shot("avviso")
            r.click("Salva qui lo stesso")


def save_files(r: Robot, extension: str) -> None:
    r.wait("Dove salvo il backup?")
    r.click("chiavetta1")
    assert r.fields() == [f"backup.{extension}"]
    r.shot("salva")
    r.click("Salva")
    confirm_if_asked(r, "La ricetta")
    r.click("Interrompi")
    assert "I file già salvati restano." in r.texts()
    r.click("Resta qui")
    if r.exists("Scrivi anche"):
        r.click("Scrivi anche il fingerprint")
    r.shot("ricetta")
    r.click("Avanti")
    r.wait("Dove salvo la ricetta?")
    r.click("chiavetta2")
    r.click("Salva")
    confirm_if_asked(r, "Fatto")
    r.shot("fine")


# --- generation -----------------------------------------------------------------

def by_hand(r: Robot) -> None:
    """Every game played, both lengths, checks, every layer; the files open with the library."""
    r.shot("inizio")
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    assert "con la massima forza possibile: 256 bit" in " ".join(r.texts().splitlines())
    r.shot("perche")
    r.click("Comincia")
    play_keys(r)
    play_grid(r)
    play_dice(r, 50, virtual=2)
    r.wait("Le tue parole")
    assert "Bastano i tuoi dadi." in r.texts() and "Dadi veri: 50, bastano" in r.texts()
    assert "Tasti: tu · Caselle: tu · Dadi: tu" in r.texts() and r.words() == [] and not r.exists("Controlla")
    r.shot("coperte")
    r.click("24 parole")
    assert "Bastano" not in r.texts() and "Dadi veri: 50 su 100" in r.texts()
    r.click("Scopri")
    long = r.words()
    r.shot("scoperte-24")
    r.click("12 parole")
    shown = r.words()
    assert (len(long), len(shown)) == (24, 12) and shown != long[:12]
    r.click("24 parole")
    assert r.words() == long  # changing one's mind changes nothing
    r.click("12 parole")
    r.shot("scoperte-12")
    r.click("SeedQR")
    assert r.words() == [] and "Non fotografare" in r.texts()
    r.shot("seedqr")
    r.click("Copri")
    assert not r.exists("Torna ai dadi")  # they have been seen: they cannot change any more (R-F3-3)
    check_words(r, shown, "Tre parole a caso", wrong=(1,))
    assert re.search(r"La parola \d+ non coincide", r.texts())
    check_words(r, shown, "Tutte le parole", wrong=(0, 11))
    assert "Le parole 1, 12 non coincidono" in r.texts()
    check_words(r, shown, "Tutte le parole")
    r.wait_text("La trascrizione è giusta.")
    r.shot("trascrizione")
    r.click("Proteggi")

    r.wait("Scegli le protezioni")
    r.click("Rivedi le parole")  # they can be recalled while the session is open
    r.click("Scopri")
    assert r.words() == shown
    r.click("Torna indietro")
    choose_layers(r, "Immagine:", "Contenitore esterno")
    inner = note_password(r)
    hide_and_pack(r)
    recovery_test(r, "debole", "nascosta", "abandon ability")
    r.wait_text("Strato interno: password sbagliata")
    recovery_test(r, "debole", "nascosta", inner)
    save_files(r, "7z")
    assert not r.exists("Rivedi le parole")

    known = recipe.parse((HOME / "chiavetta2/ricetta.md").read_bytes())
    assert [item["type"] for item in known.layers] == ["7z-outer", "png-lsb-perm", "envelope", "7z-inner", "seed-json"]
    assert known.layers[0]["file"] == "backup.7z" and known.fingerprint in r.texts()
    passwords = {"7z": "debole", "png": "nascosta", "envelope": inner}
    opened = chain.open_chain((HOME / "chiavetta1/backup.7z").read_bytes(), lambda kind, _: passwords[kind], known)
    assert opened.seed.words == shown


def skipped(r: Robot) -> None:
    """The words at once, then a second thought about the dice, and a backup without tests."""
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    r.click("Dammi subito le parole")
    r.wait("Le tue parole")
    assert "Giochi saltati" in r.texts() and "Dadi veri: 0 su 50" in r.texts()
    r.click("Torna ai dadi")
    play_dice(r, 3)
    r.wait("Le tue parole")
    assert "Tasti: saltati · Caselle: saltate · Dadi: tu" in r.texts() and "Dadi veri: 3 su 50" in r.texts()
    r.click("Torna ai dadi")  # once more: the rolls are still there
    play_dice(r, 47, already=3)
    r.wait("Le tue parole")
    assert "Bastano i tuoi dadi." in r.texts()
    r.click("Proteggi")  # without ever showing the words
    choose_layers(r)
    inner = note_password(r)
    r.wait("Prova di recupero")
    assert not r.exists("Solo le 8 parole")  # there is nothing else to leave out
    r.click("Salta")
    assert "ha già riaperto il backup da solo" in r.texts()
    r.shot("salta")
    r.click("Avanti")
    save_files(r, "i8st")
    opened = wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), inner)
    assert len(seedfile.parse(opened.content).words) == 12
    r.click("Un'altra operazione")
    r.wait("Cosa vuoi fare?")


def passing_by(r: Robot) -> None:
    """Keys released and movements made on the way to the buttons do not count as playing."""
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    r.hold("Return", 0.45)  # pressed here, released on the page of the keys
    r.wait("Batti i tasti a caso")
    r.click("Avanti")
    r.wait("Tocca le caselle")
    for x, y in ((100, 150), (200, 250), (500, 200)):
        r.point_at(*r.on_board(x, y))
    r.click("Avanti")
    r.wait("Lancia i dadi")
    r.click("Avanti")
    r.wait("Le tue parole")
    assert "Giochi saltati" in r.texts()
    r.shot("saltati")


def played_by_the_computer(r: Robot) -> None:
    """« Fallo tu » on every page, « Perché? » in the middle, and a test of the eight words only."""
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    r.click("Comincia")
    r.wait("Batti i tasti a caso")
    r.click("Fallo tu")
    r.shot("da-solo-tasti")
    r.wait("Tocca le caselle")
    r.click("Fallo tu")
    r.click("Perché?")  # the computer stops playing while the explanation is read
    r.wait("Come nasce la tua chiave")
    time.sleep(2.5)
    r.shot("perche-durante")
    r.click("Torna al gioco")
    r.wait("Tocca le caselle")
    r.click("Fallo tu")
    r.wait("Lancia i dadi")
    r.press("6")  # one real roll, then the computer goes on with its virtual dice
    r.click("Fallo tu")
    r.shot("da-solo-dadi")
    r.wait("Le tue parole")
    assert "Tasti: il computer · Caselle: il computer · Dadi: tu" in r.texts() and "Dadi veri: 1 su 50" in r.texts()
    r.shot("coperte")
    r.click("Proteggi")
    choose_layers(r, "Contenitore esterno")
    inner = note_password(r)
    r.wait("Contenitore esterno")
    r.click("Avanti")
    new_password(r, "Password del contenitore", "debole")
    r.wait("Prova di recupero")
    r.click("Solo le 8 parole")
    r.type("abandon ability")
    r.shot("solo-otto-parole")
    r.click("Avanti")
    r.wait_text("Le parole digitate non coincidono")
    r.click("Rivedi le 8 parole")
    assert note_password(r) == inner
    r.wait("Prova di recupero")
    r.type(inner.upper())
    r.press("Return")
    save_files(r, "7z")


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
    r.wait("Scegli le protezioni")
    r.click("Opzioni avanzate")
    choose_layers(r, "Aggiungi dei dadi veri")
    r.wait("Lancia i dadi")
    assert "35 bastano da soli per la password" in r.texts() and not r.exists("Fallo tu") and not r.exists("Dadi virtuali")
    r.press(*(str(index % 6 + 1) for index in range(35)))
    r.wait_text("\n35\nlanci su 35")
    r.shot("dadi-password")
    r.click("Avanti")
    first = note_password(r)
    r.wait("Prova di recupero")
    r.click("Rivedi le 8 parole")
    assert note_password(r) == first
    recovery_test(r, first.upper())
    save_files(r, "i8st")
    opened = wrap.unwrap((HOME / "chiavetta1/backup.i8st").read_bytes(), first)
    assert seedfile.parse(opened.content).words == WORDS_12


def protect_and_recover_file(r: Robot) -> None:
    """Any file: the first path writes it, the second one recovers it without a recipe."""
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
    r.click("Un file")
    r.wait("Scegli il file da proteggere")
    r.click("appunti.zip")
    r.click("Avanti")
    choose_layers(r)
    inner = note_password(r)
    recovery_test(r, inner)
    save_files(r, "i8st")
    r.click("Un'altra operazione")
    begin(r, "Recupera")
    r.wait("Scegli il backup")
    r.click("chiavetta1")
    r.click("backup.i8st")
    r.shot("scegli-backup")
    r.click("Avanti")
    r.wait("Hai la ricetta?")
    r.click("Continua senza ricetta")
    r.wait("Strato interno")
    r.type("password sbagliata")
    r.press("Return")
    r.wait_text("Password sbagliata o archivio corrotto")
    r.shot("password-errata")
    r.type(inner)
    r.press("Return")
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


def recover_seed(r: Robot) -> None:
    """Whole chain, once with the recipe and once without."""
    built = chain.protect(
        Entry("seed.json", seedfile.build(WORDS_12)), "backup.zip", chain.Inner("zoo zone", params=FAST),
        chain.Hiding((HOME / "copertura.png").read_bytes(), "nascosta"), chain.Container("zip", "gatto.png", "debole"))
    (HOME / "backup.zip").write_bytes(built.data)
    (HOME / "ricetta.md").write_bytes(recipe.Recipe(built.layers).to_markdown())
    for with_recipe in (True, False):
        begin(r, "Recupera")
        r.wait("Scegli il backup")
        r.click("backup.zip")
        r.click("Avanti")
        r.wait("Hai la ricetta?")
        if with_recipe:
            r.click("copertura.png")
            assert "danneggiata o non ne contiene" in r.texts()
            r.click("ricetta.md")
            r.shot("con-ricetta")
            r.click("Avanti")
        else:
            r.click("Continua senza ricetta")
        r.wait("Contenitore zip")
        r.type("debole")
        r.press("Return")
        if not with_recipe:
            r.wait("È un'immagine")
            r.shot("immagine")
            r.click("Sì, prova")
        r.wait("Immagine")
        r.type("nascosta")
        r.press("Return")
        r.wait("Strato interno")
        r.shot("strato-interno")
        r.type("Zoo  ZONE")
        r.press("Return")
        r.wait("Le tue parole")
        assert "Il backup si è aperto." in r.texts() and not r.exists("24 parole")
        assert not r.is_active("Ho finito")  # not before they have been seen
        r.click("Scopri")
        assert r.words() == WORDS_12
        r.shot("recuperate")
        r.click("Ho finito")
        r.wait("Fatto")
        assert "73c5da0a" in r.texts()
        r.shot("fine")
        r.click("Un'altra operazione")


def damaged_seed(r: Robot) -> None:
    """Words that fail the checksum are shown all the same, with a warning (Format §6)."""
    content = json.dumps(json.loads(seedfile.build(WORDS_12)) | {"words": ["abandon"] * 12}).encode()
    payload = archive.write_7z(Entry("seed.json", content), kdf.derive("argon2id", FAST, "pw", bytes(16)).hex())
    (HOME / "b.i8st").write_bytes(envelope.build(payload, "argon2id", FAST, bytes(16), "2026-12-19T00:00:00Z", {}))
    begin(r, "Recupera")
    r.wait("Scegli il backup")
    r.click("b.i8st")
    r.click("Avanti")
    r.wait("Hai la ricetta?")
    r.click("Continua senza ricetta")
    r.wait("Strato interno")
    r.type("pw")
    r.press("Return")
    r.wait("Le tue parole")
    assert "il controllo BIP39 non torna" in r.texts()
    r.click("Scopri")
    r.shot("avviso")
    assert r.words() == ["abandon"] * 12 and not r.exists("SeedQR")


def too_little_memory(r: Robot) -> None:
    """The session survives: the layers can be chosen again, with a lighter password."""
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
    choose_layers(r)
    first = note_password(r)
    r.wait_text("Memoria insufficiente: servono 2048 MiB")
    r.shot("memoria")
    protection.STRENGTHS[0] = ("argon2id", QUICK)
    r.click("Avanti")
    assert note_password(r) == first  # the same password: it may already be on paper
    r.wait("Prova di recupero")


# --- window ---------------------------------------------------------------------

def leaving(r: Robot) -> None:
    """« Interrompi » and the X ask the same question; leaving erases everything (R-GUI-2)."""
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    r.click("Comincia")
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
    r.wait("Tocca le caselle")
    r.click("Fallo tu")
    r.click("Interrompi")  # the computer stops playing too
    time.sleep(2.5)
    assert r.title() == "Tocca le caselle"
    session = on_screen(lambda: next(value for value in _locals(r) if isinstance(value, Generation)))
    r.click("Esci e cancella")
    end = time.monotonic() + 5
    while on_screen_or_closed(lambda: bool(Gtk.Window.list_toplevels())):
        assert time.monotonic() < end, "the window is still open"
        time.sleep(0.1)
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
    choose_layers(r)
    note_password(r)
    r.wait("Cifro lo strato interno e verifico che si riapra…")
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
    begin(r, "Genera una nuova seed")
    r.wait("Come nasce la tua chiave")
    r.click("Dammi subito le parole")
    r.wait("Le tue parole")
    r.click("Scopri")
    assert len(r.words()) == 12 and "Si ricoprono da sole tra" in r.texts()
    time.sleep(2.6)
    assert r.words() == [] and "Coperte." in r.texts() and r.exists("Scopri")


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


def every_page_in_every_theme(r: Robot) -> None:
    """Each page drawn in each theme and in two sizes, with every button inside the window."""
    session = Generation()
    session.add_keys()
    session.add_grid(new_grid())
    session.add_dice([(6, 1)] * 20)
    match = games.Match(real=[(v % 6 + 1, 1) for v in range(120)], virtual=[(v % 6 + 1, 1) for v in range(99)])
    match.estimate.bits = 150

    def played(kind, *moves):
        result = kind(match)
        for move in moves:
            move(result)
        return result

    def seed(count, *acts):
        result = words.SeedPage(session, count)
        for act in acts:
            getattr(result, act)()
        return result

    def virtual_dice():
        result = dice.DicePage(match)
        result._choose(1)
        return result

    pages = {
        "inizio": home.HomePage,
        "perche": lambda: games.WhyPage(match),
        "tasti": lambda: played(games.KeysPage, *[lambda p: p._drop("W", 1)] * 70),
        "caselle": lambda: played(games.GridPage, *[lambda p: p._touch(3)] * 6),
        "dadi": lambda: dice.DicePage(match),
        "dadi-virtuali": virtual_dice,
        "dadi-vuoti": lambda: dice.DicePage(games.Match()),
        "dadi-password": lambda: dice.DicePage(games.Match(), enough=35),
        "parole-12": lambda: seed(12),
        "parole-24": lambda: seed(24, "uncover"),
        "seedqr": lambda: seed(24, "uncover", "_turn_qr"),
        "password": lambda: flows.inner_password_page(["abstract"] * 8),
        "controllo-3": lambda: words.CheckPage(["zoo"] * 12, 3),
        "controllo-24": lambda: words.CheckPage(["zoo"] * 24, 24),
        "scrivi": words.EnterWordsPage,
        "lunghezza": lambda: flows.length_page(session),
        "strati": lambda: protection.OptionsPage(True, True, "memoria insufficiente: servono 2048 MiB liberi, ce ne sono 1000"),
        "nuova-password": lambda: protection.NewPasswordPage("Password dell'immagine", "Serve per ritrovare i dati nascosti."),
        "contenitore": lambda: protection.ContainerPage("contenuto.i8st"),
        "prova": lambda: protection.RecoveryTestPage(["7z", "png", "envelope"], "password sbagliata"),
        "ricetta": lambda: protection.RecipePage(True),
        "apri": lambda: files.OpenPage("Scegli il backup", "Il file esterno.", skip="Continua senza ricetta"),
        "salva": lambda: files.SavePage("Dove salvo il backup?", "Scegli una chiavetta.", "backup.7z"),
        "conferma": lambda: page.ConfirmPage("Sei sicuro?", ["Questa cartella è in memoria."], "Salva qui lo stesso", "Scegli un altro posto"),
        "attesa": lambda: page.BusyPage("Cifro lo strato interno…"),
        "fine": lambda: protection.FinishPage([("Backup", "/run/media/persona/CHIAVETTA/" + "a" * 40)], ["Un avviso."]),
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
            found += [f"text « {value} » {left:.0f}-{right:.0f}" for value, left, right in edges if len(value) > 2 and not 40 <= left <= right <= 920]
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
                if theme == "tavolo" or name in ("tasti", "parole-24", "strati", "apri", "inizio"):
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
    r.click("Tavolo chiaro")
    assert on_screen(lambda: r.main.theme.name) == "Tavolo chiaro"
    r.shot("tavolo-chiaro")


# --- i8st-gen -------------------------------------------------------------------

def generation_command(r: Robot) -> None:
    """The games alone, as `i8st-gen --parole 12` runs them."""
    if r.exists("Continua lo stesso"):
        r.click("Continua lo stesso")
    r.click("Comincia")
    play_keys(r)
    play_grid(r)
    play_dice(r, 50)


def generation_command_asks(r: Robot) -> None:
    """Without the option, the length is chosen at the end."""
    if r.exists("Continua lo stesso"):
        r.click("Continua lo stesso")
    r.click("Dammi subito le parole")
    r.wait("Quante parole?")
    r.shot("lunghezza")
    r.click("24 parole")


COMMANDS = {generation_command: ["--parole", "12"], generation_command_asks: []}
SCENARIOS = [by_hand, skipped, passing_by, played_by_the_computer, protect_words, protect_and_recover_file, recover_seed, damaged_seed,
             too_little_memory, leaving, leaving_while_working, secrets_cannot_be_copied, words_cover_by_themselves,
             environment_changes, every_page_in_every_theme, theme_menu, *COMMANDS]


def prepare() -> None:
    for folder in ("chiavetta1", "chiavetta2"):
        (HOME / folder).mkdir()
    (HOME / "copertura.png").write_bytes(picture(760, 700))
    (HOME / "piccola.png").write_bytes(picture(20, 20))
    (HOME / "appunti.zip").write_bytes(b"PK\x03\x04" + noise(400))
    (HOME / "chiavetta2" / os.fsdecode(b"nome \xff strano\n\x1b[31m")).write_bytes(b"")  # not UTF-8, and hostile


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
    prepare()
    if chosen is theme_menu:
        settings = HOME / ".config/ital8-seed-tools/settings.toml"
        settings.parent.mkdir(parents=True)
        settings.write_text('[gui]\ntheme = "scacchi"\n')
    if chosen in COMMANDS:
        run_command(chosen, folder)
    else:
        perform(chosen, folder)
    print("passed", chosen.__name__)
