"""What must hold for every content, name, password and choice, not only for the examples somebody thought of.

Hypothesis chooses the cases, and reduces the one that fails to the smallest.
"""

import hashlib
import json
import string
import unicodedata

import pytest
from hypothesis import assume, example, given, settings
from hypothesis import strategies as st
from py7zr import compressor
from samples import FAST, FAST_SCRYPT, photograph, picture

from ital8_seed_tools.base.errors import CorruptError, I8stError, UsageError
from ital8_seed_tools.base.messages import printable
from ital8_seed_tools.cli.terminal import numbered
from ital8_seed_tools.layers import archive, canonical_json, chain, detect, envelope, kdf, opening, pack, recipe, seedfile, stego, wrap
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.layers.chain import Container, Hiding, Inner
from ital8_seed_tools.seed import extract, password
from ital8_seed_tools.system import outfile

fewer = settings(max_examples=max(25, settings().max_examples // 20))  # each case encrypts something
COVER, SMALL_COVER = photograph(), picture(500, 420)

characters = st.characters(codec="utf-8")
passwords = st.text(characters, min_size=1, max_size=40)
contents = st.binary(max_size=3000) | st.integers(0, 200).map(bytes) | st.sampled_from([b"", b"\0", b"PK\x03\x04", b"7z\xbc\xaf\x27\x1c", b"I8ST", b"x" * 70000])


def _is_name(value: str) -> bool:
    try:
        return bool(archive.check_name(value))
    except UsageError:
        return False


names = st.text(characters, min_size=1, max_size=60).filter(_is_name) | st.sampled_from(["a", ".x", "..x", "nome con spazi.png", "è già.zip", "名前.txt", "-o", "~", "a" * 255])
seeds = st.sampled_from([16, 32]).flatmap(lambda size: st.binary(min_size=size, max_size=size)).map(extract.words_from_entropy)
fast = st.sampled_from([("argon2id", FAST), ("argon2id", {**FAST, "memory_kib": 64, "passes": 3}), ("scrypt", FAST_SCRYPT), ("scrypt", {"log2_n": 4, "r": 1, "p": 2})])


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """The key inside a 7z takes a tenth of a second: here only what is around it is tried."""
    monkeypatch.setattr(compressor, "calculate_key", lambda password, cycles, salt, digest: hashlib.sha256(password + salt).digest())


# --- one layer at a time ----------------------------------------------------------------------

@given(names, contents, passwords, st.sampled_from([detect.SEVEN_ZIP, detect.ZIP]))
def test_containers_give_back_what_they_hold(name, content, key, kind):
    data = pack.pack(Entry(name, content), key, kind)
    assert detect.layer_of(data) == kind and pack.unpack(data, key) == Entry(name, content)


@given(names, contents)
def test_the_open_container_too(name, content):
    data = pack.carry(Entry(name, content))
    assert detect.layer_of(data) == detect.OPEN_ZIP and pack.unpack(data) == Entry(name, content)


@fewer
@given(names, contents, passwords, fast)
@example("seed.txt", b"x", "caffè", ("argon2id", FAST))
def test_envelopes_give_back_what_they_hold(name, content, key, chosen):
    assume(name != seedfile.NAME)
    data = wrap.wrap(Entry(name, content), key, *chosen)
    assert wrap.unwrap(data, key) == Entry(name, content)
    # Another computer can type the same letter in another way (Format §2).
    for form in ("NFC", "NFD", "NFKC"):
        if unicodedata.normalize("NFKD", unicodedata.normalize(form, key)) == unicodedata.normalize("NFKD", key):
            assert wrap.unwrap(data, unicodedata.normalize(form, key)) == Entry(name, content)


@fewer
@given(st.binary(max_size=70), passwords, st.sampled_from([b"I8ST", b"7z\xbc\xaf\x27\x1c", b"PK\x03\x04", b"\x89PNG\r\n\x1a\n"]))
def test_images_give_back_what_they_hide(content, key, start):
    data = stego.hide(stego.prepare(SMALL_COVER, len(start + content)), start + content, key)
    assert stego.reveal(data, key) == start + content


@fewer
@given(passwords, passwords)
def test_another_password_opens_nothing(right, wrong):
    assume(not set(password.readings(wrong)) & {password.canonical(right)})
    assume(unicodedata.normalize("NFKD", right) != unicodedata.normalize("NFKD", wrong))
    entry = Entry("nome", b"contenuto")
    for data in (wrap.wrap(entry, right, params=FAST), pack.pack(entry, right, "7z"), pack.pack(entry, right, "zip")):
        assert opening.opened_by(right, [data]) == [detect.layer_of(data)] and opening.opened_by(wrong, [data]) == []


# --- the whole chain ----------------------------------------------------------------------------

@settings(max_examples=max(18, settings().max_examples // 50))  # an image takes a few seconds
@given(seeds | st.tuples(names, contents), passwords, passwords, passwords, st.sampled_from([(i, h, c) for i in (0, 1) for h in (0, 1) for c in (0, "7z", "zip") if i or h or c]))
def test_every_chain_can_be_opened_with_and_without_its_recipe(what, first, second, third, doors):
    entry = Entry(*what) if isinstance(what, tuple) else Entry(seedfile.NAME, seedfile.build(what))
    assume(isinstance(what, list) or entry.name != seedfile.NAME)
    inner, hidden, container = doors
    if hidden and not isinstance(what, list):
        entry = Entry(entry.name, entry.content[:300])  # an image has little room
    built = chain.protect(entry, "backup", Inner(first, params=FAST) if inner else None, Hiding(COVER, second) if hidden else None,
                          Container(container, "dentro.bin", third) if container else None)
    known = recipe.parse(recipe.Recipe(built.layers).to_markdown())
    answers = {"envelope": first, "png": second, "7z": third, "zip": third}
    for map_ in (known, None):
        found = opening.whole(built.data, lambda kind, error: None if error else answers[kind], map_)
        assert (found.name, found.content) == (entry.name, entry.content)
        if isinstance(what, list):
            assert found.seed.words == what and not found.problem
    assert not any(secret in known.to_markdown().decode() for secret in (first, second, third) if len(secret) > 12)


# --- words, passwords, texts ----------------------------------------------------------------------

@given(seeds)
def test_a_seed_file_is_read_as_it_was_written(words):
    found = seedfile.parse(seedfile.build(words))
    assert found.words == words and not found.problem and extract.is_valid(words)
    assert [extract.wordlist()[int(digits)] for digits in map("".join, zip(*[iter(extract.seedqr_digits(words))] * 4, strict=True))] == words


@given(seeds, st.integers(0, 23), st.sampled_from(extract.wordlist()))
def test_a_wrong_word_never_passes_for_the_same_seed(words, place, new):
    """The checksum notices most of the mistakes; the fingerprint, written beside it, all of them."""
    place %= len(words)
    assume(words[place] != new)
    value = json.loads(seedfile.build(words))
    value["words"][place] = new
    assert seedfile.read(canonical_json.dump(value)).problem in ("checksum", "fingerprint")


@given(st.lists(st.sampled_from(extract.wordlist()), min_size=1, max_size=8), st.data())
def test_words_copied_carelessly_are_the_same_password(words, data):
    careless = "".join(data.draw(st.sampled_from([" ", "  ", "\t", "\n"])) + data.draw(st.sampled_from([word, word.upper(), word.title()])) for word in words)
    assert password.canonical(careless) == " ".join(words) and " ".join(words) in password.readings(careless)


@given(st.text(password.ALPHABET, min_size=18, max_size=18), st.data())
def test_a_code_copied_carelessly_is_the_same_password(code, data):
    lookalikes = {"0": "0oO", "1": "1iIlL"}
    careless = "".join(data.draw(st.sampled_from(["", " ", "-"])) + data.draw(st.sampled_from(lookalikes.get(letter, letter + letter.upper()))) for letter in code)
    assert password.readings(careless)[0] == code


@given(passwords)
def test_reading_twice_changes_nothing(typed):
    form = password.canonical(typed)
    assert password.canonical(form) == form and form in password.readings(typed) and len(password.readings(typed)) <= 2


@given(st.recursive(st.none() | st.booleans() | st.integers() | st.text(characters), lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(characters), inner, max_size=4)))
def test_canonical_json(value):
    data = canonical_json.dump({"valore": value})
    assert canonical_json.load_object(data) == {"valore": value} and canonical_json.dump(canonical_json.load_object(data)) == data


@given(st.lists(st.text(string.ascii_lowercase, min_size=3, max_size=8), min_size=1, max_size=24), st.integers(1, 4))
def test_numbered_words_keep_their_order(words, columns):
    shown = {}
    for line in numbered(words, columns).splitlines():
        pieces = line.replace(".", " ").split()
        shown |= dict(zip(map(int, pieces[::2]), pieces[1::2], strict=True))
    assert [shown[number] for number in sorted(shown)] == words and sorted(shown) == list(range(1, len(words) + 1))


@given(st.text(st.characters(codec=None)))
def test_printable(value):
    assert printable(value).replace("\N{NO-BREAK SPACE}", "").isprintable() and len(printable(value)) == len(value) and printable(printable(value)) == printable(value)


@given(names, st.integers(0, 5))
def test_a_free_name_is_really_free(tmp_path_factory, name, taken):
    folder = tmp_path_factory.mktemp("cartella")
    assume(len(name.encode()) < 240)
    for _ in range(taken):
        outfile.create(str(folder / outfile.free_name(str(folder), name, lambda path: [path])), b"x")
    assert len(list(folder.iterdir())) == taken
    free = outfile.free_name(str(folder), name, lambda path: [path])
    assert not (folder / free).exists() and (free == name) == (taken == 0)


# --- numbers in the header --------------------------------------------------------------------------

@given(st.sampled_from(["argon2id", "scrypt"]), st.data())
def test_accepted_parameters_can_always_be_computed(name, data):
    """Whatever `check` lets through needs at most 4 GiB, and is accepted by the library; here only the small ones are tried."""
    given_ = {key: data.draw(st.integers(-1, 70) | st.integers(0, 2**33), label=key) for key in kdf.DEFAULTS[name]}
    given_ |= {"version": 19} if name == "argon2id" and data.draw(st.booleans()) else {}
    try:
        checked = kdf.check(name, given_)
    except CorruptError:
        return
    needed = kdf.memory_needed(name, checked)
    assert checked == given_ and 0 < needed <= kdf.MAX_MEMORY
    if needed < 2**20 and checked.get("passes", 1) < 4 and checked.get("p", 1) < 4:
        assert len(kdf.derive(name, checked, "x", bytes(16))) == 32


@given(contents, fast, st.binary(min_size=16, max_size=16))
def test_the_envelope_says_what_it_was_given(payload, chosen, salt):
    data = envelope.build(payload, *chosen, salt, canonical_json.timestamp(), {"name": "x"})
    found = envelope.parse(data)
    assert (found.payload, found.salt, found.header["kdf"], found.header["params"]) == (payload, salt, *chosen)
    for cut in (len(data) - 1, 8, 5):
        with pytest.raises(I8stError):
            envelope.parse(data[:cut] if payload or cut != len(data) - 1 else data[:-1])
