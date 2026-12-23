"""Test vectors and round trip on this machine (`i8st-check --vettori`, R-CLI-7)."""

import hashlib
import json
from importlib.resources import files
from pathlib import Path

from .. import accumulator, archive, canonical_json, envelope, extract, fingerprint, kdf, password, png, recipe, seedfile, stego, wrap
from ..archive import Entry


def folder():
    """Inside the installed package, or at the root of the sources."""
    installed = files("ital8_seed_tools").joinpath("vectors")
    return installed if installed.is_dir() else Path(__file__).resolve().parents[3] / "vectors"


def _load(name: str) -> dict:
    return json.loads(folder().joinpath(name).read_text("utf-8"))


def _states(case: dict) -> list[str]:
    chain = (accumulator.Accumulator.for_seed(case["word_count"]) if case["kind"] == "seed"
             else accumulator.Accumulator.for_password())
    states = [chain.state.hex()]
    for record in case["records"]:
        chain.absorb(record["label"], bytes.fromhex(record["data"]))
        states.append(chain.state.hex())
    return states


def official() -> bool:
    ext = _load("ext.json")
    h = bytes.fromhex
    return (
        all(extract.hkdf_expand(h(v["prk"]), h(v["info"]), v["length"]) == h(v["okm"]) for v in ext["hkdf_expand_sha256"])
        and all(fingerprint.of_bip32_seed(h(v["seed"])) == v["fingerprint"] for v in ext["bip32_fingerprint"])
        and all(extract.seedqr_digits(v["words"].split()) == v["digits"] for v in ext["seedqr"])
    )


def generation() -> bool:
    for case in _load("gen.json")["vectors"].values():
        states = _states(case)
        last = bytes.fromhex(states[-1])
        words = extract.words_from_state(last, case["word_count"]) if case["expand"] == "seed" else password.words_from_state(last)
        if case["states"] != states or case["words"] != " ".join(words):
            return False
    return True


def key_derivation() -> bool:
    data = _load("kdf.json")
    salt = bytes.fromhex(data["salt"])
    return all(kdf.derive(v["kdf"], v["params"], data["password"], salt).hex() == v["key"] for v in data["vectors"].values())


def file_formats() -> bool:
    data = _load("files.json")
    env = data["ENV-1"]
    built = envelope.build(bytes.fromhex(env["payload"]), env["kdf"], env["params"], bytes.fromhex(env["salt"]),
                           env["created"], env["program"])
    seed = seedfile.build(data["SEEDJSON-1"]["words"].split(), env["created"], env["program"])
    key = kdf.derive(env["kdf"], env["params"], data["WRAP-1"]["password"], bytes.fromhex(env["salt"])).hex()
    inner = archive.read_7z(folder().joinpath("wrap-1.7z").read_bytes(), key)
    block = data["RECIPE-1"]["json"]
    parsed = recipe.parse(f"```{recipe.INFO_STRING}\n{block}\n```".encode())
    return (
        built.hex() == env["envelope"]
        and hashlib.sha256(seed).hexdigest() == data["SEEDJSON-1"]["sha256"]
        and inner == Entry(seedfile.NAME, seed)
        and parsed.to_json().decode() == block
        and hashlib.sha256(block.encode()).hexdigest() == data["RECIPE-1"]["sha256"]
    )


def steganography() -> bool:
    data = _load("stego.json")
    pixels = bytearray(v for y in range(64) for x in range(64)
                       for v in ((7 * x + 13 * y) % 256, (11 * x + 3 * y) % 256, x * y % 256))
    picture = png.Picture(64, 64, 3, pixels, b"", {})
    salt = stego.derive_salt(picture)
    key = stego.derive_key(data["password"], salt)
    order = stego.carrier_order(key, picture.carriers)
    first = [next(order) for _ in range(16)]
    stego.embed(picture, data["payload"].encode(), data["password"])
    return (
        [salt.hex(), key.hex(), first] == [data["salt"], data["key"], data["order"]]
        and hashlib.sha256(picture.pixels).hexdigest() == data["stego_sha256"]
        and stego.extract(picture, data["password"]) == data["payload"].encode()
    )


def round_trip() -> bool:
    words = extract.words_from_entropy(bytes(32))
    entry = Entry(seedfile.NAME, seedfile.build(words))
    light = {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}
    opened = wrap.unwrap(wrap.wrap(entry, "prova", params=light), "prova")
    return seedfile.parse(opened.content).words == words and canonical_json.load_object(opened.content)["word_count"] == 24


TESTS = (official, generation, key_derivation, file_formats, steganography, round_trip)
