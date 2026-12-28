import json
import os
import re
import subprocess
import sys

import pytest
from console import converse, shown_code, shown_words
from samples import FAST, WORDS_12, noise, photograph, picture
from traces import CALLS, written

from ital8_seed_tools.base import messages
from ital8_seed_tools.layers import archive, envelope, kdf, recipe, seedfile, wrap
from ital8_seed_tools.layers.archive import Entry

COMMANDS = ("show", "wrap", "hide", "reveal", "pack", "unwrap", "check")
SEED = seedfile.build(WORDS_12)
QUICK = "--parametro memory_kib=8192 --parametro lanes=1"
STEGO, CONTAINER = "nascosta è qui", "debole"

# Questions of each command, with their answers.
GENERATED = [(r"Ti fidi d[\s\S]*Premi un tasto", " "), (r"Ridigita la password, .*: $", lambda s: shown_words(s) + "\n")]
NEW_STEGO = [(r"Password della steganografia: $", STEGO + "\n"), (r"Ripeti la password: $", STEGO + "\n")]
NEW_CONTAINER = [(r"Password del contenitore: $", CONTAINER + "\n"), (r"Ripeti la password: $", CONTAINER + "\n")]
OPEN_CONTAINER = [(r"Password del contenitore .*: $", CONTAINER + "\n")]
OPEN_IMAGE = [(r"nascosti dall'immagine\? \[s/N\] $", "s\n"), (r"Password della steganografia .*: $", STEGO + "\n")]
REVEAL = [(r"Password della steganografia .*: $", STEGO + "\n")]


def open_inner(password=None):
    return [(r"Password dello strato interno.*: $", password + "\n" if password else lambda s: shown_words(s) + "\n")]


@pytest.fixture(scope="session")
def programs(tmp_path_factory):
    """The commands as they are started by the installed package."""
    folder = tmp_path_factory.mktemp("bin")
    for name in COMMANDS:
        path = folder / f"i8st-{name}"
        path.write_text(f"#!{sys.executable}\nimport sys\nfrom ital8_seed_tools.cli.{name} import main\nsys.exit(main())\n")
        path.chmod(0o755)
    return folder


@pytest.fixture
def shell(programs, tmp_path):
    env = {**os.environ, "PATH": f"{programs}:{os.environ['PATH']}", "PYTHONDONTWRITEBYTECODE": "1", "TERM": "xterm"}
    (tmp_path / "seed.json").write_bytes(SEED)
    (tmp_path / "copertura.png").write_bytes(photograph())
    (tmp_path / "piccola.png").write_bytes(picture(20, 20))

    def run(script, answers=(), **options):
        result = converse(script, list(answers), tmp_path, env, **options)
        assert result.pending == [], result.screen[-1500:]
        return result

    run.folder = tmp_path
    run.env = env
    return run


def test_whole_chain_in_a_pipeline(shell):
    """Questions come one at a time, in order, even if the commands start together (D37)."""
    made = shell(f"i8st-wrap {QUICK} --ricetta r.md seed.json | i8st-hide --copertura copertura.png --ricetta r.md"
                 " | i8st-pack --nome vacanza.png --ricetta r.md -o backup.7z", [*GENERATED, *NEW_STEGO, *NEW_CONTAINER])
    assert made.code == 0, made.screen[-800:]
    password = shown_words(made.screen)
    parsed = recipe.parse((shell.folder / "r.md").read_bytes())
    assert [item["type"] for item in parsed.layers] == ["7z-outer", "png-lsb-perm", "envelope", "7z-inner", "seed-json"]
    assert [item.get("file") for item in parsed.layers] == ["backup.7z", "vacanza.png", None, None, None]
    for secret in (password, STEGO, CONTAINER, "abandon"):
        assert secret not in (shell.folder / "r.md").read_text()

    opened = shell("i8st-unwrap backup.7z | i8st-show", [
        *OPEN_CONTAINER, *OPEN_IMAGE, *open_inner(password), (r"Fingerprint: 73c5da0a[\s\S]*Premi un tasto", " ")])
    assert opened.code == 0 and shown_words(opened.screen) == " ".join(WORDS_12)
    with_recipe = shell("i8st-unwrap --ricetta r.md backup.7z | i8st-check", [
        *OPEN_CONTAINER, *REVEAL, *open_inner(password)])
    assert with_recipe.code == 0 and "fingerprint 73c5da0a" in with_recipe.screen


def test_the_same_password_and_an_image_alone(shell):
    """Two warnings, and nothing else changes (R-PWD-6, R-STEGO-8)."""
    (shell.folder / "busta").write_bytes(wrap.wrap(Entry("seed.json", SEED), STEGO, params=FAST))
    hidden = shell("i8st-hide --copertura copertura.png busta -o foto.png", NEW_STEGO)
    assert hidden.code == 0 and "apre anche lo strato interno" in hidden.screen and "mandata in una chat" in hidden.screen
    packed = shell("i8st-pack foto.png -o backup.7z", NEW_CONTAINER)
    assert packed.code == 0 and "Attenzione" not in packed.screen
    same = [(prompt, STEGO + "\n") for prompt, _ in NEW_CONTAINER]
    assert "apre anche l'immagine" in shell("i8st-pack foto.png -o altro.7z", same).screen
    piped = shell("i8st-hide --copertura copertura.png busta | i8st-pack --nome foto.png -o tubo.7z", [*NEW_STEGO, *NEW_CONTAINER])
    assert piped.code == 0 and "chat" not in piped.screen  # the image goes straight into an archive


PIECES = {
    # command -> (script, answers); each reads standard input and writes standard output
    "wrap": (f"i8st-wrap {QUICK} --nome dati", GENERATED),
    "hide": ("i8st-hide --copertura copertura.png", NEW_STEGO),
    "pack": ("i8st-pack --nome foto.png --formato zip", NEW_CONTAINER),
    "reveal": ("i8st-reveal", REVEAL),
}


@pytest.mark.parametrize("first, second, undo", [
    ("wrap", "hide", [*OPEN_IMAGE]), ("wrap", "pack", [*OPEN_CONTAINER]),
    ("hide", "pack", [*OPEN_CONTAINER, *OPEN_IMAGE]), ("hide", "reveal", []), ("pack", "wrap", None),
])
def test_every_pair_of_commands(shell, first, second, undo):
    """Round trip through each pair that can be composed (R-TEST-9)."""
    password = "abandon ability able"
    (shell.folder / "ingresso").write_bytes(wrap.wrap(Entry("seed.json", SEED), password, params=FAST)
                                            if first != "wrap" else SEED)
    (one, answers), (two, more) = PIECES[first], PIECES[second]
    made = shell(f"{one} < ingresso | {two} > uscita", [*answers, *more])
    assert made.code == 0, made.screen[-800:]
    if undo is None:  # a zip protected as a file comes back as it is (D38)
        inner = shown_words(made.screen)
        assert shell("i8st-unwrap uscita -o zip", open_inner(inner)).code == 0
        assert (shell.folder / "zip").read_bytes()[:4] == b"PK\x03\x04"
        assert shell("i8st-unwrap zip | i8st-check", [*OPEN_CONTAINER, *open_inner(password)]).code == 0
        return
    inner = shown_words(made.screen) if first == "wrap" else password
    opened = shell("i8st-unwrap uscita | i8st-check", [*undo, *open_inner(inner)])
    assert opened.code == 0 and "73c5da0a" in opened.screen


def test_any_file(shell):
    content = b"PK\x03\x04" + noise(500)
    (shell.folder / "archivio.zip").write_bytes(content)
    made = shell(f"i8st-wrap {QUICK} archivio.zip -o busta.i8st", GENERATED)
    assert made.code == 0
    opened = shell("i8st-unwrap busta.i8st -o copia", open_inner(shown_words(made.screen)))
    assert opened.code == 0 and "nome originale del file: archivio.zip" in opened.screen
    assert (shell.folder / "copia").read_bytes() == content


def test_dice(shell):
    answers = [(rf"Lancio {n} di 35", str(n % 6 + 1)) for n in range(35)]
    made = shell(f"i8st-wrap --dadi {QUICK} seed.json -o b", [
        *answers, (r"Bastano i tuoi dadi[\s\S]*Premi un tasto", " "),
        (r"Ridigita la password, .*: $", lambda s: shown_words(s) + "\n")])
    assert made.code == 0


def test_transcription_errors_show_the_words_again(shell):
    made = shell(f"i8st-wrap {QUICK} seed.json -o b", [
        (r"Premi un tasto", " "), (r"Ridigita la password, .*: $", "sbagliata\n"),
        (r"non coincidono[\s\S]*Premi un tasto", " "), (r"Ridigita la password, .*: $", lambda s: f"  {shown_words(s).upper()} \n")])
    assert made.code == 0


def test_a_code_instead_of_the_words(shell):
    retyped = lambda screen: shown_code(screen).upper().replace("0", "O").replace("1", "l")
    made = shell(f"i8st-wrap --password codice {QUICK} --ricetta r.md seed.json -o b", [
        (r"non contiene mai le lettere[\s\S]*Premi un tasto".replace("non", "Non"), " "), (r"Ridigita la password, .*: $", lambda s: retyped(s) + "\n")])
    code = shown_code(made.screen)
    assert made.code == 0 and len(code) == 18
    text = (shell.folder / "r.md").read_text()
    assert recipe.parse(text.encode()).layers[0]["password"] == "code" and "il codice di 18 caratteri" in text and code not in text
    groups = "-".join(code[i : i + 6] for i in (0, 6, 12))
    assert shell("i8st-unwrap b | i8st-check", open_inner(f" {groups.upper()} ")).code == 0


@pytest.mark.parametrize("chosen, retyped", [
    ("La mia nonna, 1962", "La mia nonna, 1962"), ("perché l'ho scelta", "perché l'ho scelta"),
    ("Abandon  ability Able", "abandon ability able"),  # only words of the list: the form of the words
    ("7K3F9A2MWQ8XH4TZ10", "7K3F9A2MWQ8XH4TZ10"),  # it looks like a code, but it is not one
])
def test_a_password_of_the_user(shell, chosen, retyped):
    first = (r"nessun programma può misurare[\s\S]*Password dello strato interno: $", "corta, 13 car\n")
    made = shell(f"i8st-wrap --password propria {QUICK} --ricetta r.md seed.json -o b", [
        first, (r"almeno 14 caratteri[\s\S]*Password dello strato interno: $", "AbAbAbababababab 1\n"),
        (r"almeno 6 caratteri diversi[\s\S]*Password dello strato interno: $", chosen + "\n"), (r"Ripeti la password: $", chosen + "\n")])
    assert made.code == 0 and "costa meno di quanto consigliato" in made.screen  # the parameters of these tests are light
    assert recipe.parse((shell.folder / "r.md").read_bytes()).layers[0]["password"] == "own" and chosen not in (shell.folder / "r.md").read_text()
    assert shell("i8st-unwrap b | i8st-check", open_inner(retyped)).code == 0


def test_words_leave_no_trace_in_the_scrollback(shell):
    result = shell("i8st-show seed.json", [(r"Premi un tasto", " ")])
    outside = re.sub(r"\x1b\[\?1049h[\s\S]*?\x1b\[\?1049l", "", result.screen)
    assert "abandon" in result.screen and "abandon" not in outside


def test_words_disappear_by_themselves(shell, programs):
    shell.env["PYTHONPATH"] = os.environ.get("PYTHONPATH", "")
    program = ("import sys\nfrom ital8_seed_tools.cli import terminal, show\nterminal.SHOW_SECONDS = 1\n"
               "sys.argv = ['i8st-show', 'seed.json']\nsys.exit(show.main())\n")
    (shell.folder / "quick.py").write_text(program)
    result = shell(f"{sys.executable} quick.py", timeout=20)
    assert result.code == 0 and result.screen.rstrip().endswith("\x1b[?1049l")


def test_seedqr(shell):
    result = shell("i8st-show --qr seed.json", [(r"Non fotografare[\s\S]*Premi un tasto", " ")])
    assert result.code == 0 and "abandon" not in result.screen and "▄" in result.screen


def test_a_code_with_the_words(shell):
    """Larger than the other one: in a small window it would lose its beginning, and the command says so before drawing it."""
    small = shell("stty rows 24 cols 80; i8st-show --qr-parole seed.json", [])
    assert small.code == 2 and "troppo piccola" in small.screen and "▄" not in small.screen
    large = shell("stty rows 60 cols 80; i8st-show --qr-parole seed.json", [(r"Non fotografare[\s\S]*Premi un tasto", " ")])
    assert large.code == 0 and "abandon" not in large.screen and "▄" in large.screen
    assert shell("i8st-show --qr --qr-parole seed.json", []).code == 2


def test_wrong_passwords(shell):
    (shell.folder / "b").write_bytes(wrap.wrap(Entry("seed.json", SEED), "giusta", params=FAST))
    wrong = [(r"Password dello strato interno.*: $", "sbagliata\n")] * 3
    result = shell("i8st-unwrap b > out", wrong)
    assert result.code == 3 and "strato non aperto: strato interno" in result.screen
    assert (shell.folder / "out").read_bytes() == b""


def test_words_that_fail_a_check_are_still_shown(shell):
    damaged = json.dumps(json.loads(SEED) | {"words": ["abandon"] * 12}).encode()
    key = kdf.derive("argon2id", FAST, "pw", bytes(16)).hex()
    payload = archive.write_7z(Entry("seed.json", damaged), key)
    (shell.folder / "b").write_bytes(envelope.build(payload, "argon2id", FAST, bytes(16), "2026-12-19T00:00:00Z", {}))
    result = shell("i8st-unwrap b | i8st-show", [*open_inner("pw"), (r"ATTENZIONE[\s\S]*12\. abandon[\s\S]*Premi un tasto", " ")])
    assert result.code == 5 and "il controllo BIP39 non torna" in result.screen


def test_accents_in_new_passwords_are_pointed_out(shell):
    accents = [(r"Password del contenitore: $", "perché\n"), (r"accenti o simboli[\s\S]*Ripeti la password: $", "perché\n")]
    assert shell("i8st-pack seed.json -o x", accents).code == 0


def test_only_the_inner_password_forgives_case_and_spaces(shell):
    inner = "abandon ability able about above absent absorb abstract"
    protected = wrap.wrap(Entry("seed.json", SEED), inner, params=FAST)
    (shell.folder / "b.7z").write_bytes(archive.write_7z(Entry("b", protected), "Zoo  Zone"))
    outer = (r"Password del contenitore .*: $", "zoo zone\n")  # words of the list, but chosen by the user
    exact = (r"Password del contenitore .*: $", "Zoo  Zone\n")
    result = shell("i8st-unwrap b.7z | i8st-check", [outer, exact, *open_inner(f" {inner.upper().replace(' ', '  ')} ")])
    assert result.code == 0 and "73c5da0a" in result.screen


def test_new_passwords_are_typed_twice(shell):
    mismatch = [(r"Password del contenitore: $", "uno\n"), (r"Ripeti la password: $", "due\n")]
    result = shell("i8st-pack seed.json -o x", [(r"Password del contenitore: $", "\n"), *mismatch, *NEW_CONTAINER][1:])
    assert result.code == 0 and "non coincidono" in result.screen
    assert shell("i8st-pack seed.json -o y", mismatch * 3).code == 1


def test_refusing_the_environment(shell, programs):
    # The checks are forced to fail, so that the test does not depend on the machine.
    program = ("import sys\nfrom ital8_seed_tools.system import envcheck\nfrom ital8_seed_tools.cli import show\n"
               "envcheck.run = lambda: [envcheck.Check('swap', False, '/dev/x')]\n"
               "sys.argv = ['i8st-show', 'seed.json']\nsys.exit(show.main())\n")
    (shell.folder / "forced.py").write_text(program)
    result = shell(f"{sys.executable} forced.py", accept_environment=False)
    assert result.code == 4 and "/dev/x" in result.screen and "abandon" not in result.screen
    assert shell(f"{sys.executable} forced.py", [(r"Premi un tasto", " ")]).code == 0


@pytest.mark.parametrize("script, code, message", [
    ("i8st-wrap seed.json", 2, "non è leggibile su un terminale"),
    ("i8st-wrap", 2, "non è leggibile su un terminale"),
    ("i8st-wrap > x", 2, "manca l'ingresso"),
    ("i8st-wrap < /dev/null > x", 2, "nessun dato in ingresso"),
    ("echo ciao | i8st-wrap > x", 2, "--nome"),
    ("i8st-wrap --nome a/b < copertura.png > x", 2, "nome non valido"),
    ("i8st-wrap --parametro memory_kib=99999999999 seed.json > x", 2, "fuori dai limiti"),
    ("i8st-wrap --parametro boh=1 seed.json > x", 2, "parametro non valido"),
    ("i8st-wrap seed.json -o copertura.png", 2, "esiste già"),
    ("i8st-wrap --password propria --dadi seed.json > x", 2, "togli --dadi"),
    ("i8st-wrap --password boh seed.json > x", 2, "--password"),
    ("i8st-wrap seed.json -o x --ricetta copertura.png", 2, "esiste già"),
    ("i8st-wrap mancante -o x", 1, "mancante"),
    ("i8st-hide --copertura copertura.png seed.json -o x", 2, "si possono nascondere solo"),
    ("i8st-hide --copertura seed.json piccola.png -o x", 2, "serve un'immagine PNG o JPEG"),
    ("i8st-hide --copertura piccola.png piccola.png -o x", 2, "troppo piccola"),
    ("i8st-hide --copertura copertura.png copertura.png -o x", 2, "al massimo 18000 byte"),
    ("i8st-pack < seed.json > x", 2, "--nome"),
    ("i8st-reveal seed.json > x", 2, "non è un'immagine PNG"),
    ("i8st-show copertura.png", 3, "JSON"),
    ("i8st-check copertura.png", 2, "i8st-unwrap"),
    ("i8st-unwrap seed.json -o x", 2, "non si scrive su file"),
    ("i8st-unwrap seed.json > x", 2, "non si scrive su file"),
])
def test_refusals(shell, script, code, message):
    result = shell(script)
    assert (result.code, message in result.screen) == (code, True), result.screen
    assert not (shell.folder / "x").exists() or (shell.folder / "x").read_bytes() == b""


def test_without_a_terminal(shell):
    run = subprocess.run(["i8st-show", "seed.json"], cwd=shell.folder, env=shell.env, stdin=subprocess.DEVNULL,
                         capture_output=True, start_new_session=True, text=True)
    assert run.returncode == 1 and "serve un terminale" in run.stderr and run.stdout == ""


def test_wrong_recipe_is_refused_before_the_questions(shell):
    (shell.folder / "r.md").write_bytes(recipe.Recipe([recipe.layer("envelope", b"x")]).to_markdown())
    before = (shell.folder / "r.md").read_bytes()
    result = shell("i8st-pack seed.json --ricetta r.md -o x")
    assert result.code == 2 and "descrive un altro file" in result.screen
    assert (shell.folder / "r.md").read_bytes() == before


def test_check(shell):
    protected = wrap.wrap(Entry("seed.json", SEED), "pw", params=FAST)
    (shell.folder / "b").write_bytes(protected)
    result = shell("i8st-check --eta b")
    assert result.code == 0 and "Da ricifrare: parametri sotto quelli raccomandati" in result.screen
    old = seedfile.build(WORDS_12, "2010-01-01T00:00:00Z")
    (shell.folder / "old.json").write_bytes(old)
    assert "ha più di 10 anni" in shell("i8st-check --eta old.json").screen
    assert "ricifrare" not in shell("i8st-check old.json").screen
    layers = [recipe.layer("envelope", protected, "b"), recipe.layer("file")]
    (shell.folder / "r.md").write_bytes(recipe.Recipe(layers).to_markdown())
    assert "b: hash corretto" in shell("i8st-check r.md").screen
    (shell.folder / "b").write_bytes(b"altro")
    assert shell("i8st-check r.md").code == 5
    bad = json.loads(SEED) | {"fingerprint": "00000000"}
    (shell.folder / "bad.json").write_text(json.dumps(bad))
    assert shell("i8st-check bad.json").code == 5


def test_names_cannot_control_the_terminal(shell):
    evil = envelope.build(b"", "argon2id", FAST, bytes(16), "2026-12-19T00:00:00Z", {"version": "\x1b[31m1.0"})
    (shell.folder / "evil").write_bytes(evil)
    result = shell("i8st-check evil")
    assert result.code == 0 and "1.0" in result.screen and "\x1b" not in result.screen


def test_seed_of_a_future_version_is_delivered(shell):
    future = json.dumps(json.loads(SEED) | {"format": 2}).encode()
    key = kdf.derive("argon2id", FAST, "pw", bytes(16)).hex()
    payload = archive.write_7z(Entry("seed.json", future), key)
    (shell.folder / "b").write_bytes(envelope.build(payload, "argon2id", FAST, bytes(16), "2026-12-19T00:00:00Z", {}))
    result = shell("i8st-unwrap b | cat", open_inner("pw"))
    assert result.code == 5 and "abandon" in result.screen and "versione 2 del formato" in result.screen
    assert shell("i8st-unwrap b -o x", open_inner("pw")).code == 2 and not (shell.folder / "x").exists()


def test_options_have_an_english_name_and_an_italian_one(shell):
    """The other tests use the Italian names; here the same journey with the English ones."""
    made = shell("i8st-wrap --parameter memory_kib=8192 --parameter lanes=1 --password words --name dati --recipe r.md < seed.json"
                 " | i8st-hide --cover copertura.png --recipe r.md | i8st-pack --name foto.png --format zip --recipe r.md -o b.zip",
                 [*GENERATED, *NEW_STEGO, *NEW_CONTAINER])
    assert made.code == 0, made.screen[-800:]
    opened = shell("i8st-unwrap --recipe r.md b.zip | i8st-check --age", [*OPEN_CONTAINER, *REVEAL, *open_inner(shown_words(made.screen))])
    assert opened.code == 0 and "73c5da0a" in opened.screen
    names = {"gen": "--words, --parole", "show": "--qr-words, --qr-parole", "check": "--vectors, --vettori", "wrap": "--dice, --dadi"}
    for command, pair in names.items():
        script = f"from ital8_seed_tools.cli.{command} import main; import sys; sys.exit(main())"
        assert pair in subprocess.run([sys.executable, "-c", script, "--help"], capture_output=True, text=True).stdout


@pytest.mark.parametrize("name", COMMANDS)
def test_help_and_version(shell, name):
    assert "uso: " in shell(f"i8st-{name} --help").screen
    assert re.search(rf"^i8st-{name} .*\(commit .+\), formato 1\r?$", shell(f"i8st-{name} --version").screen, re.MULTILINE)


def test_memory_cannot_be_dumped(shell):
    program = ("import ctypes\nfrom ital8_seed_tools.base.secret_buffer import forbid_memory_dumps\n"
               "forbid_memory_dumps()\nprint('dumpable', ctypes.CDLL(None).prctl(3, 0, 0, 0, 0))\n")
    (shell.folder / "dump.py").write_text(program)
    assert "dumpable 0" in shell(f"{sys.executable} dump.py").screen


def test_nothing_else_is_written(shell):
    """Only the requested files are opened for writing (R-TEST-13)."""
    # The commands forbid reading their memory, even to strace: these copies allow it.
    traceable = shell.folder / "bin"
    traceable.mkdir()
    for name in ("wrap", "hide", "pack"):
        (traceable / f"i8st-{name}").write_text(
            f"#!{sys.executable}\nimport sys\nfrom ital8_seed_tools.cli import common\n"
            "common.forbid_memory_dumps = lambda: None\n"
            f"from ital8_seed_tools.cli.{name} import main\nsys.exit(main())\n")
        (traceable / f"i8st-{name}").chmod(0o755)
    made = shell(f"PATH={traceable}:$PATH strace -f -qq -e trace={CALLS} -o traccia bash -c 'i8st-wrap {QUICK} --ricetta r.md seed.json"
                 " | i8st-hide --copertura copertura.png --ricetta r.md | i8st-pack --nome v.png -o backup.7z'",
                 [*GENERATED, *NEW_STEGO, *NEW_CONTAINER])
    assert made.code == 0, made.screen[-800:]
    found = {os.path.relpath(path, shell.folder) if os.path.isabs(path) else path for path in written((shell.folder / "traccia").read_text())}
    # A new version of the recipe is first written beside the old one, then takes its place.
    assert {re.sub(r"^\.i8st-\d+-0$", "beside", path) for path in found} == {"r.md", "backup.7z", "beside"}
    assert not list(shell.folder.glob(".i8st*"))


def test_a_trace_is_read_correctly():
    """A refused write is not a write, even when strace tells it in two pieces."""
    trace = """10 openat(AT_FDCWD, "/a/refused", O_RDWR|O_CREAT, 0666 <unfinished ...>
11 openat(AT_FDCWD, "/a/link-only-read", O_RDONLY|O_CLOEXEC) = 3
11 openat(AT_FDCWD, "/a/new", O_WRONLY|O_CREAT, 0600 <unfinished ...>
10 <... openat resumed>)            = -1 EROFS (File system in sola lettura)
11 <... openat resumed>)            = 4
12 rename("/a/old", "/a/changed") = 0"""
    assert written(trace) == {"/a/new", "/a/old", "/a/changed"}


@pytest.mark.parametrize("language", messages.LANGUAGES)
def test_every_language_explains_every_command(language, tmp_path, monkeypatch):
    """A stray « % » in a translation would stop the help; and the letter that says yes must be the one that is offered."""
    folder = tmp_path / "ital8-seed-tools"
    folder.mkdir()
    (folder / "settings.toml").write_text(f'language = "{language}"\n')
    monkeypatch.setattr(messages, "_language", language)
    for command in ("gen", *COMMANDS):
        script = f"from ital8_seed_tools.cli.{command} import main; import sys; sys.exit(main())"
        run = subprocess.run([sys.executable, "-c", script, "--help"], env={**os.environ, "XDG_CONFIG_HOME": str(tmp_path)}, capture_output=True, text=True)
        said = " ".join(run.stdout.split())
        assert run.returncode == 0 and not run.stderr, (command, run.stderr)
        assert all(" ".join(text.split()) in said for text in (messages.text(f"help.{command}.description"), messages.text("help.version"))), (command, said)
        assert said.startswith(" ".join(messages.table("argparse")["usage: "].split())), said[:60]
    offered, accepted = messages.text("cli.yes-no"), messages.text("cli.yes").split()
    assert re.fullmatch(r"\[\w/N\]", offered) and offered[1].lower() in accepted and "n" not in accepted


def test_commands_speak_the_language_of_the_settings(tmp_path):
    folder = tmp_path / "ital8-seed-tools"
    folder.mkdir()
    (folder / "settings.toml").write_text('language = "en"\n')
    env = {**os.environ, "XDG_CONFIG_HOME": str(tmp_path)}
    run = lambda *arguments: subprocess.run([sys.executable, "-c", "from ital8_seed_tools.cli.check import main; import sys; sys.exit(main())", *arguments],
                                            env=env, capture_output=True, text=True)
    assert "Verifies a seed, an envelope or a recipe." in run("--help").stdout
    (tmp_path / "x").write_bytes(b"{}")
    assert "damaged" in run(str(tmp_path / "x")).stderr
