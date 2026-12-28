import hashlib
import io
import json
import os
import zipfile

import pytest
from samples import FAST, WORDS_12, noise, photograph, picture

from ital8_seed_tools.base.errors import CorruptError, I8stError, UsageError
from ital8_seed_tools.layers import chain, detect, opening, pack, recipe, seedfile, wrap
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.layers.chain import Container, Hiding, Inner
from ital8_seed_tools.system import outfile

SEED = Entry("seed.json", seedfile.build(WORDS_12))
ZIP = Entry("mio.zip", b"PK\x03\x04" + noise(300))
IMAGE = Entry("foto.png", picture(9, 9))
PASSWORDS = {"envelope": "otto parole", "png": "nascosta", "7z": "debole", "zip": "debole"}
INNER = Inner(PASSWORDS["envelope"], params=FAST)


def answer(kind, error):
    assert error is None
    return PASSWORDS[kind]


def layers_for(names):
    return {
        "inner": INNER if "inner" in names else None,
        "hiding": Hiding(photograph(), PASSWORDS["png"]) if "hiding" in names else None,
        "container": Container("zip" if "zip" in names else "7z", "foto.png", "debole")
        if {"7z", "zip"} & set(names) else None,
    }


@pytest.mark.parametrize("entry", [SEED, ZIP, IMAGE], ids=lambda e: e.name)
@pytest.mark.parametrize("names", [("inner",), ("inner", "hiding"), ("inner", "7z"), ("inner", "hiding", "7z"), ("inner", "hiding", "zip"),
                                   ("hiding",), ("7z",), ("zip",), ("hiding", "7z"), ("hiding", "zip")], ids="+".join)
def test_full_circle(entry, names):
    built = chain.protect(entry, "backup", **layers_for(names))
    text = recipe.Recipe(built.layers).to_markdown()
    for known in (None, recipe.parse(text)):
        opened = opening.whole(built.data, answer, known)
        assert (opened.name, opened.content) == (entry.name, entry.content)
        assert (opened.seed is not None) == (entry is SEED)
    assert built.layers[0]["file"] == "backup"
    assert built.layers[-1] == {"type": "seed-json" if entry is SEED else "file"}
    # Without encryption something else carries the content (Format §8.1).
    assert [item["type"] for item in built.layers[-2:-1]] == ["7z-inner" if "inner" in names else "open-zip"]


@pytest.mark.parametrize("names, same, opens", [
    (("inner", "hiding", "7z"), "otto parole", ["envelope"]), (("inner", "hiding", "zip"), "nascosta", ["png"]),
    (("inner", "hiding"), "OTTO  parole", []), (("inner", "7z"), "debole", ["7z"]), (("hiding", "zip"), "debole", ["zip"]), (("hiding",), "altro", []),
], ids=str)
def test_a_password_that_opens_other_doors(names, same, opens):
    """The doors themselves say it, each one by itself, even those that are inside others (R-PWD-6)."""
    built = chain.protect(SEED, "backup", **layers_for(names))
    assert opening.opened_by(same, built.doors) == opens and len(built.doors) == len(names)


def test_words_written_in_another_way_are_the_same_password():
    built = chain.protect(SEED, "backup", inner=Inner("abandon ability able", params=FAST))
    assert opening.opened_by(" Abandon ABILITY able", built.doors) == ["envelope"]


def test_no_warning_without_the_memory_to_try(monkeypatch):
    built = chain.protect(SEED, "backup", inner=INNER)

    def refuse(needed):
        raise I8stError("memory", needed=needed, available=0)

    monkeypatch.setattr(wrap.kdf, "_ensure_memory", refuse)
    assert opening.opened_by("otto parole", built.doors) == []


@pytest.mark.parametrize("names, alone", [(("inner", "hiding"), True), (("hiding",), True), (("inner", "hiding", "7z"), False), (("inner",), False)], ids=str)
def test_the_recipe_says_to_keep_the_image_as_it_is(names, alone):
    """Only when nothing is around it (R-STEGO-8)."""
    value = recipe.Recipe(chain.protect(SEED, "backup", **layers_for(names)).layers)
    assert value.image_alone == alone == (b"mandata in una chat" in value.to_markdown()) and not recipe.Recipe([]).image_alone


def test_the_open_archive_is_an_ordinary_one(tmp_path):
    """Any program opens it, and it says neither when nor with what it was made."""
    data = pack.carry(SEED)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        (found,) = archive.infolist()
        assert archive.read(found) == SEED.content and found.filename == "seed.json" and found.date_time == (1980, 1, 1, 0, 0, 0)
        assert found.external_attr >> 16 == 0o600  # or some programs extract a file that nobody can read
    assert pack.carry(SEED) == data and detect.layer_of(data) == "open-zip" and pack.unpack(data) == SEED
    # Only its comment tells it from a ZIP of the user, or from one with a password.
    assert detect.layer_of(data[:-4] + b"I8SX") == detect.layer_of(pack.pack(SEED, "debole", "zip")) == detect.layer_of(ZIP.content) == "zip"
    for start, layer in ((b"7z\xbc\xaf\x27\x1c", "7z"), (b"\x89PNG\r\n\x1a\n", "png"), (b"I8ST", "envelope")):
        assert detect.layer_of(start + data[-6:]) == layer
    with pytest.raises(UsageError):
        pack.carry(Entry("a/b", b""))


def test_an_open_archive_that_is_damaged():
    data = pack.carry(SEED)
    for damaged in (data[:60] + b"\x00" + data[61:], data[:30] + data[90:]):
        with pytest.raises(CorruptError):
            opening.whole(damaged, lambda *_: pytest.fail("asked for a password"))


def test_recipe_reveals_nothing_secret():
    built = chain.protect(ZIP, "backup.7z", **layers_for(("inner", "hiding", "7z")))
    text = recipe.Recipe(built.layers).to_markdown().decode()
    for secret in (*PASSWORDS.values(), ZIP.name):
        assert secret not in text


def test_a_recipe_does_not_confirm_a_guess():
    """Who finds only the recipe cannot try contents until one matches: a short one, such as a PIN, would come out at once."""
    pin = Entry("pin.txt", b"4821")
    for names in (("hiding",), ("7z",), ("hiding", "7z"), ("inner", "7z")):
        built = chain.protect(pin, "backup", **layers_for(names))
        known = recipe.Recipe(built.layers).to_markdown().decode()
        assert hashlib.sha256(pin.content).hexdigest() not in known, names
        assert hashlib.sha256(pack.carry(pin)).hexdigest() not in known, names
        again = recipe.parse(known.encode())
        assert opening.whole(built.data, answer, again).content == pin.content  # it is all that is needed to come back


def test_a_zip_packed_with_the_commands_can_be_kept_as_it_is():
    data = pack.pack(ZIP, "debole")
    asked = []

    def stop_at_zip(kind, _):
        asked.append(kind)
        return "debole" if kind == "7z" else None

    opened = opening.whole(data, stop_at_zip)
    assert opened.content == ZIP.content and opened.name == "mio.zip" and asked == ["7z", "zip"]
    # With the recipe the end of the chain is known: no question about the zip.
    opened = opening.whole(data, answer, recipe.Recipe([chain.container_layer(data, "x.7z")]))
    assert opened.content == ZIP.content


def test_wrong_password_can_be_retried():
    built = chain.protect(SEED, "x", **layers_for(("inner",)))
    errors = []

    def second_try(kind, error):
        errors.append(error and error.key)
        return "sbagliata" if error is None else PASSWORDS[kind]

    assert opening.whole(built.data, second_try).seed.words == WORDS_12
    assert errors == [None, "password-or-corrupt"]


def test_damaged_header_is_reported_without_asking():
    built = chain.protect(SEED, "x", **layers_for(("inner",)))
    with pytest.raises(CorruptError):
        opening.whole(built.data[:-1], lambda *_: pytest.fail("asked for a password"))


def test_wrong_recipe():
    one = chain.protect(SEED, "x", **layers_for(("inner", "7z")))
    two = chain.protect(SEED, "x", **layers_for(("inner", "7z")))
    with pytest.raises(UsageError):
        opening.whole(one.data, answer, recipe.Recipe(two.layers))


def test_recipe_with_another_layer_type():
    built = chain.protect(SEED, "x", **layers_for(("inner",)))
    known = recipe.Recipe([{**built.layers[0], "type": "7z-outer"}, *built.layers[1:]])
    with pytest.raises(UsageError):
        opening.whole(built.data, answer, known)


def test_plain_seed_and_unknown_files():
    assert opening.whole(SEED.content, answer).seed.words == WORDS_12
    with pytest.raises(I8stError):
        opening.whole(b"something else", answer)


def test_a_seed_that_fails_its_checks_is_declared_and_delivered():
    damaged = json.dumps(json.loads(SEED.content) | {"words": ["abandon"] * 12}).encode()
    packed = chain.protect(Entry("seed.json", damaged), "x", container=Container("7z", "seed.json", "debole"))
    opened = opening.whole(packed.data, answer)
    assert opened.problem.key == "checksum" and opened.content == damaged and opened.seed.words == ["abandon"] * 12


def test_no_layers():
    with pytest.raises(UsageError):
        chain.protect(SEED, "x")


def test_recipe_round_trip_and_updates():
    built = chain.protect(SEED, "busta.i8st", **layers_for(("inner",)))
    value = recipe.Recipe(built.layers, fingerprint="73c5da0a", location="cassetto `strano`\n```")
    again = recipe.parse(value.to_markdown())
    assert again == value
    again.check_outermost(built.data)
    with pytest.raises(UsageError):
        again.check_outermost(b"another file")


def test_a_recipe_of_the_images_of_the_past():
    """The method of an image that this program does not know is said at once, before asking for passwords (Format §7)."""
    known = recipe.Recipe(chain.protect(SEED, "x", **layers_for(("inner", "hiding"))).layers).to_markdown()
    assert known.count(b'"method_version":2') == 1 and recipe.parse(known)
    for version in (1, 3):
        with pytest.raises(I8stError) as raised:
            recipe.parse(known.replace(b'"method_version":2', b'"method_version":%d' % version))
        assert raised.value.key == "image-method" and f" {version}" in str(raised.value)


def test_recipe_accepts_indented_json_and_refuses_damage():
    value = recipe.Recipe([recipe.layer("7z-outer", b"x")])
    pretty = json.dumps(json.loads(value.to_json()), indent=2)
    assert recipe.parse(f"testo\n```ital8-seed-tools-recipe\n{pretty}\n```\n".encode()) == value
    block = "```ital8-seed-tools-recipe\n%s\n```"
    for bad in ("", "nessun blocco", block % "{", block % '{"recipe":1}',
                block % '{"recipe":1,"created":"2026-12-19T00:00:00Z","program":{},"layers":[{"type":"x"}]}',
                block % '{"recipe":1,"created":"2026-12-19T00:00:00Z","program":{},"layers":[{"type":"file"},{"type":"envelope"}]}'):
        with pytest.raises(CorruptError):
            recipe.parse(bad.encode())
    with pytest.raises(I8stError):
        recipe.parse((block % '{"recipe":2,"layers":[]}').encode())


def test_files_are_never_overwritten(tmp_path):
    path = str(tmp_path / "backup.7z")
    outfile.create(path, b"one")
    assert os.stat(path).st_mode & 0o777 == 0o600
    with pytest.raises(UsageError):
        outfile.create(path, b"two")
    outfile.update(path, b"x")
    assert open(path, "rb").read() == b"x"
    with pytest.raises(I8stError):
        outfile.create(str(tmp_path / "missing" / "x"), b"")


def test_failed_writes_leave_nothing(tmp_path, monkeypatch):
    def full(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "write", full)
    with pytest.raises(I8stError):
        outfile.create(str(tmp_path / "x"), b"data")
    assert list(tmp_path.iterdir()) == []


def test_same_device(tmp_path):
    assert outfile.same_device(str(tmp_path / "a"), str(tmp_path / "b"))
    assert not outfile.same_device(str(tmp_path / "a"), "/dev/shm/b")


def test_two_files_together_or_none(tmp_path):
    first, second = str(tmp_path / "ricetta.md"), str(tmp_path / "ricetta.pdf")
    outfile.create(second, b"already here")
    with pytest.raises(UsageError):
        outfile.create_together({first: b"one", second: b"two"})
    assert sorted(path.name for path in tmp_path.iterdir()) == ["ricetta.pdf"]
    assert (tmp_path / "ricetta.pdf").read_bytes() == b"already here"
    outfile.create_together({first: b"one", str(tmp_path / "x.pdf"): b"two"})
    assert (tmp_path / "ricetta.md").read_bytes() == b"one" and (tmp_path / "x.pdf").read_bytes() == b"two"


def test_writing_over_old_files(tmp_path, monkeypatch):
    """Only when asked; and until the new ones are safe the old ones are untouched (R-PROVA-2)."""
    first, second = str(tmp_path / "ricetta.md"), str(tmp_path / "ricetta.pdf")
    old = {first: b"old", second: b"old sheet"}
    outfile.create_together(old)
    with pytest.raises(UsageError):
        outfile.create_together({first: b"new", second: b"new sheet"})
    now = lambda: {path: open(path, "rb").read() for path in old}

    def broken(descriptor, data, write=outfile._write_and_compare):
        if data == b"new sheet":
            raise OSError(28, "No space left")
        write(descriptor, data)

    with monkeypatch.context() as patch:
        patch.setattr(outfile, "_write_and_compare", broken)
        with pytest.raises(I8stError):
            outfile.create_together({first: b"new", second: b"new sheet"}, overwrite=True)
    assert now() == old and len(list(tmp_path.iterdir())) == 2
    outfile.create_together({first: b"new", second: b"new sheet"}, overwrite=True)
    assert now() == {first: b"new", second: b"new sheet"} and len(list(tmp_path.iterdir())) == 2
    (tmp_path / "cartella").mkdir()
    with pytest.raises(I8stError):
        outfile.create_together({str(tmp_path / "cartella"): b"x"}, overwrite=True)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["cartella", "ricetta.md", "ricetta.pdf"]


def test_free_name(tmp_path):
    (tmp_path / "a.md").touch()
    (tmp_path / "a-2.pdf").touch()
    both = lambda path: [path, path[:-3] + ".pdf"]
    assert [outfile.free_name(str(tmp_path), name, both) for name in ("a.md", "b.md")] == ["a-3.md", "b.md"]
    assert outfile.free_name(str(tmp_path), "a.md", lambda path: [path]) == "a-2.md"
