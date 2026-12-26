"""Whether what should be mixed is really mixed (§6.4, §6.5, Format §7).

These tests cannot prove that a source is good: a generator that somebody has rigged can pass them all. They notice a
sum that forgets something, repeats itself or prefers some results, which is what a mistake in the code would do.
"""

import math
import random
from collections import Counter

import pytest
from samples import picture

from ital8_seed_tools.layers import keystream, png, stego
from ital8_seed_tools.seed import extract, password, pool
from ital8_seed_tools.seed.generation import LABEL, Generation

SIZES = {"G1-kernel": 48, "G2-tpm": 48, "F1-testo": 20, "F1-tasti": 340, "F3-dadi": 180, "F3-dadi-virtuali": 27, "G3-tpm": 48}
RESULTS = {"24 words": lambda gathered: extract.entropy(gathered, 24), "12 words": lambda gathered: extract.entropy(gathered, 12),
           "password": lambda gathered: gathered.draw(password.PURPOSES["words"], 11)}


def key(line: dict[str, bytes], result: str = "24 words") -> int:
    gathered = pool.Pool(LABEL)
    for label, data in line.items():
        gathered.add(label, data)
    return int.from_bytes(RESULTS[result](gathered), "big")


def chi_square(observed, expected: float) -> float:
    return sum((count - expected) ** 2 / expected for count in observed)


def limit(outcomes: int) -> float:
    """What chance alone exceeds less than once in a million million tests."""
    return outcomes - 1 + 7.5 * math.sqrt(2 * (outcomes - 1)) + 40


@pytest.mark.parametrize("result, bits", [("24 words", 256), ("12 words", 128), ("password", 88)])
@pytest.mark.parametrize("source", SIZES)
def test_a_single_bit_changes_half_of_the_result(source, result, bits):
    """The avalanche: whatever source it belongs to, and wherever it is, each bit reaches every bit of the result, half of the times."""
    chance, turned, distances = random.Random(source + result), Counter(), []
    for _ in range(700):
        line = {label: chance.randbytes(size) for label, size in SIZES.items()}
        before = key(line, result)
        place = chance.randrange(SIZES[source] * 8)
        data = bytearray(line[source])
        data[place // 8] ^= 1 << place % 8
        changed = before ^ key({**line, source: bytes(data)}, result)
        distances.append(changed.bit_count())
        turned.update(bit for bit in range(bits) if changed >> bit & 1)
    average = sum(distances) / len(distances)
    assert abs(average - bits / 2) < 6 * math.sqrt(bits / 4 / len(distances)), average
    assert min(distances) > bits / 2 - 8 * math.sqrt(bits / 4)  # never a change that shows only somewhere
    assert all(abs(turned[bit] - 350) < 6.5 * math.sqrt(175) for bit in range(bits))  # and no bit that stays aside


def test_neighbours_are_strangers():
    """The most regular line there can be, a counter: the keys have nothing regular left."""
    keys = [key({**{label: bytes(size) for label, size in SIZES.items()}, "F3-dadi": number.to_bytes(180, "big")}) for number in range(4000)]
    assert len(set(keys)) == 4000
    ones = Counter(bit for value in keys for bit in range(256) if value >> bit & 1)
    assert all(abs(ones[bit] - 2000) < 6.5 * math.sqrt(1000) for bit in range(256))
    steps = [(one ^ other).bit_count() for one, other in zip(keys, keys[1:], strict=False)]
    assert abs(sum(steps) / len(steps) - 128) < 6 * 8 / math.sqrt(len(steps))


def test_the_results_say_nothing_about_one_another():
    """From the same key: 12 words, 24 words and the password have no more in common than three keys of strangers."""
    chance, together = random.Random(1), Counter()
    for _ in range(3000):
        line = {label: chance.randbytes(size) for label, size in SIZES.items()}
        long, short, secret = key(line), key(line, "12 words"), key(line, "password")
        together["first half"] += (long >> 128 ^ short).bit_count()
        together["second half"] += ((long & (1 << 128) - 1) ^ short).bit_count()
        together["password"] += (long >> 168 ^ secret).bit_count()
    for name, bits in (("first half", 128), ("second half", 128), ("password", 88)):
        assert abs(together[name] / 3000 - bits / 2) < 6 * math.sqrt(bits / 4 / 3000), name


def test_no_word_is_preferred():
    """Real sessions, with the real generator of the kernel: every word of the list, in every place, as often as the others."""
    words, first, count = Counter(), Counter(), 1500
    index = {word: number for number, word in enumerate(extract.wordlist())}
    for _ in range(count):
        session = Generation()
        session.add_chip()
        session.add_keys()
        session.add_dice()
        found = session.words(24)
        words.update(index[word] for word in found[:-1])  # the last one holds the checksum
        first.update(index[word] // 128 for word in found[:1])
    assert chi_square((words[number] for number in range(2048)), 23 * count / 2048) < limit(2048)
    assert chi_square((first[number] for number in range(16)), count / 16) < limit(16)


# --- where the bits go in an image ---------------------------------------------------------------------------

def shares(password: str, side: int = 240) -> tuple[png.Picture, list[int]]:
    """For each value of an image that carries something, the hidden bits it takes part in: 512, one for each bit of a number."""
    image = png.read(picture(side, side))
    source = keystream.pieces(stego.key_of(image, password), stego.BLOCK)
    blocks = side * side // stego.PIXELS_PER_BLOCK
    return image, [int.from_bytes(piece, "big") for piece, _ in zip(source, range(blocks + side * side * 21 // 8))][blocks:]


@pytest.mark.parametrize("secret", ["nascosta", "a", "una password molto più lunga"])
def test_every_hidden_bit_is_scattered_over_the_whole_image(secret):
    """Each one depends on half of the values, in every square and in every channel: no part of the image matters more than another."""
    _, pieces = shares(secret)
    places = [number // 21 * 24 + number % 21 + 3 for number in range(len(pieces))]
    for part in range(4):  # a quarter of the image at a time, from the top to the bottom, and one channel at a time
        some = [piece for piece, index in zip(pieces, places) if index * 4 // (240 * 240 * 3) == part and index % 3 == part % 3]
        counts = [0] * 512
        for piece in some[:3000]:
            for bit in range(512):
                counts[bit] += piece >> bit & 1
        assert sum((count - 1500) ** 2 / 750 for count in counts) < limit(513)


def test_another_password_or_another_image_means_other_places():
    """Whoever has one image does not know where to look in the next: the pieces also come from the image itself."""
    found = [shares(secret, side)[1] for side in (240, 241) for secret in ("a", "b")]
    for number, first in enumerate(found):
        for second in found[number + 1:]:
            alike = sum((one ^ other).bit_count() for one, other in zip(first, second[:20_000], strict=False))
            assert abs(alike / (512 * min(len(first), 20_000)) - 0.5) < 0.002
