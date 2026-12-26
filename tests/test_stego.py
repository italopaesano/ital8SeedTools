"""What is hidden in an image: it comes back, and nobody can tell that it is there (R-STEGO)."""

import io
import math
import struct
from array import array

import pytest
from PIL import Image, ImageOps
from samples import chunk, noise, photograph, picture, raw_png

from ital8_seed_tools.base.errors import CorruptError, UsageError
from ital8_seed_tools.layers import coins, cover, png, stego

PAYLOAD, PW = b"I8ST" + noise(720, seed=7), "photo hidden layer test"
SMALL = b"I8STtest"  # so little that a picture of 200 x 200 is enough
KEY = bytes(range(32))


def saved(image: Image.Image, kind: str = "PNG", **options) -> bytes:
    output = io.BytesIO()
    image.save(output, kind, **options)
    return output.getvalue()


def opened(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def halves(left, right=None) -> bytes:
    """Colours without order, and on the left something else."""
    image = opened(picture(300, 300))
    image.paste(left, (0, 0, 100, 300))
    return saved(image)


# ---- What is hidden comes back --------------------------------------------------------------------------------------

@pytest.mark.parametrize("cover_", [photograph(), picture(1500, 1300, "RGBA"), saved(opened(photograph()), "JPEG", quality=92)],
                         ids=["png", "transparent", "jpeg"])
def test_round_trip(cover_):
    image = stego.hide(stego.prepare(cover_, len(PAYLOAD)), PAYLOAD, PW)
    assert stego.reveal(image, PW) == PAYLOAD and opened(image).mode == "RGB"
    for wrong in ("wrong password", PW + " "):
        with pytest.raises(CorruptError) as error:
            stego.reveal(image, wrong)
        assert error.value.key == "nothing-hidden"


def test_a_copy_that_hides_nothing():
    with pytest.raises(CorruptError) as error:
        stego.reveal(png.write(stego.prepare(picture(200, 200), 8).picture), PW)
    assert error.value.key == "nothing-hidden"


def test_the_reader_follows_the_specification():
    """Section 7 again, word by word and without the program."""
    canvas = stego.prepare(picture(200, 200), len(SMALL))
    stego.embed(canvas, SMALL, KEY)
    width, height, values = canvas.picture.width, canvas.picture.height, canvas.picture.values
    size = width * height // 1500
    stream = coins.stream(KEY).update(bytes(size + 4 * 3 * width * height))
    parities = [0] * (8 * size)
    for y in range(height):
        for x in range(width):
            pixel = y * width + x
            for channel in range(3):
                i = 3 * pixel + channel
                word = int.from_bytes(stream[size + 4 * i : size + 4 * i + 4], "big")
                if pixel % 8:
                    parities[word % (8 * size)] ^= values[i] % 2
    data = bytes(sum(parities[8 * i + j] << 7 - j for j in range(8)) ^ stream[i] for i in range(size))
    assert data == (b"\0\0\0\x08" + SMALL).ljust(size, b"\0")


def test_the_salt_does_not_depend_on_what_is_hidden():
    canvas = stego.prepare(picture(200, 200), len(SMALL))
    before = stego.salt_of(canvas.picture)
    stego.embed(canvas, SMALL, KEY)
    assert stego.salt_of(canvas.picture) == before != stego.salt_of(stego.prepare(picture(200, 200), len(SMALL)).picture)


def test_unknown_payloads_are_refused():
    with pytest.raises(UsageError) as error:
        stego.hide(stego.prepare(picture(200, 200), 8), b"unknown!", PW)
    assert error.value.key == "not-hideable"


# ---- Nobody can tell ------------------------------------------------------------------------------------------------

def test_only_coins_change():
    """Whoever had the original, and made the same copy, would find nothing that a coin alone could not have done."""
    copy = cover.reduced(picture(200, 200), 18_000)
    rounding = coins.Coins(copy.values)
    canvas = stego.Canvas(png.Picture(copy.width, copy.height, rounding.pixels), rounding)
    before = bytes(rounding.pixels)
    stego.embed(canvas, SMALL, KEY)
    changed = [index for index, value in enumerate(before) if value != rounding.pixels[index]]
    assert changed and all(index in rounding.free and index % 24 > 2 and abs(before[index] - rounding.pixels[index]) == 1 for index in changed)
    assert all(abs(max(0, min(255, value)) - rounding.pixels[index]) <= 0.5 + coins.EDGE + 1e-6 for index, value in enumerate(copy.values))


def test_coins_fall_as_often_as_without_a_secret():
    """After something has been hidden each value is up as often as it would have been: neither more nor less (§7)."""
    copy = cover.reduced(picture(200, 200), 18_000)
    rounding = coins.Coins(copy.values)
    canvas, rounds = stego.Canvas(png.Picture(copy.width, copy.height, rounding.pixels), rounding), 60
    expected = {index: rounding.chance(index) for index in rounding.free}
    ups, pairs = [0.0] * 10, [0] * 10
    for turn in range(rounds):
        rounding.toss(rounding.free)
        stego.embed(canvas, b"I8ST" + noise(4, turn), noise(32, turn))
        for index, chance in expected.items():
            ups[int(chance * 10)] += (rounding.pixels[index] > rounding.free[index] >> 32) - chance
            pairs[int(chance * 10)] += 1
    assert all(count > 5000 and abs(excess) < 6 * (count / 4) ** 0.5 for excess, count in zip(ups, pairs)), (ups, pairs)


@pytest.mark.parametrize("colour", ["white", "black", (40, 90, 200)])
def test_flat_areas_stay_flat(colour):
    """A single point out of tune in the middle of a uniform sky, or of a drawing, is the easiest thing to see."""
    canvas = stego.prepare(halves(colour), len(SMALL))
    stego.embed(canvas, SMALL, KEY)
    image = opened(png.write(canvas.picture))
    corner = image.crop((0, 0, image.width // 5, image.height))
    assert corner.getcolors() == [(corner.width * corner.height, Image.new("RGB", (1, 1), colour).getpixel((0, 0)))]


def test_grey_stays_grey():
    shades = Image.frombytes("L", (100, 300), noise(30000)).convert("RGB")
    canvas = stego.prepare(halves(shades), len(SMALL))
    stego.embed(canvas, SMALL, KEY)
    image = opened(png.write(canvas.picture))
    left = image.crop((0, 0, image.width // 5, image.height)).tobytes()
    assert left[0::3] == left[1::3] == left[2::3] and len(set(left)) > 100


def test_no_two_copies_are_alike():
    made = {png.write(stego.prepare(picture(200, 200), 8).picture) for _ in range(4)}
    assert len(made) == 4


@pytest.mark.parametrize("plain", [Image.new("RGB", (300, 300), "red"), Image.frombytes("L", (300, 300), noise(90000)),
                                   opened(halves("white")).resize((100, 300)).crop((0, 0, 40, 300)).resize((300, 300), Image.Resampling.NEAREST)])
def test_images_where_changes_would_show_are_refused(plain):
    with pytest.raises(UsageError) as error:
        stego.prepare(saved(plain), len(SMALL))
    assert error.value.key == "image-too-plain"


def test_how_many_coins_are_enough(monkeypatch):
    """The limit is the one of the specification, §7.1: here it is worked out again."""
    canvas = stego.prepare(picture(200, 200), len(SMALL))
    bits = 8 * (canvas.picture.width * canvas.picture.height // 1500)
    usable = [stretched % 2**32 / 2**32 for index, stretched in canvas.rounding.free.items() if index % 24 > 2]
    fair = sum(2 * min(chance, 1 - chance) for chance in usable)
    assert 40 < len(usable) / bits < 60 and bits / 2 * math.exp(-fair / bits) < 1e-6
    monkeypatch.setattr(coins, "EDGE", 0.02)  # a little less than half of the coins: 20 each, too few
    with pytest.raises(UsageError):
        stego.prepare(picture(200, 200), len(SMALL))


def test_a_bit_that_nothing_can_change():
    """It cannot happen with an image that has been accepted; if it did, better an error than tossing for ever."""
    canvas = stego.prepare(picture(200, 200), len(SMALL))
    canvas.rounding.free.clear()
    with pytest.raises(UsageError) as error:
        stego.embed(canvas, SMALL, KEY)
    assert error.value.key == "image-too-plain"


# ---- The coins ------------------------------------------------------------------------------------------------------

def test_keystream_is_big_endian():
    # RFC 8439, appendix A.1, vector 1: zero key, zero nonce, counter 0 -> 76 b8 e0 ad a0 f1 3d 90 ...
    words = coins.words(coins.stream(bytes(32)))
    assert [next(words), next(words)] == [0x76B8E0AD, 0xA0F13D90]


def test_rounding():
    certain = [-3.0, 0.0, 0.2, 7.0, 7.44, 7.56, 254.6, 255.0, 260.5]
    rounded = coins.Coins(array("f", certain))
    assert list(rounded.pixels) == [0, 0, 0, 7, 7, 8, 255, 255, 255] and not rounded.free
    many = coins.Coins(array("f", [7.475, 100.5, 254.525] * 4000))
    for place, (lower, chance) in enumerate([(7, 0.25), (100, 0.5), (254, 0.75)]):
        fallen = many.pixels[place::3]
        assert set(fallen) == {lower, lower + 1} and abs(fallen.count(lower + 1) / 4000 - chance) < 0.05
    assert not coins.Coins(array("f", [7.5, 7.5, 7.5])).free and len(coins.Coins(array("f", [7.5, 7.5, 9.5])).free) == 3


# ---- The copy -------------------------------------------------------------------------------------------------------

def test_the_smallest_cover():
    needed = stego.min_pixels(len(PAYLOAD))
    assert 1.7e6 < needed < 1.9e6  # a screen of 1920 x 1080 is enough
    assert stego.min_pixels(700, 10) == stego.min_pixels(700) and stego.min_pixels(700, 10**7) == 10**7  # settings: only stricter
    side = int(stego.min_pixels(len(SMALL)) ** 0.5) + 1
    canvas = stego.prepare(picture(side, side), len(SMALL))
    assert canvas.picture.width * canvas.picture.height >= 1500 * 12
    with pytest.raises(UsageError) as error:
        stego.prepare(picture(side - 5, side - 5), len(SMALL))
    assert error.value.key == "image-too-small" and str(stego.min_pixels(len(SMALL))) in str(error.value)


def test_the_largest_payload():
    assert stego.min_pixels(10_000) < 25_000_000
    with pytest.raises(UsageError) as error:
        stego.min_pixels(10_001)
    assert error.value.key == "too-much-to-hide"


@pytest.mark.parametrize("size, pixels, copy", [
    ((4000, 3000), 1_092_000, (1280, 960)), ((3000, 4000), 1_092_000, (960, 1280)), ((1920, 1080), 1_092_000, (1440, 810)),
    ((8000, 6000), 9_000_000, (3840, 2880)), ((1500, 1500), 1_092_000, (1175, 1175)), ((30000, 4000), 1000, (1280, 171))])
def test_the_size_of_the_copy(size, pixels, copy):
    assert cover._size(*size, pixels) == copy
    assert max(size) * cover.CUT[0] / max(copy) >= cover.REDUCTION - 1e-3


def test_the_copy_is_a_piece_of_the_original():
    """Cut at most by 6 % and made smaller, always upright: otherwise a photograph would look strange."""
    slope = Image.linear_gradient("L").resize((400, 300))  # darker at the top
    copy = cover.reduced(saved(Image.merge("RGB", (slope, slope.transpose(Image.Transpose.ROTATE_180), slope))), 60_000)
    red, last = copy.values[0::3], 3 * copy.width * (copy.height - 1)
    assert (copy.width, copy.height) == (313, 235) and red[0] < 18 and copy.values[last] > 237
    assert copy.values[1] > 237 and copy.values[last + 1] < 18 and all(a <= b + 1 for a, b in zip(red, red[copy.width :]))


def test_a_photograph_held_upright():
    """The camera only writes how it was held: the copy is turned, and does not say it (R-STEGO-7)."""
    exif = Image.Exif()
    exif[274], exif[271] = 6, "Fotocamera"
    slope = Image.linear_gradient("L").resize((400, 300)).convert("RGB")
    photo = saved(slope, "JPEG", exif=exif, quality=95)
    assert cover.look(photo) == (300, 400) and b"Fotocamera" in photo
    copy = cover.reduced(photo, 60_000)
    seen = ImageOps.exif_transpose(opened(photo)).resize((copy.width, copy.height))
    assert copy.width < copy.height and max(abs(a - b) for a, b in zip(copy.values, seen.tobytes())) < 20


def kinds(data: bytes) -> set[bytes]:
    found, position = set(), 8
    while position < len(data):
        found.add(data[position + 4 : position + 8])
        position += 12 + int.from_bytes(data[position : position + 4], "big")
    return found


def rows(size: int) -> bytes:
    return b"".join(b"\0" + noise(size, row) for row in range(200))


def test_nothing_but_the_pixels_is_kept():
    """Not when the picture was taken, nor with what, nor the words of who made it; and not the name of this program."""
    extra = chunk(b"tEXt", b"Comment\0una foto") + chunk(b"tIME", bytes([7, 234, 12, 19, 1, 2, 3])) + chunk(b"prVt", b"private")
    image = stego.hide(stego.prepare(raw_png(200, 200, 8, 2, rows(600), extra), len(SMALL)), SMALL, PW)
    assert kinds(image) == {b"IHDR", b"IDAT", b"IEND"} and b"ital8" not in image.lower() and b"i8st" not in image.lower()


def test_the_colour_profile_is_kept():
    """Without it the colours would change; but the profile of another kind of colours would be wrong."""
    source = opened(picture(200, 200))
    for data, kept in ((saved(source, icc_profile=b"profilo"), b"profilo"), (saved(source.convert("CMYK"), "JPEG", icc_profile=b"profilo"), None)):
        assert opened(data).info["icc_profile"] == b"profilo"
        assert opened(png.write(stego.prepare(data, len(SMALL)).picture)).info.get("icc_profile") == kept


@pytest.mark.parametrize("data", [saved(opened(picture(200, 200)).convert("P")), raw_png(200, 200, 16, 2, rows(1200)),
                                  raw_png(200, 200, 8, 2, rows(600), chunk(b"tRNS", bytes(6))),
                                  raw_png(200, 200, 8, 2, rows(600), chunk(b"acTL", struct.pack(">II", 1, 0)))],
                         ids=["palette", "16-bit", "transparent-colour", "animated"])
def test_any_colour_image_will_do(data):
    """Of any kind: what is written is always a new image, of the simplest one."""
    assert stego.reveal(stego.hide(stego.prepare(data, len(SMALL)), SMALL, PW), PW) == SMALL


def test_transparency_becomes_white():
    clear = Image.new("RGBA", (300, 300), (255, 0, 0, 0))
    clear.paste(opened(picture(200, 300)), (100, 0))
    copy = cover.reduced(saved(clear), 20_000)
    assert copy.values[:3].tolist() == [255, 255, 255]


def test_a_jpeg_would_lose_what_it_hides():
    """The reason for writing a PNG: even at the highest quality the bits do not survive."""
    image = stego.hide(stego.prepare(picture(200, 200), len(SMALL)), SMALL, PW)
    with pytest.raises(CorruptError):
        stego.reveal(saved(opened(saved(opened(image), "JPEG", quality=100, subsampling=0))), PW)


def test_covers_refused_at_first_sight():
    whole = picture(300, 200)
    jpeg = saved(opened(whole), "JPEG")
    assert cover.look(whole) == cover.look(jpeg) == (300, 200) and cover.look(whole, 60_000)
    for bad, needed, key in ((b"GIF89a", 0, "not-cover"), (whole, 60_001, "image-too-small"), (jpeg, 60_001, "image-too-small"),
                             (jpeg[:60], 0, "image"), (whole[:20], 0, "image")):
        with pytest.raises((UsageError, CorruptError)) as refusal:
            cover.look(bad, needed)
        assert refusal.value.key == key
    with pytest.raises(UsageError) as refusal:
        cover.look(raw_png(20000, 20000, 8, 2, b""))
    assert refusal.value.key == "image-size" and " 100 milioni" in str(refusal.value)
    for cut in (whole[:-20000], jpeg[:-20000]):
        with pytest.raises(CorruptError):
            cover.reduced(cut, 1000)


# ---- The image that is read -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["L", "P", "LA"])
def test_other_colour_types_are_not_ours(mode):
    with pytest.raises(UsageError) as error:
        stego.reveal(picture(mode=mode), PW)
    assert error.value.key == "image-type"


def test_16_bit_images_are_not_ours():
    data = raw_png(500, 420, 16, 2, (b"\0" + noise(500 * 6)) * 420)
    assert opened(data).mode == "RGB"  # Pillow alone would not notice
    with pytest.raises(UsageError) as error:
        stego.reveal(data, PW)
    assert error.value.key == "image-type"


def test_converted_without_loss():
    """Interlaced, or with transparency added: the values are the same, and nothing is lost."""
    image = stego.hide(stego.prepare(picture(200, 200), len(SMALL)), SMALL, PW)
    assert stego.reveal(saved(opened(image).convert("RGBA"), optimize=True), PW) == SMALL
    # One Adam7 pass holds a 1 x 1 image: enough to prove that the reader accepts the flag.
    assert png.read(raw_png(1, 1, 8, 2, b"\0abc", interlace=1)).values == b"abc"


def test_damaged_images():
    good = picture(60, 60)
    for bad in (good[:20], good[:-300], good[:60] + b"\0" * 50 + good[110:], b"\x89PNG\r\n\x1a\n"):
        with pytest.raises(CorruptError):
            png.read(bad)
    with pytest.raises(UsageError):
        png.read(b"GIF89a")
    with pytest.raises(UsageError):
        png.read(raw_png(20000, 20000, 8, 2, b""))
