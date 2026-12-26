"""The method used until 0.0.5: the program only reads it, for the images that exist already (Format §7.1)."""

import pytest
from own_vectors import hidden_by_version_1
from samples import noise, picture

from ital8_seed_tools.base.errors import CorruptError
from ital8_seed_tools.layers import keystream, png, stego, stego_old

PAYLOAD, PW = b"I8ST" + noise(700, seed=7), "photo hidden layer test"


def hidden(image: bytes, payload: bytes = PAYLOAD) -> bytes:
    return hidden_by_version_1(image, payload, stego_old.key_of(png.read(image), PW))


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_an_old_image_is_still_read(mode):
    image = hidden(picture(mode=mode))
    assert stego.reveal(image, PW) == PAYLOAD
    for wrong in ("wrong password", PW + " ", ""):
        with pytest.raises(CorruptError) as error:
            stego.reveal(image, wrong)
        assert error.value.key == "nothing-hidden"


def test_order_is_a_permutation():
    order = list(stego_old.order(bytes(range(32)), 5000))
    assert sorted(order) == list(range(5000)) and order != sorted(order)


def test_order_matches_the_textbook_shuffle():
    # The text of the specification, written with the full array.
    key, total = bytes(range(32)), 3000
    words = (int.from_bytes(piece, "big") for piece in keystream.pieces(key, 4))

    def uniform(n):
        while True:
            w = next(words)
            if w < 2**32 // n * n:
                return w % n

    order = list(range(total))
    for i in range(total):
        j = i + uniform(total - i)
        order[i], order[j] = order[j], order[i]
    assert list(stego_old.order(key, total)) == order


def test_biased_words_are_rejected(monkeypatch):
    # With 3 positions left the word 2^32 - 1 is skipped; with 2 left it is fair, and odd.
    monkeypatch.setattr(stego_old, "pieces", lambda key, size: (word.to_bytes(size, "big") for word in (2**32 - 1, 5, 2**32 - 1, 0)))
    assert list(stego_old.order(bytes(32), 3)) == [2, 0, 1]


def test_longest_length_accepted_by_the_reader(monkeypatch):
    # Lengths up to 1 % of the values reach the check of the leading bytes; longer ones never do.
    image, seen = png.read(picture(110, 100)), []  # 33000 values, at most 330 bits, 37 bytes
    monkeypatch.setattr(stego_old, "layer_of", lambda payload: seen.append(len(payload)))
    monkeypatch.setattr(stego_old, "key_of", lambda picture, password: bytes(32))
    for length in (37, 38):
        for bit, place in zip(f"{length:032b}", stego_old.order(bytes(32), len(image.values))):
            image.values[place] = image.values[place] & 0xFE | int(bit)
        with pytest.raises(CorruptError):
            stego_old.extract(image, PW)
    assert seen == [37]


@pytest.mark.parametrize("side", [1, 32, 33])
def test_images_too_small_to_hide_anything(side):
    with pytest.raises(CorruptError) as error:
        stego.reveal(picture(side, side), PW)
    assert error.value.key == "nothing-hidden"


def test_hidden_bits_and_transparency_do_not_enter_the_salt():
    plain, transparent = (png.read(picture(30, 20, mode)) for mode in ("RGB", "RGBA"))
    before = stego_old.salt_of(plain)
    for index in range(0, len(plain.values), 7):
        plain.values[index] ^= 1
    assert stego_old.salt_of(plain) == before != stego_old.salt_of(transparent)
    assert len(transparent.values) == 30 * 20 * 3
