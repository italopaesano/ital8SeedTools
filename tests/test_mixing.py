"""Whether what should be mixed is really mixed (§6.4, §6.5, Format §7).

These tests cannot prove that a source is good: a generator that somebody has rigged can pass them all. They notice a
sum that forgets something, repeats itself or prefers some results, which is what a mistake in the code would do.
"""

import math
import random
from collections import Counter

import pytest
from samples import picture

from ital8_seed_tools.layers import png, stego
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

@pytest.mark.parametrize("secret", ["nascosta", "a", "una password molto più lunga"])
def test_the_bits_are_scattered_over_the_whole_image(secret):
    """Every hidden bit has its values in all the squares and all the channels, and as many as the others."""
    side = 400
    image = png.read(picture(side, side))
    mask, shares = stego.layout(image, stego.derive_key(secret, stego.salt_of(image)))
    shares, bits = list(shares), 8 * len(mask)
    assert len(shares) == side * side * 3 * 7 // 8 and [index for index, _ in shares] == sorted({index for index, _ in shares})
    sizes = Counter(bit for _, bit in shares)
    assert chi_square((sizes[bit] for bit in range(bits)), len(shares) / bits) < limit(bits)
    squares = Counter((bit % 8, index // 3 % side // 100, index // 3 // side // 100) for index, bit in shares)
    assert chi_square((squares[bit, x, y] for bit in range(8) for x in range(4) for y in range(4)), len(shares) / 128) < limit(128)
    channels = Counter((bit % 8, index % 3) for index, bit in shares)
    assert chi_square((channels[bit, channel] for bit in range(8) for channel in range(3)), len(shares) / 24) < limit(24)
    steps = Counter((other - one) % bits * 16 // bits for (_, one), (_, other) in zip(shares, shares[1:], strict=False))
    assert chi_square((steps[part] for part in range(16)), (len(shares) - 1) / 16) < limit(16)


def test_another_password_or_another_image_means_other_places():
    """Whoever has one image does not know where to look in the next: the order also comes from the image itself."""
    one, other = png.read(picture(300, 300)), png.read(picture(300, 301))
    places = [[bit for _, bit in stego.layout(image, stego.derive_key(secret, stego.salt_of(image)))[1]] for image in (one, other) for secret in ("a", "b")]
    for number, first in enumerate(places):
        for second in places[number + 1:]:
            alike = sum(a == b for a, b in zip(first, second, strict=False)) / len(first)
            assert alike < 1.2 / 480  # with 480 bits, one time in 480 by chance
