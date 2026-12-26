"""Computes the project's own vectors with this implementation (Test Vectors, sections 4 to 7).

Prints one JSON object. The Node implementation in `crosscheck/` prints the same
structure: a value is accepted only when both agree (R-TEST-11).
"""

import hashlib
import io
import itertools
import json
import unicodedata
from pathlib import Path

from PIL import Image
from replay_records import replay

from ital8_seed_tools.base.errors import CorruptError
from ital8_seed_tools.layers import archive, detect, envelope, kdf, pack, png, recipe, seedfile, stego, stego_old
from ital8_seed_tools.layers.keystream import pieces
from ital8_seed_tools.seed import extract

VECTORS = Path(__file__).resolve().parent.parent / "vectors"
DATA = bytes(range(32)).hex()
SALT = bytes(range(16))
TIME = "2026-12-19T00:00:00Z"
PROGRAM = {"commit": "0" * 40, "name": "ital8-seed-tools", "version": "0.0.0"}
PW_INNER = "abandon ability able about above absent absorb abstract"
PW_STEGO = "photo hidden layer test"
PW_ACCENTS = b"perch\xc3\xa9 cos\xc3\xac".decode()
PAYLOAD = b"I8STtest"
WIDTH, HEIGHT = 80, 50
WIDTH_2, HEIGHT_2 = 240, 200
KDF = {
    "KDF-A-FAST": ("argon2id", {"memory_kib": 8192, "passes": 1, "lanes": 1, "version": 19}),
    "KDF-A-DEF": ("argon2id", {"memory_kib": 2097152, "passes": 1, "lanes": 4, "version": 19}),
    "KDF-S-FAST": ("scrypt", {"log2_n": 10, "r": 8, "p": 1}),
    "KDF-S-DEF": ("scrypt", {"log2_n": 21, "r": 8, "p": 1}),
}
LABELS = ["G1-kernel", "G2-hwrng", "F1-testo", "F1-tasti", "F3-dadi", "F3-dadi-virtuali", "G3-hwrng"]
PASSWORD_LABELS = ["G1-kernel", "G2-hwrng", "F3-dadi"]
SEED_FIELDS = ["line", "key", "entropy12", "words12", "entropy24", "words24"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def played() -> list[dict]:
    return [{"label": label, "data": DATA} for label in LABELS]


def skipped() -> list[dict]:
    return [{"label": label + "-saltato", "data": ""} if label.startswith("F") else {"label": label[:3] + "kernel", "data": DATA}
            for label in LABELS]


def more_dice() -> list[dict]:
    """One has gone back to the dice: the last three records again, after all the others (R-F3-3)."""
    return [*played(), *played()[-3:]]


def generation() -> dict:
    by_hand, nothing, twice = (replay({"kind": "seed", "records": records}) for records in (played(), skipped(), more_dice()))
    reduced = replay({"kind": "password", "records": [{"label": label, "data": DATA} for label in PASSWORD_LABELS]})
    return {
        "GEN-ACC-1": {field: by_hand[field] for field in SEED_FIELDS},
        "GEN-ACC-2": {field: nothing[field] for field in SEED_FIELDS},
        "GEN-ACC-3": {field: twice[field] for field in SEED_FIELDS},
        "GEN-PWD-1": {"okm": by_hand["okm_words"], "words": by_hand["password_words"]},
        "GEN-PWD-2": {"line": reduced["line"], "key": reduced["key"], "okm": reduced["okm_words"], "words": reduced["password_words"]},
        "GEN-PWD-3": {"okm": by_hand["okm_code"], "code": by_hand["password_code"]},
        "GEN-PWD-4": {"okm": reduced["okm_code"], "code": reduced["password_code"]},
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
        {**recipe.stego_layer(b"png-lsb-perm", "foto.png"), "method_version": 1, "params": stego_old.PARAMS},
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
        **{name: packed(file) for name, file in (("PACK-1", "pack-1.7z"), ("PACK-2", "pack-2.zip"))},
        "PACK-3": carried("open-1.zip"),
    }


def carried(file: str) -> dict:
    data = (VECTORS / file).read_bytes()
    entry = pack.unpack(data)
    return {"entry": entry.name, "sha256": sha256(entry.content), "open": detect.layer_of(data) == detect.OPEN_ZIP}


def packed(file: str) -> dict:
    data = (VECTORS / file).read_bytes()
    entry = pack.unpack(data, PW_ACCENTS)
    try:
        pack.unpack(data, unicodedata.normalize("NFKD", PW_ACCENTS))
        refused = False
    except CorruptError:
        refused = True
    return {"entry": entry.name, "sha256": sha256(entry.content), "nfkd_rejected": refused}


def cover(alpha: bool = False, width: int = WIDTH, height: int = HEIGHT) -> bytes:
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            pixels += bytes([(7 * x + 13 * y) % 256, (11 * x + 3 * y) % 256, x * y % 256])
            if alpha:
                pixels.append((5 * x + 9 * y) % 256)
    return saved(Image.frombytes("RGBA" if alpha else "RGB", (width, height), bytes(pixels)))


def saved(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def rejected(image: bytes) -> bool:
    try:
        stego.reveal(image, "wrong password")
        return False
    except CorruptError:
        return True


def hidden_by_version_1(image: bytes, payload: bytes, key: bytes) -> bytes:
    """The program no longer writes this way; whoever has such an image must still be able to open it."""
    opened = Image.open(io.BytesIO(image))
    pixels, channels = bytearray(opened.tobytes()), len(opened.mode)
    stream = len(payload).to_bytes(4, "big") + payload
    bits = f"{int.from_bytes(stream, 'big'):0{8 * len(stream)}b}"
    for bit, place in zip(bits, stego_old.order(key, opened.width * opened.height * 3)):
        offset = place // 3 * channels + place % 3
        pixels[offset] = pixels[offset] & 0xFE | int(bit)
    return saved(Image.frombytes(opened.mode, opened.size, bytes(pixels)))


def version_1(alpha: bool) -> dict:
    picture = png.read(cover(alpha))
    salt = stego_old.salt_of(picture)
    key = stego_old.key_of(picture, PW_STEGO)
    word = int.from_bytes(next(pieces(key, 4)), "big")
    image = hidden_by_version_1(cover(alpha), PAYLOAD, key)
    result = {
        "salt": salt.hex(), "key": key.hex(), "keystream4": word.to_bytes(4, "big").hex(), "first_word": word,
        "order": list(itertools.islice(stego_old.order(key, len(picture.values)), 16)),
        "stego_sha256": sha256(png.read(image).values), "payload": stego.reveal(image, PW_STEGO).decode(),
    }
    if alpha:
        alphas = [Image.open(io.BytesIO(data)).tobytes()[3::4] for data in (cover(True), image)]
        return {**result, "alpha_unchanged": alphas[0] == alphas[1]}
    return {**result, "wrong_password_rejected": rejected(image)}


def version_2() -> dict:
    """Without coins, so that it can be done again on paper: only the first values are changed, as few as they can be."""
    picture = png.read(cover(False, WIDTH_2, HEIGHT_2))
    salt, key = stego.salt_of(picture), stego.key_of(picture, PW_STEGO)
    found = stego.sums(picture, key, {})
    changed = to_change(key, found, len(PAYLOAD).to_bytes(4, "big") + PAYLOAD)
    for index in changed:
        picture.values[index] ^= 1
    image = png.write(picture)
    return {"salt": salt.hex(), "key": key.hex(), "pieces": [piece.hex() for piece in itertools.islice(pieces(key, 64), 3)],
            "sums": b"".join(block.to_bytes(64, "big") for block in found).hex(), "changed": changed, "stego_sha256": sha256(picture.values),
            "payload": stego.reveal(image, PW_STEGO).decode(), "wrong_password_rejected": rejected(image)}


def to_change(key: bytes, found: list[int], content: bytes) -> list[int]:
    """The first values of the first block whose pieces, cut to the length of the content, are independent: one way only is left."""
    bits, solved = 8 * len(content), {}
    missing = found[0] >> 512 - bits ^ int.from_bytes(content, "big")
    for number, piece in enumerate(itertools.islice(pieces(key, 64), len(found), None)):
        if len(solved) == bits:
            break
        if number % len(found) == 0:
            rest, which = int.from_bytes(piece[: len(content)], "big"), {number}
            while rest and rest.bit_length() in solved:
                rest, which = rest ^ solved[rest.bit_length()][0], which ^ solved[rest.bit_length()][1]
            if rest:
                solved[rest.bit_length()] = rest, which
    chosen: set[int] = set()
    while missing:
        missing, chosen = missing ^ solved[missing.bit_length()][0], chosen ^ solved[missing.bit_length()][1]
    return [number // 21 * 24 + number % 21 + 3 for number in sorted(chosen)]


def orders() -> dict:
    key = bytes(range(32))
    return {"ORDER-1": list(stego_old.order(key, 40)),
            "ORDER-2": list(itertools.islice(stego_old.order(key, 3_000_000_000), 8))}


def everything() -> dict:
    keys = {name: kdf.derive(*value, PW_INNER, SALT).hex() for name, value in KDF.items()}
    keys["KDF-A-NFKD"] = kdf.derive(*KDF["KDF-A-FAST"], PW_ACCENTS, SALT).hex()
    accents = stego_old.key_of(png.read(cover()), PW_ACCENTS)
    return {**generation(), "KDF": keys, **files(), "STEGO-1": version_1(False),
            "STEGO-3": version_1(True), "STEGO-4": {"key": accents.hex()}, "STEGO-5": version_2(), **orders()}


def accepted() -> dict:
    """The values stored in `vectors/`, in the same structure."""
    gen, keys, files_, hidden = (json.loads((VECTORS / f"{name}.json").read_text("utf-8")) for name in ("gen", "kdf", "files", "stego"))
    computed = everything_keys()
    stored = {**gen["vectors"], "KDF": {name: v["key"] for name, v in keys["vectors"].items()}, **files_, **hidden}
    return {name: {k: stored[name][k] for k in fields} if fields else stored[name] for name, fields in computed.items()}


def everything_keys() -> dict:
    """The fields that both implementations print, vector by vector; None for a bare list."""
    layout = {
        "GEN-ACC-1": " ".join(SEED_FIELDS), "GEN-ACC-2": " ".join(SEED_FIELDS), "GEN-ACC-3": " ".join(SEED_FIELDS), "GEN-PWD-1": "okm words",
        "GEN-PWD-2": "line key okm words", "GEN-PWD-3": "okm code", "GEN-PWD-4": "okm code", "KDF": " ".join([*KDF, "KDF-A-NFKD"]), "ENV-1": "header_length envelope sha256",
        "SEEDJSON-1": "json sha256 fingerprint", "WRAP-1": "entry sha256", "PACK-1": "entry sha256 nfkd_rejected",
        "PACK-2": "entry sha256 nfkd_rejected", "PACK-3": "entry sha256 open", "RECIPE-1": "json sha256",
        "STEGO-1": "salt key keystream4 first_word order stego_sha256 payload wrong_password_rejected",
        "STEGO-3": "salt key keystream4 first_word order stego_sha256 payload alpha_unchanged",
        "STEGO-4": "key", "STEGO-5": "salt key pieces sums changed stego_sha256 payload wrong_password_rejected", "ORDER-1": "", "ORDER-2": "",
    }
    return {name: fields.split() or None for name, fields in layout.items()}


def write_fixed_files() -> None:
    """7z and AES zip add random values: these files are written once, then kept."""
    key = kdf.derive(*KDF["KDF-A-FAST"], PW_INNER, SALT).hex()
    text = archive.Entry("prova.txt", b"ital8-seed-tools")
    for file, data in (("wrap-1.7z", archive.write_7z(archive.Entry("seed.json", seed_json()), key)),
                       ("pack-1.7z", pack.pack(text, PW_ACCENTS, "7z")), ("pack-2.zip", pack.pack(text, PW_ACCENTS, "zip")), ("open-1.zip", pack.carry(text))):
        if not (VECTORS / file).exists():
            (VECTORS / file).write_bytes(data)


if __name__ == "__main__":
    write_fixed_files()
    print(json.dumps(everything(), indent=1, ensure_ascii=False))
