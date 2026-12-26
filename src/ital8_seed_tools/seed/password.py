"""Password of the inner layer: eight words, a code, or one chosen by the user (§7.1.1)."""

from dataclasses import dataclass

from . import assurance, sources
from .accumulator import Accumulator, dice_roll
from .extract import hkdf_expand, wordlist

WORDS, CODE, OWN = "words", "code", "own"
KINDS = (WORDS, CODE, OWN)  # the first is the one suggested
WORDS_INFO = b"ital8-seed-tools/v1/password"
CODE_INFO = b"ital8-seed-tools/v1/password-code"
WORD_COUNT, CODE_LENGTH = 8, 18  # 88 and 90 bits
OWN_LENGTH = 14  # at least
ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # five bits each; i, l, o and u look like others on paper
_LOOKALIKES = str.maketrans("ilo", "110")
REAL_DICE = "F3-dadi"


def _groups(data: bytes, size: int, count: int) -> list[int]:
    """The first `count` groups of `size` bits, most significant first."""
    bits, total = int.from_bytes(data, "big"), len(data) * 8
    return [bits >> total - size * place & (1 << size) - 1 for place in range(1, count + 1)]


def from_state(state: bytes | bytearray, kind: str) -> str:
    """The password that a state of the accumulator gives, in the form of `canonical` (R-PWD-2)."""
    if kind == WORDS:
        return " ".join(wordlist()[index] for index in _groups(hkdf_expand(state, WORDS_INFO, 11), 11, WORD_COUNT))
    if kind == CODE:
        return "".join(ALPHABET[index] for index in _groups(hkdf_expand(state, CODE_INFO, 12), 5, CODE_LENGTH))
    raise ValueError("kind of password")


def grouped(code: str) -> list[str]:
    """Three groups of six are easier to copy than eighteen characters."""
    return [code[start : start + 6] for start in range(0, CODE_LENGTH, 6)]


def canonical(typed: str) -> str:
    """The form that enters the key derivation: words of the list in lowercase, one space between them (R-PWD-5).

    Anything else is left as it is.
    """
    words = typed.lower().split()
    return " ".join(words) if words and set(words) <= set(wordlist()) else typed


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
    accumulator = Accumulator.for_password()
    accumulator.absorb("G1-kernel", sources.read_kernel().record())
    reading = sources.read_hardware(sources.detect())
    accumulator.absorb(f"G2-{reading.source}", reading.record())
    if real_rolls:
        accumulator.absorb(REAL_DICE, b"".join(dice_roll(*roll) for roll in real_rolls))
    value = from_state(accumulator.state, kind)
    accumulator.wipe()
    return Generated(value, reading.source, assurance.assess(WORD_COUNT, [reading.source], len(real_rolls)))
