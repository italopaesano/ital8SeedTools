"""Test vectors and round trip on this machine (`i8st-check --vettori`, R-CLI-7)."""

import hashlib
import json
from importlib.resources import files
from itertools import islice
from pathlib import Path

from ..layers import archive, canonical_json, detect, envelope, fingerprint, kdf, pack, png, recipe, seedfile, stego, wrap
from ..layers.archive import Entry
from ..seed import extract, password, pool
from ..seed.generation import LABEL as SEED_LABEL


def folder():
    """Inside the installed package, or at the root of the sources."""
    installed = files("ital8_seed_tools").joinpath("vectors")
    return installed if installed.is_dir() else Path(__file__).resolve().parents[3] / "vectors"


def _load(name: str) -> dict:
    return json.loads(folder().joinpath(name).read_text("utf-8"))


def _gathered(case: dict) -> tuple[bytes, pool.Pool]:
    """The label of the pool of a vector, and the pool itself, with every record inside."""
    label = SEED_LABEL if case["kind"] == "seed" else password.LABEL
    result = pool.Pool(label)
    for record in case["records"]:
        result.add(record["label"], bytes.fromhex(record["data"]))
    return label, result


def official() -> bool:
    ext = _load("ext.json")
    h = bytes.fromhex
    return (
        all(pool.extract(h(v["salt"]), [h(v["ikm"])]) == h(v["prk"]) for v in ext["hkdf_sha256"])
        and all(pool.expand(h(v["prk"]), h(v["info"]), v["length"]) == h(v["okm"]) for v in ext["hkdf_sha256"])
        and all(fingerprint.of_bip32_seed(h(v["seed"])) == v["fingerprint"] for v in ext["bip32_fingerprint"])
        and all(extract.seedqr_digits(v["words"].split()) == v["digits"] for v in ext["seedqr"])
    )


def generation() -> bool:
    for case in _load("gen.json")["vectors"].values():
        label, gathered = _gathered(case)
        line = [pool.encode_record(record["label"], bytes.fromhex(record["data"])) for record in case["records"]]
        if case["line"] != b"".join(line).hex() or case["key"] != pool.extract(label, line).hex():
            return False
        if given := [kind for kind in (password.WORDS, password.CODE) if kind in case]:
            right = all(case[kind] == password.drawn(gathered, kind) for kind in given)
        else:
            right = all(case[f"words{count}"] == " ".join(extract.words(gathered, count)) for count in extract.WORD_COUNTS)
        if not right:
            return False
    return True


def key_derivation() -> bool:
    data = _load("kdf.json")
    salt = bytes.fromhex(data["salt"])
    return all(kdf.derive(v["kdf"], v["params"], v["password"], salt).hex() == v["key"] for v in data["vectors"].values())


def _sha256(data: bytes | bytearray) -> str:
    return hashlib.sha256(data).hexdigest()


def _packed(case: dict) -> bool:
    data = folder().joinpath(case["file"]).read_bytes()
    entry = pack.unpack(data, case.get("password", ""))
    return (entry.name == case["entry"] and _sha256(entry.content) == case["sha256"]
            and (detect.layer_of(data) == detect.OPEN_ZIP) == case.get("open", False))


def file_formats() -> bool:
    data = _load("files.json")
    env = data["ENV-1"]
    salt = bytes.fromhex(env["salt"])
    built = envelope.build(bytes.fromhex(env["payload"]), env["kdf"], env["params"], salt, env["created"], env["program"])
    seed = seedfile.build(data["SEEDJSON-1"]["words"].split(), env["created"], env["program"])
    key = kdf.derive(env["kdf"], env["params"], data["WRAP-1"]["password"], salt).hex()
    inner = archive.read_7z(folder().joinpath(data["WRAP-1"]["file"]).read_bytes(), key)
    block = data["RECIPE-1"]["json"]
    parsed = recipe.parse(f"```{recipe.INFO_STRING}\n{block}\n```".encode())
    return (
        built.hex() == env["envelope"]
        and _sha256(seed) == data["SEEDJSON-1"]["sha256"]
        and inner == Entry(seedfile.NAME, seed)
        and parsed.to_json().decode() == block
        and _sha256(block.encode()) == data["RECIPE-1"]["sha256"]
        and all(_packed(data[name]) for name in ("PACK-1", "PACK-2", "PACK-3"))
    )


def steganography() -> bool:
    data = _load("stego.json")
    expected, password_ = data["STEGO-1"], data["password"]
    pixels = bytearray(v for y in range(data["height"]) for x in range(data["width"])
                       for v in ((7 * x + 13 * y) % 256, (11 * x + 3 * y) % 256, x * y % 256))
    picture = png.Picture(data["width"], data["height"], 3, pixels, b"", {})
    salt = stego.derive_salt(picture)
    key = stego.derive_key(password_, salt)
    order_key = bytes.fromhex(data["order_key"])
    payload = expected["payload"].encode()

    def first(key: bytes, total: int, count: int) -> list[int]:
        return list(islice(stego.carrier_order(key, total), count))

    computed = [salt.hex(), key.hex(), first(key, picture.carriers, 16)]
    stego.embed(picture, payload, password_)
    return (
        computed == [expected["salt"], expected["key"], expected["order"]]
        and _sha256(picture.pixels) == expected["stego_sha256"]
        and stego.extract(picture, password_) == payload
        and stego.derive_key(data["accents"], salt).hex() == data["STEGO-4"]["key"]
        and first(order_key, 40, 40) == data["ORDER-1"]
        and first(order_key, 3_000_000_000, 8) == data["ORDER-2"]
    )


def round_trip() -> bool:
    words = extract.words_from_entropy(bytes(32))
    entry = Entry(seedfile.NAME, seedfile.build(words))
    light = {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
    opened = wrap.unwrap(wrap.wrap(entry, "prova", params=light), "prova")
    return seedfile.parse(opened.content).words == words and canonical_json.load_object(opened.content)["word_count"] == 24


TESTS = (official, generation, key_derivation, file_formats, steganography, round_trip)
