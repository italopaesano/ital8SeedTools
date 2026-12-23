"""Computes the project's own vectors with this implementation (Test Vectors, sections 4 to 7).

Prints one JSON object. The Node implementation in `crosscheck/` prints the same
structure: a value is accepted only when both agree (R-TEST-11).
"""

import hashlib
import io
import json
from pathlib import Path

from PIL import Image
from replay_records import replay

from ital8_seed_tools import archive, canonical_json, envelope, extract, kdf, png, recipe, seedfile, stego
from ital8_seed_tools.errors import CorruptError

VECTORS = Path(__file__).resolve().parent.parent / "vectors"
DATA = bytes(range(32)).hex()
SALT = bytes(range(16))
TIME = "2026-12-19T00:00:00Z"
PROGRAM = {"commit": "0" * 40, "name": "ital8-seed-tools", "version": "0.0.0"}
PW_INNER = "abandon ability able about above absent absorb abstract"
PW_STEGO = "photo hidden layer test"
KDF = {
    "KDF-A-FAST": ("argon2id", {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}),
    "KDF-A-DEF": ("argon2id", {"memory_kib": 2097152, "passes": 1, "lanes": 4, "version": 19}),
    "KDF-S-FAST": ("scrypt", {"log2_n": 10, "r": 8, "p": 1}),
    "KDF-S-DEF": ("scrypt", {"log2_n": 21, "r": 8, "p": 1}),
}
LABELS = ["F1-testo", "F1-tasti", "G1-kernel", "F2-griglia", "F2-clic", "F2-moto", "G2-hwrng", "F3-dadi-completi", "G3-hwrng"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def generation() -> dict:
    def run(kind, labels, count=0):
        return replay({"kind": kind, "word_count": count, "records": [{"label": l, "data": DATA} for l in labels]})

    long, short = run("seed", LABELS, 24), run("seed", LABELS, 12)
    reduced = run("password", ["G1-kernel", "G2-hwrng", "F3-dadi-completi"])
    return {
        "GEN-ACC-1": {"states": long["states"], "okm": long["okm"], "words": long["words"]},
        "GEN-ACC-2": {"states": short["states"], "okm16": short["okm"][:32], "words": short["words"]},
        "GEN-PWD-1": {"okm": long["password_okm"], "words": long["password"]},
        "GEN-PWD-2": {"states": reduced["states"], "okm": reduced["password_okm"], "words": reduced["password"]},
    }


def seed_json() -> bytes:
    return seedfile.build(extract.words_from_entropy(b"\x7f" * 32), TIME, PROGRAM)


def files() -> dict:
    name, params = KDF["KDF-A-FAST"]
    whole = envelope.build(bytes(range(16)), name, params, SALT, TIME, PROGRAM)
    seed = seed_json()
    key = kdf.derive(name, params, PW_INNER, SALT).hex()
    wrapped = archive.read_7z((VECTORS / "wrap-1.7z").read_bytes(), key)
    chain = [
        recipe.layer("7z-outer", b"7z-outer", "backup.7z"),
        {**recipe.stego_layer(b"png-lsb-perm", "foto.png")},
        recipe.layer("envelope", b"envelope", "busta.i8st", kdf=name, params=params),
        recipe.layer("7z-inner", b"7z-inner"),
        recipe.layer("seed-json"),
    ]
    block = recipe.Recipe(chain, TIME, {**PROGRAM, "flake_lock_sha256": "0" * 64}).to_json()
    return {
        "ENV-1": {"header_length": int.from_bytes(whole[4:8], "big"), "envelope": whole.hex(), "sha256": sha256(whole)},
        "SEEDJSON-1": {"json": seed.decode(), "sha256": sha256(seed), "fingerprint": seedfile.parse(seed).fingerprint},
        "WRAP-1": {"entry": wrapped.name, "sha256": sha256(wrapped.content)},
        "RECIPE-1": {"json": block.decode(), "sha256": sha256(block)},
    }


def cover(alpha: bool) -> bytes:
    pixels = bytearray()
    for y in range(64):
        for x in range(64):
            pixels += bytes([(7 * x + 13 * y) % 256, (11 * x + 3 * y) % 256, x * y % 256])
            if alpha:
                pixels.append((5 * x + 9 * y) % 256)
    output = io.BytesIO()
    Image.frombytes("RGBA" if alpha else "RGB", (64, 64), bytes(pixels)).save(output, "PNG")
    return output.getvalue()


def steganography(alpha: bool) -> dict:
    payload = b"I8STtest"
    picture = png.read(cover(alpha))
    salt = stego.derive_salt(picture)
    key = stego.derive_key(PW_STEGO, salt)
    order = stego.carrier_order(key, picture.carriers)
    word = next(stego.keystream(key))
    first = [next(order) for _ in range(16)]
    stego.embed(picture, payload, PW_STEGO)
    image = png.read(png.write(picture)[0])
    result = {
        "salt": salt.hex(), "key": key.hex(), "keystream4": word.to_bytes(4, "big").hex(), "first_word": word,
        "order": first, "stego_sha256": sha256(stego.carrier_values(image)),
        "payload": stego.extract(image, PW_STEGO).decode(),
    }
    if alpha:
        result["alpha_unchanged"] = image.pixels[3::4] == png.read(cover(True)).pixels[3::4]
    else:
        try:
            stego.extract(image, "wrong password")
            result["wrong_password_rejected"] = False
        except CorruptError:
            result["wrong_password_rejected"] = True
    return result


def everything() -> dict:
    keys = {name: kdf.derive(*value, PW_INNER, SALT).hex() for name, value in KDF.items()}
    return {**generation(), "KDF": keys, **files(), "STEGO-1": steganography(False), "STEGO-3": steganography(True)}


if __name__ == "__main__":
    fixed = VECTORS / "wrap-1.7z"
    if not fixed.exists():  # 7z adds random values: written once, then kept
        key = kdf.derive(*KDF["KDF-A-FAST"], PW_INNER, SALT).hex()
        fixed.write_bytes(archive.write_7z(archive.Entry("seed.json", seed_json()), key))
    print(json.dumps(everything(), indent=1, ensure_ascii=False))
