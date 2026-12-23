"""Paths of the interface, followed by the robot. Each one runs in its own process:

    python gui_scenarios.py NAME [FOLDER FOR SCREENSHOTS]
"""

import json
import os
import re
import sys
from pathlib import Path

from robot import Robot, perform
from samples import FAST, WORDS_12, noise, picture

from ital8_seed_tools import archive, chain, envcheck, envelope, kdf, recipe, seedfile, wrap
from ital8_seed_tools.archive import Entry
from ital8_seed_tools.cli import gen
from ital8_seed_tools.errors import I8stError
from ital8_seed_tools.gui import app, protection, window, words

HOME = Path(os.environ["HOME"])
QUICK = {"memory_kib": 8192, "lanes": 1}
protection.STRENGTHS.insert(0, ("argon2id", QUICK))  # the real cost is measured elsewhere


def begin(r: Robot, choice: str) -> None:
    if r.exists("Ho capito"):
        r.shot("ambiente")
        r.click("Ho capito")
    r.click("Avanti")
    r.wait("Cosa vuoi fare?")
    r.shot("inizio")
    r.click(choice)


def confirm_if_asked(r: Robot, expected: str) -> None:
    """Warnings about the destination, when the test machine deserves them."""
    while r.title() != expected:
        if r.title() == "Sei sicuro?":
            r.shot("avviso")
            r.click("Salva qui lo stesso")


def phases(r: Robot, count: int, dice: str = "Dadi veri") -> None:
    r.wait("Scrivi una frase")
    r.type("due parole")
    assert not r.is_active("Avanti")
    r.type(" poi altre")
    r.shot("frase")
    r.press("Return")
    r.wait("Clicca le caselle")
    for index in range(12):
        assert not r.is_active("Avanti")
        r.cell(index * 7 % 25)
    r.shot("griglia")
    r.click("Avanti")
    r.wait("Lancia i dadi")
    r.shot("dadi")
    rolls = {12: 50, 24: 100}[count] if dice == "Dadi veri" else 3
    r.click(f"{dice}, {rolls}")
    r.wait("Lanci di dado")
    for index in range(rolls):
        r.click("Lancia") if dice == "Dado virtuale" else r.press(str(index % 6 + 1))
        if index == 1:
            r.shot("lanci")
    r.wait("Quanto è affidabile")
    r.shot("garanzia")


def transcribe(r: Robot) -> list[str]:
    r.wait("Le parole della seed")
    assert not r.is_active("Ho trascritto")
    r.click("Mostra il SeedQR")
    r.shot("seedqr")
    r.click("Mostra le parole")
    shown = r.words()
    r.shot("parole")
    r.click("Nascondi ora")
    assert r.words() == []
    r.click("Ho trascritto")
    r.wait("Controllo della trascrizione")
    return shown


def answer_check(r: Robot, shown: list[str], wrong: bool = False) -> None:
    positions = [int(n) for n in re.findall(r"^Parola (\d+)$", r.texts(), re.MULTILINE)]
    assert len(positions) == 3
    for number in positions:
        r.type("sbagliata" if wrong else shown[number - 1])
        r.press("Tab")
    r.shot("controllo")
    r.click("Verifica")


def choose_layers(r: Robot, *extra: str) -> None:
    r.wait("Scegli gli strati")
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
    r.wait("La password dello strato interno")
    r.click("Mostra le parole")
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
    r.click("Prova")


def save_files(r: Robot, extension: str) -> None:
    r.wait("Dove salvo il backup?")
    r.click("chiavetta1")
    assert r.fields() == [f"backup.{extension}"]
    r.shot("salva")
    r.click("Salva")
    confirm_if_asked(r, "La ricetta")
    r.click("Scrivi anche il fingerprint") if r.exists("Scrivi anche") else None
    r.shot("ricetta")
    r.click("Avanti")
    r.wait("Dove salvo la ricetta?")
    r.click("chiavetta2")
    r.click("Salva")
    confirm_if_asked(r, "Fatto")
    r.shot("fine")


def generate(r: Robot) -> None:
    """New seed, a wrong transcription, every layer; the files open with the library."""
    begin(r, "Genera una nuova seed")
    r.wait("Quante parole?")
    r.shot("lunghezza")
    r.click("12 parole")
    phases(r, 12)
    assert "Livello di garanzia: completo" in r.texts()
    r.click("Vai alle parole")
    shown = transcribe(r)
    answer_check(r, shown, wrong=True)
    assert transcribe(r) == shown  # an error leads back to the words (R-EST-3)
    answer_check(r, shown)
    r.wait("Vuoi proteggere subito questa seed?")
    r.click("Rivedi le parole")  # they can be recalled while the session is open
    r.click("Mostra le parole")
    assert r.words() == shown
    r.click("Torna indietro")
    r.click("Sì, crea")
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


def protect_words(r: Robot) -> None:
    """An existing seed, typed with completion, with dice added to the password."""
    begin(r, "Proteggi una seed")
    r.wait("Cosa vuoi proteggere?")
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
    r.wait("Scegli gli strati")
    r.press("Tab", "Tab", "Tab", "space")  # advanced options
    choose_layers(r, "Aggiungi 35 lanci")
    r.wait("Lanci di dado")
    for index in range(35):
        r.press(str(index % 6 + 1))
    r.wait("Quanto è affidabile")
    assert "completo" in r.texts()
    r.click("Vai alla password")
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
    r.wait("Quanto è affidabile")
    if r.exists("Ho capito"):
        r.click("Ho capito")
    r.click("Vai alla password")
    inner = note_password(r)
    recovery_test(r, inner)
    save_files(r, "i8st")
    r.click("Un'altra operazione")
    r.wait("Cosa vuoi fare?")
    r.click("Recupera")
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
    confirm_problem(r, "esiste già")
    r.click("chiavetta2")
    r.click("Salva")
    confirm_if_asked(r, "Fatto")
    assert (HOME / "chiavetta2/appunti.zip").read_bytes() == (HOME / "appunti.zip").read_bytes()


def confirm_problem(r: Robot, expected: str) -> None:
    while expected not in r.texts():
        if r.title() == "Sei sicuro?":
            r.click("Salva qui lo stesso")


def recover_seed(r: Robot) -> None:
    """Whole chain, once with the recipe and once without."""
    built = chain.protect(
        Entry("seed.json", seedfile.build(WORDS_12)), "backup.zip", chain.Inner("zoo zone", params=FAST),
        chain.Hiding((HOME / "copertura.png").read_bytes(), "nascosta"), chain.Container("zip", "gatto.png", "debole"))
    (HOME / "backup.zip").write_bytes(built.data)
    (HOME / "ricetta.md").write_bytes(recipe.Recipe(built.layers).to_markdown())
    choose = "Recupera"
    for with_recipe in (True, False):
        begin(r, choose) if with_recipe else r.click(choose)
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
        r.wait("Le parole della seed")
        r.click("Mostra le parole")
        assert r.words() == WORDS_12
        r.shot("recuperate")
        r.click("Ho finito")
        r.wait("Fatto")
        assert "73c5da0a" in r.texts()
        r.shot("fine")
        r.click("Un'altra operazione")
        r.wait("Cosa vuoi fare?")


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
    r.wait("Le parole della seed")
    assert "il controllo BIP39 non torna" in r.texts()
    r.shot("avviso")
    r.click("Mostra le parole")
    assert r.words() == ["abandon"] * 12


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
    r.wait("Quanto è affidabile")
    if r.exists("Ho capito"):
        r.click("Ho capito")
    r.click("Vai alla password")
    first = note_password(r)
    r.wait_text("Memoria insufficiente: servono 2048 MiB")
    r.shot("memoria")
    protection.STRENGTHS[0] = ("argon2id", QUICK)
    r.click("Avanti")
    assert note_password(r) == first  # the same password: it may already be on paper
    r.wait("Prova di recupero")


def cancel_and_clipboard(r: Robot) -> None:
    """Cancelling needs two presses and forgets everything; secrets cannot be pasted."""
    begin(r, "Genera una nuova seed")
    r.wait("Quante parole?")
    r.click("24 parole")
    r.wait("Scrivi una frase")
    r.type("uno due tre")
    r.press("ctrl+a", "ctrl+c", "End", "ctrl+v")
    r.press("shift+Insert")
    assert r.fields() == ["uno due tre"], r.fields()
    r.click("Annulla")
    r.shot("annulla")
    assert r.title() == "Scrivi una frase"
    r.click("Premi ancora")
    r.wait("Cosa vuoi fare?")
    r.click("Genera una nuova seed")
    r.wait("Quante parole?")
    r.click("24 parole")
    r.wait("Scrivi una frase")
    assert r.fields() == [""]


def words_hide_by_themselves(r: Robot) -> None:
    words.SHOW_SECONDS = 2
    begin(r, "Genera una nuova seed")
    r.wait("Quante parole?")
    r.click("12 parole")
    phases(r, 12, "Dado virtuale")
    assert "0 bit" in r.texts() and "completo\n" not in r.texts()
    assert not r.is_active("Vai alle parole")
    r.click("Ho capito")
    r.click("Vai alle parole")
    r.wait("Le parole della seed")
    r.click("Mostra le parole")
    assert len(r.words()) == 12
    import time
    time.sleep(2.6)
    assert r.words() == [] and "Nascoste" in r.texts()


def environment_changes(r: Robot) -> None:
    """Unplugging the cable while the first page is open turns the warning off."""
    good = [envcheck.Check(name, True) for name in ("network", "swap", "disks", "hwrng", "tpm")]
    window.envcheck.run = lambda: [envcheck.Check("network", False, "eth9"), *good[1:]]
    r.wait_text("Rete attiva: eth9")
    r.shot("cavo-inserito")
    assert not r.is_active("Avanti")
    window.envcheck.run = lambda: good
    r.wait_text("Nessuna rete attiva")
    r.wait_text("tutti i controlli superati")
    assert not r.exists("Ho capito")
    r.click("Avanti")
    r.wait("Cosa vuoi fare?")


def generation_command(r: Robot) -> None:
    """The phases alone, as `i8st-gen --parole 12` runs them."""
    if r.exists("Ho capito"):
        r.click("Ho capito")
    r.click("Avanti")
    phases(r, 12)
    r.click("Vai alle parole")


SCENARIOS = [generate, protect_words, protect_and_recover_file, recover_seed, damaged_seed, too_little_memory, cancel_and_clipboard,
             words_hide_by_themselves, environment_changes, generation_command]


def prepare() -> None:
    for folder in ("chiavetta1", "chiavetta2"):
        (HOME / folder).mkdir()
    (HOME / "copertura.png").write_bytes(picture(760, 700))
    (HOME / "piccola.png").write_bytes(picture(20, 20))
    (HOME / "appunti.zip").write_bytes(b"PK\x03\x04" + noise(400))
    (HOME / "chiavetta2" / os.fsdecode(b"nome \xff strano\n\x1b[31m")).write_bytes(b"")  # not UTF-8, and hostile


if __name__ == "__main__":
    scenario = next(s for s in SCENARIOS if s.__name__ == sys.argv[1])
    shots = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    prepare()
    if scenario is generation_command:
        # The real command, with its output connected to a pipe as in `i8st-gen | i8st-wrap`.
        app.show = lambda path: perform(scenario, shots, path)
        sys.argv = ["i8st-gen", "--parole", "12"]
        console, (reading, writing) = os.dup(1), os.pipe()
        os.dup2(writing, 1)
        code = gen.main()
        os.dup2(console, 1)
        os.close(writing)
        assert code == 0 and len(seedfile.parse(os.read(reading, 65536)).words) == 12
    else:
        perform(scenario, shots)
    print("passed", scenario.__name__)
