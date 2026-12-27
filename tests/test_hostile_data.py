"""Whatever a file contains, the program answers with one of its own errors, and shows nothing that a terminal would obey.

A seed can come back from a damaged stick, or from somebody who wants to do harm. Hypothesis invents the files:
when it finds one that breaks something, it reduces it to the smallest and shows it.
"""

import contextlib
import io
import json
import struct
import tomllib
import zlib

from hypothesis import example, given, settings
from hypothesis import strategies as st
from PIL import Image
from samples import FAST, WORDS_12, photograph, picture

from ital8_seed_tools.base.errors import I8stError
from ital8_seed_tools.base.messages import LANGUAGES
from ital8_seed_tools.cli import check
from ital8_seed_tools.cli.show import drawn
from ital8_seed_tools.cli.terminal import numbered
from ital8_seed_tools.layers import canonical_json, chain, cover, envelope, opening, png, recipe, seedfile, stego, wrap
from ital8_seed_tools.layers.archive import Entry
from ital8_seed_tools.system import settings as preferences

SEED = seedfile.build(WORDS_12)
ENVELOPE = wrap.wrap(Entry("seed.json", SEED), "abandon ability able", params=FAST)
CHAIN = [recipe.layer("7z-outer", b"a", "backup.7z"), recipe.stego_layer(b"b", "foto.png"),
         recipe.layer("envelope", b"c", kdf="argon2id", params=dict(FAST), password="words"), recipe.layer("7z-inner", b"d"), recipe.layer("seed-json")]
RECIPE = recipe.Recipe(CHAIN, fingerprint="73c5da0a", location="nel cassetto").to_markdown()

texts = st.text(st.characters(codec=None), max_size=12)  # lone surrogates and control characters too
values = st.recursive(st.none() | st.booleans() | st.integers() | st.floats() | texts | st.sampled_from(["", "x" * 5000, 2**64, -1, "argon2id", "scrypt"]),
                      lambda inner: st.lists(inner, max_size=4) | st.dictionaries(texts, inner, max_size=4), max_leaves=8)


def places(value, before=()):
    """Every field of a JSON value, however deep."""
    if before:
        yield before
    for key, item in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield from places(item, (*before, key))


@st.composite
def altered(draw, original: dict):
    """The same object with one to three fields changed, removed or added."""
    result = json.loads(json.dumps(original))
    for _ in range(draw(st.integers(1, 3))):
        found = list(places(result))
        if not found:
            break
        *path, last = draw(st.sampled_from(found))
        node = result
        for key in path:
            node = node[key]
        action = draw(st.sampled_from(["change", "change", "remove", "add"]))
        if action == "remove":
            del node[last]
        elif action == "add" and isinstance(node, dict):
            node[draw(texts)] = draw(values)
        else:
            node[last] = draw(values)
    return result


def ours():
    return contextlib.suppress(I8stError)


def harmless(shown: str) -> None:
    assert not [c for c in shown if not c.isprintable() and c not in "\n\N{NO-BREAK SPACE}"], repr(shown[:200])


def as_envelope(header: dict, payload: bytes) -> bytes:
    data = json.dumps(header).encode()
    return b"I8ST" + len(data).to_bytes(4, "big") + data + payload


# --- the three files made of JSON ------------------------------------------------------------

@given(altered(json.loads(SEED)))
@example({**json.loads(SEED), "words": ["abandon abandon"] * 12})
@example({**json.loads(SEED), "words": ["\x1b[2J"] * 12})
@example({**json.loads(SEED), "words": ["\ud800"] * 12})
def test_seed_files(value):
    with ours():
        found = seedfile.read(json.dumps(value).encode())
        harmless(numbered(found.words))
        harmless(found.created)
        if not found.problem:
            assert found.words == WORDS_12  # nothing else has these words, this checksum and this fingerprint
            for kind in ("numbers", "words"):
                drawn(found.words, kind)


@given(altered(envelope.parse(ENVELOPE).header), st.binary(max_size=60) | st.just(envelope.parse(ENVELOPE).payload))
def test_envelopes(header, payload):
    with ours():
        found = envelope.parse(as_envelope(header, payload))
        assert found.payload == payload and len(found.salt) == 16
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            harmless(check._envelope(as_envelope(header, payload), None))
        harmless(shown.getvalue())


@given(altered(json.loads(recipe.parse(RECIPE).to_json())))
@example({**json.loads(recipe.parse(RECIPE).to_json()), "layers": [{"type": "envelope", "kdf": "argon2id"}]})
@example({**json.loads(recipe.parse(RECIPE).to_json()), "layers": [{"type": "envelope", "kdf": ["x"], "params": {}}]})
@example({**json.loads(recipe.parse(RECIPE).to_json()), "location": "\ud800"})
def test_recipes(value):
    data = f"```{recipe.INFO_STRING}\n{json.dumps(value)}\n```\n".encode()
    with ours():
        found = recipe.parse(data)
        again = found.to_markdown()
        assert recipe.parse(again) == found
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            harmless(check._recipe(data, None))
        harmless(shown.getvalue())
        harmless(again.decode().partition("```")[0])  # the readable part; the block repeats the data as they are
        for item in found.layers:
            recipe.describe(item)
        with ours():
            opening.whole(ENVELOPE, lambda kind, error: None, found)


@given(st.binary(max_size=80) | st.text(max_size=80).map(str.encode))
@example(b'{"a":' * 5000)
@example(b"9" * 5000)
def test_any_bytes_as_json(data):
    for read in (seedfile.read, canonical_json.load_object, recipe.parse, envelope.parse, lambda d: envelope.parse(b"I8ST" + d),
                 lambda d: recipe.parse(f"```{recipe.INFO_STRING}\n".encode() + d + b"\n```")):
        with ours():
            read(data)


@given(values)
def test_any_date(value):
    with ours():
        assert canonical_json.parse_timestamp(value).utcoffset().total_seconds() == 0


# --- images ------------------------------------------------------------------------------------

SMALL = picture(40, 30)


def chunk(kind: bytes, content: bytes) -> bytes:
    return struct.pack(">I", len(content)) + kind + content + struct.pack(">I", zlib.crc32(kind + content))


@given(st.lists(st.tuples(st.sampled_from([b"tEXt", b"zTXt", b"iTXt", b"iCCP", b"eXIf", b"pHYs", b"gAMA", b"cHRM", b"sRGB", b"tIME", b"bKGD", b"PLTE",
                                           b"sBIT", b"hIST", b"sPLT", b"acTL", b"fcTL", b"fdAT", b"tRNS", b"xxXx", b"IDAT", b"IHDR", b"IEND"]),
                          st.binary(max_size=40) | st.just(b"Chiave\0\0" + zlib.compress(b"valore"))), max_size=4), st.integers(0, 60))
def test_png_images_with_any_metadata(extra, place):
    """The metadata may be anything: either the image is refused, or what it hides comes back."""
    end = 33 if place % 2 else len(SMALL) - 12  # after the header, or before the end
    data = SMALL[:end] + b"".join(chunk(*item) for item in extra) + SMALL[end:]
    with ours():
        assert cover.look(data)[0] == 40
        assert len(cover.reduced(data, 400).values) >= 1200
    with ours():
        found = png.read(data)
        assert png.read(png.write(found)).values == found.values


@given(st.integers(0, len(SMALL) - 1), st.binary(min_size=1, max_size=8), st.booleans())
def test_damaged_png_images(place, new, cut):
    data = SMALL[:place] + new + (b"" if cut else SMALL[place + len(new):])
    with ours():
        cover.look(data)
        cover.reduced(data, 400)
    with ours():
        stego.reveal(data, "x")


def jpeg(exif: bytes = b"") -> bytes:
    output = io.BytesIO()
    Image.frombytes("RGB", (32, 24), bytes(range(256)) * 9).save(output, "JPEG", **({"exif": exif} if exif else {}))
    return output.getvalue()


PHOTOGRAPH = jpeg()
LYING = Image.Exif()
LYING[274] = 6
TURNED = jpeg(LYING.tobytes())


@given(st.sampled_from([PHOTOGRAPH, TURNED]), st.integers(3, 200), st.binary(min_size=1, max_size=12), st.booleans())
def test_damaged_photographs(original, place, new, cut):
    data = original[:place] + new + (b"" if cut else original[place + len(new):])
    with ours():
        width, height = cover.look(data)
        ready = cover.reduced(data, 200)
        assert (ready.width < ready.height) == (width < height)


@given(st.binary(max_size=60))
def test_photographs_with_any_exif(exif):
    with ours():
        data = jpeg(b"Exif\0\0" + exif)
        cover.look(data)
        cover.reduced(data, 200)


# --- settings -------------------------------------------------------------------------------------

@given(st.dictionaries(st.sampled_from(["language", "gui", "stego", "altro"]), values, max_size=4))
def test_settings_with_any_value(data):
    """Whatever somebody writes there, the program starts, with values that it can use."""
    found, warnings = preferences._interpret(data, "settings.toml")
    assert found.theme in preferences.THEMES and found.language in LANGUAGES and 0 <= found.min_pixels <= png.MAX_PIXELS
    for warning in warnings:
        harmless(warning)


@given(st.binary(max_size=60) | st.sampled_from([b"language = 1", b"[gui]\ntheme = []", b"[stego]\nmin_pixels = 1e400", b"gui = 3", b"[[gui]]"]))
def test_settings_files(tmp_path, data):
    path = tmp_path / "settings.toml"
    path.write_bytes(data)
    preferences_paths, preferences.paths = preferences.paths, lambda: [path]
    try:
        assert preferences.load()[0].theme in preferences.THEMES
    finally:
        preferences.paths = preferences_paths
    with contextlib.suppress(ValueError):
        tomllib.loads(data.decode("utf-8", "replace"))


# --- a whole chain, with its bytes changed -----------------------------------------------------------

WHOLE = chain.protect(Entry("seed.json", SEED), "backup", chain.Inner("abandon ability able", params=FAST),
                      chain.Hiding(photograph(), "nascosta"), chain.Container("zip", "foto.png", "debole"))
ANSWERS = {"zip": "debole", "png": "nascosta", "envelope": "abandon ability able"}


@settings(max_examples=max(40, settings().max_examples // 10))  # each one opens a whole chain
@given(st.integers(0, len(WHOLE.data) - 1), st.binary(min_size=1, max_size=20))
def test_a_damaged_backup_never_gives_other_words(place, new):
    data = WHOLE.data[:place] + new + WHOLE.data[place + len(new):]
    with ours():
        found = opening.whole(data, lambda kind, error: None if error else ANSWERS.get(kind, "x"))
        if found.seed and not found.problem:
            assert found.seed.words == WORDS_12


def test_the_examples_are_still_good():
    """If one of these stopped being valid, the tests above would try nothing."""
    assert seedfile.parse(SEED).words == WORDS_12 and envelope.parse(ENVELOPE) and recipe.parse(RECIPE).location == "nel cassetto"
    assert cover.look(TURNED) == (24, 32) and opening.whole(WHOLE.data, lambda kind, _: ANSWERS[kind]).seed.words == WORDS_12

