import io
import struct

import pytest
from PIL import Image, ImageOps
from samples import chunk, noise, picture, raw_png

from ital8_seed_tools.base.errors import CorruptError, I8stError, UsageError
from ital8_seed_tools.layers import cover, png, stego

PAYLOAD = b"I8ST" + noise(700, seed=7)
PW = "photo hidden layer test"


def pixels(data):
    return Image.open(io.BytesIO(data)).tobytes()


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_round_trip(mode):
    cover = picture(mode=mode)
    image, lost = stego.hide(cover, PAYLOAD, PW)
    assert stego.reveal(image, PW) == PAYLOAD
    before, after = pixels(cover), pixels(image)
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    assert all(before[i] ^ after[i] == 1 for i in changed)  # only least significant bits
    assert len(changed) <= stego.bits_needed(len(PAYLOAD))
    if mode == "RGBA":
        assert before[3::4] == after[3::4]  # alpha untouched
    assert lost == []


def test_wrong_password():
    image, _ = stego.hide(picture(), PAYLOAD, PW)
    for wrong in ("wrong password", PW + " ", ""):
        with pytest.raises(CorruptError) as error:
            stego.reveal(image, wrong)
        assert error.value.key == "nothing-hidden"
    with pytest.raises(CorruptError):
        stego.reveal(picture(), PW)  # nothing hidden at all


def test_capacity_is_exact():
    needed = stego.min_pixels(len(PAYLOAD))
    assert stego.bits_needed(len(PAYLOAD)) * 100 <= needed * 3 and stego.bits_needed(len(PAYLOAD)) * 100 > (needed - 1) * 3
    stego.hide(picture(needed, 1), PAYLOAD, PW)
    with pytest.raises(UsageError) as error:
        stego.hide(picture(needed - 1, 1), PAYLOAD, PW)
    assert error.value.key == "image-too-small" and str(needed) in str(error.value)


def test_settings_only_make_the_limit_stricter():
    assert stego.min_pixels(700, 10) == stego.min_pixels(700)
    assert stego.min_pixels(700, 10**7) == 10**7
    with pytest.raises(UsageError):
        stego.hide(picture(), PAYLOAD, PW, stricter=10**7)


def test_order_is_a_permutation():
    order = list(stego.carrier_order(bytes(range(32)), 5000))
    assert sorted(order) == list(range(5000)) and order != sorted(order)


def test_order_matches_the_textbook_shuffle():
    # The text of the specification, written with the full array.
    key, total = bytes(range(32)), 3000
    words = stego.keystream(key)

    def uniform(n):
        while True:
            w = next(words)
            if w < 2**32 // n * n:
                return w % n

    order = list(range(total))
    for i in range(total):
        j = i + uniform(total - i)
        order[i], order[j] = order[j], order[i]
    assert list(stego.carrier_order(key, total)) == order


def test_capacity_is_one_percent():
    assert [stego.capacity(n) for n in (12288, 100, 99)] == [122, 1, 0]


def test_longest_length_accepted_by_the_reader():
    # Lengths up to the 1 % limit reach the check of the leading bytes; longer ones never do.
    image = png.read(picture(110, 100))  # 33000 carriers, at most 330 bits, 37 bytes
    key = stego.derive_key(PW, stego.derive_salt(image))
    seen = []
    original = stego.layer_of
    for length in (37, 38):
        order = stego.carrier_order(key, image.carriers)
        for bit in range(32):
            offset = next(order)
            image.pixels[offset] = image.pixels[offset] & 0xFE | length >> (31 - bit) & 1
        stego.layer_of = lambda payload: seen.append(len(payload))
        try:
            with pytest.raises(CorruptError):
                stego.extract(image, PW)
        finally:
            stego.layer_of = original
    assert seen == [37]


def test_keystream_is_big_endian():
    # RFC 8439, appendix A.1, vector 1: zero key, zero nonce, counter 0 -> 76 b8 e0 ad ...
    assert next(stego.keystream(bytes(32))) == 0x76B8E0AD


def test_biased_words_are_rejected(monkeypatch):
    # With 3 positions left the word 2^32 - 1 is skipped; with 2 left it is fair, and odd.
    monkeypatch.setattr(stego, "keystream", lambda key: iter([2**32 - 1, 5, 2**32 - 1, 0]))
    assert list(stego.carrier_order(b"", 3)) == [2, 0, 1]


def test_alpha_does_not_enter_the_salt():
    rgba = Image.open(io.BytesIO(picture(30, 20, "RGBA")))
    buffer = io.BytesIO()
    rgba.convert("RGB").save(buffer, "PNG")
    colours = png.read(buffer.getvalue())
    assert stego.derive_salt(png.read(picture(30, 20, "RGBA"))) == stego.derive_salt(colours)


def test_unknown_payloads_are_refused():
    with pytest.raises(UsageError):
        stego.hide(picture(), b"unknown content", PW)


@pytest.mark.parametrize("mode", ["L", "P", "LA"])
def test_other_colour_types_are_refused(mode):
    with pytest.raises(UsageError) as error:
        stego.hide(picture(mode=mode), PAYLOAD, PW)
    assert error.value.key == "image-type"


def test_16_bit_images_are_refused():
    rows = (b"\0" + noise(500 * 6)) * 420
    data = raw_png(500, 420, 16, 2, rows)
    assert Image.open(io.BytesIO(data)).mode == "RGB"  # Pillow alone would not notice
    with pytest.raises(UsageError) as error:
        stego.hide(data, PAYLOAD, PW)
    assert error.value.key == "image-type"


def test_animated_and_colour_key_images_are_refused():
    rows = (b"\0" + noise(1500)) * 420
    for extra, key in ((chunk(b"acTL", struct.pack(">II", 1, 0)), "image-animated"),
                       (chunk(b"tRNS", bytes(6)), "image-transparent-colour")):
        with pytest.raises(UsageError) as error:
            stego.hide(raw_png(500, 420, 8, 2, rows, extra), PAYLOAD, PW)
        assert error.value.key == key


def test_interlaced_images_are_read():
    # One Adam7 pass holds a 1 x 1 image: enough to prove that the reader accepts the flag.
    assert png.read(raw_png(1, 1, 8, 2, b"\0abc", interlace=1)).pixels == b"abc"


def test_metadata_are_copied():
    info = chunk(b"gAMA", struct.pack(">I", 45455)) + chunk(b"pHYs", struct.pack(">IIB", 3780, 3780, 1))
    info += chunk(b"tEXt", b"Comment\0una foto") + chunk(b"tIME", bytes([7, 234, 12, 19, 1, 2, 3]))
    info += chunk(b"bKGD", bytes(6)) + chunk(b"prVt", b"private")
    cover = raw_png(500, 420, 8, 2, (b"\0" + noise(1500)) * 420, info)
    image, lost = stego.hide(cover, PAYLOAD, PW)
    assert lost == []
    result = Image.open(io.BytesIO(image))
    assert result.text == {"Comment": "una foto"} and result.info["gamma"] == 0.45455
    assert b"ital8" not in image.lower() and b"i8st" not in image.lower()


def test_metadata_that_cannot_be_copied_are_declared():
    aspect_only = chunk(b"pHYs", struct.pack(">IIB", 2, 1, 0))  # Pillow drops it
    cover = raw_png(500, 420, 8, 2, (b"\0" + noise(1500)) * 420, aspect_only)
    assert stego.hide(cover, PAYLOAD, PW)[1] == ["pHYs"]


def test_damaged_images():
    good = picture(60, 60)
    for bad in (good[:20], good[:-300], good[:60] + b"\0" * 50 + good[110:], b"\x89PNG\r\n\x1a\n"):
        with pytest.raises(CorruptError):
            png.read(bad)
    with pytest.raises(UsageError):
        png.read(b"GIF89a")
    with pytest.raises(UsageError):
        png.read(raw_png(20000, 20000, 8, 2, b""))


def jpeg(width=700, height=500, orientation=1, mode="RGB", **options):
    image = Image.frombytes("RGB", (width, height), noise(width * height * 3)).convert(mode)
    exif, output = Image.Exif(), io.BytesIO()
    exif[274], exif[271] = orientation, "Fotocamera"
    image.save(output, "JPEG", exif=exif, quality=92, **options)
    return output.getvalue()


@pytest.mark.parametrize("mode", ["RGB", "L", "CMYK"])
def test_a_photograph_becomes_a_png(mode):
    """The same picture, upright, and nothing about where it comes from (R-STEGO-7)."""
    photo = jpeg(orientation=6, mode=mode, icc_profile=b"profilo")
    assert cover.look(photo) == cover.Look(500, 700, True)
    made = cover.prepare(photo)
    assert cover.look(made) == cover.Look(500, 700, False) and b"Fotocamera" in photo and b"Fotocamera" not in made
    assert (b"iCCP" in made) == (mode == "RGB")  # the profile of another kind of colours would be wrong
    upright = ImageOps.exif_transpose(Image.open(io.BytesIO(photo))).convert("RGB")
    assert png.read(made).pixels == upright.tobytes()
    image, lost = stego.hide(made, PAYLOAD, "pw")
    assert stego.reveal(image, "pw") == PAYLOAD and lost == []


def test_a_jpeg_would_lose_what_it_hides():
    """The reason for the copy: even at the highest quality the bits do not survive."""
    image, _ = stego.hide(cover.prepare(jpeg()), PAYLOAD, "pw")
    again = io.BytesIO()
    Image.open(io.BytesIO(image)).save(again, "JPEG", quality=100, subsampling=0)
    with pytest.raises(CorruptError):
        stego.reveal(cover.prepare(again.getvalue()), "pw")


def test_covers_refused_at_first_sight():
    whole = picture(300, 200)
    assert cover.look(whole) == cover.Look(300, 200, False) and cover.prepare(whole) is whole
    for bad, needed, key in ((b"GIF89a", 0, "not-cover"), (whole, 60001, "image-too-small"), (jpeg(), 350001, "image-too-small"), (jpeg()[:60], 0, "image")):
        with pytest.raises(I8stError) as refusal:
            cover.look(bad, needed)
        assert refusal.value.key == key
    animated = whole[:33] + chunk(b"acTL", bytes(8)) + whole[33:]
    with pytest.raises(UsageError):
        cover.look(animated)
    with pytest.raises(CorruptError):
        cover.prepare(jpeg()[:-20000])
