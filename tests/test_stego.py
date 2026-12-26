"""What is hidden in an image: it comes back, and nobody can tell that it is there (R-STEGO)."""

import io
import struct
from array import array
from collections import Counter

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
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
    canvas = stego.prepare(picture(320, 300), len(SMALL))
    stego.embed(canvas, SMALL, KEY)
    width, height, values = canvas.picture.width, canvas.picture.height, canvas.picture.values
    count = width * height // 24000
    source = stego.pieces(KEY)
    blocks = [bytearray(next(source)) for _ in range(count)]
    number = 0
    for y in range(height):
        for x in range(width):
            pixel = y * width + x
            if pixel % 8 == 0:
                continue
            for channel in range(3):
                piece = next(source)
                if values[3 * pixel + channel] % 2:
                    for place in range(64):
                        blocks[number % count][place] ^= piece[place]
                number += 1
    assert count == 2 and blocks[0].startswith(b"\0\0\0\x08" + SMALL)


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
    copy = cover.reduced(picture(200, 200), 24_000)
    pixels, found = coins.rounded(copy.values, 1)
    canvas = stego.Canvas(png.Picture(copy.width, copy.height, pixels), found)
    before = bytes(pixels)
    stego.embed(canvas, SMALL, KEY)
    lower = dict(found[0])
    changed = {index for index, value in enumerate(before) if value != pixels[index]}
    assert changed and changed <= lower.keys() and all(pixels[index] - value in (0, 1) for index, value in found[0])
    assert all(abs(max(0, min(255, value)) - pixels[index]) <= 0.5 + (coins.FARTHEST if index in lower else 0) for index, value in enumerate(copy.values))


def test_which_values_are_coins():
    """The nearest to halfway of each block, and as many as are needed; never in the pixels that give the salt (§7.1)."""
    copy = cover.reduced(picture(320, 300), 48_000)
    pixels, found = coins.rounded(copy.values, 2)
    for block, mine in enumerate(found):
        chosen, distance = {index for index, _ in mine}, lambda index: abs(copy.values[index] % 1 - 0.5)
        farthest = max(map(distance, chosen))
        others = [index for index, value in enumerate(copy.values) if index % 24 > 2 and coins.number_of(index) % 2 == block and 0 < value < 255 and index not in chosen]
        assert len(chosen) == 640 and all(index % 24 > 2 for index in chosen) and farthest < 0.02 and all(distance(index) >= farthest for index in others)
        assert all(lower == int(copy.values[index]) for index, lower in mine)


def test_every_way_of_saying_it_is_as_likely():
    """The heart of the method: six coins and three bits can be said in eight ways, and each one comes out one time in eight."""
    pieces = [0b101, 0b011, 0b110, 0b111, 0b001, 0b100]
    for wanted in range(8):
        found = Counter(coins.choose(pieces, wanted) for _ in range(8000))
        for sides in found:
            total = 0
            for place, piece in enumerate(pieces):
                total ^= piece * (sides >> place & 1)
            assert total == wanted
        assert len(found) == 8 and sum((count - 1000) ** 2 / 1000 for count in found.values()) < 60
    assert coins.choose([0b110, 0b110], 0b001) is None and coins.choose([], 0) == 0 and coins.choose([], 1) is None


def test_coins_fall_as_often_as_without_a_secret():
    """Something different is hidden many times in the same copy: each coin is up half of the times, and so is each pair of neighbours alike."""
    copy = cover.reduced(picture(200, 200), 24_000)
    pixels, found = coins.rounded(copy.values, 1)
    canvas, rounds = stego.Canvas(png.Picture(copy.width, copy.height, pixels), found), 60
    up, alike = 0, 0
    for turn in range(rounds):
        stego.embed(canvas, b"I8ST" + noise(56, turn), noise(32, turn))
        sides = [pixels[index] - lower for index, lower in found[0]]
        up += sum(sides)
        alike += sum(one == other for one, other in zip(sides, sides[1:]))
    assert all(abs(count - 640 * rounds / 2) < 6 * (640 * rounds / 4) ** 0.5 for count in (up, alike)), (up, alike)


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
                                   opened(halves("white")).resize((100, 300)).crop((0, 0, 35, 300)).resize((300, 300), Image.Resampling.NEAREST)])
def test_images_where_changes_would_show_are_refused(plain):
    with pytest.raises(UsageError) as error:
        stego.prepare(saved(plain), len(SMALL))
    assert error.value.key == "image-too-plain"


def test_how_many_coins_are_enough(monkeypatch):
    """In a photograph there are about ten times as many as needed; one less than needed, and the image is refused."""
    copy = cover.reduced(picture(200, 200), 24_000)
    there_are = sum(abs(value % 1 - 0.5) < 0.05 and 0 < value < 255 and index % 24 > 2 for index, value in enumerate(copy.values))
    monkeypatch.setattr(coins, "ENOUGH", there_are)
    assert 4000 < there_are < 9000 and len(coins.rounded(copy.values, 1)[1][0]) == there_are
    monkeypatch.setattr(coins, "ENOUGH", there_are + 1)
    with pytest.raises(UsageError) as error:
        coins.rounded(copy.values, 1)
    assert error.value.key == "image-too-plain"


def test_a_bit_that_nothing_can_change():
    """It cannot happen with 128 coins to spare; if it did, better an error than an image that says something else."""
    canvas = stego.prepare(picture(200, 200), len(SMALL))
    with pytest.raises(UsageError) as error:
        stego.embed(stego.Canvas(canvas.picture, [canvas.coins[0][:50]]), SMALL, KEY)
    assert error.value.key == "image-too-plain"


# ---- The coins ------------------------------------------------------------------------------------------------------

def test_the_keystream_comes_in_pieces():
    # RFC 8439, appendix A.1, vector 1: zero key, zero nonce, counter 0 -> 76 b8 e0 ad a0 f1 3d 90 ...
    pieces = stego.pieces(bytes(32))
    assert next(pieces).hex().startswith("76b8e0ada0f13d90") and len(next(pieces)) == 64
    # The pieces are taken many at a time: nothing is lost, or repeated, from one batch to the next.
    many = [next(pieces) for _ in range(3000)]
    whole = Cipher(algorithms.ChaCha20(bytes(32), bytes(16)), mode=None).encryptor().update(bytes(64 * 3002))
    assert b"".join(many) == whole[128:]


def test_rounding(monkeypatch):
    monkeypatch.setattr(coins, "ENOUGH", 0)
    certain = [-3.0, 0.0, 0.2, 7.0, 7.44, 7.56, 254.6, 255.0, 260.5]
    assert list(coins.rounded(array("f", certain), 1)[0]) == [0, 0, 0, 7, 7, 8, 255, 255, 255]
    assert coins.rounded(array("f", [100.501, 7.499, 3.5] * 8), 1)[0] == bytes([101, 7, 4] * 8)


def test_numbers_have_no_gaps():
    carriers = [index for index in range(24 * 9) if index % 24 > 2]
    assert [coins.number_of(index) for index in carriers] == list(range(len(carriers)))


# ---- The copy -------------------------------------------------------------------------------------------------------

def test_the_smallest_cover():
    needed = stego.min_pixels(len(PAYLOAD))
    assert needed == 480_000  # half a million pixels: any photograph
    assert stego.min_pixels(700, 10) == stego.min_pixels(700) and stego.min_pixels(700, 10**7) == 10**7  # settings: only stricter
    side = int(stego.min_pixels(len(SMALL)) ** 0.5) + 1
    canvas = stego.prepare(picture(side, side), len(SMALL))
    assert canvas.picture.width * canvas.picture.height >= 24_000 and len(canvas.coins) == 1
    with pytest.raises(UsageError) as error:
        stego.prepare(picture(side - 5, side - 5), len(SMALL))
    assert error.value.key == "image-too-small" and str(stego.min_pixels(len(SMALL))) in str(error.value)


def test_the_largest_payload():
    assert stego.min_pixels(18_000) < 4032 * 3024  # the photograph of a phone is enough
    with pytest.raises(UsageError) as error:
        stego.min_pixels(18_001)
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
