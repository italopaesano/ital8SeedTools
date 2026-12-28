"""The commands with any option, any file and any answer: always one of the declared exit codes (R-CLI-6), and no seed where it must not be.

They run inside this process, with somebody else at the terminal: thousands of combinations in the time of a few real ones,
that are in `test_cli`.
"""

import contextlib
import io
import os
import stat
import sys

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from PIL import Image
from samples import FAST, WORDS_12, photograph

from ital8_seed_tools.base.errors import CorruptError, UsageError
from ital8_seed_tools.cli import check, common, hide, pack, reveal, show, terminal, unwrap, wrap
from ital8_seed_tools.layers import chain, detect, kdf, recipe, seedfile, stego
from ital8_seed_tools.layers import wrap as layers_wrap
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.system import envcheck

SEED = seedfile.build(WORDS_12)
BUILT = chain.Builder(Entry("seed.json", SEED))
BUILT.add_inner(chain.Inner("abandon ability able", params=FAST, kind="words"))
ENVELOPE = BUILT.data
BUILT.add_hiding(stego.prepare(photograph(), len(ENVELOPE)), "nascosta")
IMAGE = BUILT.data
BUILT.add_container(chain.Container("7z", "foto.png", "debole"))
FILES = {"seed.json": SEED, "busta": ENVELOPE, "foto.png": IMAGE, "backup.7z": BUILT.data, "ricetta.md": recipe.Recipe(BUILT.layers).to_markdown(),
         "copertina.png": photograph(), "vuoto": b"", "testo": "è solo un testo".encode(), "rotto": ENVELOPE[:-5], "altra.md": recipe.Recipe(BUILT.layers[2:]).to_markdown()}
COMMANDS = {"wrap": wrap, "hide": hide, "reveal": reveal, "pack": pack, "unwrap": unwrap, "show": show, "check": check}
ANSWERS = ["debole", "nascosta", "abandon ability able", "una password tutta mia", "", "perché", "x\x00y", "\udcff"]

file = st.sampled_from([*FILES, "inesistente", ".", "/dev/null", "/dev/full", "nome\nstrano", "x" * 300])
new_file = st.sampled_from(["nuovo", "seed.json", "ricetta.md", "cartella/nuovo", "cartella-che-non-ce/nuovo", "/dev/full", "/proc/nuovo", "x" * 300, ""])
options = {
    "wrap": st.lists(st.one_of(st.tuples(st.just("-o"), new_file), st.tuples(st.just("--ricetta"), new_file), st.tuples(st.just("--nome"), st.sampled_from(["a", "a/b", "", "seed.json", "è\x1b"])),
                               st.tuples(st.just("--password"), st.sampled_from(["parole", "codice", "propria", "altro"])), st.just(("--dadi",)), st.just(("--fingerprint",)),
                               st.tuples(st.just("--kdf"), st.sampled_from(["argon2id", "scrypt", "md5"])), st.tuples(st.just("--luogo"), st.text(max_size=10)),
                               st.tuples(st.just("--parametro"), st.sampled_from(["passes=2", "memory_kib=9999999999", "lanes=0", "log2_n=5", "x=1", "passes", "=", "passes=²"]))), max_size=4),
    "hide": st.lists(st.one_of(st.tuples(st.just("-o"), new_file), st.tuples(st.just("--ricetta"), new_file), st.tuples(st.just("--copertura"), file)), max_size=3),
    "pack": st.lists(st.one_of(st.tuples(st.just("-o"), new_file), st.tuples(st.just("--ricetta"), new_file), st.tuples(st.just("--nome"), st.sampled_from(["a", "..", "è.png", "x" * 256])),
                               st.tuples(st.just("--formato"), st.sampled_from(["7z", "zip", "rar"]))), max_size=3),
    "unwrap": st.lists(st.one_of(st.tuples(st.just("-o"), new_file), st.tuples(st.just("--ricetta"), file)), max_size=2),
    "reveal": st.lists(st.tuples(st.just("-o"), new_file), max_size=1),
    "show": st.lists(st.sampled_from([("--qr",), ("--qr-parole",)]), max_size=2),
    "check": st.just([]),
}
lines = st.sampled_from(sorted(COMMANDS)).flatmap(lambda name: st.tuples(st.just(name), options[name].map(lambda chosen: [str(part) for option in chosen for part in option]),
                                                                       file | st.none(), st.sampled_from([*FILES, None])))


class Somebody:
    """At the terminal: answers with what comes next, and sees everything that is said."""

    def __init__(self, answers, seen) -> None:
        self._answers, self.seen = iter(answers), seen

    def _next(self, otherwise):
        return next(self._answers, otherwise)

    def say(self, value: str) -> None:
        self.seen.append(value)

    write = say

    def room(self) -> os.terminal_size:
        return os.terminal_size((80, 60))

    def confirm(self, question: str) -> bool:
        self.say(question)
        return self._next("s") != ""

    def password(self, prompt: str) -> str:
        self.say(prompt)
        return self._next("debole")

    new_password = terminal.Terminal.new_password

    def dice(self, count: int) -> list[tuple[int, int]]:
        return [(number % 6 + 1, number) for number in range(count)]

    def show_briefly(self, content: str) -> None:
        self.say(content)
        shown = [word for word in content.replace(".", " ").split() if word.isalpha() and word.islower()]
        self._answers = iter([" ".join(shown[-8:]), *self._answers])  # sometimes it is really what must be typed


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(kdf.DEFAULTS, "argon2id", dict(FAST))
    monkeypatch.setitem(kdf.DEFAULTS, "scrypt", {"log2_n": 4, "r": 1, "p": 1})
    monkeypatch.setattr(common, "forbid_memory_dumps", lambda: None)
    monkeypatch.setattr(envcheck, "run", lambda *_: [envcheck.Check("swap", False, "/dev/x")])
    return tmp_path


def run(folder, monkeypatch, name, given_options, source, piped, answers):
    for path in folder.iterdir():
        path.unlink() if path.is_file() or path.is_symlink() else None
    (folder / "cartella").mkdir(exist_ok=True)
    for path in (folder / "cartella").iterdir():
        path.unlink()
    for path, data in FILES.items():
        (folder / path).write_bytes(data)
    seen, out, said = [], io.BytesIO(), io.StringIO()
    with monkeypatch.context() as patch, open(os.devnull, "wb") as nothing:
        for module in COMMANDS.values():
            if hasattr(module, "Terminal"):
                patch.setattr(module, "Terminal", lambda: Somebody(answers, seen))
        output = io.TextIOWrapper(out, "utf-8", write_through=True)
        output.fileno = nothing.fileno
        patch.setattr(sys, "stdout", output)
        stdin = io.TextIOWrapper(io.BytesIO(FILES.get(piped, b"")))
        stdin.isatty = lambda: piped is None
        patch.setattr(sys, "stdin", stdin)
        patch.setattr(sys, "argv", [f"i8st-{name}", *given_options, *([source] if source else [])])
        with contextlib.redirect_stderr(said):
            try:
                code = COMMANDS[name].main()
            except SystemExit as end:  # argparse: something is wrong in the options
                code = end.code
        data = out.getvalue()
        output.detach()
    return code, data, said.getvalue(), seen


@given(lines, st.lists(st.sampled_from(ANSWERS), max_size=8))
@example(("show", ["--qr"], "seed.json", None), [])
@example(("show", ["--qr-parole"], "seed.json", None), [])
@example(("wrap", ["--password", "propria", "-o", "nuovo"], "seed.json", None), ["s", "una password tutta mia", "una password tutta mia"])
@example(("wrap", ["--nome", "x", "--password", "propria", "-o", "nuovo"], "testo", None), ["s", "\udcff" * 14, "\udcff" * 14])
@example(("check", [], "altra.md", None), [])
def test_any_command_line(folder, monkeypatch, line, answers):
    name, chosen, source, piped = line
    before = dict(FILES)
    code, out, said, seen = run(folder, monkeypatch, name, chosen, source, piped, answers)
    assert code in (0, 1, 2, 3, 4, 5) and "Traceback" not in said
    assert code == 0 or said.strip(), "an error without a word"
    now = {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    updated = {chosen[index + 1] for index, option in enumerate(chosen[:-1]) if option == "--ricetta"} if name in ("hide", "pack") and code == 0 else set()
    for path, data in before.items():  # nothing that was there is ever changed, apart from the recipe that one asks to update
        assert now[path] == data or path in updated, path
    for path in set(now) - set(before):
        assert stat.S_IMODE((folder / path).stat().st_mode) == 0o600 and seedfile.NAME not in path
        assert b"abandon" not in now[path], "a seed in clear on the disk"
    if name != "unwrap":
        assert b"abandon" not in out
    if code == 0 and name in ("wrap", "hide", "pack") and out:
        assert detect.layer_of(out) == {"wrap": detect.ENVELOPE, "hide": detect.PNG}.get(name, detect.layer_of(out))
    assert not any("\x1b" in text for text in seen), "a file commands the terminal"


def test_the_outcome_does_not_depend_on_where_the_file_comes_from(folder, monkeypatch):
    """From a name or from a pipe, the same."""
    for name, source in (("check", "seed.json"), ("check", "busta"), ("unwrap", "backup.7z"), ("reveal", "foto.png")):
        answers = {"unwrap": ["s", "debole", "s", "nascosta", "abandon ability able"], "reveal": ["s", "nascosta"]}.get(name, [])
        one, other = run(folder, monkeypatch, name, [], source, None, answers), run(folder, monkeypatch, name, [], None, source, answers)
        assert one[:2] == other[:2] and one[0] == 0, (name, one, other)


# --- each thing that a command does, or says ------------------------------------------------------------

def test_what_is_delivered_is_really_there(folder, monkeypatch):
    """An exit code of zero means that the file exists, and opens."""
    own = "una password tutta mia"
    code, _, _, seen = run(folder, monkeypatch, "wrap", ["--password", "propria", "-o", "nuovo"], "seed.json", None, ["s", own, own])
    assert code == 0 and layers_wrap.unwrap((folder / "nuovo").read_bytes(), own).content == SEED and any("Quanto è forte lo sai solo tu" in text for text in seen)
    code, _, said, _ = run(folder, monkeypatch, "hide", ["--copertura", "copertina.png", "-o", "nuovo"], "busta", None, ["s", "nascosta", "nascosta"])
    assert code == 0 and stego.reveal((folder / "nuovo").read_bytes(), "nascosta") == ENVELOPE and "Tieni l'immagine com'è" in said
    code, _, _, _ = run(folder, monkeypatch, "reveal", ["-o", "nuovo"], "foto.png", None, ["s", "nascosta"])
    assert code == 0 and (folder / "nuovo").read_bytes() == ENVELOPE
    code, out, _, _ = run(folder, monkeypatch, "unwrap", [], "testo", None, ["s"])
    assert code == 3 and out == b""


@pytest.mark.parametrize("name, source", [("wrap", "seed.json"), ("hide", "busta"), ("pack", "busta"), ("unwrap", "backup.7z"), ("reveal", "foto.png"), ("show", "seed.json")])
def test_an_unsafe_computer_needs_a_yes(folder, monkeypatch, name, source):
    """Whoever does not say it gets nothing, and has not been asked for any password (R-AMB-2)."""
    chosen = {"hide": ["--copertura", "copertina.png"]}.get(name, [])
    code, out, said, seen = run(folder, monkeypatch, name, chosen, source, None, [""])
    assert code == 4 and out == b"" and said.strip() and any("swap" in text for text in seen) and not any("assword" in text for text in seen)


@pytest.mark.parametrize("wrong", [0, 1, 2, 3])
def test_three_attempts_and_no_more(folder, monkeypatch, wrong):
    code, out, _, seen = run(folder, monkeypatch, "reveal", [], "foto.png", None, ["s", *["sbagliata"] * wrong, "nascosta"])
    assert (code, out) == ((0, ENVELOPE) if wrong < 3 else (3, b""))
    assert sum("Password" in text for text in seen) == min(wrong + 1, 3) and sum("nulla di nascosto" in text or "non nasconde" in text or "sbagliata" in text for text in seen) == min(wrong, 2)


def test_accents_are_told_about(folder, monkeypatch):
    """On another keyboard they may be missing: the password is accepted all the same."""
    code, _, _, seen = run(folder, monkeypatch, "pack", ["-o", "nuovo"], "busta", None, ["s", "perché", "perché"])
    assert code == 0 and any("accenti o simboli" in text for text in seen)


def test_how_short_a_password_can_be(folder, monkeypatch):
    """One character for a container, that only puts off the curious; fourteen for the crypt, and not one less. An empty one is never good."""
    code, _, _, seen = run(folder, monkeypatch, "pack", ["-o", "nuovo"], "busta", None, ["s", "", "x", "x"])
    assert code == 0 and pack.pack.unpack((folder / "nuovo").read_bytes(), "x").content == ENVELOPE and any("vuota" in text for text in seen)
    for own, good in (("abcdefghijklm", False), ("abcdefghijklmn", True)):
        code, _, _, seen = run(folder, monkeypatch, "wrap", ["--password", "propria", "-o", "nuovo"], "seed.json", None, ["s", own, own, own, own, own, own])
        assert (code == 0) == good == (not any("Troppo corta" in text for text in seen))


def test_what_happens_to_the_cover_is_said(folder, monkeypatch):
    """A copy is used, and the original must not go around; settings that cannot be used are told about too."""
    monkeypatch.setattr(hide.settings, "load", lambda: (hide.settings.Settings(), ["impostazione ignorata: prova"]))
    code, _, said, _ = run(folder, monkeypatch, "hide", ["--copertura", "copertina.png", "-o", "nuovo"], "busta", None, ["s", "x", "x"])
    assert code == 0 and "impostazione ignorata: prova" in said and "Se puoi cancella l'originale" in said


def test_settings_can_ask_for_a_larger_cover(folder, monkeypatch):
    monkeypatch.setattr(hide.settings, "load", lambda: (hide.settings.Settings(min_pixels=5_000_000), []))
    code, out, said, seen = run(folder, monkeypatch, "hide", ["--copertura", "copertina.png"], "busta", None, ["s", "x", "x"])
    assert code == 2 and out == b"" and "5000000 pixel" in said and not seen


def test_a_flat_drawing_is_refused_before_asking_for_a_password(folder, monkeypatch):
    drawing = io.BytesIO()
    Image.new("RGB", (1500, 1300), "red").save(drawing, "PNG")
    monkeypatch.setitem(FILES, "disegno.png", drawing.getvalue())
    code, out, said, seen = run(folder, monkeypatch, "hide", ["--copertura", "disegno.png"], "busta", None, ["s", "x", "x"])
    assert code == 2 and out == b"" and "Serve una fotografia a colori" in said and not seen


@pytest.mark.parametrize("error, words", [(KeyboardInterrupt, "interrotto"), (EOFError, "terminale"), (BrokenPipeError, "chiuso il collegamento"),
                                          (OSError(28, "No space left on device", "/x"), "No space left on device: /x"), (OSError("strano"), "strano")], ids=str)
def test_what_can_interrupt_a_command(monkeypatch, error, words):
    """A word on the terminal, exit code 1, and no trace of the program's insides."""
    def broken(_):
        raise error

    monkeypatch.setattr(common.os, "dup2", lambda *_: None)
    monkeypatch.setattr(common, "forbid_memory_dumps", lambda: None)
    with open(os.devnull, "w") as nothing:
        monkeypatch.setattr(sys, "stdout", nothing)
        monkeypatch.setattr(sys, "argv", ["i8st-check"])
        with contextlib.redirect_stderr(io.StringIO()) as said:
            assert common.run(common.parser("check"), broken) == 1
    assert words in said.getvalue() and "Traceback" not in said.getvalue()


def test_the_program_says_when_it_does_not_trust_itself(folder, monkeypatch, capsys):
    """`i8st-check --vettori`: one test that fails, or breaks, is enough (R-CLI-7)."""
    def official():
        return True

    def generation():
        return False

    def steganography():
        raise CorruptError("header")

    monkeypatch.setattr(sys, "argv", ["i8st-check", "--vettori"])
    for tests, code, words in (([official], 0, "superata"), ([official, generation], 5, "NON SUPERATA"), ([steganography, official], 5, "NON SUPERATA")):
        monkeypatch.setattr(check.selftest, "TESTS", tests)
        assert check.main() == code
        assert words in capsys.readouterr().out


def test_a_terminal_that_does_not_send_text(monkeypatch):
    def broken(_):
        raise UnicodeDecodeError("utf-8", b"\xe9", 0, 1, "x")

    monkeypatch.setattr(terminal.getpass, "getpass", broken)
    with pytest.raises(UsageError, match="caratteri non validi"):
        terminal.Terminal.password(None, "Password")
