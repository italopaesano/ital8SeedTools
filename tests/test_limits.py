"""Too large, too small, not enough memory; and what happens if what was just written cannot be read back.

The limits are lowered for the test: a gigabyte would only make it slow. The numbers said to the user are checked too:
« servono 2048 MiB » is of no use if the number is wrong.
"""

import io

import pytest
from PIL import Image
from samples import FAST, WORDS_12, picture

from ital8_seed_tools.base.errors import CorruptError, I8stError, UsageError, VerifyError
from ital8_seed_tools.layers import archive, chain, cover, envelope, kdf, opening, pack, png, seedfile, stego, wrap
from ital8_seed_tools.layers.archive import Entry

SMALL, LARGE = Entry("a", bytes(5000)), Entry("a", bytes(5001))
MiB = 2**20


def refused(key, work, **said):
    with pytest.raises(I8stError) as raised:
        work()
    assert raised.value.key == key, raised.value
    for value in said.values():
        assert str(value) in str(raised.value)


@pytest.fixture
def narrow(monkeypatch):
    monkeypatch.setattr(archive, "MAX_CONTENT", 5000)


@pytest.mark.parametrize("make", [lambda entry: pack.pack(entry, "x", "7z"), lambda entry: pack.pack(entry, "x", "zip"), pack.carry,
                                  lambda entry: wrap.wrap(entry, "x", params=FAST)], ids=["7z", "zip", "open", "envelope"])
def test_contents_that_are_too_large(narrow, make):
    assert make(SMALL)
    refused("too-large", lambda: make(LARGE))


@pytest.mark.parametrize("kind", ["7z", "zip"])
def test_archives_that_hold_too_much(monkeypatch, kind):
    """A small file can become a huge one: it is stopped while it grows, not after it has filled the memory."""
    small, large = pack.pack(SMALL, "x", kind), pack.pack(LARGE, "x", kind)
    monkeypatch.setattr(archive, "MAX_CONTENT", 5000)
    assert pack.unpack(small, "x") == SMALL
    refused("too-large", lambda: pack.unpack(large, "x"))


def test_the_limit_is_said_in_mebibytes():
    assert archive.MAX_CONTENT == 1024 * MiB
    for make in (lambda: archive.check_size(FakeContent()), lambda: archive._Memory().write(FakeContent())):
        refused("too-large", make, limit=" 1024 ")


class FakeContent(bytes):
    """Says that it is larger than the limit, without being it."""

    def __len__(self) -> int:
        return 1024 * MiB + 1


def test_the_writer_of_py7zr():
    """It takes the place of one of the library, which cuts large files without a word."""
    memory = archive._Memory()
    assert memory.write(b"abcdef") == 6 and memory.size() == 6
    assert (memory.seek(1), memory.read(2), memory.read()) == (1, b"bc", b"def") and memory.read(5) == b""
    assert (memory.seek(-2, 2), memory.seek(1, 1), memory.read(None)) == (4, 5, b"f")


# --- memory ---------------------------------------------------------------------------------------------

def test_memory_that_is_missing(monkeypatch):
    """The program says how much is needed and how much there is, before the system stops it."""
    table = "MemTotal: 9 kB\nMemAvailable: 1048576 kB\n"
    monkeypatch.setattr(kdf, "open", lambda *_, **__: io.StringIO(table), raising=False)
    refused("memory", lambda: kdf.derive("argon2id", kdf.DEFAULTS["argon2id"], "x", bytes(16)), needed=" 2048 MiB", available="sono 1024")
    assert kdf._ensure_memory(1024 * MiB) is None
    refused("memory", lambda: kdf._ensure_memory(1024 * MiB + 1))
    for broken in ("", "MemAvailable: tanta\n", "MemAvailable:\n", "niente"):  # nothing is known: one tries
        monkeypatch.setattr(kdf, "open", lambda *_, broken=broken, **__: io.StringIO(broken), raising=False)
        assert kdf._ensure_memory(2**60) is None


@pytest.mark.parametrize("name", ["argon2id", "scrypt"])
def test_memory_that_ends_half_way(monkeypatch, name):
    def full(*_, **__):
        raise MemoryError

    monkeypatch.setattr(kdf, "_ensure_memory", lambda needed: None)
    monkeypatch.setattr(kdf, "hash_secret_raw", full)
    monkeypatch.setattr(kdf, "Scrypt", full)
    refused("memory", lambda: kdf.derive(name, kdf.DEFAULTS[name], "x", bytes(16)), needed=" 2048 ", available="?")


def test_a_password_that_is_not_text():
    refused("password-text", lambda: kdf.password_bytes("\udcff"))
    for kind in ("7z", "zip"):
        refused("password-text", lambda kind=kind: pack.pack(SMALL, "\udcff", kind))


# --- images -------------------------------------------------------------------------------------------------

def test_images_that_are_too_large(monkeypatch):
    photo = io.BytesIO()
    Image.new("RGB", (100, 80)).save(photo, "JPEG")
    for module in (png, cover):
        monkeypatch.setattr(module, "MAX_PIXELS", 8_000_000)
    assert cover.look(photo.getvalue()) == (100, 80)
    small, image = picture(100, 80), picture(100, 80)
    huge = image[:16] + (4000).to_bytes(4, "big") + (2001).to_bytes(4, "big") + image[24:]
    refused("image-size", lambda: png.header(huge), limit=" 8 ")
    refused("image-size", lambda: png.header(image[:16] + bytes(4) + image[20:]))
    assert png.header(small) == (100, 80, 3)
    for module in (png, cover):
        monkeypatch.setattr(module, "MAX_PIXELS", 7999)
    refused("image-size", lambda: png.header(small))
    refused("image-size", lambda: cover.look(photo.getvalue()), limit=" 0 ")


def test_an_image_that_is_too_small_says_how_large_it_should_be():
    payload = b"I8ST" + bytes(700)
    needed = stego.min_pixels(len(payload))
    refused("image-too-small", lambda: stego.prepare(picture(100, 80), len(payload)), pixels=needed)
    side = int(needed**0.5) + 1
    assert stego.reveal(stego.hide(stego.prepare(picture(side, side), len(payload)), payload, "x"), "x") == payload


def test_an_image_that_is_not_what_it_says(monkeypatch):
    """The header promises a size, the pixels are another number."""
    real = Image.Image.tobytes
    monkeypatch.setattr(Image.Image, "tobytes", lambda self, *arguments: real(self, *arguments)[:-1])
    refused("image", lambda: png.read(picture(50, 40)))


# --- reading back ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("module, reader, make", [
    (pack, "unpack", lambda: pack.pack(SMALL, "x")), (pack, "unpack", lambda: pack.carry(SMALL)), (wrap, "unwrap", lambda: wrap.wrap(SMALL, "x", params=FAST))],
    ids=["container", "open", "envelope"])
def test_what_cannot_be_read_back_is_not_delivered(monkeypatch, module, reader, make):
    """Every layer is opened again before anybody gets it (R-WRAP-4): here the library gives back something else."""
    monkeypatch.setattr(module, reader, lambda *_: Entry("a", b"altro"))
    with pytest.raises(VerifyError):
        make()


def test_an_image_that_gives_back_something_else(monkeypatch):
    monkeypatch.setattr(stego, "extract", lambda *_: b"I8ST altro")
    with pytest.raises(VerifyError):
        stego.hide(stego.prepare(picture(300, 200), 11), b"I8ST giusto", "x")


def test_things_that_are_not_what_was_expected():
    with pytest.raises(CorruptError):
        pack.unpack(b"niente di tutto questo")
    with pytest.raises(VerifyError):
        seedfile.build(["abandon"] * 12)
    with pytest.raises(ValueError):
        envelope.build(b"", "argon2id", FAST, bytes(15), "2026-01-01T00:00:00Z", {})
    with pytest.raises(UsageError):
        archive.check_name("")


def test_an_error_that_another_password_cannot_cure():
    """Asking again would be useless, and cruel: the layer is damaged, not closed."""
    built = chain.protect(Entry("seed.json", seedfile.build(WORDS_12)), "x", chain.Inner("a b", params=FAST))
    asked = []

    def answer(kind, error):
        asked.append(kind)
        return "a b"

    broken = archive.write_7z(Entry("a/b", b"x"), "chiave")
    with pytest.raises(I8stError):
        opening.whole(built.data[:-3], answer)
    assert asked == [] and opening.whole(built.data, answer).seed.words == WORDS_12 and len(asked) == 1 and broken
