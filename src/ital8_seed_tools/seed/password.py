"""Password of the inner layer: eight words, a code, or one chosen by the user (§7.1.1)."""

from dataclasses import dataclass

from . import assurance, sources
from .extract import wordlist
from .pool import Pool
from .records import dice_roll

WORDS, CODE, OWN = "words", "code", "own"
KINDS = (WORDS, CODE, OWN)  # the first is the one suggested
LABEL = b"ital8-seed-tools/v4/password"  # of the pool, when there is no seed to generate
PURPOSES = {WORDS: b"ital8-seed-tools/v4/password/words", CODE: b"ital8-seed-tools/v4/password/code"}
BYTES = {WORDS: 11, CODE: 12}
WORD_COUNT, CODE_LENGTH = 8, 18  # 88 and 90 bits
OWN_LENGTH, OWN_VARIETY = 14, 6  # at least: characters, and different ones
ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # five bits each; i, l, o and u look like others on paper
_LOOKALIKES = str.maketrans("ilo", "110")
REAL_DICE = "F3-dadi"


def _groups(data: bytes, size: int, count: int) -> list[int]:
    """The first `count` groups of `size` bits, most significant first."""
    bits, total = int.from_bytes(data, "big"), len(data) * 8
    return [bits >> total - size * place & (1 << size) - 1 for place in range(1, count + 1)]


def drawn(pool: Pool, kind: str) -> str:
    """The password that a pool gives, in the form of `canonical` (R-PWD-2)."""
    data = pool.draw(PURPOSES[kind], BYTES[kind])
    if kind == WORDS:
        return " ".join(wordlist()[index] for index in _groups(data, 11, WORD_COUNT))
    return "".join(ALPHABET[index] for index in _groups(data, 5, CODE_LENGTH))


def grouped(code: str) -> list[str]:
    """Three groups of six are easier to copy than eighteen characters."""
    return [code[start : start + 6] for start in range(0, CODE_LENGTH, 6)]


def canonical(typed: str) -> str:
    """The form that enters the key derivation: words of the list in lowercase, one space between them (R-PWD-5).

    Anything else is left as it is.
    """
    words = typed.lower().split()
    return " ".join(words) if words and set(words) <= set(wordlist()) else typed


def too_simple(own: str) -> bool:
    """The only weakness that a program can be sure of: the same few characters again and again."""
    return len(set(own.casefold())) < OWN_VARIETY


def readings(typed: str) -> list[str]:
    """What a password copied from paper can mean, the most likely first (R-PWD-5)."""
    plain = "".join(typed.lower().split()).replace("-", "").translate(_LOOKALIKES)
    code = [plain] if len(plain) == CODE_LENGTH and set(plain) <= set(ALPHABET) else []
    return list(dict.fromkeys([*code, canonical(typed)]))


@dataclass(frozen=True)
class Generated:
    value: str
    source: str  # the one read for G2
    trust: assurance.Trust


def generate(kind: str = WORDS, real_rolls: list[tuple[int, int]] = ()) -> Generated:
    """Password for existing content: kernel, hardware and, if wanted, real dice (R-PWD-3).

    `real_rolls` are pairs (value, time in ns).
    """
    pool = Pool(LABEL)
    pool.add("G1-kernel", sources.read_kernel().record())
    reading = sources.read_hardware(sources.detect())
    pool.add(f"G2-{reading.source}", reading.record())
    if real_rolls:
        pool.add(REAL_DICE, b"".join(dice_roll(*roll) for roll in real_rolls))
    value = drawn(pool, kind)
    pool.wipe()
    return Generated(value, reading.source, assurance.assess(WORD_COUNT, [reading.source], len(real_rolls)))
