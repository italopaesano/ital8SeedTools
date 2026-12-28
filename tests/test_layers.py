import json
import subprocess

import pytest
import pyzipper
from samples import FAST, FAST_SCRYPT, WORDS_12, noise

from ital8_seed_tools.base.errors import CorruptError, I8stError, UsageError, VerifyError
from ital8_seed_tools.layers import archive, canonical_json, envelope, kdf, pack, seedfile, wrap
from ital8_seed_tools.layers.archive import Entry

PW = "abandon ability able about above absent absorb abstract"
SEED = Entry("seed.json", seedfile.build(WORDS_12))
FILE = Entry("lettera è.txt", b"contenuto qualsiasi\n" * 50)


@pytest.mark.parametrize("kdf_name, params, key", [
    ("argon2id", FAST, "81e41a3ee5a3dfd954cd94b2ca4f0b718fb54f3a4e4b00e075371493c3d8e161"),
    ("argon2id", kdf.DEFAULTS["argon2id"], "2b0e6c9b77d5e6a991c2a24eae85e7291535b108d91f0d7485b6e469023cb350"),
    ("scrypt", FAST_SCRYPT, "3a5c0e6dffabe4a4655ff1625a262d90a8c1f11b83453671259208d750cefe83"),
    ("scrypt", kdf.DEFAULTS["scrypt"], "149085c5e7b2cc640d00afc6d147b9af59afb8d02d748403ddc1e3f48939bf81"),
])
def test_kdf_vectors(kdf_name, params, key):
    assert kdf.derive(kdf_name, params, PW, bytes(range(16))).hex() == key


def test_passwords_are_normalized():
    assert kdf.password_bytes("è") == kdf.password_bytes("è") == b"e\xcc\x80"


@pytest.mark.parametrize("kdf_name, change", [
    ("argon2id", {"memory_kib": 4 * 2**20 + 1}), ("argon2id", {"passes": 65}), ("argon2id", {"lanes": 65}),
    ("argon2id", {"version": 16}), ("argon2id", {"passes": 0}), ("argon2id", {"passes": True}),
    ("argon2id", {"memory_kib": 7}), ("argon2id", {"passes": "1"}), ("argon2id", {"lanes": None}),
    ("scrypt", {"log2_n": 23}), ("scrypt", {"log2_n": 10**9}), ("scrypt", {"p": 65}), ("scrypt", {"r": -1}),
    ("bcrypt", {}),
])
def test_kdf_bounds(kdf_name, change):
    base = {"argon2id": FAST, "scrypt": FAST_SCRYPT}.get(kdf_name, {})
    with pytest.raises(CorruptError):
        kdf.check(kdf_name, {**base, **change})


@pytest.mark.parametrize("name, change, weaker", [
    ("argon2id", {}, False), ("argon2id", {"memory_kib": 1048576}, True), ("argon2id", {"passes": 3}, False), ("argon2id", {"lanes": 1}, False),
    ("argon2id", {"memory_kib": 4194304}, False), ("scrypt", {}, False), ("scrypt", {"log2_n": 20}, True), ("scrypt", {"log2_n": 20, "r": 16}, False),
])
def test_parameters_that_make_a_password_easier_to_try(name, change, weaker):
    assert kdf.weaker(name, {**kdf.DEFAULTS[name], **change}) == weaker


def test_missing_memory_is_reported_before_allocating(monkeypatch):
    monkeypatch.setattr("builtins.open", lambda *a, **k: iter(["MemAvailable:  1024 kB\n"]).__class__ and _Fake())
    with pytest.raises(I8stError) as error:
        kdf.derive("argon2id", FAST, PW, bytes(16))
    assert error.value.key == "memory"


class _Fake:
    def __enter__(self):
        return ["MemAvailable:  1024 kB\n"]

    def __exit__(self, *_):
        return False


@pytest.mark.parametrize("entry", [SEED, FILE, Entry("vuoto", b""), Entry("a.zip", b"PK\x03\x04" + noise(99))],
                         ids=lambda e: e.name)
@pytest.mark.parametrize("kdf_name, params", [("argon2id", FAST), ("scrypt", FAST_SCRYPT)])
def test_wrap_round_trip(entry, kdf_name, params):
    data = wrap.wrap(entry, PW, kdf_name, params)
    assert wrap.unwrap(data, PW) == entry
    assert entry.name.encode() not in data and entry.name.encode("utf-16-le") not in data
    header = envelope.parse(data).header
    assert header["params"] == params
    assert data[8:].startswith(canonical_json.dump(header))


def test_7zz_opens_the_inner_archive(tmp_path):
    parsed = envelope.parse(wrap.wrap(SEED, PW, params=FAST))
    (tmp_path / "inner.7z").write_bytes(parsed.payload)
    key = kdf.derive("argon2id", FAST, PW, parsed.salt).hex()
    run = subprocess.run(["7zz", "x", "-so", "-p" + key, "inner.7z"], cwd=tmp_path, capture_output=True, check=True)
    assert run.stdout == SEED.content


@pytest.mark.parametrize("options", [["-mhe=on"], [], ["-mx0"]], ids=["header", "plain", "store"])
def test_archives_of_7zz_are_read(tmp_path, options):
    (tmp_path / FILE.name).write_bytes(FILE.content)
    subprocess.run(["7zz", "a", "-ppw", *options, "a.7z", FILE.name], cwd=tmp_path, capture_output=True, check=True)
    data = (tmp_path / "a.7z").read_bytes()
    assert archive.read_7z(data, "pw") == FILE
    with pytest.raises(CorruptError):
        archive.read_7z(data, "wrong")


@pytest.mark.parametrize("container", ["7z", "zip"])
def test_pack_round_trip(tmp_path, container):
    data = pack.pack(FILE, "debole", container)
    assert pack.unpack(data, "debole") == FILE
    (tmp_path / "a").write_bytes(data)
    run = subprocess.run(["7zz", "x", "-so", "-pdebole", "a"], cwd=tmp_path, capture_output=True, check=True)
    assert run.stdout == FILE.content
    with pytest.raises(CorruptError):
        pack.unpack(data, "sbagliata")


def test_zipcrypto_is_read(tmp_path):
    (tmp_path / "f.txt").write_bytes(FILE.content)
    subprocess.run(["7zz", "a", "-tzip", "-pdebole", "-mem=ZipCrypto", "a.zip", "f.txt"], cwd=tmp_path,
                   capture_output=True, check=True)
    data = (tmp_path / "a.zip").read_bytes()
    assert pack.unpack(data, "debole").content == FILE.content
    with pytest.raises(CorruptError):
        pack.unpack(data, "sbagliata")


def test_zip_uses_aes_256():
    import io
    info = pyzipper.AESZipFile(io.BytesIO(pack.pack(FILE, "debole", "zip"))).infolist()[0]
    assert (info.wz_aes_strength, info.wz_aes_version) == (3, 2)  # 256 bit, AE-2


def test_two_entries_are_refused(tmp_path):
    for name in ("a", "b"):
        (tmp_path / name).write_bytes(b"x")
    for kind in ("7z", "zip"):
        subprocess.run(["7zz", "a", f"-t{kind}", "-ppw", "x", "a", "b"], cwd=tmp_path, capture_output=True, check=True)
        data = next(tmp_path.glob("x.*")).read_bytes()
        next(tmp_path.glob("x.*")).unlink()
        with pytest.raises(CorruptError) as error:
            pack.unpack(data, "pw")
        assert error.value.key == "one-entry"


@pytest.mark.parametrize("name", ["", ".", "..", "a/b", "a\\b", "a\nb", "\0", "x" * 256])
def test_bad_entry_names(name):
    with pytest.raises(UsageError):
        pack.pack(Entry(name, b"x"), "pw")


def test_seed_name_is_reserved():
    with pytest.raises(UsageError):
        wrap.wrap(Entry("seed.json", b"not a seed"), PW, params=FAST)


def test_many_wrong_passwords_never_open():
    # py7zr raises errors of several types: none may escape (R-REC-2).
    data = pack.pack(FILE, "giusta")
    for number in range(60):
        with pytest.raises(CorruptError):
            pack.unpack(data, f"sbagliata {number}")


def test_damaged_envelopes_always_fail_cleanly():
    data = wrap.wrap(SEED, PW, params=FAST)
    for length in [*range(0, 12), 100, 300, len(data) - 1]:
        with pytest.raises(I8stError):
            wrap.unwrap(data[:length], PW)
    with pytest.raises(I8stError):
        wrap.unwrap(data + b"\0", PW)
    for position in range(0, len(data), 7):
        damaged = bytearray(data)
        damaged[position] ^= 0x10
        try:
            assert wrap.unwrap(bytes(damaged), PW) == SEED  # e.g. inside the program version
        except I8stError:
            pass


def altered(**changes):
    data = wrap.wrap(SEED, PW, params=FAST)
    parsed = envelope.parse(data)
    header = canonical_json.dump({**parsed.header, **changes})
    return b"I8ST" + len(header).to_bytes(4, "big") + header + parsed.payload


@pytest.mark.parametrize("change, key", [
    ({"format": 2}, "newer-format"), ({"format": "1"}, "header"), ({"type": "x"}, "header"),
    ({"salt": "00"}, "header"), ({"salt": 5}, "header"), ({"key_encoding": "base64"}, "header"),
    ({"payload_length": 5}, "truncated"), ({"created": "ieri"}, "json"), ({"program": []}, "header"),
    ({"params": {**FAST, "memory_kib": 2**40}}, "kdf"),
])
def test_altered_headers(change, key):
    with pytest.raises(I8stError) as error:
        envelope.parse(altered(**change))
    assert error.value.key == key


def test_unknown_header_keys_are_ignored():
    assert wrap.unwrap(altered(future="x"), PW) == SEED


def test_seed_file():
    parsed = seedfile.parse(SEED.content)
    assert parsed.words == WORDS_12 and parsed.fingerprint == "73c5da0a"  # value known to every wallet
    value = json.loads(SEED.content)
    assert seedfile.parse(json.dumps({k: v for k, v in value.items() if k != "fingerprint"}).encode())
    for change, error in (({"fingerprint": "00000000"}, VerifyError), ({"words": ["abandon"] * 12}, VerifyError),
                          ({"words": [1] * 12}, CorruptError), ({"word_count": 24}, CorruptError),
                          ({"wordlist": "x"}, CorruptError), ({"format": 2}, I8stError)):
        with pytest.raises(error):
            seedfile.parse(json.dumps({**value, **change}).encode())


def test_opening_does_not_depend_on_where_the_program_is_started(tmp_path, monkeypatch):
    """In the current folder there can be anything, even with the name of what is in the backup: a link, a folder, a file."""
    data = {kind: pack.pack(Entry("foto.png", b"contenuto"), "x", kind) for kind in ("7z", "zip")}
    (tmp_path / "altrove").mkdir()
    for number, prepare in enumerate((lambda path: path.symlink_to("/etc"), lambda path: path.symlink_to(path), lambda path: path.mkdir(), lambda path: path.write_bytes(b""),
                                      lambda path: path.symlink_to(path.parent), lambda path: None)):
        folder = tmp_path / str(number)
        folder.mkdir()
        prepare(folder / "foto.png")
        monkeypatch.chdir(folder)
        for kind in data:
            assert pack.unpack(data[kind], "x") == Entry("foto.png", b"contenuto"), (number, kind)
            assert pack.pack(Entry("foto.png", b"altro"), "x", kind)
    monkeypatch.chdir(tmp_path / "altrove")
    (tmp_path / "altrove").rmdir()  # not even the folder is there any more
    for kind in data:
        assert pack.unpack(data[kind], "x").content == b"contenuto" and pack.pack(Entry("a", b"b"), "x", kind)


@pytest.mark.parametrize("name", ["A:foto.png", "z:", "C:\\x"])
def test_names_that_are_a_disk_for_another_system(name):
    with pytest.raises(UsageError, match="nome non valido"):
        pack.pack(Entry(name, b"x"), "x")
